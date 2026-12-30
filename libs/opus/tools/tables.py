"""Writes ../tables.blood from the source listing of RFC 6716: tables.py LISTING_DIR
LISTING_DIR is the unpacked archive of appendix A of the RFC (see docs/opus.md for how to get it)."""
import os, re, sys

ROOT = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tables.blood")


def numbers(path, name, defines={}):
    s = open(f"{ROOT}/{path}").read()
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    m = re.search(r"\b" + re.escape(name) + r"\s*((?:\[[^\]]*\]\s*)+)=\s*\{(.*?)\}\s*;", s, flags=re.S)
    if not m:
        sys.exit(f"{name} not found in {path}")
    out = []
    for t in re.sub(r"[{}]", " ", m.group(2)).split(","):
        t = t.strip()
        if t:
            out.append(int(eval(t.replace("f", ""), {}, defines)))
    return out


QUANT = dict(OFFSET_VL_Q10=32, OFFSET_VH_Q10=100, OFFSET_UVL_Q10=100, OFFSET_UVH_Q10=240)
T = [
    # name, type, file, name in the listing, comment
    ("BAND_EDGES", "u64", "celt/modes.c", "eband5ms", "Edges of the 21 bands, in lines of a 2.5 ms transform."),
    ("ALLOCATION", "i32", "celt/modes.c", "band_allocation", "Eleven allocations of 21 bands, in 1/32 bit per line."),
    ("BAND_LOG", "i32", "celt/static_modes_float.h", "logN400", "Eight times the logarithm of the width of each band."),
    ("CACHE_AT", "i32", "celt/static_modes_float.h", "cache_index50", "Where the costs of a band start in CACHE_BITS: 21 bands for each of five lengths, half a short block first."),
    ("CACHE_BITS", "u8", "celt/static_modes_float.h", "cache_bits50", "Costs of 1, 2 ... pulse steps in 1/8 bit less one; the first number of each list says how many follow."),
    ("CACHE_CAPS", "u8", "celt/static_modes_float.h", "cache_caps50", "The most bits that are of use to a band: 21 bands for each of four lengths and one or two channels."),
    ("ENERGY_MODEL", "u8", "celt/quant_bands.c", "e_prob_model", "Probability of 0 and decay for the coarse energy: 21 pairs for each of four lengths, predicted and not."),
    ("LOG2_FRAC", "i32", "celt/rate.c", "LOG2_FRAC_TABLE", "The logarithm of a small number in 1/8 bit, rounded up."),
    ("TF_SELECT", "i32", "celt/celt.c", "tf_select_table", ""),
    ("SMALL_ENERGY", "u8", "celt/quant_bands.c", "small_energy_icdf", ""),
    ("TRIM_CDF", "u8", "celt/celt.c", "trim_icdf", ""),
    ("SPREAD_CDF", "u8", "celt/celt.c", "spread_icdf", ""),
    ("TAPSET_CDF", "u8", "celt/celt.c", "tapset_icdf", ""),
    ("GAIN_CDF", "u8", "silk/tables_gain.c", "silk_gain_iCDF", "Three signal types, eight numbers each."),
    ("DELTA_GAIN_CDF", "u8", "silk/tables_gain.c", "silk_delta_gain_iCDF", ""),
    ("PERIOD_CDF", "u8", "silk/tables_LTP.c", "silk_LTP_per_index_iCDF", ""),
    ("LTP_CDF", "u8", "silk/tables_LTP.c", ["silk_LTP_gain_iCDF_0", "silk_LTP_gain_iCDF_1", "silk_LTP_gain_iCDF_2"], "Three books of 8, 16 and 32 entries."),
    ("LTP_TAPS", "i32", "silk/tables_LTP.c", ["silk_LTP_gain_vq_0", "silk_LTP_gain_vq_1", "silk_LTP_gain_vq_2"], "The same books: five filter taps for each entry."),
    ("LSF_CB1_N", "i32", "silk/tables_NLSF_CB_NB_MB.c", "silk_NLSF_CB1_NB_MB_Q8", "Line spectral frequencies, first stage: 32 vectors of 10 (N: 8 and 12 kHz) or 16 (W: 16 kHz)."),
    ("LSF_CB1_CDF_N", "u8", "silk/tables_NLSF_CB_NB_MB.c", "silk_NLSF_CB1_iCDF_NB_MB", ""),
    ("LSF_SELECT_N", "u8", "silk/tables_NLSF_CB_NB_MB.c", "silk_NLSF_CB2_SELECT_NB_MB", ""),
    ("LSF_CB2_CDF_N", "u8", "silk/tables_NLSF_CB_NB_MB.c", "silk_NLSF_CB2_iCDF_NB_MB", ""),
    ("LSF_PREDICT_N", "i32", "silk/tables_NLSF_CB_NB_MB.c", "silk_NLSF_PRED_NB_MB_Q8", ""),
    ("LSF_GAP_N", "i32", "silk/tables_NLSF_CB_NB_MB.c", "silk_NLSF_DELTA_MIN_NB_MB_Q15", ""),
    ("LSF_CB1_W", "i32", "silk/tables_NLSF_CB_WB.c", "silk_NLSF_CB1_WB_Q8", ""),
    ("LSF_CB1_CDF_W", "u8", "silk/tables_NLSF_CB_WB.c", "silk_NLSF_CB1_iCDF_WB", ""),
    ("LSF_SELECT_W", "u8", "silk/tables_NLSF_CB_WB.c", "silk_NLSF_CB2_SELECT_WB", ""),
    ("LSF_CB2_CDF_W", "u8", "silk/tables_NLSF_CB_WB.c", "silk_NLSF_CB2_iCDF_WB", ""),
    ("LSF_PREDICT_W", "i32", "silk/tables_NLSF_CB_WB.c", "silk_NLSF_PRED_WB_Q8", ""),
    ("LSF_GAP_W", "i32", "silk/tables_NLSF_CB_WB.c", "silk_NLSF_DELTA_MIN_WB_Q15", ""),
    ("LSF_COS", "i32", "silk/table_LSF_cos.c", "silk_LSFCosTab_FIX_Q12", "Cosine of 0 to pi in 128 steps, times 8192."),
    ("STEREO_LEVELS", "i32", "silk/tables_other.c", "silk_stereo_pred_quant_Q13", ""),
    ("STEREO_CDF", "u8", "silk/tables_other.c", "silk_stereo_pred_joint_iCDF", ""),
    ("MID_ONLY_CDF", "u8", "silk/tables_other.c", "silk_stereo_only_code_mid_iCDF", ""),
    ("SPARE2_CDF", "u8", "silk/tables_other.c", "silk_LBRR_flags_2_iCDF", ""),
    ("SPARE3_CDF", "u8", "silk/tables_other.c", "silk_LBRR_flags_3_iCDF", ""),
    ("LOW_BIT_CDF", "u8", "silk/tables_other.c", "silk_lsb_iCDF", ""),
    ("LTP_SCALE_CDF", "u8", "silk/tables_other.c", "silk_LTPscale_iCDF", ""),
    ("TYPE_ACTIVE_CDF", "u8", "silk/tables_other.c", "silk_type_offset_VAD_iCDF", ""),
    ("TYPE_QUIET_CDF", "u8", "silk/tables_other.c", "silk_type_offset_no_VAD_iCDF", ""),
    ("LSF_BLEND_CDF", "u8", "silk/tables_other.c", "silk_NLSF_interpolation_factor_iCDF", ""),
    ("QUANT_OFFSET", "i32", "silk/tables_other.c", "silk_Quantization_Offsets_Q10", ""),
    ("LTP_SCALE", "i32", "silk/tables_other.c", "silk_LTPScales_table_Q14", ""),
    ("EVEN3_CDF", "u8", "silk/tables_other.c", "silk_uniform3_iCDF", ""),
    ("EVEN4_CDF", "u8", "silk/tables_other.c", "silk_uniform4_iCDF", ""),
    ("EVEN5_CDF", "u8", "silk/tables_other.c", "silk_uniform5_iCDF", ""),
    ("EVEN6_CDF", "u8", "silk/tables_other.c", "silk_uniform6_iCDF", ""),
    ("EVEN8_CDF", "u8", "silk/tables_other.c", "silk_uniform8_iCDF", ""),
    ("LSF_MORE_CDF", "u8", "silk/tables_other.c", "silk_NLSF_EXT_iCDF", ""),
    ("LAG_CDF", "u8", "silk/tables_pitch_lag.c", "silk_pitch_lag_iCDF", ""),
    ("LAG_DELTA_CDF", "u8", "silk/tables_pitch_lag.c", "silk_pitch_delta_iCDF", ""),
    ("CONTOUR_CDF", "u8", "silk/tables_pitch_lag.c", "silk_pitch_contour_iCDF", "Pitch contours of 20 ms, then at 8 kHz, then the same two for 10 ms."),
    ("CONTOUR_N_CDF", "u8", "silk/tables_pitch_lag.c", "silk_pitch_contour_NB_iCDF", ""),
    ("CONTOUR_10_CDF", "u8", "silk/tables_pitch_lag.c", "silk_pitch_contour_10_ms_iCDF", ""),
    ("CONTOUR_N_10_CDF", "u8", "silk/tables_pitch_lag.c", "silk_pitch_contour_10_ms_NB_iCDF", ""),
    ("CONTOUR", "i32", "silk/pitch_est_tables.c", "silk_CB_lags_stage3", "One row for each quarter of a frame."),
    ("CONTOUR_N", "i32", "silk/pitch_est_tables.c", "silk_CB_lags_stage2", ""),
    ("CONTOUR_10", "i32", "silk/pitch_est_tables.c", "silk_CB_lags_stage3_10_ms", ""),
    ("CONTOUR_N_10", "i32", "silk/pitch_est_tables.c", "silk_CB_lags_stage2_10_ms", ""),
    ("PULSE_COUNT_CDF", "u8", "silk/tables_pulses_per_block.c", "silk_pulses_per_block_iCDF", "Ten rate levels, 18 numbers each."),
    ("RATE_LEVEL_CDF", "u8", "silk/tables_pulses_per_block.c", "silk_rate_levels_iCDF", ""),
    ("SPLIT_CDF", "u8", "silk/tables_pulses_per_block.c", ["silk_shell_code_table0", "silk_shell_code_table1", "silk_shell_code_table2", "silk_shell_code_table3"], "How pulses are shared between two halves: blocks of 2, 4, 8 and 16 samples, 152 numbers each."),
    ("SPLIT_AT", "u64", "silk/tables_pulses_per_block.c", "silk_shell_code_table_offsets", ""),
    ("SIGN_CDF", "u8", "silk/tables_pulses_per_block.c", "silk_sign_iCDF", ""),
    ("UP_FRACTIONS", "i32", "silk/resampler_rom.c", "silk_resampler_frac_FIR_12", "Interpolation at 1/24, 3/24 ... 23/24 of a sample: twelve rows of four."),
]

notice = open(f"{ROOT}/COPYING").read().strip().split("\n")
with open(OUT, "w") as f:
    f.write("/// The tables of the codec, taken from the source listing of RFC 6716 by tools/tables.py. The names here are our own. A table\n"
            "/// that ends in CDF holds 256 (or 128, 32, 4) less the sum of the probabilities up to a symbol, as in section 4.1.3.3.\n///\n")
    for l in notice:
        f.write(("/// " + l).rstrip() + "\n")
    f.write("namespace opus\n")
    for name, kind, path, source, note in T:
        v = sum((numbers(path, s, QUANT) for s in ([source] if isinstance(source, str) else source)), [])
        f.write("\n")
        if note:
            f.write(f"/// {note}\n")
        if len(v) <= 24:
            f.write(f"const {name}: [{kind}; {len(v)}] = [{', '.join(map(str, v))}]\n")
            continue
        f.write(f"const {name}: [{kind}; {len(v)}] = [\n")
        line = "   "
        for x in v:
            if len(line) + len(str(x)) > 140:
                f.write(line + "\n")
                line = "   "
            line += f" {x},"
        f.write(line + "\n]\n")
