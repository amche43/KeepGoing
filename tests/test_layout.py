import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
import os,ctypes
sys.argv.append('--selftest')
import desktop as d
from types import SimpleNamespace
r=d.root
r.attributes('-alpha',0)
r.update()
print('density',d.density,'screen',d.area(0,0))
def measure(*widgets):
 for w in widgets:
  print(str(w),w.winfo_width(),w.winfo_height(),'req',w.winfo_reqwidth(),w.winfo_reqheight())
measure(r,d.top,d.sidebar,d.rail,d.left,d.right,d.bar,d.log,d.tools16)
r.geometry(f'{d.minimum[0]}x{d.minimum[1]}')
r.update()
assert d.bar.winfo_reqwidth()<=d.bar.winfo_width()
assert d.log.winfo_height()>20
assert d.empty_local.winfo_ismapped()
assert d.start(True)
r.update()
d.switch()
r.update()
d.render()
measure(d.mini,d.pick,d.line,d.buttons,d.pausebtn)
assert d.buttons.winfo_ismapped()
assert d.buttons.winfo_y()+d.buttons.winfo_height()<=d.mini.winfo_height()
assert d.tone('已暂停',True,True)=='paused'
assert d.tone('网络中断')=='error'
assert d.tone('队列结束')=='done'
assert d.tone('执行中',True)=='live'
assert d.tone('预约 · 15:30',True)=='wait'
d.control()
assert d.jobs['1'].paused
d.floatmode()
r.attributes('-alpha',0)
r.update()
d.render()
print(d.anchor,d.orbit.winfo_width(),d.orbit.winfo_height())
for scale in (1,1.25,1.5):
 d.density=scale
 for side in (False,True):
  d.rightdot=side
  d.shape(False)
  for i,name in enumerate(('toggle','stop','fold','expand')):
   e=SimpleNamespace(x=d.px(173+i*32-(36 if side else 0)),y=d.px(21))
   assert d.hit(e)==name
  d.shape(True)
  assert d.orbit.find_all()
  d.shape(False)
d.density=max(1,min(1.7,r.winfo_fpixels('1i')/96))
d.full()
r.attributes('-alpha',0)
r.update()
measure(r,d.left,d.right,d.table,d.web,d.log)
assert d.table.winfo_ismapped() and d.log.winfo_ismapped()
assert not d.empty_local.winfo_ismapped()
d.area=lambda x,y:(-1920,0,0,1040) if x<0 else (0,0,1920,1040)
assert d.location(-2000,999,294,42)==(-1920,998)
assert d.location(1800,999,294,42)==(1626,998)
print('PASS desktop layout, status colors, compact controls, scale factors and simulated monitor bounds')
d.jobs['1'].stop()
d.close()
