import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json, subprocess as sp, shutil, threading, queue, os
from pathlib import Path

import bridge,time,sys
server=tray=None
def webcmd(cmd,alltabs=False):
    with bridge.lock:
        for key in list(bridge.tabs) if alltabs else web.selection():
            if key not in bridge.tabs:continue
            stamp,_,_,_,state=bridge.tabs[key]
            if time.monotonic()-stamp<8 and (cmd=='stop' or (cmd=='resume' and state=='paused') or (cmd=='pause' and state=='running')):
                bridge.commands[key]=(cmd,time.monotonic()+6)

def sync():
    with bridge.lock:
        for k,(stamp,label,state,count,mode) in list(bridge.tabs.items()):
            age=time.monotonic()-stamp
            if k in bridge.commands and bridge.commands[k][1]<time.monotonic():bridge.commands.pop(k,None)
            if age>90:
                del bridge.tabs[k]
                bridge.runs.pop(k,None)
                bridge.commands.pop(k,None)
                if web.exists(k):web.delete(k)
                continue
            if not web.exists(k):web.insert('',0,iid=k)
            web.item(k,values=(k[:4]+' · '+label,count,'已离线' if age>8 else '等待响应' if k in bridge.commands else state))
    webbuttons()
    root.after(750,sync)
def copycode():
    root.clipboard_clear()
    root.clipboard_append(f'{server.server_port}-{bridge.token}')
    note.config(text='已复制 · 请验证')
def both(value):
    for j in jobs.values():j.pause(value)
    webcmd('pause' if value else 'resume',True)
def installtray():
    global tray
    import pystray
    from PIL import Image
    def restore(*args):root.after(0,lambda:(full(),root.deiconify()))
    tray=pystray.Icon('KeepGoing',Image.open(BASE/'KeepGoing/icon.png'),'KeepGoing 1.7',pystray.Menu(
        pystray.MenuItem('显示主窗口',restore,default=True),
        pystray.MenuItem('全部暂停',lambda:root.after(0,both,True)),
        pystray.MenuItem('退出',lambda:root.after(0,close))))
    tray.run_detached()
    ttk.Button(top,text='托盘',width=5,command=root.withdraw).pack(side='right',padx=10)


BASE=Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
NODE=shutil.which('node.exe')
CLI=shutil.which('codex.exe')
HIDDEN=sp.CREATE_NO_WINDOW
events=queue.Queue()
jobs={}
demo=False

def collect(key,p,data):
    try:
        out,err=p.communicate(json.dumps(data).encode())
        if p.returncode:
            raise RuntimeError(err.decode('utf8','replace')[-1800:] or '运行器退出')
        events.put((key,json.loads(out),None))
    except Exception as e:
        events.put((key,None,str(e)))

class Job:
    def __init__(self,path,prompt,follow,limit,mode,sid=None,ticket=None):
        self.key=str(len(jobs)+1)
        self.path,self.prompt,self.follow,self.limit,self.mode=path,prompt,follow,limit,mode
        self.steps=tuple(flow) if mode!='demo' and enabled.get() else ()
        if self.steps:self.limit=len(self.steps)
        self.ticket=ticket or uuid.uuid4().hex
        self.track=bool((self.steps or ticket) and track_enabled.get())
        self.responses=[] if mode=='demo' else list(prefs.get('responses',[]))
        self.next_message=follow
        self.recent=[]
        self.round=0
        self.delay=int(seconds.get())
        self.every=int(interval.get())
        self.words=[w.strip().casefold() for w in keywords.get().split('|') if w.strip()]
        self.active=True
        self.paused=False
        self.proc=self.timer=self.last=None
        self.sid=sid
        self.log=f'{path}   ·   {mode}\n{prompt}\n续发内容：{follow}\n'
        if self.steps:self.log=f'{path} · {mode} · 初始任务\n{prompt}\n队列共 {self.limit} 步\n'
        if sid:self.log+='继续会话  '+sid+'\n'
        jobs[self.key]=self
        table.insert('',0,iid=self.key)
        table.selection_set(self.key)
        self.launch()

    def update(self,state):
        self.state=state
        table.item(self.key,values=(self.key,self.prompt.replace('\n',' ')[:34],f'{self.round} / {self.limit+1}',state),tags=('live' if self.active else 'idle',))
        refresh()

    def launch(self):
        self.timer=None
        if not self.active or self.paused:return
        self.round+=1
        checkpoint(self,"unknown")
        if self.steps and self.round>1:self.log+=f'\n→ 步骤 {self.round-1}/{self.limit}  {self.next_message}\n'
        self.update(f'队列 {self.round-1}/{self.limit} · 执行中' if self.steps else '执行中')
        if demo:
            self.timer=root.after(1200,lambda:self.receive(dict(id='DEMO',answer='模拟回复，准备进入下一轮' if self.round==1 else '【全部完成】',stop='' if self.round==1 else '检测到结束标记'),None))
            return
        try:
            self.proc=sp.Popen([NODE,'--preserve-symlinks','--preserve-symlinks-main',str(BASE/'run.cjs'),'--desktop-turn'],cwd=self.path,env=dict(os.environ,KEEPGOING_CLI=CLI),stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,creationflags=HIDDEN)
            data=dict(prompt=self.prompt if self.round==1 else self.next_message,id=self.sid,last=self.last,mode=self.mode,remaining=self.limit+1-self.round if self.steps else 0)
            threading.Thread(target=collect,args=(self.key,self.proc,data),daemon=True).start()
        except Exception as ex:self.receive(None,str(ex))

    def receive(self,result,error):
        self.proc=self.timer=None
        if not self.active:return
        if error:
            self.log+='\n'+error
            return self.finish('运行失败')
        self.sid,self.last=result['id'],result['answer']
        self.log+=f'\n第 {self.round} 轮  ·  {self.sid}\n{self.last}\n'
        if result['stop'] and result['stop'].startswith(('额度不足','临时限流','上下文超限')):
            checkpoint(self,'unknown')
            self.log+='\n本轮结果未确认，已停止，不会自动重试。请核对原会话。'+('可在「恢复断点」中核对步骤。' if self.track else '本任务未开启队列断点。')+'\n'
            return self.finish(result['stop'])
        if result['stop']:return self.finish(result['stop'])
        normalized=' '.join(self.last.split()).casefold()
        if normalized in self.recent:return self.finish('检测到循环回复')
        self.recent=(self.recent+[normalized])[-6:]
        if any(w in self.last.casefold() for w in self.words):return self.finish('命中自定义停止词')
        hit=rule_match(self.last,self.responses)
        if hit and hit[0]=='停止':return self.finish('命中停止规则')
        if self.steps and self.round>self.limit:return self.finish('队列结束 · 末步已回复')
        if self.steps and hit and hit[0]=='回复':hit=None
        self.next_message=hit[1] if hit and hit[0]=='回复' else self.follow
        gate=False
        if self.steps:
            self.next_message,gate=self.steps[self.round-1]
            self.log+=f'\n待发第 {self.round} 步 · {self.next_message}\n'
        if hit:self.log+='命中规则 · '+hit[0]+'\n'
        if (gate or (hit and hit[0]=='暂停') or (self.every and self.round%self.every==0)) and self.round<=self.limit:
            self.paused=True
            alert(self,"阶段检查")
        if self.round>self.limit:return self.finish('达到轮数上限')
        self.schedule()

    def schedule(self):
        checkpoint(self,"ready")
        if self.paused:return self.update(f'已暂停 · 待发第 {self.round} 步' if self.steps else '已暂停')
        self.left=self.delay
        self.countdown()
    def countdown(self):
        if self.left<=0:return self.launch()
        self.update(f'{self.left} 秒后发第 {self.round} 步' if self.steps else f'{self.left} 秒后续发')
        self.left-=1
        self.timer=root.after(1000,self.countdown)

    def pause(self,value):
        if not self.active or self.paused==value:return
        self.paused=value
        if self.proc or (demo and self.state in ('执行中','本轮后暂停')):
            self.update('本轮后暂停' if value else '执行中')
        else:
            if self.timer:root.after_cancel(self.timer)
            self.timer=None
            self.schedule()

    def finish(self,state):
        self.active=False
        if state not in ('运行失败','已停止') and not state.startswith(('额度不足','临时限流','上下文超限')):checkpoint(self,'done')
        if self.timer:root.after_cancel(self.timer)
        self.timer=None
        self.log+='\n'+state+'\n'
        self.update(state)
        record(self,state)
        alert(self,state)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            rc=sp.run([os.path.join(os.environ['SystemRoot'],'System32','taskkill.exe'),'/PID',str(self.proc.pid),'/T','/F'],creationflags=HIDDEN,capture_output=True)
            if rc.returncode and self.proc.poll() is None:
                self.pause(True)
                messagebox.showerror('未能停止','本轮仍在运行，已暂停续发。')
                return
        self.finish('已停止')

def poll():
    while not events.empty():
        key,result,error=events.get()
        jobs[key].receive(result,error)
    root.after(150,poll)

def askstop(j):
    if j and j.active and (j.mode=='demo' or messagebox.askyesno('停止任务',f'停止 #{j.key} 的执行与续发？已写入的文件不会回滚。',parent=root)):j.stop()
def selected():
    return jobs.get(next(iter(table.selection()),None))

def refresh(*_):
    job=selected()
    stats.set(f'{sum(j.active for j in jobs.values())} 运行   /   {len(jobs)} 任务')
    for widget in [toggle,stop]:
        widget.config(state='normal' if job and job.active else 'disabled')
    copy_id.config(state='normal' if job and job.sid and job.mode!='demo' else 'disabled')
    toggle.config(text='恢复续发' if job and job.paused else '暂停续发')
    signature=(job.key,len(job.log)) if job else ()
    if getattr(log,'signature',None)==signature:return
    log.signature=signature
    log.config(state='normal')
    log.delete('1.0','end')
    log.insert('end',job.log if job else '选择一个任务查看输出。')
    log.config(state='disabled')
    log.see('end')

def browse():
    p=filedialog.askdirectory()
    if p:path.set(p)

