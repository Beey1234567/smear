#!/usr/bin/env python3
"""Compare two real yt-dlp downloads and replay the merger on identical inputs."""
import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

import ytdlp as bench


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def download(wd, program, source, selector):
    args = [bench.YTDLP, '--ignore-config', '--no-plugin-dirs', '--no-cache-dir', '--no-playlist',
            '--no-progress', '--no-simulate', '--keep-video', '--verbose', '--socket-timeout', '15',
            '--extractor-retries', '1', '--retries', '2', '--ffmpeg-location', program,
            '--print', 'before_dl:%(.{id,extractor_key,format_id,duration,resolution})j',
            '--print', 'after_move:%(filepath)j',
            '-o', 'clip.%(ext)s']
    if selector:
        args.extend(['-f', selector])
    env = dict(os.environ, SMEAR_FFMPEG=bench.FF, SMEAR_USE='best', SMEAR_SAY='0')
    env.pop('FFREPORT', None)
    start = time.perf_counter()
    p = subprocess.run([*args, *source], cwd=wd, env=env, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, errors='replace', timeout=3600)
    elapsed = time.perf_counter() - start
    if p.returncode:
        # Debug logs may contain signed URLs. Keep only a redacted error.
        error = next((line for line in p.stderr.splitlines() if line.startswith('ERROR:')), 'yt-dlp failed')
        raise RuntimeError(re.sub(r'https?://\S+', '[URL]', error)[:400])
    info, filename = map(json.loads, p.stdout.strip().splitlines())
    if not isinstance(info, dict) or not info.get('id') or not info.get('format_id') or not isinstance(filename, str):
        raise ValueError('Expected a single video and its selected format')
    path = (wd / filename).resolve()
    if path.parent != wd or not path.is_file():
        raise ValueError('Missing yt-dlp output')
    # Only replay a local two-file stream copy, with arguments constructed here.
    merges = []
    for line in p.stderr.splitlines():
        if not line.startswith('[debug] ffmpeg command line: '):
            continue
        words = shlex.split(line.split('command line: ', 1)[1])
        if Path(words[0]) != program / 'ffmpeg' or words.count('-i') != 2:
            continue
        names = [s for s in words if s.startswith('file:')]
        if len(names) != 3 or not all(re.fullmatch(r'file:clip\.[\w.-]+', s) for s in names):
            continue
        v, a, out = names
        cmd = ['-y', '-loglevel', 'repeat+info', '-i', v, '-i', a, '-c', 'copy', '-map',
               '0:v:0', '-map', '1:a:0', '-movflags', '+faststart', out]
        if words[1:] == cmd and out.startswith('file:clip.temp.'):
            merges.append(cmd)
    return dict(info, seconds=round(elapsed, 3), bytes=path.stat().st_size,
                container=path.suffix[1:]), path, merges


def compare(root, tools, source, selector, replays):
    results, files, commands = {}, [], []
    for key, program in zip(('stock', 'trial'), tools):
        wd = root / f'run-{key}'
        wd.mkdir()
        print(f'{key}: starting yt-dlp', flush=True)
        try:
            result, output, jobs = download(wd, program, source, selector)
        except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
            results[key] = {'error': 'download timed out' if isinstance(exc, subprocess.TimeoutExpired) else str(exc)}
            print(key, results[key]['error'], flush=True)
            continue
        results[key] = result
        files.append(output)
        commands.append(jobs)
        print(key, result, flush=True)
    if len(files) == 2:
        try:
            verify(results, files, commands, tools, replays)
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            # Preserve both measurements even when the CDN sent different streams.
            results['verification_error'] = str(exc)
        else:
            results['seconds_saved'] = round(results['stock']['seconds'] - results['trial']['seconds'], 3)
    return results


def verify(results, files, commands, tools, replays):
    if (any(results['stock'][k] != results['trial'][k] for k in ('id', 'format_id', 'container'))
            or commands[0] != commands[1]):
        raise ValueError('Different streams or commands selected. Pin a format pair with --format.')
    print('Checking stream metadata, packets and timestamps', flush=True)
    a, b = map(bench.media, files)
    if a != b:
        raise ValueError('Stream metadata, packet contents or timestamps differ')
    results['streams'] = [{k: s[k] for k in ('codec_name', 'packets', 'packet_hash')} for s in a]
    if len(commands[0]) != 1:
        results['merger'] = 'no standard two-stream merge detected'
        return
    cmd = commands[0][0]
    for name in (cmd[4], cmd[6]):
        if len({digest(path.parent / name[5:]) for path in files}) != 1:
            raise ValueError('Source bytes changed between downloads')
    results['same_source_bytes'] = True
    wd = files[1].parent
    out = wd / cmd[-1][5:]
    if out.exists():
        raise ValueError('Unexpected temporary file')
    direct = [[folder / 'ffmpeg', *cmd] for folder in tools]
    trace = bench.run(direct[1], wd, say=True)[0].stderr.decode(errors='replace')
    route = next((line for line in trace.splitlines() if line.startswith('smear: ')), None)
    if not route or out.stat().st_size != results['trial']['bytes']:
        raise ValueError('Could not verify the merger replay')
    out.unlink()
    results['merger'] = route.replace(f' ({bench.FF})', '')
    if files[1].suffix == '.mp4' and not all(bench.faststart(f) for f in files):
        raise ValueError('Missing fast start')
    if replays:
        sizes = [results[key]['bytes'] for key in ('stock', 'trial')]
        results['local_merge'] = bench.pairs(direct, wd, out, sizes, replays)
        times = results['local_merge']
        print(f"Local merge medians: FFmpeg {times['stock_ms']:.1f} ms, "
              f"smear wrapper {times['trial_ms']:.1f} ms")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('url')
    parser.add_argument('--format', help='optional yt-dlp format selector, the same for both')
    parser.add_argument('--replays', type=int, default=3, help='extra paired local merges, no network')
    parser.add_argument('--json', type=Path)
    opts = parser.parse_args()
    url = urlsplit(opts.url)
    if url.scheme != 'https' or not url.hostname or opts.replays < 0:
        parser.error('expected an HTTPS video URL and nonnegative replay count')
    with tempfile.TemporaryDirectory(prefix='smear-live-') as tmp:
        root = Path(tmp).resolve()
        tools = bench.programs(root, opts.binary)
        results = compare(root, tools, ['--', opts.url], opts.format, opts.replays)
    results['trial_sha256'] = digest(opts.binary)
    if opts.json:
        opts.json.write_text(json.dumps(results, indent=2) + '\n')
    if any('error' in results[k] for k in ('stock', 'trial')):
        raise SystemExit(1)
    if 'verification_error' in results:
        raise SystemExit(f"Comparison invalid: {results['verification_error']}")
    print('Matched all packets and timestamps.', results['merger'])
    print(f"End-to-end difference (stock minus trial): {results['seconds_saved']:+.3f} seconds")
