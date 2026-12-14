"""Exercise one Windows desktop process for a chosen time, using only mock CLI calls."""
import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
import argparse
import csv
import ctypes
import subprocess
import time
import types
from test_concurrency import BASE, sandbox


def sample():
    api = ctypes.windll.kernel32
    handles = ctypes.c_ulong()
    counters = (ctypes.c_size_t * 16)()
    process = ctypes.c_void_p(-1)
    if not api.GetProcessHandleCount(process, ctypes.byref(handles)):
        raise ctypes.WinError()
    if not ctypes.windll.psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), ctypes.sizeof(counters)):
        raise ctypes.WinError()
    return round(counters[2 if ctypes.sizeof(ctypes.c_void_p)==8 else 3]/1048576, 2), handles.value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--minutes', type=float, default=2)
    parser.add_argument('--interval', type=int, default=60)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--en', action='store_true')
    args = parser.parse_args()
    if not 0 < args.minutes <= 1440 or not 5 <= args.interval <= 3600:
        parser.error('Use up to 1440 minutes and intervals of 5–3600 seconds')
    with args.report.open('x', newline='', encoding='utf8') as out, sandbox() as (d, errors):
        writer = csv.writer(out)
        writer.writerow(['elapsed_s','completed_jobs','sends','rss_mib','handles','cpu_s','state'])
        count = 0
        start = time.monotonic()
        cpu = time.process_time()
        end = start + args.minutes*60
        def log(state):
            writer.writerow([round(time.monotonic()-start,2),sum(not j.active for j in d.jobs.values()),
                             count,*sample(),round(time.process_time()-cpu,2),state])
            out.flush()
        def spawn(argv, **kw):
            nonlocal count
            if kw['env']['KEEPGOING_CLI'] != 'fake-cli-only':
                raise RuntimeError('Expected offline mock')
            count += 1
            return subprocess.Popen([*argv[:3], '-r', str(BASE/'tests/mock-cli.cjs'), *argv[3:]], **kw)
        d.sp = types.SimpleNamespace(Popen=spawn, PIPE=subprocess.PIPE, run=subprocess.run, SubprocessError=subprocess.SubprocessError)
        d.seconds.set('0')
        d.interval.set('0')
        d.enabled.set(True)
        d.track_enabled.set(True)
        log('start')
        try:
            while time.monotonic() < end:
                now = time.monotonic()
                n = len(d.jobs)+1
                d.flow[:] = [(f'task-{n}-step-1', False)]
                if not d.start(session=(None,str(BASE),f'task-{n}-step-0')):
                    raise RuntimeError('Job rejected')
                job = d.jobs[str(n)]
                while job.active and time.monotonic()-now < 30 and not errors:
                    d.root.update()
                    time.sleep(.02)
                if (job.active or job.proc or job.timer or errors or d.records or count != n*2
                        or job.last != f'reply-{n}-1' or not job.state.startswith('队列结束')):
                    raise RuntimeError((job.state,errors))
                log('sample')
                while time.monotonic() < min(end,now+args.interval):
                    d.root.update()
                    if errors or d.events.qsize():
                        raise RuntimeError(('Unexpected idle events', errors))
                    time.sleep(.05)
            log('pass')
        except BaseException:
            log('interrupted')
            raise


if __name__ == '__main__':
    main()
