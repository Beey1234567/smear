// Scaling, colour conversion, tone mapping and overlay for bi-planar 4:2:0 video,
// and the way into and out of the frame rate converter.
// Written from the formulas in ITU-R BT.601, BT.709, BT.1886, BT.2020, BT.2100
// and BT.2390. src/reference_tests.blood holds the same formulas for the CPU tests.
#include <metal_stdlib>
using namespace metal;

constant int  TAPS    [[function_constant(0)]];
constant bool OVERLAY [[function_constant(1)]];
constant int  MODE    [[function_constant(2)]]; // as BbmGpuConfig.mode

struct Color {
    float y_mul, y_add, c_mul, c_add;
    float in_y_mul, in_y_add, in_c_mul, in_c_add;
    float r_cr, g_cb, g_cr, b_cb;
    float gamut[9];
    float src_peak_pq, knee, target_pq, target_nits;
    float kr, kb;
};

// Intermediate textures are 16 bit unorm on the direct path. The filters overshoot
// 0..1, so values are stored as (v + 0.5) / 2, which keeps -0.5..1.5. The colour
// path has 32 bit float textures and stores values as they are.
static inline float4 pack_mid(float4 v) { return MODE == 0 ? v * 0.5f + 0.25f : v; }
static inline float4 unpack_mid(float4 v) { return MODE == 0 ? v * 2.0f - 0.5f : v; }

// Horizontal filter for one plane, one or two channels.
kernel void scale_h(texture2d<float, access::read> src [[texture(0)]],
                    texture2d<float, access::write> dst [[texture(1)]],
                    constant int *starts [[buffer(0)]],
                    constant float *weights [[buffer(1)]],
                    uint2 p [[thread_position_in_grid]]) {
    float4 sum = 0;
    uint x = uint(starts[p.x]);
    constant float *w = weights + p.x * uint(TAPS);
    for (int i = 0; i < TAPS; i++) sum += w[i] * src.read(uint2(x + uint(i), p.y));
    dst.write(pack_mid(sum), p);
}

static inline float4 filter_v(texture2d<float, access::read> src, constant int *starts,
                              constant float *weights, uint2 p) {
    float4 sum = 0;
    uint y = uint(starts[p.y]);
    constant float *w = weights + p.y * uint(TAPS);
    for (int i = 0; i < TAPS; i++) sum += w[i] * src.read(uint2(p.x, y + uint(i)));
    return unpack_mid(sum);
}

// Vertical filter, range and depth conversion, overlay: luma of the direct path.
kernel void direct_y(texture2d<float, access::read> src [[texture(0)]],
                     texture2d<float, access::write> dst [[texture(1)]],
                     texture2d<float, access::read> over [[texture(2), function_constant(OVERLAY)]],
                     constant int *starts [[buffer(0)]],
                     constant float *weights [[buffer(1)]],
                     constant Color &c [[buffer(2)]],
                     uint2 p [[thread_position_in_grid]]) {
    float y = saturate(filter_v(src, starts, weights, p).r * c.y_mul + c.y_add);
    if (OVERLAY) {
        float2 o = over.read(p).rg;
        y = y * o.g + o.r;
    }
    dst.write(float4(y, 0, 0, 1), p);
}

// The same for the interleaved chroma plane.
kernel void direct_c(texture2d<float, access::read> src [[texture(0)]],
                     texture2d<float, access::write> dst [[texture(1)]],
                     texture2d<float, access::read> over [[texture(2), function_constant(OVERLAY)]],
                     constant int *starts [[buffer(0)]],
                     constant float *weights [[buffer(1)]],
                     constant Color &c [[buffer(2)]],
                     uint2 p [[thread_position_in_grid]]) {
    float2 v = saturate(filter_v(src, starts, weights, p).rg * c.c_mul + c.c_add);
    if (OVERLAY) {
        float4 o = over.read(p);
        v = v * o.b + o.rg;
    }
    dst.write(float4(v, 0, 1), p);
}

// SMPTE ST 2084 (BT.2100 PQ), signal 0..1 <-> cd/m2.
constant float PQ_M1 = 2610.0f / 16384.0f;
constant float PQ_M2 = 2523.0f / 4096.0f * 128.0f;
constant float PQ_C1 = 3424.0f / 4096.0f;
constant float PQ_C2 = 2413.0f / 4096.0f * 32.0f;
constant float PQ_C3 = 2392.0f / 4096.0f * 32.0f;