presets={
    '单轮检查':('0','0','5','检查当前结果并汇报发现。'),
    '逐轮审核':('5','1','5','按已确认的计划推进下一步，完成后汇报。'),
    '连续执行':('5','0','5','继续完成原任务中尚未完成的部分，不扩展范围。'),
    '每两轮检查':('8','2','8','继续当前计划并汇报进展和剩余工作。')
}
def preset_changed(event=None):
    if preset.get() not in presets:return
    n,e,delay,text=presets[preset.get()]
    for v,x in ((limit,n),(interval,e),(seconds,delay),(follow,text),(mode,'read-only')):v.set(x)
    describe()
def describe(*args):
    if 'interval' not in globals():return
    name=next((label for label,data in presets.items() if data==(limit.get(),interval.get(),seconds.get(),follow.get()) and mode.get()=='read-only'),'自定义')
    if preset.get()!=name:preset.set(name)
    check='不续发' if limit.get()=='0' else (f'每 {interval.get()} 轮检查' if interval.get()!='0' else '自动续发')
    detail.set(check+('' if limit.get()=='0' else '  ·  间隔 '+seconds.get()+' 秒')+('  ·  有停止词' if keywords.get() else ''))
def session_id(text):
    text=text.strip().lower()
    if not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',text):
        raise ValueError('请粘贴完整的 Codex 会话 UUID，不接受名称、网址或最近会话。')
    if any(j.active and j.sid and j.sid.lower()==text for j in jobs.values()):
        raise ValueError('此会话已在本控制中心运行。')
    return text

def resume_dialog(recovery=None):
    win=tk.Toplevel(root)
    win.title('继续已有 Codex 会话')
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=20)
    frame.pack()
    ttk.Label(frame,text='继续指定会话',font=(font[0],14,'bold')).pack(anchor='w')
    ttk.Label(frame,text='仅限本机 Codex CLI 可恢复的会话。请先确认原会话已空闲。').pack(anchor='w',pady=7)
    previous=selected()
    usable=previous and not previous.active and previous.mode!='demo' and previous.sid
    uid=tk.StringVar(value=previous.sid if usable else '')
    folder=tk.StringVar(value=str(previous.path) if usable else path.get())
    if recovery:
        uid.set(recovery.get('sid') or '')
        folder.set(recovery['path'])
    ttk.Label(frame,text='会话 ID  ·  UUID').pack(anchor='w')
    entry=ttk.Entry(frame,textvariable=uid,width=54)
    entry.pack(fill='x',pady=5)
    ttk.Label(frame,text='原项目目录').pack(anchor='w')
    row=ttk.Frame(frame)
    row.pack(fill='x',pady=5)
    ttk.Entry(row,textvariable=folder).pack(side='left',fill='x',expand=True)
    def browse_original():
        result=filedialog.askdirectory(parent=win)
        if result:folder.set(result)
    ttk.Button(row,text='浏览',command=browse_original).pack(side='right')
    ttk.Label(frame,text='本轮指令  ·  之后使用主窗口中的续发语句').pack(anchor='w')
    msg=tk.Text(frame,width=50,height=4,wrap='char',bg=field,fg=ink,insertbackground=ink,relief='flat',padx=8,pady=6)
    msg.insert('1.0',task.get('1.0','end').strip() if (enabled.get() or recovery) and task.get('1.0','end').strip() else follow.get())
    msg.pack(fill='x',pady=6)
    ttk.Label(frame,text=f'{mode.get()}   ·   最多额外续发 {limit.get()} 次   ·   {flow_label.get() if enabled.get() else detail.get()}',foreground='#c3bdff').pack(anchor='w')
    error=tk.StringVar()
    ttk.Label(frame,textvariable=error,foreground='#ffacbd',wraplength=440).pack(anchor='w',pady=5)
    def submit():
        try:
            sid=session_id(uid.get())
            if not folder.get().strip() or not Path(folder.get()).is_dir():raise ValueError('请选择原项目目录。')
            text=msg.get('1.0','end').strip()
            if not text:raise ValueError('请填写本轮指令。')
        except (ValueError,OSError) as exc:
            error.set(str(exc))
            return
        previous_key=next((k for k,v in records.items() if v is recovery),None)
        if recovery and recovery.get('sid') and sid!=recovery['sid'].lower():
            error.set('会话 ID 与断点不一致，请核对。')
            return
        if start(session=(sid,folder.get(),text),ticket=previous_key):
            if previous_key and not track_enabled.get():
                records.pop(previous_key,None)
                save()
            win.destroy()
    ttk.Button(frame,text='发送到此会话  ·  使用模型额度',style='Go.TButton',command=submit).pack(fill='x')
    entry.focus_set()

def guide():
    win=tk.Toplevel(root)
    win.title('KeepGoing  /  快速上手')
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=24)
    frame.pack()
    ttk.Label(frame,text='✦  KeepGoing   /   1.7',font=(font[0],17,'bold'),foreground='#c4bdff').pack(anchor='w')
    for title,text in [
        ('01    先试一次离线演示','体验暂停、续发和自动停止。演示不调用模型，也不修改项目。'),
        ('02    选择任务和检查频率','新任务先选项目目录，可点“工作流模板库”编排任务。继续旧任务请用“继续已有会话”，填写本机 Codex 会话 ID。预设都会重置为只读。'),
        ('03    选择监控方式','Ctrl+M 切换小窗，Ctrl+J 进入极简。网页端需要单独加载扩展并配对。窗口绑定只提供切换。')]:
        ttk.Label(frame,text=title,font=(font[0],11,'bold')).pack(anchor='w',pady=(14,3))
        ttk.Label(frame,text=text,foreground='#bbc6df',wraplength=410).pack(anchor='w')
    ttk.Label(frame,text='Node.js  '+('已找到' if NODE else '未找到')+'     /     Codex CLI  '+('已找到' if CLI else '未找到')+'     ·     未检查登录',foreground='#beb1ff').pack(anchor='w',pady=16)
    row=ttk.Frame(frame)
    row.pack(fill='x')
    def done(sim=False):
        prefs['intro10']=True
        save()
        win.destroy()
        if sim:start(True)
    win.protocol('WM_DELETE_WINDOW',done)
    ttk.Button(row,text='直接进入',command=done).pack(side='left')
    ttk.Button(row,text='开始离线演示   →',style='Go.TButton',command=lambda:done(True)).pack(side='right')


def start(sim=False,session=None,ticket=None):
    global demo
    prompt=task.get('1.0','end').strip()
    directory=path.get()
    sid=None
    if session:sid,directory,prompt=session
    try:folder=BASE if sim else Path(directory).resolve()
    except (OSError,ValueError):messagebox.showerror('项目目录','请检查目录路径。');return False
    if any(j.active for j in jobs.values()) and demo!=sim:
        messagebox.showinfo('运行模式','请先结束另一种模式的任务。');return False
    if not sim:
        if not NODE or not CLI:messagebox.showerror('环境','请安装 Node.js 和 Codex CLI，并确保都在 PATH 中。');return False
        if not prompt or not directory.strip() or not folder.is_dir() or (not enabled.get() and not follow.get().strip()) or not limit.get().isdecimal() or len(limit.get())>2 or not 0<=int(limit.get())<=30:
            messagebox.showerror('检查输入','请选择项目目录，填写任务和续发语，续发次数为 0–30。');return False
        if enabled.get() and len(flow)>int(limit.get()):
            messagebox.showwarning('续发上限不足','请提高续发次数上限或停用队列。');return False
        if any(j.active and j.path==folder and 'workspace-write' in (j.mode,mode.get()) for j in jobs.values()):
            messagebox.showinfo('目录占用','同一目录有写入任务时请串行执行。');return False
    demo=sim
    if sim:
        job=Job(BASE,'离线演示 · 不调用模型','模拟继续',1,'demo')
        job.delay=5
        job.every=0
        job.words=[]
    else:Job(folder,prompt,follow.get().strip(),int(limit.get()),mode.get(),sid,ticket)
    return True

def close():
    running=[j for j in jobs.values() if j.active]
    if running and not messagebox.askyesno('退出','停止所有运行中的任务并退出？已写入的文件不会回滚。'):return
    for j in running:j.stop()
    if not any(j.active for j in jobs.values()):
        if tray:tray.stop()
        if server:server.shutdown()
        root.destroy()

root=tk.Tk()
root.title('KeepGoing  1.7   /   Windows')
root.geometry('1100x760')
root.minsize(1030,730)
root.configure(bg='#0e111d')
font=('Microsoft YaHei UI',10)
root.option_add('*Font',font)
style=ttk.Style()
style.theme_use('clam')
ink='#f1f3ff'
muted='#a7b0ca'
panel='#171b2b'
base='#0e111d'
field='#101422'
root.option_add('*Toplevel.background',panel)
root.option_add('*TCombobox*Listbox.background',field)
root.option_add('*TCombobox*Listbox.foreground',ink)
root.option_add('*TCombobox*Listbox.selectBackground','#5144be')
style.configure('.',background=panel,foreground=ink,font=font,troughcolor=field,selectbackground='#5144be',selectforeground=ink)
style.configure('Treeview',rowheight=32,background=panel,fieldbackground=panel,borderwidth=0,bordercolor=panel,lightcolor=panel,darkcolor=panel)
style.map('Treeview',background=[('selected','#373369')],foreground=[('selected','white')])
style.configure('Treeview.Heading',background='#21263b',foreground='#bec7e3',padding=6,relief='flat',borderwidth=0)
style.map('Treeview.Heading',background=[('active','#2e3651')])
for kind in ['TEntry','TCombobox','TSpinbox']:
    style.configure(kind,padding=6,foreground=ink,insertcolor=ink,arrowcolor='#c2bcff',background='#292f47',fieldbackground=field,bordercolor='#333950',lightcolor=field,darkcolor=field)
    style.map(kind,fieldbackground=[('readonly',field)],foreground=[('readonly',ink)],background=[('active','#393963')],bordercolor=[('focus','#9081ff'),('active','#6962b4')])
style.map('TRadiobutton',background=[('active','#303654')])
for name,bg,hover,pressed,fg in [('TButton','#262c43','#383f5e','#191e31',ink),('Go.TButton','#6554e7','#7968f7','#493ab9','white'),('End.TButton','#35202f','#59293d','#281a27','#ffa3b4')]:
    style.configure(name,background=bg,foreground=fg,padding=(10,7),borderwidth=0,relief='flat',anchor='center')
    style.map(name,background=[('disabled','#1d2233'),('pressed',pressed),('active',hover),('focus',hover)],foreground=[('disabled','#8189a4')],relief=[('pressed','sunken')])
