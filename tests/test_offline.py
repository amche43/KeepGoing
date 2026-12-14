"""Simulate timer deadlines without changing Windows connectivity or sending prompts."""
import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
from unittest.mock import patch
from test_concurrency import sandbox, BASE

with sandbox() as (d, errors), patch.object(d.Job, 'launch', autospec=True) as send:
    d.seconds.set('0')
    d.enabled.set(True)
    d.flow[:] = [('next', False)]
    for kind in ('scheduled', 'retry', 'next'):
        job = d.Job(BASE, 'offline test', 'follow', 1, 'read-only', start_at=d.time.time()+100)
        d.root.after_cancel(job.timer)
        job.timer = None
        job.start_at = 0 if kind == 'scheduled' else None
        job.retry_until = 0 if kind == 'retry' else None
        job.round = 0 if kind == 'scheduled' else 1
        job.left = 0
        tick = {'scheduled':job.wait_start, 'retry':job.retry_tick, 'next':job.countdown}[kind]
        d.last_heartbeat = d.time.time()-120
        tick()
        assert job.paused and not job.timer
        send.assert_not_called()
        d.connected = lambda: False
        job.pause(False)
        assert job.paused and job.state.startswith('网络中断') and not job.timer
        assert job.round == (0 if kind == 'scheduled' else 1)
        d.connected = lambda: True
        tick()
        send.assert_not_called()
        job.pause(False)
        if kind == 'retry':
            send.assert_called_once_with(job, retry=True)
        else:
            send.assert_called_once_with(job)
        send.reset_mock()
        job.active = False
        print('PASS', kind, 'wake, offline hold, manual resume')
    assert not errors, errors