template <typename T> static inline T pq_to_nits(T e) {
    T p = precise::pow(max(e, T(0)), T(1.0f / PQ_M2));
    return 10000.0f * precise::pow(max(p - PQ_C1, T(0)) / (PQ_C2 - PQ_C3 * p), T(1.0f / PQ_M1));
}
static inline float nits_to_pq(float n) {
    float p = precise::pow(max(n, 0.0f) / 10000.0f, PQ_M1);
    return precise::pow((PQ_C1 + PQ_C2 * p) / (1.0f + PQ_C3 * p), PQ_M2);
}

// BT.2390 EETF with zero black level, PQ signal in and out.
static inline float eetf(float e, constant Color &c) {
    float e1 = min(e / c.src_peak_pq, 1.0f);
    if (e1 <= c.knee) return e1 * c.src_peak_pq;
    float t = (e1 - c.knee) / (1.0f - c.knee), t2 = t * t, t3 = t2 * t;
    float max_lum = c.target_pq / c.src_peak_pq;
    float e2 = (2 * t3 - 3 * t2 + 1) * c.knee + (t3 - 2 * t2 + t) * (1 - c.knee) +
               (3 * t2 - 2 * t3) * max_lum;
    return e2 * c.src_peak_pq;
}

static inline float3 convert(float3 rgb, constant Color &c) {
    if (MODE == 1) return saturate(rgb);
    float3 lin;
    if (MODE == 3) {
        float3 nits = pq_to_nits(saturate(rgb));
        float peak = max(max(nits.r, nits.g), nits.b);
        float mapped = pq_to_nits(eetf(nits_to_pq(peak), c));
        lin = nits * (peak > 0 ? mapped / peak : 0.0f) / c.target_nits;
    } else {
        lin = precise::pow(saturate(rgb), float3(2.4f));
    }
    float3 out = float3(dot(float3(c.gamut[0], c.gamut[1], c.gamut[2]), lin),
                        dot(float3(c.gamut[3], c.gamut[4], c.gamut[5]), lin),
                        dot(float3(c.gamut[6], c.gamut[7], c.gamut[8]), lin));
    return precise::pow(saturate(out), float3(1.0f / 2.4f));
}

// Vertical filter of both planes at output luma resolution, conversion through
// RGB to BT.709, overlay on luma. Chroma goes to a full resolution texture.
kernel void color_y(texture2d<float, access::read> src_y [[texture(0)]],
                    texture2d<float, access::read> src_c [[texture(1)]],
                    texture2d<float, access::write> dst_y [[texture(2)]],
                    texture2d<float, access::write> dst_c [[texture(3)]],
                    texture2d<float, access::read> over [[texture(4), function_constant(OVERLAY)]],
                    constant int *starts_y [[buffer(0)]],
                    constant float *weights_y [[buffer(1)]],
                    constant int *starts_c [[buffer(2)]],
                    constant float *weights_c [[buffer(3)]],
                    constant int &taps_c [[buffer(4)]],
                    constant Color &c [[buffer(5)]],
                    uint2 p [[thread_position_in_grid]]) {
    float y = filter_v(src_y, starts_y, weights_y, p).r * c.in_y_mul + c.in_y_add;
    float4 sum = 0;
    for (int i = 0; i < taps_c; i++)
        sum += weights_c[p.y * uint(taps_c) + uint(i)] *
               src_c.read(uint2(p.x, uint(starts_c[p.y]) + uint(i)));
    float2 cc = unpack_mid(sum).rg * c.in_c_mul + c.in_c_add;
    float3 rgb = float3(y + c.r_cr * cc.y, y + c.g_cb * cc.x + c.g_cr * cc.y, y + c.b_cb * cc.x);
    rgb = convert(rgb, c);
    float luma = c.kr * rgb.r + (1 - c.kr - c.kb) * rgb.g + c.kb * rgb.b;
    float cb = (rgb.b - luma) / (2 * (1 - c.kb));
    float cr = (rgb.r - luma) / (2 * (1 - c.kr));
    float out = (16 + 219 * luma) / 255;
    if (OVERLAY) {
        float2 o = over.read(p).rg;
        out = out * o.g + o.r;
    }
    dst_y.write(float4(out, 0, 0, 1), p);
    dst_c.write(float4((128 + 224 * cb) / 255, (128 + 224 * cr) / 255, 0, 1), p);
}