style.configure('Horizontal.TProgressbar',troughcolor='#292f49',background='#9183ff',borderwidth=0,lightcolor='#9183ff',darkcolor='#9183ff',bordercolor=panel)
root.bind_class('TButton','<Enter>',lambda e:e.widget.configure(cursor='hand2' if not e.widget.instate(['disabled']) else 'arrow'),add='+')
try:
    import ctypes
    def title_dark(w):
        h=ctypes.windll.user32.GetParent(w.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(h,20,ctypes.byref(ctypes.c_int(1)),4)
    root.bind_all('<Map>',lambda e:title_dark(e.widget) if isinstance(e.widget,(tk.Tk,tk.Toplevel)) else None,add='+')
    appicon=tk.PhotoImage(file=str(BASE/'KeepGoing/icon.png'))
    root.iconphoto(True,appicon)
except Exception:pass

stats=tk.StringVar()
path=tk.StringVar()
mode=tk.StringVar(value='read-only')
limit=tk.StringVar(value='3')
follow=tk.StringVar(value='继续完成原任务中尚未完成的部分。')
top=tk.Frame(root,bg='#171b2b',padx=22,pady=15)
top.pack(fill='x')
tk.Label(top,text='✦  KeepGoing  ',bg='#171b2b',fg='white',font=(font[0],15,'bold')).pack(side='left')
tk.Label(top,textvariable=stats,bg='#171b2b',fg='#b4acff').pack(side='right')
left=tk.Frame(root,bg=panel,padx=18,pady=12)
left.pack(side='left',fill='y',padx=14,pady=14)
def label(s):tk.Label(left,text=s,bg=panel,fg='#bcc5e3').pack(anchor='w',pady=(4,2))
preset=tk.StringVar(value='自定义')
detail=tk.StringVar()
presets_row=tk.Frame(left,bg=panel)
presets_row.pack(fill='x')
ttk.Label(presets_row,text='执行预设').pack(side='left')
selector=ttk.Combobox(presets_row,textvariable=preset,values=list(presets),state='readonly',width=16)
selector.pack(side='right')
selector.bind('<<ComboboxSelected>>',preset_changed)
tk.Label(left,textvariable=detail,fg='#bdb6ff',bg=panel).pack(anchor='w',pady=(3,0))
label('项目目录 · 可信 Git 仓库')
row=tk.Frame(left,bg=panel)
row.pack(fill='x')
ttk.Entry(row,textvariable=path,width=24).pack(side='left',expand=True,fill='both')
ttk.Button(row,text='浏览',width=5,command=browse).pack(side='right')
taskbar=tk.Frame(left,bg=panel)
taskbar.pack(fill='x',pady=(5,2))
ttk.Label(taskbar,text='任务目标').pack(side='left')
ttk.Button(taskbar,text='工作流模板库  ↗',style='Go.TButton',command=lambda:library()).pack(side='right')
task=tk.Text(left,width=32,height=4,wrap='char',relief='flat',bd=0,bg=field,fg=ink,insertbackground=ink,highlightthickness=1,highlightbackground='#333950',highlightcolor='#9081ff',padx=6,pady=6)
task.pack(fill='x')
label('续发语句')
ttk.Entry(left,textvariable=follow).pack(fill='x')
label('最多额外续发次数 · 0–30')
ttk.Spinbox(left,textvariable=limit,from_=0,to=30).pack(fill='x')
label('沙箱 · 只读 / 允许工作区写入')
ttk.Combobox(left,textvariable=mode,values=['read-only','workspace-write'],state='readonly').pack(fill='x')
ttk.Button(left,text='新建任务   →   使用模型额度',style='Go.TButton',command=start).pack(fill='x',pady=(10,5))
actions=tk.Frame(left,bg=panel)
actions.pack(fill='x')
ttk.Button(actions,text='继续已有会话',command=resume_dialog).pack(side='left',fill='x',expand=True)
ttk.Button(actions,text='离线演示',command=lambda:start(True)).pack(side='right',padx=(5,0))
right=tk.Frame(root,bg='#0e111d')
right.pack(fill='both',expand=True,pady=14,padx=(0,14))
def heading(text):
    tk.Label(right,text=text,font=(font[0],10,'bold'),bg=base,fg='#a9a4ff').pack(anchor='w',pady=(2,6))
heading('CODEX    /    本地任务')
table=ttk.Treeview(right,columns=('id','task','round','state'),show='headings',height=4,selectmode='browse')
for k,name,w in zip(table['columns'],['编号','任务','轮次 / 上限','状态'],[48,195,90,160]):
    table.heading(k,text=name)
    table.column(k,width=w,stretch=k=='task')
table.tag_configure('live',foreground='#c6c0ff')
table.tag_configure('idle',foreground='#a7b0ca')
table.pack(fill='x')
table.bind('<<TreeviewSelect>>',refresh)
bar=tk.Frame(right,bg='#0e111d')
bar.pack(fill='x',pady=9)
toggle=ttk.Button(bar,command=lambda:selected().pause(not selected().paused))
stop=ttk.Button(bar,text='停止任务',style='End.TButton',command=lambda:askstop(selected()))
toggle.configure(style='Go.TButton')
for btn in [toggle,stop]:btn.pack(side='left',padx=2)
def copy_session():
    j=selected()
    if not j or not j.sid or j.mode=='demo':return
    root.clipboard_clear()
    root.clipboard_append(j.sid)
    copy_id.config(text='已复制')
    root.after(1400,lambda:copy_id.config(text='复制会话 ID'))
copy_id=ttk.Button(bar,text='复制会话 ID',command=copy_session)
copy_id.pack(side='left',padx=2)
for v,title in [(False,'全部恢复'),(True,'全部暂停')]:
    ttk.Button(bar,text=title,command=lambda value=v:both(value)).pack(side='right',padx=2)
webbar=tk.Frame(right,bg='#0e111d')
webbar.pack(fill='x')
note=tk.Label(webbar,text='WEB    /    网页续发',bg='#0e111d',fg='#bcc5e3')
note.pack(side='left')
try:
    server=bridge.serve()
    ttk.Button(webbar,text='复制配对码',width=10,command=copycode).pack(side='right')
except OSError:note.config(text='本机端口被占用，网页联动不可用')
def webstate(k):
    with bridge.lock:
        info=bridge.tabs.get(k)
        if not info or time.monotonic()-info[0]>=8:return 'offline'
        return 'pending' if k in bridge.commands else info[-1]
def webbuttons(*args):
    st=webstate(next(iter(web.selection()),''))
    for w in [wp,we]:w.config(state='normal' if st in ('paused','running') else 'disabled')
    wp.config(text='恢复' if st=='paused' else '等待响应' if st=='pending' else '暂停')
def sendweb(cmd):
    webcmd(cmd)
    webbuttons()
we=ttk.Button(webbar,text='停止',width=5,style='End.TButton',command=lambda:sendweb('stop'))
wp=ttk.Button(webbar,width=8,command=lambda:sendweb('resume' if wp['text']=='恢复' else 'pause'))
for w in (we,wp):w.pack(side='right',padx=3)
web=ttk.Treeview(right,columns=('tab','n','state'),show='headings',height=2,selectmode='browse')
for col,title,width in [('tab','网页对话',140),('n','已续发',66),('state','状态',230)]:
    web.heading(col,text=title)
    web.column(col,width=width)
web.bind('<<TreeviewSelect>>',webbuttons)
web.pack(fill='x',pady=6)
sync()
heading('OUTPUT    /    本轮记录')
log=tk.Text(right,width=1,height=5,wrap='char',bg='#121625',fg='#d6daf1',padx=16,pady=14,relief='flat')
log.pack(fill='both',expand=True)
prefsfile=Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'KeepGoing'/'settings.json'
if '--selftest' in sys.argv:prefsfile=None
try:
    prefs=json.loads(prefsfile.read_text('utf8')) if prefsfile else {}
except (OSError,ValueError):prefs={}
templates=prefs.setdefault('templates',{})
history=prefs.setdefault('history',[])
def save():
    if not prefsfile:return True
    try:
        prefsfile.parent.mkdir(parents=True,exist_ok=True)
        temp=prefsfile.with_suffix('.tmp')
        temp.write_text(json.dumps(prefs,ensure_ascii=False),'utf8')
        temp.replace(prefsfile)
        return True
    except OSError:
        stats.set('本地设置未保存')
        return False

import re
from ctypes import wintypes as wt
u32=ctypes.windll.user32
u32.GetWindowTextW.argtypes=[wt.HWND,wt.LPWSTR,ctypes.c_int]
u32.GetWindowThreadProcessId.argtypes=[wt.HWND,ctypes.POINTER(wt.DWORD)]
for func in [u32.IsWindowVisible,u32.IsIconic,u32.SetForegroundWindow]:func.argtypes=[wt.HWND]
u32.ShowWindow.argtypes=[wt.HWND,ctypes.c_int]
enumproc=ctypes.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
linked={}
def identity(hwnd):
    pid=wt.DWORD()
    tid=u32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
    return (pid.value,tid)
def windows():
    items={}
    @enumproc
    def add(hwnd,_):
        ident=identity(hwnd)
        if ident[0]!=os.getpid() and u32.IsWindowVisible(hwnd):
            buf=ctypes.create_unicode_buffer(256)
            if u32.GetWindowTextW(hwnd,buf,256) and buf.value.strip():
                items[hwnd]=(ident,buf.value.strip())
        return True
    u32.EnumWindows(add,0)
    return items
def valid(k):
    return k in linked and identity(linked[k][0])==linked[k][1]
def focuswindow(k):
    if not valid(k):return messagebox.showinfo('窗口已关闭','请重新绑定窗口。',parent=root)
    h=linked[k][0]
    if u32.IsIconic(h):u32.ShowWindow(h,9)
    if not u32.SetForegroundWindow(h):messagebox.showinfo('系统未允许切换','请从任务栏切换到目标窗口。',parent=root)
def bindings():
    win=tk.Toplevel(root)
    win.title('窗口绑定 · 仅切换窗口')
    win.transient(root)
    win.grab_set()
    f=ttk.Frame(win,padding=16)
    f.pack(fill='both',expand=True)
    ttk.Label(f,text='选择已打开的 AI 窗口。仅本次运行有效，不读取对话或自动操作。').pack(anchor='w',pady=6)
    view=ttk.Treeview(f,columns=('app','status'),show='headings',height=12,selectmode='browse')
    view.heading('app',text='窗口标题')
    view.heading('status',text='状态')
    view.column('app',width=420)
    view.column('status',width=100)
    view.pack(fill='both',expand=True)
    choices={}
    def scan():
        view.delete(*view.get_children())
        choices.clear()
        for h,(ident,title) in windows().items():
            choices['win'+str(h)]=(h,ident,title)
        for k,v in linked.items():choices.setdefault(k,v)
        for k,v in sorted(choices.items(),key=lambda p:(p[0] not in linked,not re.search('codex|claude|chatgpt|gemini|cursor|deepseek|豆包|通义|千问',p[1][2],re.I))):
            view.insert('', 'end', iid=k, values=(v[2],'未绑定' if k not in linked else '已绑定' if valid(k) else '已关闭'))
    def act(action):
        key=next(iter(view.selection()),None)
        if not key:return
        if action=='bind':
            v=choices[key]
            if identity(v[0])!=v[1]:return scan()
            linked[key]=v
        elif action=='remove':linked.pop(key,None)
        elif key in linked:
            win.destroy()
            return focuswindow(key)
        scan()
        if view.exists(key):view.selection_set(key)
    row=ttk.Frame(f)
    row.pack(fill='x',pady=8)
    for text,cmd in [('绑定','bind'),('解除绑定','remove'),('切换到已绑定窗口','focus')]:
        ttk.Button(row,text=text,command=lambda a=cmd:act(a)).pack(side='left',padx=3)
    ttk.Button(row,text='刷新',command=scan).pack(side='right')
    scan()

categories=['文件变更需要审核','网络访问需要审核','外部发布需要审核','权限请求需要审核','遇到阻塞或需要确认','完成或达到上限','失败或重复回复','阶段检查']
alerts=prefs.setdefault('alerts',{})
def alert(job,state):
    if job.mode=='demo' or state=='已停止':return
    category=state if state in categories else ('失败或重复回复' if any(w in state for w in ('重复','失败','循环','相同','额度不足','临时限流','上下文超限')) else '遇到阻塞或需要确认' if '问题' in state else '完成或达到上限')
    if alerts.get(category,True):
        root.bell()
        if tray:
            try:tray.notify(f'任务 #{job.key} · {state}','KeepGoing')
            except Exception:pass
def alert_options():
    win=tk.Toplevel(root)
    win.title('Codex 提醒规则')
    win.transient(root)
    win.grab_set()
    f=ttk.Frame(win,padding=18)
    f.pack()
    ttk.Label(f,text='勾选后响铃并尝试发送托盘通知。\n未勾选时仍会停止或暂停，仅在面板记录。').pack(pady=8)
    values={}
    for name in categories:
        values[name]=tk.BooleanVar(value=alerts.get(name,True))
        tk.Checkbutton(f,text=name,variable=values[name],bg=panel,fg=ink,selectcolor=field,activebackground=panel,activeforeground=ink).pack(anchor='w')
    def done():
        alerts.update({name:v.get() for name,v in values.items()})
        save()
        win.destroy()
    ttk.Button(f,text='保存规则',style='Go.TButton',command=done).pack(fill='x',pady=8)
def cycle(e):
    render()
    if targets:
        pick.current((pick.current()+(-1 if getattr(e,'delta',0)>0 else 1))%len(targets))
        render()
    return 'break'
def choose(e):
    render()
    menu=tk.Menu(root,tearoff=False,bg=panel,fg=ink,activebackground='#5144be',activeforeground='white')
    def select(k):
        if k in targets:
            pick.current(targets.index(k))
            render()
    for k,label in zip(targets,pick['values'] or ()):
        menu.add_command(label=('● ' if current()==k else '   ')+label,command=lambda key=k:select(key))
    if targets:menu.add_separator()
    menu.add_command(label='返回完整窗口',command=full)
    try:menu.tk_popup(e.x_root,e.y_root)
    finally:menu.grab_release()
    return 'break'


def record(job,state):
    if job.mode=='demo':return
    history.insert(0,[time.strftime('%m-%d %H:%M'),job.mode,str(job.round),state])
    del history[100:]
    save()

def showhistory():
    win=tk.Toplevel(root)
    win.title('最近 100 个 Codex 任务 · 不保存对话正文')
    tv=ttk.Treeview(win,columns=('time','mode','round','state'),show='headings')
    for name,title,width in zip(tv['columns'],['结束时间','沙箱','轮次','结果'],[115,145,58,260]):
        tv.heading(name,text=title)
        tv.column(name,width=width)
    tv.pack(fill='both',expand=True)
    for item in history:tv.insert('', 'end',values=item)
    def clear():
        if messagebox.askyesno('清空历史','删除本地任务摘要？',parent=win):
            history.clear()
            tv.delete(*tv.get_children())
            save()
    ttk.Button(win,text='清空历史',command=clear).pack(pady=8)

def rule_match(text,rows):
    text=text.strip().lower()
    matches=[]
    for kind,word,action,reply in rows:
        w=word.strip().lower()
        if not w:continue
        if (w in text if kind=='包含' else text==w if kind=='完全匹配' else text.split('\n')[-1].strip()==w):
            matches.append((action,reply))
    return next((pair for a in ('停止','暂停','回复') for pair in matches if pair[0]==a),None)

def edit_responses(parent):
    win=tk.Toplevel(parent)
    win.title('Codex  /  条件与动作')
    win.transient(parent)
    win.grab_set()
    f=ttk.Frame(win,padding=16)
    f.pack(fill='both',expand=True)
    ttk.Label(f,text='回复规则    ·    仅应用于新启动的 Codex 任务',font=(font[0],12,'bold')).pack(anchor='w')
    ttk.Label(f,text='内置保护优先。多条命中时依次选择停止、暂停、回复。同类按列表顺序。').pack(anchor='w',pady=6)
    tree=ttk.Treeview(f,columns=('match','term','action','reply'),show='headings',height=5,selectmode='browse')
    for k,title,w in zip(tree['columns'],['条件','触发词','动作','续发内容'],[108,165,80,248]):
        tree.heading(k,text=title)
        tree.column(k,width=w)
    tree.pack(fill='x')
    data=[list(row) for row in prefs.get('responses',[])]
    row=ttk.Frame(f)
    row.pack(fill='x',pady=8)
    kind,word,act,reply=[tk.StringVar(value=v) for v in ['包含','','暂停','']]
    ttk.Combobox(row,values=['包含','完全匹配','末行等于'],textvariable=kind,state='readonly',width=9).pack(side='left')
    ttk.Entry(row,textvariable=word,width=18).pack(side='left',padx=4)
    ttk.Combobox(row,values=['暂停','停止','回复'],textvariable=act,state='readonly',width=6).pack(side='left')
    replybox=ttk.Entry(row,textvariable=reply,width=25)
    replybox.pack(side='left',padx=4,fill='x',expand=True)
    def sync_reply_field(*args):replybox.configure(state='normal' if act.get()=='回复' else 'disabled')
    act.trace_add('write',sync_reply_field)
    sync_reply_field()
    def redraw():
        tree.delete(*tree.get_children())
        for i,r in enumerate(data):tree.insert('', 'end',iid=str(i),values=r)
    def select(*args):
        if tree.selection():
            for var,v in zip([kind,word,act,reply],data[int(tree.selection()[0])]):var.set(v)
    tree.bind('<<TreeviewSelect>>',select)
    def change(cmd):
        selected=tree.selection()
        if cmd!='新增' and not selected:return
        if cmd=='删除':data.pop(int(selected[0]))
        else:
            item=[kind.get(),word.get().strip(),act.get(),reply.get().strip() if act.get()=='回复' else '']
            if not item[1] or (item[2]=='回复' and not item[3]):return messagebox.showwarning('规则不完整','请填写触发词及对应的回复内容。',parent=win)
            if cmd=='新增':
                if len(data)>=12:return messagebox.showwarning('数量上限','最多 12 条规则。',parent=win)
                data.append(item)
            else:data[int(selected[0])]=item
        redraw()
    redraw()
    tools=ttk.Frame(f)
    tools.pack(fill='x')
    for cmd in ['新增','更新选中','删除']:
        ttk.Button(tools,text=cmd,command=lambda c=cmd:change(c)).pack(side='left',padx=2)
    ttk.Label(f,text='模拟回复 · 仅预览列表匹配，不发送消息').pack(anchor='w',pady=(12,5))
    sample=tk.Text(f,height=3,width=60,bg=field,fg=ink,insertbackground=ink,relief='flat')
    sample.pack(fill='x')
    result=tk.StringVar()
    def test():
        hit=rule_match(sample.get('1.0','end'),data)
        result.set(('  ·  '.join(filter(None,hit)))[:50] if hit else '未命中')
    ttk.Label(f,textvariable=result,foreground='#bdb6ff',wraplength=500).pack(anchor='w')
    def close_rules():
        win.destroy()
        parent.grab_set()
    def commit():
        prefs['responses']=data
        save()
        close_rules()
    win.protocol('WM_DELETE_WINDOW',close_rules)
    ttk.Button(f,text='测试列表',command=test).pack(side='left')
    ttk.Button(f,text='保存列表',style='Go.TButton',command=commit).pack(side='right')


flow=[]
enabled=tk.BooleanVar(value=False)
flow_label=tk.StringVar(value='指令队列  ·  未启用')
def flow_status():
    flow_label.set(f'指令队列  ·  {len(flow)} 步  /  '+('已启用' if enabled.get() else '未启用') if flow else '指令队列  ·  新建')
personal=prefs.setdefault('personal',[])
records=prefs.setdefault('checkpoints',{})
track_enabled=tk.BooleanVar(value=prefs.get('track',False))
def save_tracking():
    prefs['track']=track_enabled.get()
    save()
import uuid
def validate_pack(pack):
    def valid(s,size):return isinstance(s,str) and s.strip() and len(s)<=size and '\0' not in s
    if not isinstance(pack,dict) or pack.get('format')!='keepgoing/1' or not isinstance(pack.get('items'),list) or not 1<=len(pack['items'])<=30:raise ValueError('仅接受 KeepGoing 模板 JSON，最多 30 个。')
    result=[]
    for item in pack['items']:
        if not isinstance(item,dict) or not valid(item.get('name'),48) or not valid(item.get('initial'),6000):raise ValueError('请填写模板名（48 字以内）和初始指令（6000 字以内）。')
        rows=item.get('steps')
        if not isinstance(rows,list) or not 1<=len(rows)<=30:raise ValueError('每个模板需要 1–30 条后续指令。')
        if any(not isinstance(r,dict) or not valid(r.get('text'),2000) or type(r.get('gate'))!=bool for r in rows):raise ValueError('请核对指令长度（1–2000 字）与检查点格式。')
        result.append(dict(name=item['name'].strip(),initial=item['initial'].strip(),steps=[dict(text=r['text'].strip(),gate=r['gate']) for r in rows]))
    return result

def pack_items(items):return {'format':'keepgoing/1','items':items}
def rows_of(steps):return [dict(text=t,gate=g) for t,g in steps]
def checkpoint(job,phase):
    if not getattr(job,'track',False):return
    if phase=='done':records.pop(job.ticket,None)
    else:
        records[job.ticket]=dict(initial=job.prompt,steps=rows_of(job.steps),sid=job.sid,path=str(job.path),
            stamp=time.strftime('%Y-%m-%d %H:%M'),index=job.round if phase=='ready' else job.round-1,phase=phase)
    if not save():job.log+='断点保存失败，请勿依赖自动恢复。\n'

def restore_plan(item,index=0):
    prompts=[item['initial']]+[r['text'] for r in item['steps']]
    task.delete('1.0','end')
    task.insert('1.0',prompts[index])
    flow[:]=[(r['text'],r['gate']) for r in item['steps'][index:]]
    enabled.set(bool(flow))
    flow_status()
    interval.set('0')
    seconds.set('5')
    limit.set(str(len(flow)))
    mode.set('read-only')
    if item.get('path'):path.set(item['path'])

def vault(recover=False):
    from tkinter import simpledialog
    win=tk.Toplevel(root)
    win.title('我的工作流  /  KeepGoing')
    win.transient(root)
    win.grab_set()
    f=ttk.Frame(win,padding=16)
    f.pack(fill='both',expand=True)
    tabs=ttk.Notebook(f)
    tabs.pack(fill='both',expand=True)
    custom=ttk.Frame(tabs,padding=12)
    recovery=ttk.Frame(tabs,padding=12)
    tabs.add(custom,text=' 我的模板 ')
    tabs.add(recovery,text=' 中断恢复 ')
    def listbox(parent):
        lb=tk.Listbox(parent,bg=field,fg=ink,selectbackground='#5144be',selectforeground=ink,exportselection=False,width=65,height=6,relief='flat')
        lb.pack(fill='x',pady=6)
        return lb
    def preview(parent):
        area=tk.Text(parent,wrap='char',height=8,width=64,relief='flat',bg=field,fg=ink,padx=8,pady=6)
        area.pack(fill='both',expand=True,pady=6)
        return area
    def display(area,item):
        text='初始任务  ·  '+item['initial'] if item else '暂无记录'
        if item:
            for n,row in enumerate(item['steps'],1):text+=f"\n\n{n:02}  "+('检查后发送' if row['gate'] else '自动')+'  ·  '+row['text']
        area.config(state='normal')
        area.delete('1.0','end');area.insert('1.0',text)
        area.config(state='disabled')
    ttk.Label(custom,text='将主窗口的初始任务和已启用队列存为模板。导入后请核对所有指令。').pack(anchor='w')
    names=listbox(custom)
    view=preview(custom)
    def picked():
        return personal[names.curselection()[0]] if names.curselection() else None
    def populate(i=0):
        names.delete(0,'end')
        for it in personal:names.insert('end',it['name'])
        if personal:
            names.selection_set(i)
            names.see(i)
        display(view,picked())
    names.bind('<<ListboxSelect>>',lambda e:display(view,picked()))
    def add(items):
        items=validate_pack(pack_items(items))
        if len(items)+len(personal)>30:raise ValueError('个人模板库最多 30 个。')
        used={x['name'] for x in personal}
        for item in items:
            n=1
            base=item['name']
            while item['name'] in used:
                n+=1
                item['name']=base[:42]+f' ({n})'
            used.add(item['name'])
        personal.extend(items)
        save()
        populate(len(personal)-len(items))
    def capture():
        if not flow or not enabled.get():return messagebox.showinfo('需要队列','请先在主窗口应用工作流模板或启用指令队列。',parent=win)
        name=simpledialog.askstring('另存模板','模板名称（指令将明文保存在本机）',parent=win)
        if name is None:return
        try:add([dict(name=name,initial=task.get('1.0','end').strip(),steps=rows_of(flow))])
        except ValueError as ex:messagebox.showerror('未保存',str(ex),parent=win)
    def import_file():
        src=filedialog.askopenfilename(parent=win,filetypes=[('KeepGoing JSON','*.json')])
        if not src:return
        try:
            if Path(src).stat().st_size>8000000:raise ValueError('文件超过 8 MB。')
            add(validate_pack(json.loads(Path(src).read_text('utf-8-sig'))))
        except (ValueError,OSError,RecursionError) as ex:messagebox.showerror('无法导入',str(ex),parent=win)
    def export_file():
        if not personal:return messagebox.showinfo('空模板库','请先保存模板。',parent=win)
        dst=filedialog.asksaveasfilename(parent=win,initialfile='KeepGoing-templates.json',defaultextension='.json',filetypes=[('JSON','*.json')])
        if dst:
            try:Path(dst).write_text(json.dumps(pack_items(personal),ensure_ascii=False,indent=2),'utf8')
            except OSError as ex:messagebox.showerror('无法导出',str(ex),parent=win)
    def remove():
        if picked() and messagebox.askyesno('删除模板',picked()['name'],parent=win):
            personal.remove(picked());save();populate()
    def replace_ok():
        return not (task.get('1.0','end').strip() or flow) or messagebox.askyesno('替换草稿','替换主窗口任务与队列并恢复只读？不会自动发送。',parent=win)
    def apply():
        if picked() and replace_ok():
            restore_plan(picked())
            win.destroy()
    populate()
    tools=ttk.Frame(custom)
    tools.pack(fill='x')
    for text,fn in [('另存当前',capture),('导入',import_file),('导出全部',export_file),('删除',remove),('应用',apply)]:
        ttk.Button(tools,text=text,width=8,command=fn,style='Go.TButton' if fn==apply else 'TButton').pack(side='left',padx=2)
    ttk.Label(custom,text='导出文件包含完整指令，不包含会话 ID、路径设置或恢复记录。',foreground=muted).pack(anchor='w',pady=5)
    tk.Checkbutton(recovery,text='为新队列保存断点（本机明文记录指令、目录和会话 ID）',variable=track_enabled,command=save_tracking,bg=panel,fg=ink,selectcolor=field,activebackground=panel,activeforeground=ink).pack(anchor='w')
    tickets=[]
    saved=listbox(recovery)
    detailbox=preview(recovery)
    ttk.Label(recovery,text='先核对原对话和项目，选择首个未完成的步骤。结果未知时不默认重发。',foreground='#ffcb87').pack(anchor='w')
    resume_from=ttk.Combobox(recovery,state='readonly',width=58)
    resume_from.pack(fill='x',pady=6)
    def ticket():
        return tickets[saved.curselection()[0]] if saved.curselection() else None
    def show(*_):
        item=records.get(ticket())
        display(detailbox,item)
        resume_from.set('')
        if not item:return
        resume_from['values']=['初始任务  '+item['initial'][:28]]+[f"第 {i} 步  "+row['text'][:28] for i,row in enumerate(item['steps'],1)]
        if item['phase']=='ready':resume_from.current(item['index'])
    def reload():
        tickets[:]=[k for k in reversed(records) if not any(getattr(j,'ticket',None)==k and j.active for j in jobs.values())]
        saved.delete(0,'end')
        for k in tickets:
            it=records[k]
            point=('待发送' if it['phase']=='ready' else '结果未知')+' · '+('第 '+str(it['index'])+' 步' if it['index'] else '初始任务')
            saved.insert('end',it['stamp']+'  '+point+'  '+it['initial'][:18])
        if tickets:saved.selection_set(0)
        show()
    def forget():
        if ticket() and messagebox.askyesno('删除断点','只移除本机断点，不删除项目或对话。',parent=win):
            del records[ticket()];save();reload()
    def stage():
        item=records.get(ticket())
        i=resume_from.current()
        if not item or i<0:return messagebox.showinfo('先核对进度','请选择要继续的步骤。',parent=win)
        if not replace_ok():return
        restore_plan(item,i)
        win.destroy()
        resume_dialog(item)
    saved.bind('<<ListboxSelect>>',show)
    reload()
    ttk.Button(recovery,text='删除断点',command=forget).pack(side='left')
    ttk.Button(recovery,text='核对会话与指令  →',command=stage,style='Go.TButton').pack(side='right')
    if recover:tabs.select(recovery)


def load_library():
    source=(BASE/'KeepGoing'/'workflows.js').read_text('utf-8-sig')
    return json.loads(source.split('=',1)[1])

def library():
    try:catalog=load_library()
    except (OSError,ValueError,IndexError):
        return messagebox.showerror('模板库不可用','请完整解压，保留 KeepGoing/workflows.js。')
    win=tk.Toplevel(root)
    win.title('工作流模板库  /  KeepGoing')
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=18)
    frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='工作流模板库',font=(font[0],15,'bold')).pack(anchor='w')
    toolbar=ttk.Frame(frame)
    toolbar.pack(fill='x',pady=8)
    summary=tk.StringVar()
    ttk.Label(frame,textvariable=summary,foreground='#bdb6ff').pack(anchor='w')
    ttk.Label(frame,text='任务目标').pack(anchor='w',pady=(10,3))
    goal=tk.Text(frame,height=3,width=62,wrap='char',relief='flat',bg=field,fg=ink,insertbackground=ink,padx=8,pady=6)
    goal.pack(fill='x')
    existing=task.get('1.0','end').strip()
    if existing and not existing.startswith('本次工作目标：'):goal.insert('1.0',existing)
    example=tk.StringVar()
    ttk.Label(frame,textvariable=example,foreground=muted).pack(anchor='w',pady=4)
    tabs=ttk.Notebook(frame)
    tabs.pack(fill='both',expand=True,pady=6)
    hint=tk.StringVar()
    ttk.Label(frame,textvariable=hint,wraplength=560,foreground='#ffcb87').pack(anchor='w',pady=4)
    ttk.Label(frame,text='应用后仅填入初始任务和队列，重置为只读，保留停止词和回复规则。').pack(anchor='w')
    drafts={}
    current=[0]
    buttons=[]
    def show(i):
        current[0]=i
        item=catalog[i]
        for n,btn in enumerate(buttons):btn.configure(style='Go.TButton' if n==i else 'TButton')
        for page in tabs.tabs():tabs.forget(page)
        if i not in drafts:
            drafts[i]=[]
            for n,(text,gate) in enumerate([(item['first'],False)]+item['steps']):
                page=ttk.Frame(tabs,padding=10)
                box=tk.Text(page,height=5,width=58,wrap='char',relief='flat',bg=field,fg=ink,insertbackground=ink,padx=8,pady=6)
                box.insert('1.0',text)
                box.pack(fill='both',expand=True)
                flag=tk.BooleanVar(value=gate)
                if n:
                    tk.Checkbutton(page,text='发送此步骤前暂停，等待人工检查',variable=flag,bg=panel,fg=ink,selectcolor=field,activebackground=panel,activeforeground=ink).pack(anchor='w',pady=4)
                else:ttk.Label(page,text='启动时会把上方目标与本段指令合并。').pack(anchor='w',pady=5)
                drafts[i].append((page,box,flag))
        for n,(page,box,flag) in enumerate(drafts[i]):
            tabs.add(page,text=' 初始任务 ' if not n else f' 第 {n} 步 '+('· 检查 ' if flag.get() else ''))
            def update(*_,p=page,v=flag,k=n,j=i):
                if j==current[0]:tabs.tab(p,text=f' 第 {k} 步 '+('· 检查 ' if v.get() else ''))
            if n and not flag.trace_info():flag.trace_add('write',update)
        summary.set(item['desc']+f"   /   共 {len(drafts[i])} 轮")
        example.set('例如  '+item['example'])
        hint.set('需要修改文件时，请在主窗口明确选择 workspace-write 再启动。' if item['write'] else '只读模板 · 可在各步骤中编辑指令和检查点。')
    for i,item in enumerate(catalog):
        btn=ttk.Button(toolbar,text=item['name'],width=9,command=lambda j=i:show(j))
        btn.pack(side='left',expand=True,fill='x',padx=2)
        buttons.append(btn)
    def apply():
        target=goal.get('1.0','end').strip()
        rows=[(box.get('1.0','end').strip(),gate.get()) for _,box,gate in drafts[current[0]]]
        if not target or not all(t for t,_ in rows):
            return messagebox.showwarning('内容不完整','请填写目标，检查各步指令是否为空。',parent=win)
        if (existing or flow) and not messagebox.askyesno('替换草稿','用此模板替换主窗口的任务和队列草稿？已启动的任务不受影响。',parent=win):return
        prompt='本次工作目标：'+target+'\n分步执行，仅完成本轮要求。\n'+rows[0][0]
        task.delete('1.0','end')
        task.insert('1.0',prompt)
        flow[:]=rows[1:]
        enabled.set(True)
        flow_status()
        limit.set(str(len(flow)))
        seconds.set('5')
        interval.set('0')
        mode.set('read-only')
        win.destroy()
    bottom=ttk.Frame(frame)
    bottom.pack(fill='x',pady=(12,0))
    ttk.Button(bottom,text='取消',command=win.destroy).pack(side='left')
    ttk.Button(bottom,text='应用到主窗口   →',style='Go.TButton',command=apply).pack(side='right')
    show(0)
    goal.focus_set()


