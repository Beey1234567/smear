#!/bin/bash
# threads.sh BBPRORES CLIPS_DIR : the same bytes with 1, 2 and 4 threads and through a pipe, for every clip
T=$(mktemp -d /dev/shm/threads.XXXX)
bad=0
for f in "$2"/*.yuv; do
    n=$(basename "$f" .yuv); s=1920x1080; [[ $n == chimera* ]] && s=4096x2160
    # The first frames are enough: 12 of 1080p or 6 of 4K.
    k=$((12 * 8294400)); [[ $n == chimera* ]] && k=$((6 * 35389440))
    head -c $k "$f" > "$T/in.yuv"
    for t in 1 2 4; do
        "$1" encode --size $s --fps 30 --threads $t "$T/in.yuv" -o "$T/$t.mov" 2>/dev/null
        "$1" decode "$T/1.mov" --threads $t -o "$T/$t.yuv" 2>/dev/null
    done
    "$1" encode --size $s --fps 30 - -o "$T/p.mov" < "$T/in.yuv" 2>/dev/null
    "$1" decode "$T/1.mov" -o - 2>/dev/null > "$T/p.yuv"
    a=$(sha256sum "$T"/{1,2,4,p}.mov | cut -d' ' -f1 | sort -u | wc -l); b=$(sha256sum "$T"/{1,2,4,p}.yuv | cut -d' ' -f1 | sort -u | wc -l)
    [ "$a$b" = 11 ] && r=equal || { r=DIFFERENT; bad=1; }
    echo "$n: $r, $(stat -c %s "$T/1.mov") bytes of MOV, sha256 $(sha256sum "$T/1.mov" | cut -c1-16) and $(sha256sum "$T/1.yuv" | cut -c1-16)"
    rm -f "$T"/*
done
rmdir "$T"
exit $bad
