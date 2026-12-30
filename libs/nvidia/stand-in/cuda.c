// A stand-in for libcuda.so.1, for tests without a card: memory is ordinary memory, and the kernels run on an OpenCL driver
// for the processor (PoCL). It offers only what native/card.c calls, and refuses what a card would refuse.
//
// The text that is loaded as a module is not read: the kernels come from the file named in BBN_KERNELS, which
// tools/translate.py makes from the same functions. A failed check in a kernel ends the whole program (SIGILL).
//
// PoCL 5 loses such a check for all places of a group but those in its first line, which hid a fault that the first real card found. So
// every place is a group of its own here. For tests of what comes after a stop there is BBN_FAULT=KERNEL:N: launch N of that kernel fails
// with 719 like a check on a card, and everything after it until there is a new context, or for good with BBN_SPOILT=1.
#define CL_TARGET_OPENCL_VERSION 300
#include <CL/cl.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define API __attribute__((visibility("default")))
enum { OK = 0, INVALID_VALUE = 1, NOT_INITIALIZED = 3, NO_DEVICE = 100, INVALID_IMAGE = 200, INVALID_CONTEXT = 201, NOT_FOUND = 500, INVALID_HANDLE = 400, LAUNCH_FAILED = 719 };

static cl_context context;
static cl_device_id device;
static cl_program program;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static _Thread_local void *current;
static int ready;

typedef struct { cl_command_queue queue; } Stream;

static int broken; // the context is lost

// All memory that is given out, so that an address among a kernel's values is known as one.
static struct { char *at; size_t size; } held[4096];

static int is_place(unsigned long long v) {
    int found = 0;
    pthread_mutex_lock(&lock);
    for (int i = 0; i < 4096 && !found; i++) found = held[i].at && (char *)v >= held[i].at && (char *)v < held[i].at + held[i].size;
    pthread_mutex_unlock(&lock);
    return found;
}

API int cuInit(unsigned flags) {
    if (flags) return INVALID_VALUE;
    if (getenv("BBN_NO_CARD")) return NO_DEVICE;
    if (ready) return OK;
    cl_platform_id p[8];
    cl_uint n = 0;
    clGetPlatformIDs(8, p, &n);
    for (cl_uint i = 0; i < n && i < 8 && !device; i++) clGetDeviceIDs(p[i], CL_DEVICE_TYPE_CPU, 1, &device, NULL);
    if (!device) return NO_DEVICE;
    cl_int e;
    context = clCreateContext(NULL, 1, &device, NULL, NULL, &e);
    ready = !e;
    return e ? NO_DEVICE : OK;
}
API int cuDriverGetVersion(int *v) { return *v = 12040, OK; }
API int cuDeviceGetCount(int *n) { return *n = 1, ready ? OK : NOT_INITIALIZED; }
API int cuDeviceGet(int *d, int i) { return *d = i, i ? 101 : OK; }
API int cuDeviceGetName(char *s, int n, int d) { return (void)d, snprintf(s, n, "stand-in without a card (PoCL)"), OK; }
API int cuDeviceGetAttribute(int *v, int what, int d) { return (void)d, (void)what, *v = 1, OK; }
API int cuDeviceTotalMem_v2(size_t *n, int d) { return (void)d, *n = (size_t)4 << 30, OK; }
API int cuCtxCreate_v2(void **c, unsigned flags, int d) {
    (void)flags, (void)d;
    if (!getenv("BBN_SPOILT")) broken = 0;
    return *c = current = &context, OK;
}
API int cuCtxSetCurrent(void *c) { return current = c, OK; }
API int cuCtxDestroy_v2(void *c) { return (void)c, current = NULL, OK; }
API int cuGetErrorName(int e, const char **s) { return *s = e == NO_DEVICE ? "CUDA_ERROR_NO_DEVICE" : "stand-in error", OK; }

API int cuModuleLoadDataEx(void **m, const void *image, unsigned n, int *options, void **values) {
    (void)n, (void)options, (void)values;
    if (!current) return INVALID_CONTEXT;
    if (!strstr(image, ".version") || !strstr(image, ".entry")) return INVALID_IMAGE;
    const char *path = getenv("BBN_KERNELS");
    FILE *f = path ? fopen(path, "rb") : NULL;
    if (!f) return fprintf(stderr, "stand-in: BBN_KERNELS does not name a file\n"), INVALID_IMAGE;
    fseek(f, 0, SEEK_END);
    size_t size = ftell(f);
    rewind(f);
    unsigned char *b = malloc(size);
    if (!b || fread(b, 1, size, f) != size) return fclose(f), INVALID_IMAGE;
    fclose(f);
    cl_int e, s;
    program = clCreateProgramWithBinary(context, 1, &device, &size, (const unsigned char **)&b, &s, &e);
    free(b);
    if (!e) e = clBuildProgram(program, 1, &device, "-x spir -spir-std=1.2", NULL, NULL);
    if (e) return fprintf(stderr, "stand-in: the OpenCL driver refuses the kernels: %d\n", e), INVALID_IMAGE;
    *m = program;
    return OK;
}

// A function is its name; every launch makes a kernel object of its own, so threads do not meet.
API int cuModuleGetFunction(void **f, void *m, const char *name) {
    static char *known[64];
    if (m != program) return INVALID_HANDLE;
    cl_int e;
    cl_kernel k = clCreateKernel(program, name, &e);
    if (e) return NOT_FOUND;
    clReleaseKernel(k);
    pthread_mutex_lock(&lock);
    int i = 0;
    while (i < 63 && known[i] && strcmp(known[i], name)) i++;
    if (!known[i]) known[i] = strdup(name);
    *f = known[i];
    pthread_mutex_unlock(&lock);
    return OK;
}