def edit_flow():
    win=tk.Toplevel(root)
    win.title('指令队列  /  Codex')
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=16)
    frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='初始任务   →   等待回复   →   按顺序续发   →   停止',font=(font[0],12,'bold'),foreground='#c7c0ff').pack(anchor='w')
    ttk.Label(frame,text='初始任务来自主窗口或会话对话框。队列只填写后续步骤，最多 30 步。').pack(anchor='w',pady=6)
    items=list(flow)
    tree=ttk.Treeview(frame,columns=('n','text','check'),show='headings',height=5,selectmode='browse')
    for c,title,width in [('n','步骤',56),('text','续发指令',394),('check','发送前',105)]:
        tree.heading(c,text=title)
        tree.column(c,width=width)
    tree.pack(fill='x')
    row=ttk.Frame(frame)
    row.pack(fill='x',pady=6)
    def index():
        return int(tree.selection()[0]) if tree.selection() else None
    def draw(i=None):
        tree.delete(*tree.get_children())
        for n,(msg,gate) in enumerate(items):
            tree.insert('', 'end',iid=str(n),values=(n+1,' '.join(msg.split())[:45],'人工检查' if gate else '自动'))
        if i is not None and items:
            k=str(max(0,min(i,len(items)-1)))
            tree.selection_set(k)
            tree.see(k)
    def move(by):
        i=index()
        if i is None:return
        if not by:
            items.pop(i)
            return draw(i)
        if 0<=i+by<len(items):
            items[i],items[i+by]=items[i+by],items[i]
            draw(i+by)
    for name,by in [('上移',-1),('下移',1),('删除',0)]:
        ttk.Button(row,text=name,command=lambda n=by:move(n),width=6).pack(side='left',padx=2)
    def example():
        if items and not messagebox.askyesno('替换草稿','用示例替换当前队列草稿？',parent=win):return
        items[:]=[('根据上一轮的分析，列出风险并按优先级排序。',False),('根据风险清单提出修复方案，等待我审核，不修改文件。',True),('汇总前两步的结论，给出验收清单。',False)]
        draw(0)
    ttk.Button(row,text='载入示例',command=example).pack(side='right')
    msg=tk.Text(frame,height=3,width=55,bg=field,fg=ink,insertbackground=ink,relief='flat',wrap='char',padx=8,pady=6)
    msg.pack(fill='x')
    gate=tk.BooleanVar()
    def select(*_):
        i=index()
        if i is None:return
        msg.delete('1.0','end')
        msg.insert('1.0',items[i][0])
        gate.set(items[i][1])
    tree.bind('<<TreeviewSelect>>',select)
    def change(new):
        text=msg.get('1.0','end').strip()
        if not text:return messagebox.showwarning('空步骤','请输入指令。',parent=win)
        if new:
            if len(items)>=30:return messagebox.showwarning('队列已满','最多 30 步。',parent=win)
            items.append((text,gate.get()))
            draw(len(items)-1)
        elif index() is not None:
            i=index()
            items[i]=(text,gate.get())
            draw(i)
    controls=ttk.Frame(frame)
    controls.pack(fill='x',pady=6)
    tk.Checkbutton(controls,text='发送这一步前暂停',variable=gate,bg=panel,fg=ink,selectcolor=field,activebackground=panel,activeforeground=ink).pack(side='left')
    ttk.Button(controls,text='更新选中',command=lambda:change(False)).pack(side='right')
    ttk.Button(controls,text='追加步骤',command=lambda:change(True)).pack(side='right',padx=5)
    ttk.Label(frame,text='队列替代默认续发和自定义回复。停止条件与每 N 轮检查仍生效。').pack(anchor='w')
    ttk.Label(frame,text='仅对之后启动的任务生效。应用不会发送消息，保存到本机会明文记录指令。',foreground=muted).pack(anchor='w',pady=4)
    line=ttk.Frame(frame)
    line.pack(fill='x')
    def commit(on):
        if on and not items:return messagebox.showwarning('缺少步骤','请先追加步骤。',parent=win)
        if on and (not limit.get().isdecimal() or len(limit.get())>2 or int(limit.get())<len(items)):
            if not messagebox.askyesno('续发上限不足',f'是否将主窗口的续发上限调至 {len(items)} 次？',parent=win):return
            limit.set(str(len(items)))
        flow[:]=items
        enabled.set(on)
        flow_status()
        win.destroy()
    def store():
        prefs['savedFlow']=list(items)
        save()
        saved.config(text='已保存')
    def load():
        items[:]=[tuple(v) for v in prefs.get('savedFlow',[])]
        draw(0)
    saved=ttk.Button(line,text='保存到本机',command=store)
    saved.pack(side='left')
    ttk.Button(line,text='读取本机',command=load).pack(side='left',padx=4)
    ttk.Button(line,text='停用队列',command=lambda:commit(False)).pack(side='right')
    ttk.Button(line,text='应用队列',command=lambda:commit(True),style='Go.TButton').pack(side='right',padx=4)
    draw(0)
