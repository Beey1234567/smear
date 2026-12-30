#!/usr/bin/env python3
"""Makes the kernels for a card from libs/nvidia/kernels.blood.

    python3 -I libs/nvidia/tools/translate.py [--blood BLOOD] [--out DIR]

`blood build --emit ir` writes LLVM IR for the processor. This script takes the functions named bbn_* out of it, gives them
the form of kernels, and lets LLVM 18 finish them:

    DIR/kernels.ptx   for the driver of an NVIDIA card (Turing and later)
    DIR/kernels.bc    the same functions for PoCL 5, an OpenCL driver for the processor (needs llvm-as-16), for tests

Nothing of the CUDA toolkit is needed. Blood's own checks stay in: a failed one ends in the instruction `trap`.
"""
import argparse
import os
import re
import shutil
import subprocess
import tempfile

KERNELS = ["bbn_pad", "bbn_denoise3", "bbn_denoise5", "bbn_denoise7", "bbn_mix", "bbn_across1", "bbn_across2", "bbn_tone", "bbn_shrink"]
NAME = r'"[^"]+"|[\w$.\-]+'

# Which pixel a call is for, and 2^x, for each kind of card.
NVIDIA = "declare float @llvm.nvvm.ex2.approx.ftz.f(float)\n" + "".join(
    "declare i32 @llvm.nvvm.read.ptx.sreg.%s.%s()\n" % (r, a) for r in ("tid", "ntid", "ctaid") for a in "xy") + "".join("""
define i32 @bbn_%s() alwaysinline {
  %%t = call i32 @llvm.nvvm.read.ptx.sreg.tid.%s()
  %%n = call i32 @llvm.nvvm.read.ptx.sreg.ntid.%s()
  %%c = call i32 @llvm.nvvm.read.ptx.sreg.ctaid.%s()
  %%m = mul i32 %%c, %%n
  %%r = add i32 %%m, %%t
  ret i32 %%r
}
""" % (a, a, a, a) for a in "xy") + """
define float @bbn_exp2(float %x) alwaysinline {
  %r = call float @llvm.nvvm.ex2.approx.ftz.f(float %x)
  ret float %r
}
"""
OPENCL = """
declare spir_func i64 @_Z13get_global_idj(i32)
declare spir_func float @_Z4exp2f(float)
""" + "".join("""
define i32 @bbn_%s() alwaysinline {
  %%t = call spir_func i64 @_Z13get_global_idj(i32 %d)
  %%r = trunc i64 %%t to i32
  ret i32 %%r
}
""" % (a, i) for i, a in enumerate("xy")) + """
define float @bbn_exp2(float %x) alwaysinline {
  %r = call spir_func float @_Z4exp2f(float %x)
  ret float %r
}
"""


