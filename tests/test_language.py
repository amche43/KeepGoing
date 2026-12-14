import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
import os,ctypes,re
sys.argv.append('--selftest')
import desktop as d
root=d.root
root.attributes('-alpha',0)
root.update()
errors=[]
root.report_callback_exception=lambda *a:errors.append(a)
def widgets(w):
 for child in w.winfo_children():
  yield child
  yield from widgets(child)
def check(w):
 for c in widgets(w):
  if 'text' in c.keys() and c['text']!='中文' and d.EN and re.search('[一-鿿]',str(c['text'])):raise AssertionError(c['text'])
def buttons(win):
 return {str(w['text']):w for w in widgets(win) if w.winfo_class()=='TButton'}
def icon(w):
 hwnd=ctypes.windll.user32.GetParent(w.winfo_id())
 for i,h in enumerate(d.native_icons):
  actual=ctypes.windll.user32.SendMessageW(hwnd,0x7f,i,0)
  assert h and actual==ctypes.c_int(h).value,(actual,h)
icon(root)
assert len(d.load_library())==7
check(root)
for fn in [d.guide,d.vault,d.library,d.edit_flow,d.rules,d.bindings,d.versions,d.showhistory,d.alert_options,d.appearance,d.resume_dialog]:
 fn()
 win=next(x for x in root.winfo_children() if isinstance(x,d.tk.Toplevel))
 win.attributes('-alpha',0);root.update()
 check(win)
 icon(win)
 print(win.title(),win.winfo_width(),win.winfo_height())
 win.destroy()
for old in ('停止','暂停','检查'):
 assert d.rows_of([(old,False)])[0]['text']==old
assert d.workflow.decide('OK\n[PASS]',0,2)=='pass'
assert d.workflow.decide('[FAIL]',0,2)=='repair'
assert d.workflow.decide('【通过】\n[FAIL]',0,2)=='unknown'
assert d.workflow.decide('【通过】',0,2)=='pass'
assert not errors,errors
d.close()