API int cuLaunchKernel(void *f, unsigned gx, unsigned gy, unsigned gz, unsigned bx, unsigned by, unsigned bz, unsigned shared, Stream *q, void **values, void **extra) {
    if (!current) return INVALID_CONTEXT;
    if (!gx || !gy || !gz || bx * by * bz > 1024 || shared || extra || !q) return INVALID_VALUE;
    if (broken) return LAUNCH_FAILED;
    const char *fault = getenv("BBN_FAULT");
    static int launches;
    size_t length = strlen(f);
    if (fault && !strncmp(fault, f, length) && fault[length] == ':' && ++launches == atoi(fault + length + 1)) return broken = 1, OK;
    cl_int e;
    cl_kernel k = clCreateKernel(program, f, &e);
    if (e) return INVALID_HANDLE;
    cl_uint n = 0;
    clGetKernelInfo(k, CL_KERNEL_NUM_ARGS, sizeof n, &n, NULL);
    for (cl_uint i = 0; i < n && !e; i++)
        e = is_place(*(unsigned long long *)values[i]) ? clSetKernelArgSVMPointer(k, i, *(void **)values[i]) : clSetKernelArg(k, i, 8, values[i]);
    size_t global[] = {(size_t)gx * bx, (size_t)gy * by}, local[] = {1, 1};
    if (!e) e = clEnqueueNDRangeKernel(q->queue, k, 2, NULL, global, local, 0, NULL, NULL);
    clReleaseKernel(k);
    if (e) return fprintf(stderr, "stand-in: %s does not start: %d\n", (char *)f, e), LAUNCH_FAILED;
    clFlush(q->queue);
    return OK;
}

API int cuMemAlloc_v2(unsigned long long *p, size_t n) {
    if (!current) return INVALID_CONTEXT;
    if (!n) return INVALID_VALUE;
    void *m = clSVMAlloc(context, CL_MEM_READ_WRITE, n, 128);
    if (!m) return 2;
    memset(m, 0xA5, n); // a card does not clear it either
    pthread_mutex_lock(&lock);
    int i = 0;
    while (i < 4095 && held[i].at) i++;
    held[i].at = m, held[i].size = n;
    pthread_mutex_unlock(&lock);
    return *p = (unsigned long long)m, OK;
}
API int cuMemAllocPitch_v2(unsigned long long *p, size_t *pitch, size_t w, size_t h, unsigned element) {
    if (element != 4 && element != 8 && element != 16) return INVALID_VALUE;
    *pitch = (w + 511) / 512 * 512;
    return cuMemAlloc_v2(p, *pitch * h);
}
API int cuMemFree_v2(unsigned long long p) {
    pthread_mutex_lock(&lock);
    int i = 0;
    while (i < 4096 && held[i].at != (char *)p) i++;
    if (i < 4096) held[i].at = NULL;
    pthread_mutex_unlock(&lock);
    if (i == 4096) return INVALID_VALUE;
    return clSVMFree(context, (void *)p), OK;
}
API int cuMemcpyHtoD_v2(unsigned long long to, const void *from, size_t n) { return current ? (memcpy((void *)to, from, n), OK) : INVALID_CONTEXT; }
API int cuMemcpyDtoH_v2(void *to, unsigned long long from, size_t n) {
    if (!current) return INVALID_CONTEXT;
    if (broken) return LAUNCH_FAILED;
    memcpy(to, (void *)from, n);
    if (getenv("BBN_WRONG") && n > 1000) ((unsigned char *)to)[10] += 9; // a test wants to see a wrong picture noticed
    return OK;
}

API int cuStreamCreate(Stream **s, unsigned flags) {
    if (flags > 1 || !current) return INVALID_VALUE;
    cl_int e;
    *s = calloc(1, sizeof **s);
    (*s)->queue = clCreateCommandQueueWithProperties(context, device, NULL, &e);
    return e ? INVALID_VALUE : OK;
}
API int cuStreamSynchronize(Stream *s) { return clFinish(s->queue) || broken ? LAUNCH_FAILED : OK; }
API int cuStreamDestroy_v2(Stream *s) { return clReleaseCommandQueue(s->queue), free(s), OK; }

// Memory for copies, and copies that wait for their stream. These wait at once, which is stricter: a program that touches the memory too
// early would still be wrong on a card.
API int cuMemAllocHost_v2(void **p, size_t n) { return current && n ? (*p = aligned_alloc(4096, (n + 4095) / 4096 * 4096), *p ? OK : 2) : INVALID_CONTEXT; }
API int cuMemFreeHost(void *p) { return free(p), OK; }
API int cuMemcpyHtoDAsync_v2(unsigned long long to, const void *from, size_t n, Stream *s) { return cuStreamSynchronize(s) ? LAUNCH_FAILED : cuMemcpyHtoD_v2(to, from, n); }
API int cuMemcpyDtoHAsync_v2(void *to, unsigned long long from, size_t n, Stream *s) { return cuStreamSynchronize(s) ? LAUNCH_FAILED : cuMemcpyDtoH_v2(to, from, n); }

// An event remembers the stream that it was recorded in; waiting for it waits for the whole stream, which is stricter.
API int cuEventCreate(Stream ***e, unsigned flags) { return (void)flags, *e = calloc(1, sizeof **e), OK; }
API int cuEventRecord(Stream **e, Stream *s) { return *e = s, OK; }
API int cuEventSynchronize(Stream **e) { return *e ? cuStreamSynchronize(*e) : OK; }
API int cuEventDestroy_v2(Stream **e) { return free(e), OK; }