flow_status()


def rules():
    win=tk.Toplevel(root)
    win.title('Codex · 规则与模板')
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=18)
    frame.pack()
    def title(t):ttk.Label(frame,text=t).pack(anchor='w',pady=(8,4))
    ttk.Button(frame,text='回复规则   /   条件与动作   →',style='Go.TButton',command=lambda:edit_responses(win)).pack(fill='x')
    title('模板名称 · 保存当前任务、续发语、轮数与下方规则')
    name=ttk.Combobox(frame,values=list(templates),width=42)
    name.pack(fill='x')
    delay=tk.StringVar(value=seconds.get())
    keys=tk.StringVar(value=keywords.get())
    check=tk.StringVar(value=interval.get())
    for text,var in [('额外停止词 · 以 | 分隔，任一命中即停止','keys'),('每隔几轮暂停检查 · 0 关闭，最多 30','check'),('续发等待秒数 · 3–300','delay')]:
        title(text)
        ttk.Entry(frame,textvariable={'keys':keys,'delay':delay,'check':check}[var]).pack(fill='x')
    title('权限策略 · 加载模板时重置为只读')
    access=tk.StringVar(value=mode.get())
    for key,text in [('read-only','只读'),('workspace-write','允许工作区写入')]:
        ttk.Radiobutton(frame,text=text,variable=access,value=key).pack(anchor='w')
    title('识别到授权请求即停止。规则仅影响新任务。')
    def apply(store=False):
        if not delay.get().isdecimal() or not 3<=int(delay.get())<=300 or not check.get().isdecimal() or not 0<=int(check.get())<=30:
            return messagebox.showwarning('检查数字','请输入范围内的整数',parent=win)
        n=name.get().strip()
        if store:
            if not n:return messagebox.showwarning('模板','请填写名称',parent=win)
            if n in templates and not messagebox.askyesno('覆盖模板',n,parent=win):return
            templates[n]=[task.get('1.0','end').strip(),follow.get(),limit.get(),keys.get(),check.get(),delay.get()]
            save()
        for var,value in [(keywords,keys),(interval,check),(seconds,delay),(mode,access)]:var.set(value.get())
        win.destroy()
    def load():
        data=templates.get(name.get().strip())
        if not data:return
        task.delete('1.0','end')
        task.insert('1.0',data[0])
        for var,value in zip((follow,limit,keys,check,delay),data[1:]):var.set(value)
        access.set('read-only')
        apply()
    def remove():
        n=name.get().strip()
        if n in templates and messagebox.askyesno('删除模板',n,parent=win):
            del templates[n]
            name.set('')
            name.config(values=list(templates))
            save()
    row=ttk.Frame(frame)
    row.pack(pady=10)
    for t,fn in [('加载',load),('删除',remove),('保存模板',lambda:apply(True)),('应用规则',apply)]:
        ttk.Button(row,text=t,command=fn,width=9).pack(side='left',padx=2)

