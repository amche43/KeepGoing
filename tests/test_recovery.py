"""No model calls. Exercise failure paths through the desktop controls."""
import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
from unittest.mock import patch
from test_concurrency import sandbox, BASE


def widgets(parent):
    for child in parent.winfo_children():
        yield child
        yield from widgets(child)


with sandbox() as (d, errors):
    d.track_enabled.set(True)
    d.enabled.set(True)
    d.flow[:] = [('next', False)]
    assert d.save()
    original = d.prefsfile.read_bytes()
    with patch.object(d.os, 'fsync', side_effect=OSError('disk full')), patch.object(d.sp, 'Popen') as spawn:
        d.start(session=(None, str(BASE), 'offline test'))
        spawn.assert_not_called()
        job = d.jobs['1']
        assert not job.active and job.state == '运行失败', job.state
        assert d.prefsfile.read_bytes() == original
        assert not list(d.prefsfile.parent.glob('tmp*'))
    assert d.save()
    item = d.records[job.ticket]
    item['sid'] = '12345678-1234-4234-8234-123456789abc'
    d.resume_dialog(item)
    window = d.root.grab_current()
    send = next(w for w in widgets(window) if w.winfo_class() == 'TButton' and w['style'] == 'Go.TButton')
    with patch.object(d, 'start', return_value=False) as start:
        d.records[job.ticket] = item.copy()
        send.invoke()
        start.assert_not_called()
        d.records[job.ticket] = item
        send.invoke()
        start.assert_called_once()
    window.destroy()
    assert not errors, errors
    print('PASS disk failure, original settings intact, stale recovery blocked, valid recovery accepted')
