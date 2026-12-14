"""Offline integration test: 5 independent jobs, real Node runners, simulated CLI."""
import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
import os,time,tempfile,subprocess,types
from collections import Counter
from unittest.mock import patch
from contextlib import contextmanager

BASE=_REPO

@contextmanager
def sandbox():
    with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'LOCALAPPDATA':tmp}):
        import desktop as d
        d.root.withdraw()
        d.root.update()
        d.options.update(sound=False,tray=False)
        d.CLI='fake-cli-only'
        d.connected=lambda:True  # Local mock runners do not require internet.
        assert d.NODE,'Node.js required'
        errors=[]
        d.root.report_callback_exception=lambda *args:errors.append(args)
        try:yield d,errors
        finally:
            d.messagebox.askyesno=lambda *a,**k:True
            d.close()

def main():
    with sandbox() as (d,errors):
        start=time.monotonic()
        cpu=time.process_time()
        import ctypes
        class Counters(ctypes.Structure):
            _fields_=[('cb',ctypes.c_uint32),('faults',ctypes.c_uint32)]+[(name,ctypes.c_size_t) for name in 'peak rss peakPaged paged peakNon non swap peakSwap'.split()]
        memory=Counters()
        memory.cb=ctypes.sizeof(memory)
        def rss():
            if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(memory),memory.cb):raise ctypes.WinError()
            return round(memory.rss/1048576,1)
        initial=rss()
        delay=3 if '--paced' in sys.argv else 0
        sent=Counter()
        processes=[]
        def spawn(args,**kw):
            assert kw['env']['KEEPGOING_CLI']=='fake-cli-only'
            proc=subprocess.Popen([*args[:3],'-r',str(BASE/'tests/mock-cli.cjs'),*args[3:]],**kw)
            processes.append(proc)
            return proc
        d.sp=types.SimpleNamespace(Popen=spawn,PIPE=subprocess.PIPE,run=subprocess.run,SubprocessError=subprocess.SubprocessError)
        original=d.collect
        def collect(key,proc,data):
            sent[(key,data['prompt'])]+=1
            original(key,proc,data)
        d.collect=collect
        d.seconds.set(str(delay))
        d.interval.set('0')
        d.limit.set('19')
        d.enabled.set(True)
        d.track_enabled.set(True)
        for i in range(1,6):
            d.flow[:]=[(f'task-{i}-step-{n}',False) for n in range(1,20)]
            assert d.start(session=(None,str(BASE),f'task-{i}-step-0'))
        assert sum(j.active for j in d.jobs.values())==5
        d.jobs['1'].launch()
        d.events.put(('1',object(),None,'stale response'))
        assert len(processes)==5
        while any(j.active for j in d.jobs.values()) and time.monotonic()-start<90 and not errors:
            d.root.update()
            time.sleep(.01)
        assert not errors,errors
        for k,j in d.jobs.items():
            assert not j.active and j.round==20 and j.state.startswith('队列结束'),j.log[-500:]
            assert j.last==f'reply-{k}-19'
            assert not j.proc and not j.timer
            assert all(sent[(k,f'task-{k}-step-{n}')]==1 for n in range(20))
        assert len(processes)==100 and all(p.poll()==0 for p in processes)
        assert not d.records and len(d.history)==5 and d.events.empty()
        print('Python process only: RSS MiB initial',initial,'end',rss(),'peak',round(memory.peak/1048576,1),'CPU seconds',round(time.process_time()-cpu,2))
        print('PASS 5 jobs x 20 rounds, 100 unique sends, no pending timers or subprocesses, %.2fs'%(time.monotonic()-start))

if __name__=='__main__':main()