def run(*command):
    r = subprocess.run(command, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(" ".join(command)[:400] + "\n" + r.stderr[:3000])


def parameters(head):
    """The parameters of a Blood function in LLVM IR: type, and whether it is a slice that is written to."""
    out = []
    for kind, attributes in re.findall(r"(ptr|i64|i32|float|i16|i8)\b([^,%]*)%\w+", head):
        # A slice that is read arrives as pointer and length, one that is written as a pointer to both.
        out.append((kind, kind == "ptr" and "dereferenceable(16)" in attributes and "readonly" not in attributes))
    return out


def wrapper(kernel, text):
    """A plain function in front of the kernel's Blood function, without the checks for callers in C."""
    start = re.search(r"^define ccc void @%s\(" % kernel, text, re.M).start()
    entry = text[start:text.index("\n}\n", start)]
    inner = re.search(r"call fastcc \S+ @(%s)\(" % r"blood\$\S*\.%s\$\w+" % kernel, entry)[1]
    head = re.search(r"^define internal fastcc (\S+) @%s\((.*)\) .*\{$" % re.escape(inner), text, re.M)
    signature, body, call = [], [], []
    for i, (kind, written) in enumerate(parameters(head[2])):
        signature.append("%s %%p%d" % (kind, i))
        if written:
            signature.append("i64 %%n%d" % i)
            body += ["%%s%d = alloca { ptr, i64 }, align 8" % i, "store ptr %%p%d, ptr %%s%d" % (i, i),
                     "%%l%d = getelementptr inbounds i8, ptr %%s%d, i64 8" % (i, i), "store i64 %%n%d, ptr %%l%d" % (i, i)]
            call.append("ptr %%s%d" % i)
        else:
            call.append("%s %%p%d" % (kind, i))
    body += ["%%r = call fastcc %s @%s(%s)" % (head[1], inner, ", ".join(call)), "ret void"]
    return "\ndefine void @entry_%s(%s) {\n  %s\n}\n" % (kernel, ", ".join(signature), "\n  ".join(body))


def retarget(text, triple, layout):
    text = re.sub(r"^target datalayout.*$", 'target datalayout = "%s"' % layout, text, flags=re.M)
    text = re.sub(r"^target triple.*$", 'target triple = "%s"' % triple, text, flags=re.M)
    # What was asked of an x86 processor means nothing here.
    drop = lambda m: m[1] + re.sub(r'"[^"]*"(="[^"]*")?|\b(nonlazybind|uwtable|inlinehint|noinline)\b', "", m[2]) + " }"
    return re.sub(r"^(attributes #\d+ = \{)(.*)\}$", drop, text, flags=re.M)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--blood", default="blood")
    a.add_argument("--out", default="libs/nvidia/build")
    a.add_argument("--keep", help="a new folder for the files in between")
    o = a.parse_args()
    os.makedirs(o.out, exist_ok=True)
    work = o.keep or tempfile.mkdtemp(prefix="translate-")
    ir = os.path.join(work, "ir")
    run(o.blood, "build", "nvidia.device.main", "--emit", "ir", "-o", ir)

    shards, traps, entries = [], {}, {}
    for name in sorted(os.listdir(ir)):
        if not name.endswith(".ll"):
            continue
        with open(os.path.join(ir, name)) as f:
            text = f.read()
        for m in re.finditer(r"^declare hidden void @(__blood_(?:trap_\w+|blame))\(([^)]*)\)", text, re.M):
            traps[m[1]] = m[2]
        for kernel in KERNELS:
            if re.search(r"^define ccc void @%s\(" % kernel, text, re.M):
                entries[kernel] = wrapper(kernel, text)
                text += entries[kernel]
        text = re.sub(r"^@llvm\.(global_ctors|global_dtors|used|compiler\.used) = .*$", "", text, flags=re.M)
        shards.append(os.path.join(work, name))
        with open(shards[-1], "w") as f:
            f.write(text)
    missing = [k for k in KERNELS if k not in entries]
    if missing:
        raise SystemExit("not in the IR: " + ", ".join(missing))

    # A failed check stops the kernel at once; there is nobody to tell why.
    support = "declare void @llvm.trap() noreturn\n" + "".join(
        "define void @%s(%s) %s {\n  %s\n}\n" % (n, args, "alwaysinline" if n == "__blood_blame" else "noreturn", "ret void" if n == "__blood_blame" else "call void @llvm.trap()\n  unreachable") for n, args in traps.items())
    passes = ["--inline-threshold=1000000", "--unroll-threshold=100000", "--unroll-max-iteration-count-to-analyze=1000"]

    def join(kind, extra, triple, layout):
        path, joined = os.path.join(work, kind + "-support.ll"), os.path.join(work, kind + ".ll")
        with open(path, "w") as f:
            f.write(support + extra)
        run("llvm-link-18", "-S", *shards, "--override", path, "-o", joined)
        run("opt-18", "-S", "--passes=internalize,globaldce,strip-dead-prototypes", "--internalize-public-api-list=" + ",".join("entry_" + k for k in KERNELS), joined, "-o", joined)
        with open(joined) as f:
            return joined, retarget(f.read(), triple, layout)

    path, text = join("nvidia", NVIDIA, "nvptx64-nvidia-cuda", "e-i64:64-i128:128-v16:16-v32:32-n16:32:64")
    text = re.sub(r"@entry_(\w+)", r"@\1", text)
    text += "\n!nvvm.annotations = !{%s}\n" % ", ".join("!%d" % (9000 + i) for i in range(len(KERNELS)))
    text += "".join('!%d = !{ptr @%s, !"kernel", i32 1}\n' % (9000 + i, k) for i, k in enumerate(KERNELS))
    with open(path, "w") as f:
        f.write(text)
    run("opt-18", "-S", "-O3", *passes, "-mcpu=sm_75", path, "-o", path + ".opt")
    # Products and sums may be fused, as CUDA does by default; no other freedom is given.
    run("llc-18", "-O3", "-march=nvptx64", "-mcpu=sm_75", "-mattr=+ptx70", "-fp-contract=fast", path + ".opt", "-o", os.path.join(o.out, "kernels.ptx"))

    # A load or store has to lie at a multiple of its size. All kernels take addresses that are multiples of the size of one number, so none
    # may move more than one number of at most 32 bits at once. LLVM would be free to join some if it could prove more.
    with open(os.path.join(o.out, "kernels.ptx")) as f:
        moves = sorted(set(re.findall(r"\b((?:ld|st)\.(?:global|local|shared)?\S*)", f.read())) - {"ld.param.u64"})
    wide = [m for m in moves if not re.fullmatch(r"(ld|st)\.(global|local)\.[usbf](8|16|32)", m)]
    if wide:
        raise SystemExit("the kernels move more than one number at once: " + ", ".join(wide))

    if shutil.which("llvm-as-16"):
        path, text = join("opencl", OPENCL, "spir64-unknown-unknown", "e-i64:64-v16:16-v24:32-v32:32-v48:64-v96:128-v192:256-v256:256-v512:512-v1024:1024-n8:16:32:64")
        notes, number = [], 9000
        for kernel in KERNELS:
            head = re.search(r"^define (?:internal )?void @entry_%s\((.*?)\)" % kernel, text, re.M)[1]
            kinds = [p.split()[0] for p in head.split(", ")]
            table = [("addr_space", ["i32 1" if k == "ptr" else "i32 0" for k in kinds]), ("access_qual", ['!"none"'] * len(kinds)),
                     ("type", ['!"uchar*"' if k == "ptr" else '!"ulong"' for k in kinds]), ("base_type", ['!"uchar*"' if k == "ptr" else '!"ulong"' for k in kinds]), ("type_qual", ['!""'] * len(kinds))]
            attached = ""
            for what, values in table:
                attached += " !kernel_arg_%s !%d" % (what, number)
                notes.append("!%d = !{%s}" % (number, ", ".join(values)))
                number += 1
            text += "\ndefine spir_kernel void @%s(%s) nounwind%s {\n" % (kernel, ", ".join(("ptr addrspace(1)" if k == "ptr" else k) + " %%a%d" % i for i, k in enumerate(kinds)), attached)
            text += "".join("  %%g%d = addrspacecast ptr addrspace(1) %%a%d to ptr\n" % (i, i) for i, k in enumerate(kinds) if k == "ptr")
            text += "  call void @entry_%s(%s)\n  ret void\n}\n" % (kernel, ", ".join("%s %%%s%d" % (k, "g" if k == "ptr" else "a", i) for i, k in enumerate(kinds)))
        text += "\n!opencl.ocl.version = !{!8999}\n!opencl.spir.version = !{!8999}\n!8999 = !{i32 2, i32 0}\n" + "\n".join(notes) + "\n"
        with open(path, "w") as f:
            f.write(text)
        run("llvm-as-16", path, "-o", os.path.join(o.out, "kernels.bc"))
    if not o.keep:
        shutil.rmtree(work)
    print("made %s for %d kernels" % (", ".join(sorted(os.listdir(o.out))), len(KERNELS)))


main()