tools16=tk.Frame(left,bg=panel)
tools16.pack(fill='x',pady=5)
ttk.Button(tools16,textvariable=flow_label,command=edit_flow,width=18).pack(side='left',fill='x',expand=True)
ttk.Button(tools16,text='我的模板',command=vault,width=8).pack(side='right',padx=(4,0))
ttk.Button(bar,text='恢复断点',command=lambda:vault(True),width=7).pack(side='left',padx=2)
seconds=tk.StringVar(value='5')
interval=tk.StringVar(value='0')
keywords=tk.StringVar()
for var in (follow,mode,limit,interval,seconds,keywords):var.trace_add("write",describe)
describe()
compact=False
pin=tk.BooleanVar(value=True)
mini=tk.Frame(root,bg='#171b2b',padx=12,pady=9)
head=tk.Frame(mini,bg='#171b2b')
head.pack(fill='x')
tk.Label(head,text='✦  KeepGoing',font=(font[0],12,'bold'),bg='#171b2b',fg='white').pack(side='left')
tk.Checkbutton(head,text='置顶',variable=pin,command=lambda:root.attributes('-topmost',pin.get()),bg='#171b2b',fg='#c3bdff',selectcolor='#171b2b',activebackground=panel,activeforeground='white',cursor='hand2').pack(side='right')
pick=ttk.Combobox(mini,state='readonly',width=26)
pick.pack(fill='x',pady=5)
line=tk.Label(mini,text='',bg='#171b2b',fg='#c3bdff',anchor='w')
line.pack(fill='x')
meter=tk.Canvas(mini,bg='#303650',height=4,width=1,highlightthickness=0)
meter.pack(fill='x',pady=(4,2),ipady=0)
style.configure('Horizontal.TProgressbar',thickness=4)
buttons=tk.Frame(mini,bg='#171b2b')
buttons.pack(fill='x',pady=(6,0))
targets=[]
def current():
    i=pick.current()
    return targets[i] if 0<=i<len(targets) else None
