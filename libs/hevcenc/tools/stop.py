#!/usr/bin/env python3
"""stop.py ENCODER FILM.y4m: what is left of the output when a run is stopped by a signal, fails, or ends well. The film should take the encoder some seconds."""
import os, signal, subprocess, sys, tempfile, time


def main():
    tool, film = (os.path.abspath(p) for p in sys.argv[1:3])
    bad = 0

    def check(what, good, more=''):
        nonlocal bad
        bad += not good
        print('%-5s %s %s' % ('ok' if good else 'WRONG', what, more))

    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        here = lambda: sorted(os.listdir('.'))
        start = lambda *a, **k: subprocess.Popen([tool, *a], stderr=subprocess.DEVNULL, **k)
        run = lambda *a: subprocess.run([tool, *a], stderr=subprocess.DEVNULL, stdout=subprocess.PIPE)
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            for threads in ('1', '4'):
                p = start('--threads', threads, film, '-o', 'a.mp4')
                time.sleep(0.5)
                during, t = here(), time.time()
                p.send_signal(s)
                status = p.wait(10)
                check('%s with %s threads' % (s.name, threads), during == ['a.mp4.part'] and here() == [] and status == 128 + s, 'status %d after %.0f ms' % (status, 1000 * (time.time() - t)))
        open('a.mp4', 'w').write('old')
        p = start(film, '-o', 'a.mp4')
        time.sleep(0.5)
        p.terminate()
        p.wait(10)
        check('a file from before stays', here() == ['a.mp4'] and open('a.mp4').read() == 'old')
        p = start('--threads', '1', '-', '-o', 'a.hevc', stdin=subprocess.PIPE)
        p.stdin.write(open(film, 'rb').read(10_000_000))
        p.stdin.flush()
        time.sleep(0.5)
        t = time.time()
        p.terminate()
        check('while it waits for a pipe', p.wait(10) == 143 and here() == ['a.mp4'], 'after %.0f ms' % (1000 * (time.time() - t)))
        os.remove('a.mp4')
        whole = open(film, 'rb').read(20_000_000)
        open('cut.y4m', 'wb').write(whole)
        open('none.y4m', 'wb').write(whole[:whole.index(b'\n') + 1])
        check('input that ends in a picture: what came before is kept', run('cut.y4m', '-o', 'b.mp4').returncode == 1 and here() == ['b.mp4', 'cut.y4m', 'none.y4m'] and os.path.getsize('b.mp4') > 1000)
        os.remove('b.mp4')
        check('input without a picture leaves nothing', run('none.y4m', '-o', 'b.mp4').returncode == 1 and here() == ['cut.y4m', 'none.y4m'])
        check('a device', run('cut.y4m', '-o', '/dev/null').returncode == 1 and not os.path.isfile('/dev/null') and not os.path.exists('/dev/null.part'))
        check('a full device', run('cut.y4m', '-o', '/dev/full').returncode == 1)
        check('the standard output', len(run('cut.y4m', '-o', '-').stdout) > 1000)
        open('far.hevc', 'w').close()
        os.symlink('far.hevc', 'link.hevc')
        run('cut.y4m', '-o', 'link.hevc')
        check('a link', os.path.islink('link.hevc') and os.path.getsize('far.hevc') > 1000 and not [x for x in here() if x.endswith('.part')])
        check('no directory', run('cut.y4m', '-o', 'nowhere/b.mp4').returncode == 1)
        check('the input is the output', run('cut.y4m', '-o', 'cut.y4m').returncode == 1 and os.path.getsize('cut.y4m') == len(whole))
        os.rename('cut.y4m', 'b.mp4.part')
        check('the input has the name for the time between', run('b.mp4.part', '-o', 'b.mp4').returncode == 1 and os.path.getsize('b.mp4.part') == len(whole))
        os.chdir('/')
    sys.exit(bad > 0)


main()
