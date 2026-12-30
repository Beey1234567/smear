#!/usr/bin/env python3
"""Exercise an unmodified yt-dlp with local, synthetic media. See docs/yt-dlp.md."""
import argparse
import hashlib
import json
import os
import platform
import random
import resource
import shlex
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

CASES = ['small', 'large', 'dash', 'm4a', 'av1', 'vp9', 'webm', 'mixed', 'mp3']
WEBM = {'webm', 'mixed', 'av1-webm', 'vp9-opus', 'long-mixed', 'long-webm', 'vp9-10', 'av1-10'}
MKV = {'mkv-avc', 'mkv-vp9', 'mkv-av1', 'mkv-vp9-aac'}
MEDIAN = statistics.median
FF, PROBE, YTDLP = [shutil.which(p) for p in ('ffmpeg', 'ffprobe', 'yt-dlp')]


def programs(root, binary):
    if not (FF and PROBE and YTDLP) or not os.access(binary, os.X_OK) or binary.samefile(FF):
        raise SystemExit('Need a separate executable dropin binary and ffmpeg, ffprobe and yt-dlp on PATH')
    folders = [root / 'stock', root / 'trial']
    for folder, exe in zip(folders, (Path(FF).resolve(), binary.resolve())):
        folder.mkdir()
        (folder / 'ffmpeg').symlink_to(exe)
        (folder / 'ffprobe').symlink_to(Path(PROBE).resolve())
    return folders


def run(args, cwd=None, say=False):
    env = dict(os.environ, SMEAR_SAY=str(int(say)), SMEAR_USE='best', SMEAR_FFMPEG=FF)
    env.pop('FFREPORT', None)
    start = time.perf_counter_ns()
    p = subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=180)
    ms = (time.perf_counter_ns() - start) / 1e6
    if p.returncode:
        raise RuntimeError(f'{args[0]} exited with {p.returncode}\n{p.stderr.decode(errors="replace")[-1800:]}')
    return p, ms