def control(stop=False):
    key=current()
    if key in linked:
        if not stop:focuswindow(key)
        return
    if key in jobs:
        j=jobs[key]
        if j.active:
            if stop:askstop(j)
            else:j.pause(not j.paused)
    elif key and web.exists(key):
        web.selection_set(key)
        webcmd('stop' if stop else ('resume' if pausebtn['text']=='恢复' else 'pause'))
    render()
def render():
    old=current()
    labels=[]
    targets.clear()
    for j in reversed(list(jobs.values())):
        targets.append(j.key)
        labels.append('#'+j.key+'  '+j.prompt.replace('\n',' ')[:22])
    for k in web.get_children():
        targets.append(k)
        labels.append(str(web.item(k,'values')[0]))
    for k,v in linked.items():
        targets.append(k)
        labels.append('窗口 · '+v[2][:24])
    pick.config(values=labels)
    active=paused=False
    state='暂无任务，展开后新建'
    if targets:
        pick.current(targets.index(old) if old in targets else 0)
        k=current()
        if k in jobs:
            j=jobs[k]
            state=f'{j.round}/{j.limit+1}  ·  {j.state}'
            active,paused=j.active,j.paused
        elif k in linked:
            state='窗口已打开 · 仅切换' if valid(k) else '窗口已关闭'
        else:
            _,n,text=web.item(k,'values')
            state=f'已续发 {n} 次  ·  {text}'
            with bridge.lock:info=bridge.tabs.get(k)
            if info:
                active=webstate(k) in ('paused','running')
                paused=info[-1]=='paused'
    else:pick.set('')
    meter.delete('all')
    if targets and k in jobs:
        j=jobs[k]
        meter.create_rectangle(0,0,meter.winfo_width()*j.round/(j.limit+1),4,fill='#9a8cff',outline='')
    line.config(text='●  '+state[:28],fg='#ffcb87' if paused else '#beb6ff' if active else '#b2bbd6')
    pausebtn.config(text='恢复' if paused else '暂停')
    for b in (pausebtn,endbtn):b.config(state='normal' if active else 'disabled')
    if current() in linked:pausebtn.config(text='切换',state='normal' if valid(current()) else 'disabled')
    paint()
def mini_timer():
    if compact and not pick.instate(['pressed']):render()
    root.after(600,mini_timer)
lastlist=table
def remember(widget):
    global lastlist
    lastlist=widget
for source in (table,web):
    source.bind('<Button-1>',lambda e:remember(e.widget),add='+')
    source.bind('<KeyRelease>',lambda e:remember(e.widget),add='+')
def switch():
    global compact,layout,fullsize,wasmax
    if floating:leavefloat()
    if not compact:
        wasmax=root.state()=='zoomed'
        if wasmax:root.state('normal')
        fullsize=f'{root.winfo_width()}x{root.winfo_height()}'
        layout=[(w,w.pack_info()) for w in root.pack_slaves()]
        for w,_ in layout:w.pack_forget()
        mini.pack(fill='both',expand=True)
        root.minsize(335,196)
        root.geometry('350x202')
        root.attributes('-topmost',pin.get())
        render()
        chosen=next(iter(lastlist.selection()),None)
        if chosen in targets:
            pick.current(targets.index(chosen))
            render()
    else:
        key=current()
        if key:
            source=table if key in jobs else web
            if source.exists(key):
                source.selection_set(key)
                source.see(key)
                remember(source)
        root.attributes('-topmost',False)
        mini.pack_forget()
        for w,opts in layout:w.pack(**opts)
        root.minsize(1030,730)
        root.geometry(fullsize+f'+{max(0,min(root.winfo_x(),root.winfo_screenwidth()-int(fullsize.split("x")[0])))}+{max(0,min(root.winfo_y(),root.winfo_screenheight()-int(fullsize.split("x")[1])-55))}')
        if wasmax:root.state('zoomed')
    compact=not compact
pausebtn=ttk.Button(buttons,text='暂停',command=control,width=8,style='Go.TButton')
endbtn=ttk.Button(buttons,text='停止',style='End.TButton',command=lambda:control(True),width=8)
for b in (pausebtn,endbtn,ttk.Button(buttons,text='展开',command=switch,width=8)):
    b.pack(side='left',expand=True,fill='x',padx=2)
pick.bind('<<ComboboxSelected>>',lambda e:render())
floating=False
folded=False
transient=False
drag=None
hover=''
pending_fold=None
orbit=tk.Canvas(root,bg='#010203',highlightthickness=0,bd=0)
import math
from ctypes import wintypes
settings=prefs.setdefault('float',{})
snap=tk.BooleanVar(value=settings.get('snap',True))
pulse=tk.BooleanVar(value=settings.get('pulse',True))
opacity=tk.IntVar(value=settings.get('alpha',94))
rightdot=False
def area():
    rect=wintypes.RECT()
    if ctypes.windll.user32.SystemParametersInfoW(48,0,ctypes.byref(rect),0):
        return rect.left,rect.top,rect.right,rect.bottom
    return 0,0,root.winfo_screenwidth(),root.winfo_screenheight()-48
def location(x,y,w,h):
    l,t,r,b=area()
    return max(l,min(x,r-w)),max(t,min(y,b-h))
def position(x,y):
    global anchor
    anchor=location(x,y,294,42)
    x,y=anchor
    if folded and rightdot:x+=252
    root.geometry(f'{42 if folded else 294}x42+{x}+{y}')
def dock():
    global rightdot
    l,t,r,b=area()
    x,y=anchor
    horizontal=vertical=''
    if snap.get():
        if x-l<=22:x=l+5;horizontal='left'
        elif r-x-294<=22:x=r-299;horizontal='right'
        if y-t<=22:y=t+5;vertical='top'
        elif b-y-42<=22:y=b-47;vertical='bottom'
    rightdot=x+147>(l+r)/2
    position(x,y)
    settings.update(x=anchor[0],y=anchor[1],side=horizontal,edge=vertical)
    save()
    paint()
def restore_position():
    global rightdot
    l,t,r,b=area()
    x=settings.get('x',root.winfo_x())
    y=settings.get('y',root.winfo_y())
    if settings.get('side')=='right':x=r-299
    if settings.get('side')=='left':x=l+5
    if settings.get('edge')=='bottom':y=b-47
    if settings.get('edge')=='top':y=t+5
    rightdot=x+147>(l+r)/2
    position(x,y)