// 4:4:4 to 4:2:0 with left-sited chroma: 1 2 1 across, 1 1 down. Then overlay.
kernel void color_c(texture2d<float, access::read> src [[texture(0)]],
                    texture2d<float, access::write> dst [[texture(1)]],
                    texture2d<float, access::read> over [[texture(2), function_constant(OVERLAY)]],
                    uint2 p [[thread_position_in_grid]]) {
    uint x = p.x * 2, y = p.y * 2;
    uint l = x == 0 ? 0 : x - 1, r = min(x + 1, src.get_width() - 1);
    uint b = min(y + 1, src.get_height() - 1);
    float2 v = (src.read(uint2(l, y)).rg + 2 * src.read(uint2(x, y)).rg + src.read(uint2(r, y)).rg +
                src.read(uint2(l, b)).rg + 2 * src.read(uint2(x, b)).rg + src.read(uint2(r, b)).rg) / 8;
    if (OVERLAY) {
        float4 o = over.read(p);
        v = v * o.b + o.rg;
    }
    dst.write(float4(v, 0, 1), p);
}

// Between 8 bit video range 4:2:0 (BT.709, left-sited chroma) and the R'G'B' in half float that
// Apple's frame rate converter takes. Values are not clipped, so that nothing is lost on the way.
kernel void yuv_to_rgb(texture2d<float, access::read> src_y [[texture(0)]],
                       texture2d<float, access::read> src_c [[texture(1)]],
                       texture2d<float, access::write> dst [[texture(2)]],
                       uint2 p [[thread_position_in_grid]]) {
    float y = (src_y.read(p).r * 255 - 16) / 219;
    int2 last = int2(src_c.get_width(), src_c.get_height()) - 1, c = int2(p / 2);
    // across: even pixels lie on a sample, odd ones between two; down: a quarter off the nearer one
    int2 right = int2(min(c.x + int(p.x & 1), last.x), c.y);
    int row = clamp(c.y + (p.y & 1 ? 1 : -1), 0, last.y);
    float2 near = (src_c.read(uint2(c)).rg + src_c.read(uint2(right)).rg) / 2;
    float2 far = (src_c.read(uint2(c.x, row)).rg + src_c.read(uint2(right.x, row)).rg) / 2;
    float2 cc = ((0.75f * near + 0.25f * far) * 255 - 128) / 224;
    dst.write(float4(y + 1.5748f * cc.y, y - 0.187324f * cc.x - 0.468124f * cc.y, y + 1.8556f * cc.x, 1), p);
}

static inline float3 to_ycc(float3 rgb) {
    float y = dot(rgb, float3(0.2126f, 0.7152f, 0.0722f));
    return float3(y, (rgb.b - y) / 1.8556f, (rgb.r - y) / 1.5748f);
}

kernel void rgb_to_y(texture2d<float, access::read> src [[texture(0)]],
                     texture2d<float, access::write> dst [[texture(1)]],
                     uint2 p [[thread_position_in_grid]]) {
    dst.write(float4((16 + 219 * to_ycc(src.read(p).rgb).x) / 255, 0, 0, 1), p);
}

// 1 2 1 across, 1 1 down, as in color_c
kernel void rgb_to_c(texture2d<float, access::read> src [[texture(0)]],
                     texture2d<float, access::write> dst [[texture(1)]],
                     uint2 p [[thread_position_in_grid]]) {
    uint x = p.x * 2, y = p.y * 2;
    uint l = x == 0 ? 0 : x - 1, r = min(x + 1, src.get_width() - 1), b = min(y + 1, src.get_height() - 1);
    float3 v = (src.read(uint2(l, y)).rgb + 2 * src.read(uint2(x, y)).rgb + src.read(uint2(r, y)).rgb +
                src.read(uint2(l, b)).rgb + 2 * src.read(uint2(x, b)).rgb + src.read(uint2(r, b)).rgb) / 8;
    dst.write(float4((128 + 224 * to_ycc(v).yz) / 255, 0, 1), p);
}