def generate(root, cases, seconds):
    def make(*args):
        run([FF, '-nostdin', '-v', 'error', *args], root)

    def sound(name, duration, codec='aac'):
        make('-f', 'lavfi', '-i', f'sine=frequency=997:sample_rate=48000:duration={duration}',
             '-ac', '2', '-c:a', codec, '-b:a', '128k', name)

    def loop(src, dest):
        make('-stream_loop', str((seconds - 1) // 6), '-i', src,
             '-frames:v', str(30 * seconds), '-c', 'copy', dest)

    # When the final loop ends on an odd second, DASH still needs a whole GOP.
    gop = '30' if 'dash' in cases and seconds % 2 else '60'
    make('-f', 'lavfi', '-i', 'testsrc2=s=1280x720:r=30:d=6', '-an', '-c:v', 'libx264',
         '-threads', '4', '-g', gop, '-preset', 'veryfast', '-crf', '22', '-movflags', '+faststart', 'v.mp4')
    sound('a.m4a', 6)
    clips = {'small': [[root / 'v.mp4'], [root / 'a.m4a']], 'mp3': [[root / 'a.m4a']]}
    if {'large', 'dash', 'm4a'}.intersection(cases):
        loop('v.mp4', 'long.mp4')
        sound('long.m4a', seconds)
        clips['large'] = [[root / 'long.mp4'], [root / 'long.m4a']]
    if {'dash', 'm4a'}.intersection(cases):
        make('-i', 'long.mp4', '-i', 'long.m4a', '-map', '0:v', '-map', '1:a', '-c', 'copy',
             '-f', 'dash', '-seg_duration', '6', 'local.mpd')
        clips['dash'] = [[root / f'init-stream{i}.m4s', *sorted(root.glob(f'chunk-stream{i}-*.m4s'))]
                         for i in (0, 1)]
        clips['m4a'] = clips['dash'][1:]
    if {'av1', 'mixed', 'long-mixed', 'av1-webm'}.intersection(cases):
        make('-i', 'v.mp4', '-vf', 'scale=640:360', '-c:v', 'libsvtav1', '-svtav1-params', 'lp=2',
             '-preset', '12', '-crf', '36', '-g', '60', 'av1.mp4')
        clips['av1'] = [[root / 'av1.mp4'], [root / 'a.m4a']]
    if {'webm', 'mixed', 'av1-webm', 'vp9-opus', 'vp9-10', 'av1-10', 'mkv-vp9', 'mkv-av1'}.intersection(cases):
        make('-i', 'a.m4a', '-c:a', 'libopus', '-b:a', '128k', 'a.webm')
    if 'av1-webm' in cases:
        make('-i', 'av1.mp4', '-c', 'copy', 'av1.webm')
        clips['av1-webm'] = [[root / 'av1.webm'], [root / 'a.webm']]
    if {'long-mixed', 'long-webm'}.intersection(cases):
        sound('long.webm', seconds, 'libopus')
    if 'long-mixed' in cases:
        loop('av1.mp4', 'long-av1.mp4')
        clips['long-mixed'] = [[root / 'long-av1.mp4'], [root / 'long.webm']]
    if 'mixed' in cases:
        clips['mixed'] = [[root / 'av1.mp4'], [root / 'a.webm']]
    for case, filename, audio in [('webm', 'v.webm', 'a.webm'), ('vp9', 'vp9.mp4', 'a.m4a')]:
        other = 'long-webm' if case == 'webm' else 'vp9-opus'
        if case in cases or other in cases:
            make('-i', 'v.mp4', '-vf', 'scale=640:360', '-c:v', 'libvpx-vp9', '-threads', '4',
                 '-deadline', 'realtime', '-cpu-used', '8', '-b:v', '0', '-crf', '32', filename)
            clips[case] = [[root / filename], [root / audio]]
    if 'long-webm' in cases:
        loop('v.webm', 'long-vp9.webm')
        clips['long-webm'] = [[root / 'long-vp9.webm'], [root / 'long.webm']]
    if 'vp9-opus' in cases:
        clips['vp9-opus'] = [[root / 'vp9.mp4'], [root / 'a.webm']]
    # Exercise 10-bit sampling and colour tags in the normal yt-dlp merger.
    high = 'scale=640:360,format=yuv420p10le,setparams=range=tv:color_primaries=bt2020:colorspace=bt2020nc:color_trc=smpte2084'
    if {'vp9-10', 'mkv-vp9', 'mkv-vp9-aac'}.intersection(cases):
        make('-i', 'v.mp4', '-vf', high, '-c:v', 'libvpx-vp9', '-threads', '4', '-g', '60',
             '-deadline', 'realtime', '-cpu-used', '8', '-b:v', '0', '-crf', '32', 'vp9-10.webm')
        clips['vp9-10'] = clips['mkv-vp9'] = [[root / 'vp9-10.webm'], [root / 'a.webm']]
        clips['mkv-vp9-aac'] = [[root / 'vp9-10.webm'], [root / 'a.m4a']]
    if {'av1-10', 'mkv-av1'}.intersection(cases):
        make('-i', 'v.mp4', '-vf', high, '-c:v', 'libsvtav1', '-svtav1-params', 'lp=2',
             '-preset', '12', '-crf', '36', '-g', '60', 'av1-10.mp4')
        clips['av1-10'] = clips['mkv-av1'] = [[root / 'av1-10.mp4'], [root / 'a.webm']]
    clips['mkv-avc'] = clips['small']
    return clips


def manifest(root, case, tracks):
    formats = []
    for i, pieces in enumerate(tracks):
        video = len(tracks) == 2 and i == 0
        ext = 'webm' if pieces[0].suffix == '.webm' else 'mp4' if video else 'm4a'
        if video:
            if case in ('vp9-10', 'mkv-vp9', 'mkv-vp9-aac'):
                codec = 'vp9.2'
            elif case in ('av1-10', 'mkv-av1'):
                codec = 'av01.0.01M.10'
            elif case in ('webm', 'long-webm'):
                codec = 'vp9'
            elif case in ('vp9', 'vp9-opus'):
                codec = 'vp09.00.30.08'
            elif case in ('av1', 'mixed', 'long-mixed', 'av1-webm'):
                codec = 'av01.0.01M.08'
            else:
                codec = 'avc1.64001f'
        else:
            codec = 'opus' if ext == 'webm' else 'mp4a.40.2'
        fmt = dict(format_id='v' if video else 'a', url=pieces[0].as_uri(), ext=ext,
                   vcodec=codec if video else 'none', acodec='none' if video else codec)
        if len(pieces) > 1:
            fmt.update(protocol='http_dash_segments', container=f'{ext}_dash',
                       fragments=[dict(url=x.as_uri()) for x in pieces])
        formats.append(fmt)
    info = root / f'{case}.info.json'
    info.write_text(json.dumps(dict(id=case, title=case, extractor='generic', extractor_key='Generic',
                                    webpage_url='https://example.invalid/' + case, formats=formats)))
    return info


def faststart(path):
    with path.open('rb') as f:
        while header := f.read(8):
            n = int.from_bytes(header[:4], 'big')
            if header[4:] == b'moov':
                return True
            if header[4:] == b'mdat' or n < 8:
                return False
            f.seek(n - 8, 1)
    return False


def media(path):
    """One digest per stream, independent of interleaving and physical file offsets."""
    p = run([PROBE, '-v', 'error', '-show_streams', '-show_data_hash', 'sha256',
                   '-of', 'json', path])[0]
    streams = json.loads(p.stdout)['streams']
    if not streams or p.stderr:
        raise ValueError('Missing or invalid media')
    for s in streams:
        s.pop('bit_rate', None)
        p = run([PROBE, '-v', 'error', '-select_streams', str(s['index']),
                       '-show_packets', '-show_data_hash', 'sha256', '-of', 'compact=p=0',
                       '-show_entries', 'packet=pts,dts,duration,flags,size,data_hash:packet_side_data', path])[0]
        if p.stderr or b'data_hash=SHA256:' not in p.stdout:
            raise ValueError('Missing packet hashes or probe error')
        s['packet_hash'] = hashlib.sha256(p.stdout).hexdigest()
        s['packets'] = p.stdout.count(b'data_hash=SHA256:')
    return streams


def verify(ref, out, decode):
    streams = media(ref)
    if streams != media(out):
        raise ValueError('Stream metadata, packet contents or timestamps differ')
    if ref.suffix in ('.mp4', '.m4a') and not all(faststart(f) for f in (ref, out)):
        raise ValueError('Missing fast start')
    if ref.suffix in ('.webm', '.mkv'):
        doc = b'webm' if ref.suffix == '.webm' else b'matroska'
        with out.open('rb') as f:
            if b'\x42\x82' + bytes([0x80 | len(doc)]) + doc not in f.read(64):
                raise ValueError('Wrong EBML document type')
    if decode:
        for i in range(len(streams)):
            hashes = [run([FF, '-nostdin', '-v', 'error', '-xerror', '-i', f, '-map', f'0:{i}',
                           '-f', 'hash', '-hash', 'sha256', '-'])[0].stdout for f in (ref, out)]
            if hashes[0] != hashes[1]:
                raise ValueError(f'Decoded stream {i} differs')
    return [s['packets'] for s in streams]


def pairs(commands, cwd, output, sizes, count):
    wall, cpu = [], []
    for i in range(count + 1):  # Warm up both programs, then alternate the order.
        times, costs = [0, 0], [0, 0]
        for k in ([0, 1] if i % 2 else [1, 0]):
            used = resource.getrusage(resource.RUSAGE_CHILDREN)
            _, times[k] = run(commands[k], cwd)
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            costs[k] = 1000 * ((after.ru_utime - used.ru_utime) + (after.ru_stime - used.ru_stime))
            if output.stat().st_size != sizes[k]:
                raise ValueError(f'Output size changed during timing: {output}')
            output.unlink()
        if i:
            wall.append([round(t, 3) for t in times])
            cpu.append([round(t, 3) for t in costs])
    a, b = map(MEDIAN, zip(*wall))
    delta = [x - y for x, y in wall]
    rng = random.Random(42)
    boot = sorted(MEDIAN(rng.choices(delta, k=count)) for _ in range(2000))
    return dict(stock_ms=round(a, 3), trial_ms=round(b, 3), savings_pct=round(100 * (1 - b / a), 2),
                speedup=round(a / b, 3), wins=sum(d > 0 for d in delta), paired_ms=round(MEDIAN(delta), 3),
                paired_interval_ms=[round(boot[i], 3) for i in (50, 1949)], wall_ms=wall, cpu_ms=cpu)


def measure(root, case, tracks, programs, opts):
    wd, replay = root / case, root / f'{case}-replay'
    wd.mkdir()
    replay.mkdir()
    info = manifest(root, case, tracks)
    # File URLs are only enabled for the manifest generated in this private temporary directory.
    args = [YTDLP, '--ignore-config', '--no-plugin-dirs', '--no-cache-dir', '--no-progress',
            '--enable-file-urls', '--load-info-json', info, '-o', 'test clip.%(ext)s']
    # Let yt-dlp choose the container, including AV1 in MP4 + Opus in WebM.
    ext = 'webm' if case in WEBM else case if case in ('mp3', 'm4a') else 'mp4'
    if case in MKV:
        args.extend(['--merge-output-format', 'mkv'])
        ext = 'mkv'
    if len(tracks) == 1:
        args.extend(['-f', 'a'])
    if case == 'mp3':
        args.extend(['--extract-audio', '--audio-format', 'mp3'])
    if opts.limit_rate:
        args.extend(['--limit-rate', opts.limit_rate])
    cli = [args + ['--ffmpeg-location', folder] for folder in programs]
    out = wd / f'test clip.{ext}'
    ref = root / f'ref-{case}.{ext}'
    run(cli[0] + ['--quiet'], wd)
    out.rename(ref)
    p, _ = run(cli[1] + ['--verbose'], wd)
    log = (p.stderr + p.stdout).decode()
    if case in ('dash', 'm4a') and 'Invoking dashsegments downloader' not in log:
        raise ValueError('DASH downloader did not run')
    packets = verify(ref, out, opts.decode)
    sizes = [ref.stat().st_size, out.stat().st_size]
    ref.unlink()
    out.unlink()

    # Replay the actual postprocessor argv without Python or the download. Inputs are byte
    # concatenations of the same generated pieces. Only the executable changes between runs.
    # yt-dlp also labels the ffprobe query in an audio extraction "ffmpeg command line".
    calls = [shlex.split(s.split('ffmpeg command line: ', 1)[1])
             for s in log.splitlines() if 'ffmpeg command line: ' in s]
    jobs = [call[1:] for call in calls if Path(call[0]) == programs[1] / 'ffmpeg']
    if len(jobs) != 1:
        raise ValueError(f'Expected one ffmpeg call, got {calls}')
    argv = jobs[0]
    files = [i for i in range(1, len(argv)) if argv[i-1] == '-i'] + [len(argv)-1]
    if len(files) != len(tracks) + 1 or not all(argv[i].startswith('file:') for i in files):
        raise ValueError(f'Unexpected yt-dlp invocation {argv}')
    for i in files:
        argv[i] = 'file:' + Path(argv[i][5:]).name
    for i, pieces in zip(files, tracks):
        with (replay / argv[i][5:]).open('wb') as f:
            for src in pieces:
                with src.open('rb') as part:
                    shutil.copyfileobj(part, f)
    final = replay / argv[-1][5:]
    direct = [[folder / 'ffmpeg', *argv] for folder in programs]
    trace = run(direct[1], replay, say=True)[0].stderr.decode()
    final.unlink()
    route = 'smear' if 'smear: done by smear:' in trace else 'ffmpeg' if 'smear: ffmpeg does it' in trace else None
    if route != ('ffmpeg' if case == 'mp3' else 'smear'):
        raise ValueError(f'{case} took an unexpected route: {trace[:500]} ... {trace[-180:]}')
    result = dict(input_bytes=sum(x.stat().st_size for parts in tracks for x in parts),
                  output_bytes=sizes, files=[len(x) for x in tracks], packets=packets, route=route, argv=argv)
    print(f'{case:<6} {route:<7} {packets} packets verified', flush=True)
    if opts.pairs:
        result['step'] = pairs(direct, replay, final, sizes, opts.pairs)
        result['cli'] = pairs([cmd + ['--quiet'] for cmd in cli], wd, out, sizes, opts.pairs)
        for key in ('step', 'cli'):
            m = result[key]
            print(f"  {key:<5} {m['stock_ms']:8.2f} -> {m['trial_ms']:8.2f} ms, {m['savings_pct']:6.2f}% saved, "
                  f"{m['wins']}/{opts.pairs} wins, paired interval {m['paired_interval_ms']} ms", flush=True)
    shutil.rmtree(replay)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path, help='release build of dropin')
    parser.add_argument('--pairs', type=int, default=10, help='0 for correctness checks only')
    parser.add_argument('--seconds', type=int, default=180, help='duration of large, DASH, M4A and long WebM clips')
    parser.add_argument('--cases', nargs='+', choices=CASES + sorted((WEBM | MKV).difference(CASES)), default=CASES)
    parser.add_argument('--limit-rate', help='yt-dlp transfer cap, e.g. 1M with --cases small')
    parser.add_argument('--decode', action='store_true', help='also compare decoded video frames and PCM')
    parser.add_argument('--json', type=Path, help='save summary, arguments and paired raw measurements')
    options = parser.parse_args()
    if len(set(options.cases)) != len(options.cases):
        parser.error('name each case once')
    if options.pairs < 0 or options.seconds <= 0:
        parser.error('expected non-negative pairs and positive seconds')
    if not (FF and PROBE and YTDLP):
        parser.error('need ffmpeg, ffprobe and yt-dlp on PATH')
    results = dict(system=platform.platform(), seconds=options.seconds, pairs=options.pairs,
                   limit_rate=options.limit_rate, decode=options.decode, cases={})
    for name, exe in [('ffmpeg', FF), ('ffprobe', PROBE), ('yt-dlp', YTDLP)]:
        cmd = [exe, '--ignore-config', '--version'] if exe == YTDLP else [exe, '-version']
        results[name] = run(cmd)[0].stdout.decode().splitlines()[0]
    with tempfile.TemporaryDirectory(prefix='smear-yt-') as tmp:
        root = Path(tmp).resolve()
        paths = programs(root, options.binary)
        clips = generate(root, options.cases, options.seconds)
        for case in options.cases:
            results['cases'][case] = measure(root, case, clips[case], paths, options)
    if options.json:
        options.json.write_text(json.dumps(results, indent=2) + '\n')