def adjust():
    opacity.set(max(45,min(100,opacity.get())))
    settings.update(alpha=opacity.get(),pulse=pulse.get(),snap=snap.get())
    if not snap.get():settings.update(side='',edge='')
    if floating:root.attributes('-alpha',opacity.get()/100)
    save()
    paint()
def wheel(e):
    opacity.set(opacity.get()+(5 if e.delta>0 else -5))
    adjust()
orbit.bind('<MouseWheel>',wheel)
def appearance():
    win=tk.Toplevel(root)
    win.title('悬浮外观')
    win.transient(root)
    win.grab_set()
    f=ttk.Frame(win,padding=20)
    f.pack()
    ttk.Label(f,text='状态栏与圆点  /  不透明度 %').pack(anchor='w')
    slider=tk.Scale(f,from_=45,to=100,orient='horizontal',length=280,variable=opacity,bg=panel,fg=ink,troughcolor=field,highlightthickness=0,activebackground='#9589ff',bd=0)
    slider.pack(fill='x')
    for text,var in [('拖动到屏幕边缘时吸附',snap),('运行中显示呼吸光效',pulse)]:
        tk.Checkbutton(f,text=text,variable=var,bg=panel,fg=ink,activebackground=panel,activeforeground=ink,selectcolor=field).pack(anchor='w',pady=5)
    ttk.Label(f,text='悬浮时滚动鼠标滚轮也可调节透明度',foreground=muted).pack(pady=6)
    row=ttk.Frame(f)
    row.pack(fill='x')
    def reset():
        opacity.set(94)
        pulse.set(True)
        snap.set(True)
        settings.clear()
        adjust()
        win.destroy()
    def done():
        adjust()
        win.destroy()
    ttk.Button(row,text='重置外观与位置',command=reset).pack(side='left')
    ttk.Button(row,text='完成',style='Go.TButton',command=done).pack(side='right')
    win.protocol('WM_DELETE_WINDOW',done)
def drawglow():
    live=floating and pulse.get() and orbit.find_withtag('glow')
    if live:
        a=(1+math.sin(time.monotonic()*2.25))/2
        x=273 if rightdot and not folded else 21
        radius=12+4*a
        orbit.coords('glow',x-radius,21-radius,x+radius,21+radius)
        orbit.itemconfigure('glow',fill='#%02x%02x%02x'%(int(51+44*a),int(48+30*a),int(85+86*a)))
    return live
def breathe():
    root.after(50 if drawglow() else 350,breathe)
breathe()

def paint():
    if not floating:return
    key=current()
    active=key not in linked and not pausebtn.instate(['disabled'])
    paused=pausebtn['text']=='恢复'
    title='暂无任务'
    number=''
    if key in jobs:
        j=jobs[key]
        title=j.state
        number=f'{j.round}/{j.limit+1}'
    elif key and web.exists(key):
        _,n,title=web.item(key,'values')

        number=f'×{n}'
    elif key in linked:
        title=linked[key][2] if valid(key) else '窗口已关闭'
        number='窗口'
    color='#ffbc78' if paused else '#9985ff' if active else '#8892b1'
    if any(w in title for w in ('失败','异常','阻塞','审核','离线','确认','错误','额度不足','临时限流','上下文超限')):color='#ff7999'
    elif '完成' in title or '结束标记' in title:color='#6bcffa'
    c=orbit
    c.delete('all')
    if not folded:
        c.create_line(21,21,273,21,width=40,capstyle='round',fill='#484367')
        c.create_line(21,21,273,21,width=38,capstyle='round',fill='#171928')
    dx=273 if rightdot and not folded else 21
    shift=36 if rightdot else 0
    for radius,fill in [(19,'#22263c'),(14,'#353352'),(9,color),(4,'#efeeff')]:
        c.create_oval(dx-radius,21-radius,dx+radius,21+radius,fill=fill,outline='',tags=('glow',) if pulse.get() and radius==14 and color=='#9985ff' else ())
    drawglow()
    if folded:return
    badge=''
    if key in jobs:badge='#'+key
    elif key and web.exists(key):badge=key[:4]
    if badge:
        title=j.state if key in jobs else web.item(key,'values')[2]
        number=badge+' '+number
    c.create_text(14 if rightdot else 42,21,text=title[:4],anchor='w',font=(font[0],9,'bold'),fill=ink)
    c.create_text(152-shift,21,text=number,anchor='e',font=('Consolas',8),fill='#c1baff')
    for action,x in [('toggle',173),('stop',205),('fold',237),('expand',269)]:
        x-=shift
        enabled=active or (action=='toggle' and valid(key)) or action in ('fold','expand')
        fg=('#ff9bb2' if action=='stop' else '#d8d6ff') if enabled else '#555b75'
        c.create_oval(x-14,7,x+14,35,fill='#494272' if hover==action and enabled else '#242940',outline='')
        if action=='toggle':
            if key in linked:c.create_text(x,21,text='↗',fill=fg,font=(font[0],12))
            elif paused:c.create_polygon(x-4,14,x+6,21,x-4,28,fill=fg)
            else:
                for i in (-4,2):c.create_rectangle(x+i,15,x+i+2,27,fill=fg,outline='')
        elif action=='stop':c.create_rectangle(x-5,16,x+5,26,fill=fg,outline='')
        elif action=='fold':c.create_oval(x-4,17,x+4,25,fill=fg,outline='')
        else:
            c.create_line(x-6,27,x+6,15,width=2,fill=fg)
            c.create_line(x-3,15,x+6,15,x+6,24,width=2,fill=fg)
def shape(small,auto=False):
    global folded,transient,anchor
    if not floating:return

    folded,transient=small,auto
    position(*anchor)
    paint()
def floatmode():
    global floating,folded,anchor,transient
    if floating:
        leavefloat()
        return
    if not compact:switch()
    root.update_idletasks()
    anchor=(root.winfo_x(),root.winfo_y())
    floating=True
    folded=transient=False
    mini.pack_forget()
    root.minsize(42,42)
    root.overrideredirect(True)
    root.attributes('-transparentcolor','#010203','-topmost',True)
    orbit.pack(fill='both',expand=True)
    restore_position()
    root.attributes('-alpha',opacity.get()/100)
    render()
def leavefloat():
    global floating,drag
    if not floating:return
    floating=False
    drag=None
    orbit.pack_forget()
    root.overrideredirect(False)
    root.attributes('-transparentcolor','','-topmost',pin.get(),'-alpha',1.0)
    root.minsize(335,196)
    x,y=location(root.winfo_x(),root.winfo_y(),350,202)
    root.geometry(f'350x202+{x}+{y}')
    mini.pack(fill='both',expand=True)
    root.deiconify()
    root.update_idletasks()
    render()
def hit(e):
    if not folded and 6<=e.y<=36:
        for i,name in enumerate(('toggle','stop','fold','expand')):
            if abs(e.x+(36 if rightdot else 0)-173-32*i)<=14:return name
    return 'move'
def motion(e):
    global hover
    action=hit(e)
    if hover!=action:
        hover=action
        orbit.config(cursor='fleur' if action=='move' else 'hand2')
        paint()
def press(e):
    global drag
    drag=(e.x_root,e.y_root,*anchor,hit(e),current())
def move(e):
    global anchor
    if drag and drag[4]=='move':
        x,y,a,b,_,_=drag
        anchor=(a+e.x_root-x,b+e.y_root-y)
        position(*anchor)
def release(e):
    global drag,transient
    old=drag
    drag=None
    if not old:return
    if old[4]=='move' and abs(e.x_root-old[0])+abs(e.y_root-old[1])>=4:
        dock()
        if transient:depart(e)
        return
    if hit(e)!=old[4] or old[5]!=current():return
    cmd=old[4]
    if cmd=='move':
        if abs(e.x_root-old[0])+abs(e.y_root-old[1])<4:
            if folded:shape(False)
            transient=False
    elif cmd=='expand':leavefloat()
    elif cmd=='fold':shape(True)
    elif not (endbtn if cmd=='stop' else pausebtn).instate(['disabled']):control(cmd=='stop')
def enter(e):
    global pending_fold
    if pending_fold:root.after_cancel(pending_fold)
    pending_fold=None
    if folded and not drag:shape(False,True)
def depart(e):
    global pending_fold,hover
    hover=''
    paint()
    if pending_fold:root.after_cancel(pending_fold)
    pending_fold=root.after(550,autofold)
def autofold():
    global pending_fold
    pending_fold=None
    if floating and transient and not drag and not (0<=root.winfo_pointerx()-root.winfo_rootx()<root.winfo_width() and 0<=root.winfo_pointery()-root.winfo_rooty()<root.winfo_height()):shape(True)
for event,fn in [('Enter',enter),('Leave',depart),('Motion',motion),('ButtonPress-1',press),('B1-Motion',move),('ButtonRelease-1',release)]:
    orbit.bind('<'+event+'>',fn)
def full():
    leavefloat()
    if compact:switch()
orbit.bind('<Button-2>',choose)
orbit.bind('<Control-MouseWheel>',cycle)
orbit.bind('<Button-3>',lambda e:full())
root.bind('<Control-j>',lambda e:floatmode())
root.bind('<Escape>',lambda e:leavefloat())
ttk.Button(head,text='极简',width=5,command=floatmode).pack(side='right',padx=4)


for t,fn in [('规则与模板',rules),('窗口',bindings),('提醒',alert_options),('历史',showhistory),('外观',appearance),('帮助',guide),('小窗',switch),('极简',floatmode)]:
    ttk.Button(top,text=t,command=fn,width=len(t)+2,style='Go.TButton' if t=='小窗' else 'TButton').pack(side='left',padx=2)
root.bind('<Control-m>',lambda e:switch())
mini_timer()

root.protocol('WM_DELETE_WINDOW',close)
refresh()
poll()
if __name__=='__main__':
    try:installtray()
    except Exception:tray=None
    if '--selftest' in sys.argv:
        start(True)
        root.after(200,switch)
        root.after(400,floatmode)
        root.after(700,lambda:shape(True))
        root.after(950,lambda:shape(False))
        root.after(1350,full)
        root.after(1700,lambda: [j.stop() for j in jobs.values() if j.active])
        root.after(2000,close)
    elif not prefs.get('intro10'):root.after(200,guide)
    root.mainloop()




