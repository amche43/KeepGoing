import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json, subprocess as sp, shutil, threading, queue, os
from pathlib import Path

import bridge,time,sys,kg_workflow as workflow,kg_activity as activity
server=tray=None
def webcmd(cmd,alltabs=False):
    with bridge.lock:
        for key in list(bridge.tabs) if alltabs else web.selection():
            if key not in bridge.tabs or bridge.commands.get(key,('',))[0]=='stop':continue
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
            display='已离线' if age>8 else '等待响应' if k in bridge.commands else state
            web.item(k,values=(k[:4]+' · '+label,count,tr(display)),tags=(tone(display,mode=='running',mode=='paused'),))
    if web.get_children():empty_web.place_forget()
    else:empty_web.place(relx=.49,rely=.66,anchor='center')
    webbuttons()
    root.after(750,sync)
def copycode():
    root.clipboard_clear()
    root.clipboard_append(f'{server.server_port}-{bridge.token}')
    note.config(text=tr('配对码已复制'))
    root.after(2400,lambda:note.config(text=tr('网页续发    /    WEB')))
def both(value):
    for j in list(jobs.values()):j.pause(value)
    webcmd('pause' if value else 'resume',True)
def installtray():
    global tray
    import pystray
    from PIL import Image
    def restore(*args):root.after(0,lambda:(full(),root.deiconify()))
    tray=pystray.Icon('KeepGoing',Image.open(BASE/'KeepGoing/icon32.png'),'KeepGoing 2.0 RC2',pystray.Menu(
        pystray.MenuItem(tr('显示主窗口'),restore,default=True),
        pystray.MenuItem(tr('紧急停止'),lambda:root.after(0,emergency)),
        pystray.MenuItem(tr('全部暂停'),lambda:root.after(0,both,True)),
        pystray.MenuItem(tr('退出'),lambda:root.after(0,close))))
    tray.run_detached()
    ttk.Button(top,text=tr('托盘'),width=-1,command=root.withdraw).pack(side='right',padx=10)


BASE=Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
from kg_locale import load_locale
LANG,LANGFILE,tr=load_locale(BASE)
EN=LANG=='en'
lease=None
if __name__=='__main__' and '--selftest' not in sys.argv:
    from kg_instance import DesktopLease
    try:
        lease=DesktopLease(LANGFILE.parent)
    except OSError:
        messagebox.showerror('KeepGoing','Cannot lock the settings folder. Check permissions.' if EN else '无法锁定设置目录，请检查目录权限。')
        raise SystemExit(1)
    if not lease.primary:raise SystemExit(0)

def switch_language():
    target='zh' if EN else 'en'
    try:
        LANGFILE.parent.mkdir(parents=True,exist_ok=True)
        LANGFILE.write_text(target,'ascii')
    except OSError:
        messagebox.showerror('KeepGoing','无法保存语言设置 / Could not save language.')
        return
    messagebox.showinfo('KeepGoing','下次启动使用中文。当前任务不受影响。' if EN else 'English will apply on the next launch. 当前任务不受影响，重启后生效。')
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
        result=json.loads(out)
        if not isinstance(result,dict) or not isinstance(result.get('answer'),str) or not isinstance(result.get('stop'),str) or 'id' not in result:
            raise ValueError(tr('运行器返回不完整，已停止。'))
        events.put((key,p,result,None))
    except Exception as e:
        events.put((key,p,None,str(e)))

def connected():
    import ctypes
    try:
        flags=ctypes.c_ulong()
        return bool(ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(flags),0))
    except (AttributeError,OSError):return None

class Job:
    reminder=None
    reset_at=0
    def cancel_reminder(self):
        if self.reminder is not None:
            root.after_cancel(self.reminder)
            self.reminder=None
            self.log+=tr('\n已取消提醒。\n')
            self.update('已取消提醒 · 请核对进度')

    def watch(self):
        self.reminder=None
        now=time.time()
        if self.reset_at:
            if now<self.reset_at:
                self.reminder=root.after(min(30000,max(1000,int((self.reset_at-now)*1000))),self.watch)
                return
            msg='额度等待到期 · 请核对用量'
        else:
            online=connected()
            if online is False:self.saw_offline=True
            if online and self.saw_offline:msg='系统已联网 · 请核对会话'
            elif now>=self.watch_end:msg='网络检测结束 · 请检查连接'
            else:
                self.reminder=root.after(15000,self.watch)
                return
        self.log+=tr('\n'+msg+'，未自动发送。\n')
        self.update(msg)
        alert(self,msg)

    def __init__(self,path,prompt,follow,limit,mode,sid=None,ticket=None,start_at=None):
        self.key=str(len(jobs)+1)
        self.path,self.prompt,self.follow,self.limit,self.mode=path,prompt,follow,limit,mode
        self.profile=profile.get() if mode!='demo' else tr('离线演示')
        observe=self.profile==profiles[0]
        if observe:self.limit=0
        self.steps=tuple(flow) if not observe and mode!='demo' and enabled.get() else ()
        if self.steps:self.limit=len(self.steps)
        self.budget=branch.get() if self.steps and branch.get()>=0 else None
        self.ticket=ticket or uuid.uuid4().hex
        self.track=bool((self.steps or ticket) and track_enabled.get())
        self.responses=[] if mode=='demo' else list(prefs.get('responses',[]))
        self.next_message=follow
        self.recent=[]
        self.retry_count=records.get(ticket,{}).get('attempts',0)
        self.retry_until=None
        self.retry_max=0 if observe else retry_max.get()
        self.retry_minutes=retry_minutes.get()
        self.round=0
        self.delay=int(seconds.get())
        self.every=int(interval.get())
        self.words=[w.strip().casefold() for w in keywords.get().split('|') if w.strip()]
        self.initial_retries=self.retry_count
        self.started_at=None
        self.created=time.monotonic()
        self.ended=None
        self.active=True
        self.paused=False
        self.proc=self.timer=self.last=None
        self.sid=sid
        self.log=f'{path}   ·   {mode}\n{prompt}\n'+tr('续发内容：')+follow+'\n'
        if self.steps:self.log=f'{path} · {mode} · '+tr('初始任务')+'\n'+prompt+'\n'+tr(f'队列共 {self.limit} 步')+'\n'
        if mode=='demo':self.log='离线演示 · 不调用模型，也不会修改文件。\n可以试试暂停、切换到小窗，或把状态栏收起成圆点。\n'
        if self.budget is not None:self.log+=tr(f'条件检查 · 最多 {self.budget} 次修复，未明确通过时不进入汇总。\n')
        if sid:self.log+=tr('继续会话  '+sid+'\n')
        if mode=='demo':self.log=tr(self.log)
        self.log+=tr('运行模式')+' · '+self.profile+'\n'
        jobs[self.key]=self
        table.insert('',0,iid=self.key)
        table.selection_set(self.key)
        self.start_at=start_at
        if start_at is None:self.launch()
        else:
            self.log+=tr('预约启动 · '+time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(start_at))+' · 关闭程序将取消。\n')
            self.wait_start()

    def offline_hold(self):
        if self.mode=='demo' or connected() is not False:return False
        self.paused=True
        state='网络中断 · 未发送，请联网后继续'
        self.log+='\n'+tr(state)+'\n'
        self.update(state)
        alert(self,state)
        return True

    def wait_start(self):
        self.timer=None
        handle_hotkeys()
        check_wake()
        if not self.active or self.paused or self.start_at is None:return
        left=self.start_at-time.time()
        if left<=0:
            if self.offline_hold():return
            self.start_at=None
            try:valid=self.path.is_dir() and self.path.resolve()==self.path
            except (OSError,RuntimeError):valid=False
            if not valid:
                self.log+=tr('预约目录已变化，未启动。\n')
                return self.finish('运行失败')
            return self.launch()
        self.update('预约 · '+time.strftime('%m-%d %H:%M:%S',time.localtime(self.start_at)))
        self.timer=root.after(min(1000,max(1,int(left*1000))),self.wait_start)

    def update(self,state):
        self.state=state
        table.item(self.key,values=(self.key,(tr(self.prompt) if self.mode=='demo' else self.prompt).replace('\n',' ')[:34],f'{self.round} / {self.limit+1}',tr(state)),tags=(tone(state,self.active,self.paused),))
        refresh()

    def retry_tick(self):
        handle_hotkeys()
        self.timer=None
        check_wake()
        if not self.active or self.paused or self.retry_until is None:return
        left=self.retry_until-time.monotonic()
        if left<=0:
            if self.offline_hold():return
            self.retry_until=None
            return self.launch(retry=True)
        self.update(f'限流 · {int(left)+1} 秒后重试')
        self.timer=root.after(1000,self.retry_tick)

    def launch(self,retry=False):
        if self.proc is not None:return
        self.timer=None
        if not self.active or self.paused:return
        if self.sid and any(other is not self and other.active and other.sid and other.sid.lower()==self.sid.lower() for other in jobs.values()):
            self.log+=tr('\n会话已被其他任务占用，取消发送。\n')
            return self.finish('运行失败')
        if not self.round:self.started_at=(time.time(),time.monotonic())
        if not retry:self.round+=1
        if not checkpoint(self,"unknown"):
            self.log+=tr('未能写入断点，本轮未发送。请检查磁盘空间和目录权限。\n')
            return self.finish('运行失败')
        if self.steps and self.round>1:self.log+=tr(f'\n→ 步骤 {self.round-1}/{self.limit}  ')+self.next_message+'\n'
        self.update(f'队列 {self.round-1}/{self.limit} · 执行中' if self.steps else '执行中')
        if demo:
            self.timer=root.after(1200,lambda:self.receive(dict(id='DEMO',answer='模拟回复，准备进入下一轮' if self.round==1 else '【全部完成】',stop='' if self.round==1 else '检测到结束标记'),None))
            return
        try:
            self.proc=sp.Popen([NODE,'--preserve-symlinks','--preserve-symlinks-main',str(BASE/'run.cjs'),'--desktop-turn'],cwd=self.path,env=dict(os.environ,KEEPGOING_CLI=CLI),stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,creationflags=HIDDEN)
            data=dict(language=LANG,prompt=self.prompt if self.round==1 else self.next_message,id=self.sid,last=self.last,mode=self.mode,remaining=self.limit+1-self.round if self.steps else 0)
            if self.budget is not None:data['prompt']+='\n'+tr(workflow.PROTOCOL)
            threading.Thread(target=collect,args=(self.key,self.proc,data),daemon=True).start()
        except Exception as ex:self.receive(None,str(ex))

    def receive(self,result,error):
        self.proc=self.timer=None
        if not self.active:return
        if error:
            self.log+='\n'+tr(error)
            return self.finish('运行失败')
        if (self.mode=='read-only' and result.get('retryable') is True and
            result.get('stop','').startswith('临时限流') and self.retry_count<self.retry_max):
            wait=max(self.retry_minutes*60*2**self.retry_count,result.get('retryAfter',0))
            if wait<=28800:
                self.sid=result['id']
                self.retry_count+=1
                self.retry_until=time.monotonic()+wait
                checkpoint(self,'waiting')
                self.log+=tr(f'\n第 {self.round} 轮未开始，限流等待 {wait} 秒，重试 {self.retry_count}/{self.retry_max}。\n')
                alert(self,'临时限流 · 等待重试')
                if self.paused:return self.update('重试已暂停')
                return self.retry_tick()
        self.sid,self.last=result['id'],result['answer']
        self.log+=('\nTurn ' if EN else '\n第 ')+str(self.round)+('' if EN else ' 轮')+f'  ·  {self.sid}\n'+(tr(self.last) if self.mode=='demo' else self.last)+'\n'
        if result['stop'] and result['stop'].startswith(('额度不足','临时限流','上下文超限','网络中断','执行超时')):
            cause=result['stop'].split(' · ')[0]
            if cause=='额度不足':self.reset_at=result.get('resetAt',0)
            checkpoint(self,'unknown',result['stop'].split(' · ')[0])
            self.log+=tr('\n本轮结果未确认，已停止，不会自动重试。请核对原会话。'+('可在「恢复断点」中核对步骤。' if self.track else '本任务未开启队列断点。')+'\n')
            self.finish(result['stop'])
            if self.reset_at>time.time():
                stamp=time.strftime('%m-%d %H:%M:%S',time.localtime(self.reset_at))
                self.log+=tr('额度等待至 '+stamp+'，到期仅提醒。\n')
                self.watch()
                self.update('额度等待至 '+stamp[:11])
            elif cause=='网络中断':
                self.watch_end=time.time()+1800
                self.saw_offline=False
                self.log+=tr('30 分钟内检测系统离线到联网的变化，仅提醒。\n')
                self.watch()
                self.update('网络中断 · 检测中')
            return
        if result['stop']:return self.finish(result['stop'])
        normalized=' '.join(self.last.split()).casefold()
        if normalized in self.recent:return self.finish('检测到循环回复')
        self.recent=(self.recent+[normalized])[-6:]
        if any(w in self.last.casefold() for w in self.words):return self.finish('命中自定义停止词')
        hit=rule_match(self.last,self.responses)
        if hit and hit[0]=='停止':return self.finish('命中停止规则')
        if self.budget is not None:
            index=self.round-1
            decision=workflow.decide(self.last,index,self.budget)
            if decision in ('unknown','exhausted'):
                reason='检查结果不明确' if decision=='unknown' else '修复次数已用完'
                checkpoint(self,'unknown',reason)
                return self.finish(reason+' · 请人工核对')
            if decision=='pass':
                self.log+=tr(f'末行标记通过 · 跳过 {self.budget-index} 次修复，进入后续队列。\n')
                self.steps=self.steps[:index]+self.steps[self.budget:]
                self.limit=len(self.steps)
                self.budget=None
            else:
                self.log+=tr(f'末行标记未通过 · 准备修复 {self.round}/{self.budget}。\n')
        if self.steps and self.round>self.limit:return self.finish('队列结束 · 末步已回复')
        if self.steps and hit and hit[0]=='回复':hit=None
        self.next_message=hit[1] if hit and hit[0]=='回复' else self.follow
        gate=False
        if self.steps:
            self.next_message,gate=self.steps[self.round-1]
            self.log+=tr(f'\n待发第 {self.round} 步 · ')+self.next_message+'\n'
        if hit:self.log+=tr('命中规则 · '+hit[0]+'\n')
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
        handle_hotkeys()
        self.timer=None
        check_wake()
        if not self.active or self.paused:return
        if self.left<=0:
            if self.offline_hold():return
            return self.launch()
        self.update(f'{self.left} 秒后发第 {self.round} 步' if self.steps else f'{self.left} 秒后续发')
        self.left-=1
        self.timer=root.after(1000,self.countdown)

    def pause(self,value):
        if not self.active or self.paused==value:return
        if not value:check_wake()
        self.paused=value
        if self.proc or (demo and self.state in ('执行中','本轮后暂停')):
            self.update('本轮后暂停' if value else '执行中')
        else:
            if self.timer:root.after_cancel(self.timer)
            self.timer=None
            if self.start_at is not None:
                if value:return self.update('预约已暂停')
                return self.wait_start()
            if self.retry_until is not None:
                if value:return self.update('重试已暂停')
                return self.retry_tick()
            self.schedule()

    def finish(self,state):
        self.start_at=None
        self.ended=time.monotonic()
        self.active=False
        if self.budget is not None and state not in ('运行失败','已停止') and not state.startswith(('额度不足','临时限流','上下文超限','网络中断','执行超时')):
            checkpoint(self,'unknown',state.split(' · ')[0])
        elif state not in ('运行失败','已停止') and '请人工核对' not in state and not state.startswith(('额度不足','临时限流','上下文超限','网络中断','执行超时')):checkpoint(self,'done')
        if self.timer:root.after_cancel(self.timer)
        self.timer=None
        self.log+='\n'+tr(state)+'\n'
        self.update(state)
        record(self,state)
        alert(self,state)

    def stop(self,urgent=False):
        if self.proc and self.proc.poll() is None:
            rc=sp.run([os.path.join(os.environ['SystemRoot'],'System32','taskkill.exe'),'/PID',str(self.proc.pid),'/T','/F'],creationflags=HIDDEN,capture_output=True,timeout=5 if urgent else None)
            if rc.returncode and self.proc.poll() is None:
                self.pause(True)
                if urgent:return False
                messagebox.showerror(tr('未能停止'),tr('本轮仍在运行，已暂停续发。'))
                return
        self.finish('已停止')

hot_events=queue.SimpleQueue()
emergency_id=0
def listen_hotkey():
    import ctypes
    api=ctypes.windll.user32
    if not api.RegisterHotKey(None,19,0x4003,0x77):
        hot_events.put('unavailable')
        return
    hot_events.put('registered')
    msg=wt.MSG()
    try:
        while api.GetMessageW(ctypes.byref(msg),None,0,0)>0:
            if msg.message==0x312 and msg.wParam==19:hot_events.put('stop')
    finally:api.UnregisterHotKey(None,19)

def emergency():
    global emergency_id
    emergency_id+=1
    active=[j for j in jobs.values() if j.active]
    with bridge.lock:
        targets=[k for k,v in bridge.tabs.items() if v[-1] in ('running','paused')]
        for k in targets:bridge.commands[k]=('stop',time.monotonic()+90)
    for j in list(jobs.values()):
        j.cancel_reminder()
    for j in active:
        if j.timer:root.after_cancel(j.timer)
        j.timer=None
        j.paused=True
    failures=[]
    for j in active:
        try:
            if j.stop(urgent=True) is False:failures.append(j.key)
        except (OSError,sp.SubprocessError):failures.append(j.key)
    summary=f'本地停止 {len(active)-len(failures)} · 网页请求 {len(targets)}'
    if failures:summary+=' · 未终止 #'+','.join(failures)
    history.insert(0,[stamp(),'紧急停止','—',summary])
    notice('紧急停止',summary)
    stats.set(tr(summary))
    if tray:
        try:tray.notify(tr(summary),tr('KeepGoing · 紧急停止'))
        except Exception:pass
    if failures:messagebox.showwarning(tr('需手动检查'),tr(summary+'。未终止的进程已暂停后续发送。'))

def handle_hotkeys():
    while not hot_events.empty():
        action=hot_events.get()
        if action=='stop':emergency()
        else:panic.config(text=tr('急停 Ctrl+Alt+F8' if action=='registered' else '急停 · 快捷键不可用'))

last_heartbeat=time.time()
def check_wake():
    global last_heartbeat
    now=time.time()
    gap=now-last_heartbeat
    last_heartbeat=now
    if 0<=gap<60:return
    for job in list(jobs.values()):
        if job.active and not job.paused and job.mode!='demo':
            job.log+=tr('\n检测到系统休眠、时钟变化或程序长时间无响应，请核对进度后恢复。\n')
            job.pause(True)
            alert(job,'阶段检查')

def poll():
    handle_hotkeys()
    check_wake()
    while not events.empty():
        key,source,result,error=events.get()
        job=jobs.get(key)
        if job and job.active and source is job.proc:job.receive(result,error)
    root.after(150,poll)

def askstop(j):
    if j and j.reminder is not None:return j.cancel_reminder()
    if j and j.active and (j.mode=='demo' or messagebox.askyesno(tr('停止任务'),tr(f'停止 #{j.key} 的执行与续发？已写入的文件不会回滚。'),parent=root)):j.stop()
def selected():
    return jobs.get(next(iter(table.selection()),None))

def refresh(*_):
    job=selected()
    live=sum(j.active and not j.paused and j.start_at is None for j in jobs.values())
    waiting=sum(j.active for j in jobs.values())-live
    stats.set(tr(f'运行 {live}    等待 {waiting}    本地 {len(jobs)}'))
    if jobs:empty_local.place_forget()
    for widget in [toggle,stop]:
        widget.config(state='normal' if job and job.active else 'disabled')
    if job and job.reminder is not None:stop.config(state='normal',text=tr('取消提醒'))
    else:stop.config(text=tr('停止任务'))
    copy_id.config(state='normal' if job and job.sid and job.mode!='demo' else 'disabled')
    toggle.config(text=tr('恢复续发' if job and job.paused else '暂停续发'))
    signature=(job.key,len(job.log)) if job else ()
    if getattr(log,'signature',None)==signature:return
    log.signature=signature
    log.config(state='normal')
    log.delete('1.0','end')
    log.insert('end',job.log if job else tr('选择任务后，这里会显示指令、回复和暂停原因。'))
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
presets={tr(k):(*v[:3],tr(v[3])) for k,v in presets.items()}
def preset_changed(event=None):
    if preset.get() not in presets:return
    n,e,delay,text=presets[preset.get()]
    for v,x in ((limit,n),(interval,e),(seconds,delay),(follow,text),(mode,'read-only')):v.set(x)
    describe()
def describe(*args):
    if 'interval' not in globals():return
    name=next((label for label,data in presets.items() if data==(limit.get(),interval.get(),seconds.get(),follow.get()) and mode.get()=='read-only'),tr('自定义'))
    if preset.get()!=name:preset.set(name)
    check='不续发' if limit.get()=='0' else (f'每 {interval.get()} 轮检查' if interval.get()!='0' else '自动续发')
    detail.set(tr(check+('' if limit.get()=='0' else '  ·  间隔 '+seconds.get()+' 秒')+('  ·  有停止词' if keywords.get() else '')))
def session_id(text):
    text=text.strip().lower()
    if not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',text):
        raise ValueError(tr('请粘贴完整的 Codex 会话 UUID，不接受名称、网址或最近会话。'))
    if any(j.active and j.sid and j.sid.lower()==text for j in jobs.values()):
        raise ValueError(tr('此会话已在本控制中心运行。'))
    return text

def resume_dialog(recovery=None):
    win=tk.Toplevel(root)
    win.title(tr('继续已有 Codex 会话'))
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=20)
    frame.pack()
    ttk.Label(frame,text=tr('继续指定会话'),font=(font[0],14,'bold')).pack(anchor='w')
    ttk.Label(frame,text=tr('仅限本机 Codex CLI 可恢复的会话。请先确认原会话已空闲。')).pack(anchor='w',pady=7)
    previous=selected()
    usable=previous and not previous.active and previous.mode!='demo' and previous.sid
    uid=tk.StringVar(value=previous.sid if usable else '')
    folder=tk.StringVar(value=str(previous.path) if usable else path.get())
    if recovery:
        uid.set(recovery.get('sid') or '')
        folder.set(recovery['path'])
    ttk.Label(frame,text=tr('会话 ID  ·  UUID')).pack(anchor='w')
    entry=ttk.Entry(frame,textvariable=uid,width=54)
    entry.pack(fill='x',pady=5)
    ttk.Label(frame,text=tr('原项目目录')).pack(anchor='w')
    row=ttk.Frame(frame)
    row.pack(fill='x',pady=5)
    ttk.Entry(row,textvariable=folder).pack(side='left',fill='x',expand=True)
    def browse_original():
        result=filedialog.askdirectory(parent=win)
        if result:folder.set(result)
    ttk.Button(row,text=tr('浏览'),command=browse_original).pack(side='right')
    ttk.Label(frame,text=tr('本轮指令  ·  之后使用主窗口中的续发语句')).pack(anchor='w')
    msg=tk.Text(frame,width=50,height=4,wrap='char',bg=field,fg=ink,insertbackground=ink,relief='flat',padx=8,pady=6)
    msg.insert('1.0',task.get('1.0','end').strip() if (enabled.get() or recovery) and task.get('1.0','end').strip() else follow.get())
    msg.pack(fill='x',pady=6)
    ttk.Label(frame,text=tr(f'{mode.get()}   ·   最多额外续发 {0 if profile.get()==profiles[0] else limit.get()} 次   ·   {flow_label.get() if enabled.get() else detail.get()}'),foreground='#c3bdff').pack(anchor='w')
    error=tk.StringVar()
    ttk.Label(frame,textvariable=error,foreground='#ffacbd',wraplength=440).pack(anchor='w',pady=5)
    def submit():
        try:
            sid=session_id(uid.get())
            if not folder.get().strip() or not Path(folder.get()).is_dir():raise ValueError(tr('请选择原项目目录。'))
            text=msg.get('1.0','end').strip()
            if not text:raise ValueError(tr('请填写本轮指令。'))
        except (ValueError,OSError) as exc:
            error.set(tr(str(exc)))
            return
        previous_key=next((k for k,v in records.items() if v is recovery),None)
        if recovery is not None and (not previous_key or any(j.active and j.ticket==previous_key for j in jobs.values())):
            error.set(tr('断点已变更或正在使用，请重新核对。'))
            return
        if recovery and recovery.get('sid') and sid!=recovery['sid'].lower():
            error.set(tr('会话 ID 与断点不一致，请核对。'))
            return
        if start(session=(sid,folder.get(),text),ticket=previous_key):
            if previous_key and not track_enabled.get():
                records.pop(previous_key,None)
                save()
            win.destroy()
    ttk.Button(frame,text=tr('发送到此会话  ·  使用模型额度'),style='Go.TButton',command=submit).pack(fill='x')
    entry.focus_set()

def guide():
    win=tk.Toplevel(root)
    win.title(tr('KeepGoing  /  快速上手'))
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=24)
    frame.pack()
    ttk.Label(frame,text=tr('KeepGoing   /   2.0 RC2'),font=(font[0],17,'bold'),foreground='#c4bdff').pack(anchor='w')
    for title,text in [
        ('01    先试一次离线演示','体验暂停、续发和自动停止。演示不调用模型，也不修改项目。'),
        ('02    选择任务和检查频率','新任务先选项目目录，可点“工作流模板库”编排任务。继续旧任务请用“继续已有会话”，填写本机 Codex 会话 ID。预设都会重置为只读。'),
        ('03    选择监控方式','Ctrl+M 切换小窗，Ctrl+J 进入极简。网页端需要单独加载扩展并配对。窗口绑定只提供切换。')]:
        ttk.Label(frame,text=tr(title),font=(font[0],11,'bold')).pack(anchor='w',pady=(14,3))
        ttk.Label(frame,text=tr(text),foreground='#bbc6df',wraplength=410).pack(anchor='w')
    ttk.Label(frame,text=tr('Node.js  '+('已找到' if NODE else '未找到')+'     /     Codex CLI  '+('已找到' if CLI else '未找到')+'     ·     未检查登录'),foreground='#beb1ff').pack(anchor='w',pady=16)
    row=ttk.Frame(frame)
    row.pack(fill='x')
    def done(sim=False):
        prefs['intro10']=True
        save()
        win.destroy()
        if sim:start(True)
    win.protocol('WM_DELETE_WINDOW',done)
    ttk.Button(row,text=tr('直接进入'),command=done).pack(side='left')
    ttk.Button(row,text=tr('开始离线演示   →'),style='Go.TButton',command=lambda:done(True)).pack(side='right')


def plan_start():
    from tkinter import simpledialog
    minutes=simpledialog.askinteger(tr('一次性预约'),tr('多少分钟后启动新任务？（1–1440）\n预约使用当前任务和权限，启动时消耗模型额度。\n请保持程序运行。休眠后须手动恢复，退出会取消。'),initialvalue=15,minvalue=1,maxvalue=1440,parent=root)
    if minutes is not None:start(delay_minutes=minutes)

def start(sim=False,session=None,ticket=None,delay_minutes=0):
    global demo
    prompt=task.get('1.0','end').strip()
    directory=path.get()
    sid=None
    if session:sid,directory,prompt=session
    try:folder=BASE if sim else Path(directory).resolve()
    except (OSError,ValueError):messagebox.showerror(tr('项目目录'),tr('请检查目录路径。'));return False
    if any(j.active for j in jobs.values()) and demo!=sim:
        messagebox.showinfo(tr('运行模式'),tr('请先结束另一种模式的任务。'));return False
    if not sim:
        if not NODE or not CLI:messagebox.showerror(tr('环境'),tr('请安装 Node.js 和 Codex CLI，并确保都在 PATH 中。'));return False
        if not prompt or not directory.strip() or not folder.is_dir() or (profile.get()!=profiles[0] and not enabled.get() and not follow.get().strip()) or not limit.get().isdecimal() or len(limit.get())>2 or not 0<=int(limit.get())<=30:
            messagebox.showerror(tr('检查输入'),tr('请选择项目目录，填写任务和续发语，续发次数为 0–30。'));return False
        if enabled.get() and len(flow)>int(limit.get()):
            messagebox.showwarning(tr('续发上限不足'),tr('请提高续发次数上限或停用队列。'));return False
        if profile.get()==profiles[0] and (enabled.get() or ticket):
            messagebox.showinfo(tr('观察模式'),tr('仅发送单轮只读任务。请关闭队列或改用标准模式。'));return False
        if mode.get() not in ('read-only','workspace-write'):return False
        if sid and any(j.active and j.sid and j.sid.lower()==sid.lower() for j in jobs.values()):
            messagebox.showinfo(tr('会话占用'),tr('同一个会话只能运行一个任务。'));return False
        if any(j.active and (j.path==folder or j.path in folder.parents or folder in j.path.parents) and 'workspace-write' in (j.mode,mode.get()) for j in jobs.values()):
            messagebox.showinfo(tr('目录占用'),tr('项目目录重叠且有写入任务，请串行执行。'));return False
        if mode.get()=='workspace-write':
            stamp=emergency_id
            if not messagebox.askyesno(tr('确认本次托管范围'),tr('项目目录：')+str(folder)+tr(f'\n沙箱：workspace-write\n最多 {1+(len(flow) if enabled.get() else int(limit.get()))} 轮。\n允许 CLI 在工作区修改文件，不代为批准额外权限。停止不会撤销改动。是否启动？'),default='no',parent=root):return False
            handle_hotkeys()
            if stamp!=emergency_id:return False
    demo=sim
    if sim:
        job=Job(BASE,'离线演示 · 不调用模型','模拟继续',1,'demo')
        job.delay=5
        job.every=0
        job.words=[]
    else:
        start_at=time.time()+60*delay_minutes if delay_minutes else None
        Job(folder,prompt,follow.get().strip(),int(limit.get()),mode.get(),sid,ticket,start_at)
    return True

def close():
    running=[j for j in jobs.values() if j.active]
    if running and not messagebox.askyesno(tr('退出'),tr('停止所有运行中的任务并退出？已写入的文件不会回滚。')):return
    for j in running:j.stop()
    if not any(j.active for j in jobs.values()):
        if tray:tray.stop()
        if server:server.shutdown()
        root.destroy()

root=tk.Tk()
root.title('KeepGoing  2.0 RC2   /   Windows')
density=max(1,min(1.7,root.winfo_fpixels('1i')/96))
def px(n):return round(n*density)
def fit(width,height):
    return min(px(width),root.winfo_screenwidth()-26),min(px(height),root.winfo_screenheight()-86)
minimum=fit(980,636)
w0,h0=fit(1150,796)
root.geometry(f'{w0}x{h0}')
root.minsize(*minimum)
root.configure(bg='#0b0d15')
font=('Segoe UI',10) if EN else ('Microsoft YaHei UI',10)
root.option_add('*Font',font)
style=ttk.Style()
style.theme_use('clam')
ink='#f1f3ff'
muted='#a7b0ca'
panel='#151928'
base='#0b0d15'
field='#0e1220'
root.option_add('*Toplevel.background',panel)
root.option_add('*TCombobox*Listbox.background',field)
root.option_add('*TCombobox*Listbox.foreground',ink)
root.option_add('*TCombobox*Listbox.selectBackground','#4e52c8')
style.configure('.',background=panel,foreground=ink,font=font,troughcolor=field,selectbackground='#4e52c8',selectforeground=ink)
style.configure('Treeview',rowheight=px(30),background=panel,fieldbackground=panel,borderwidth=0,bordercolor=panel,lightcolor=panel,darkcolor=panel)
style.map('Treeview',background=[('selected','#2b376b')],foreground=[('selected','white')])
style.configure('Treeview.Heading',background='#1e2539',foreground='#bec7e3',padding=6,relief='flat',borderwidth=0)
style.map('Treeview.Heading',background=[('active','#2e3651')])
for kind in ['TEntry','TCombobox','TSpinbox']:
    style.configure(kind,padding=6,foreground=ink,insertcolor=ink,arrowcolor='#c2bcff',background='#292f47',fieldbackground=field,bordercolor='#333950',lightcolor=field,darkcolor=field)
    style.map(kind,fieldbackground=[('readonly',field)],foreground=[('readonly',ink)],background=[('active','#393963')],bordercolor=[('focus','#9081ff'),('active','#6962b4')])
style.map('TRadiobutton',background=[('active','#303654')])
for name,bg,hover,pressed,fg in [('TButton','#232c45','#334471','#191e31',ink),('Go.TButton','#515ce5','#6674ff','#3b43b6','white'),('End.TButton','#35202f','#59293d','#281a27','#ffa3b4')]:
    style.configure(name,background=bg,foreground=fg,padding=(9,6),borderwidth=0,relief='flat',anchor='center')
    style.map(name,background=[('disabled','#1d2233'),('pressed',pressed),('active',hover),('focus',hover)],foreground=[('disabled','#8189a4')],relief=[('pressed','sunken')])
style.configure('Horizontal.TProgressbar',troughcolor='#292f49',background='#9183ff',borderwidth=0,lightcolor='#9183ff',darkcolor='#9183ff',bordercolor=panel)
style.configure('Nav.TButton',background=panel,foreground='#ced7f9',padding=(10,6))
style.map('Nav.TButton',background=[('pressed','#303971'),('active','#263357')])
style.configure('Vertical.TScrollbar',background='#374268',troughcolor=panel,arrowcolor=muted,bordercolor=panel,lightcolor=panel,darkcolor=panel,arrowsize=10)
style.map('Vertical.TScrollbar',background=[('active','#6874b0')])
root.bind_class('TButton','<Enter>',lambda e:e.widget.configure(cursor='hand2' if not e.widget.instate(['disabled']) else 'arrow'),add='+')
import ctypes
from ctypes import wintypes as wt
appicons=[tk.PhotoImage(data=(BASE/'KeepGoing'/f'icon{n}.png').read_bytes(),format='png') for n in (16,32,48,64,128)]
root.iconphoto(True,*appicons)
# Windows can fall back to the Python or cached class icon when only iconphoto is used.
def native_icon(size):
    api=ctypes.windll.user32
    source=next(n for n in (16,32,48,64,128) if n>=min(size,128))
    data=(BASE/'KeepGoing'/f'icon{source}.png').read_bytes()
    create=api.CreateIconFromResourceEx
    create.restype=wt.HANDLE
    create.argtypes=[ctypes.c_char_p,wt.DWORD,wt.BOOL,wt.DWORD,ctypes.c_int,ctypes.c_int,wt.UINT]
    return create(data,len(data),True,0x30000,size,size,0)
native_icons=[native_icon(ctypes.windll.user32.GetSystemMetrics(i)) for i in (49,11)]
def title_dark(w):
    api=ctypes.windll.user32
    h=api.GetParent(w.winfo_id())
    if not h:return
    for kind,handle in enumerate(native_icons):
        if handle:api.SendMessageW(h,0x80,kind,ctypes.c_void_p(handle))
    try:ctypes.windll.dwmapi.DwmSetWindowAttribute(h,20,ctypes.byref(ctypes.c_int(1)),4)
    except OSError:pass
root.bind_all('<Map>',lambda e:title_dark(e.widget) if isinstance(e.widget,(tk.Tk,tk.Toplevel)) else None,add='+')
root.after_idle(lambda:title_dark(root))

stats=tk.StringVar()
path=tk.StringVar()
mode=tk.StringVar(value='read-only')
profiles=tuple(map(tr,('观察 · 单轮只读','标准 · 只读续发','托管 · 工作区写入')))
profile=tk.StringVar(value=profiles[1])
def sync_profile(*args):
    profile.set(profiles[2] if mode.get()=='workspace-write' else profiles[1])
mode.trace_add('write',sync_profile)
def select_profile(event=None):
    value=profile.get()
    mode.set('workspace-write' if value==profiles[2] else 'read-only')
    profile.set(value)
limit=tk.StringVar(value='3')
follow=tk.StringVar(value=tr('继续完成原任务中尚未完成的部分。'))
colors={'live':'#72a6ff','wait':'#b49aff','paused':'#ffc676','error':'#ff819c','done':'#60dbfa','idle':'#a5aec9'}
def tone(text,active=False,paused=False):
    if any(w in text for w in ('失败','异常','阻塞','审核','离线','确认','错误','额度不足','上下文超限','网络中断','执行超时','核对','不明确','未终止')):return 'error'
    if paused or '暂停' in text:return 'paused'
    if any(w in text for w in ('等待','预约','倒计时','秒后','限流','正在生成')):return 'wait'
    if active:return 'live'
    if any(w in text for w in ('完成','队列结束','结束标记','回复结束')):return 'done'
    return 'idle'
def logo(parent):
    image=appicons[1 if density<1.25 else 2]
    tk.Label(parent,image=image,bg=panel,bd=0).pack(side='left',padx=(0,6))
top=tk.Frame(root,bg=panel,padx=16,pady=10)
top.pack(fill='x')
logo(top)
tk.Label(top,text=tr('KeepGoing'),bg=panel,fg='white',font=('Segoe UI',15,'bold')).pack(side='left',padx=(0,12))
tk.Label(top,textvariable=stats,bg=panel,fg='#b3c8ff',font=(font[0],9)).pack(side='right')
sidebar=tk.Frame(root,bg=panel)
sidebar.pack(side='left',fill='y',padx=14,pady=14)
rail=tk.Canvas(sidebar,bg=panel,width=px(354 if EN else 336),height=1,highlightthickness=0)
rail.pack(side='left',fill='both',expand=True)
railbar=ttk.Scrollbar(sidebar,command=rail.yview)
rail.configure(yscrollcommand=railbar.set)
left=tk.Frame(rail,bg=panel,padx=16,pady=12)
slot=rail.create_window(0,0,window=left,anchor='nw')
def rail_layout(event=None):
    rail.itemconfigure(slot,width=max(rail.winfo_width(),left.winfo_reqwidth()))
    rail.configure(scrollregion=rail.bbox('all'))
    if left.winfo_reqheight()>rail.winfo_height():
        if not railbar.winfo_manager():railbar.pack(side='right',fill='y')
    else:
        rail.yview_moveto(0)
        railbar.pack_forget()
def rail_wheel(e):
    if str(e.widget).startswith(str(rail)) and railbar.winfo_manager() and e.widget!=task:
        rail.yview_scroll(-1 if e.delta>0 else 1,'units')
rail.bind('<Configure>',rail_layout)
left.bind('<Configure>',rail_layout)
root.bind_all('<MouseWheel>',rail_wheel,add='+')
tk.Label(left,text=tr('新任务'),bg=panel,fg=ink,font=(font[0],13,'bold')).pack(anchor='w',pady=(0,8))
tk.Frame(left,bg='#2a3350',height=1).pack(fill='x',pady=(0,8))
def label(s):tk.Label(left,text=tr(s),bg=panel,fg='#bcc5e3').pack(anchor='w',pady=(4,2))
preset=tk.StringVar(value=tr('自定义'))
detail=tk.StringVar()
presets_row=tk.Frame(left,bg=panel)
presets_row.pack(fill='x')
ttk.Label(presets_row,text=tr('执行预设')).pack(side='left')
selector=ttk.Combobox(presets_row,textvariable=preset,values=list(presets),state='readonly',width=16)
selector.pack(side='right')
selector.bind('<<ComboboxSelected>>',preset_changed)
tk.Label(left,textvariable=detail,fg='#bdb6ff',bg=panel).pack(anchor='w',pady=(3,0))
label('项目目录 · 可信 Git 仓库')
row=tk.Frame(left,bg=panel)
row.pack(fill='x')
ttk.Entry(row,textvariable=path,width=24).pack(side='left',expand=True,fill='both')
ttk.Button(row,text=tr('浏览'),width=-1,command=browse).pack(side='right')
taskbar=tk.Frame(left,bg=panel)
taskbar.pack(fill='x',pady=(8,4))
ttk.Label(taskbar,text=tr('任务目标')).pack(side='left')
ttk.Button(taskbar,text=tr('工作流模板库  ↗'),style='Nav.TButton',command=lambda:library()).pack(side='right')
task=tk.Text(left,width=32,height=4,wrap='char',relief='flat',bd=0,bg=field,fg=ink,insertbackground=ink,highlightthickness=1,highlightbackground='#333950',highlightcolor='#9081ff',padx=6,pady=6)
task.pack(fill='x')
label('续发语句')
ttk.Entry(left,textvariable=follow).pack(fill='x')
counter=ttk.Frame(left)
counter.pack(fill='x',pady=(6,0))
ttk.Label(counter,text=tr('最多续发次数  ·  0–30')).pack(side='left')
ttk.Spinbox(counter,textvariable=limit,width=5,from_=0,to=30).pack(side='right')
label('运行模式 · 额外权限需人工审核')
profile_box=ttk.Combobox(left,textvariable=profile,values=profiles,state='readonly')
profile_box.pack(fill='x')
profile_box.bind('<<ComboboxSelected>>',select_profile)
launchbar=ttk.Frame(left)
launchbar.pack(fill='x',pady=(10,5))
ttk.Button(launchbar,text=tr('启动任务  →  使用额度'),style='Go.TButton',command=start).pack(side='left',fill='x',expand=True)
ttk.Button(launchbar,text=tr('预约'),width=-1,command=plan_start).pack(side='right',padx=(5,0))
actions=tk.Frame(left,bg=panel)
actions.pack(fill='x')
ttk.Button(actions,text=tr('继续已有会话'),command=resume_dialog).pack(side='left',fill='x',expand=True)
ttk.Button(actions,text=tr('离线演示'),command=lambda:start(True)).pack(side='right',padx=(5,0))
right=tk.Frame(root,bg='#0b0d15')
right.pack(fill='both',expand=True,pady=14,padx=(0,14))
def heading(text):
    tk.Label(right,text=tr(text),font=(font[0],10,'bold'),bg=base,fg='#9cb5ff').pack(anchor='w',pady=(2,6))
retry_max=tk.IntVar(value=0)
retry_minutes=tk.IntVar(value=5)
def retry_options():
    from tkinter import simpledialog
    count=simpledialog.askinteger(tr('只读任务 · 临时限流'),tr('仅当 CLI 明确限流且未开始执行时重试。\n每个新任务最多重试几次？0 表示关闭。\n设置仅本次打开程序有效。'),parent=root,initialvalue=retry_max.get(),minvalue=0,maxvalue=3)
    if count is None:return
    if count:
        minutes=simpledialog.askinteger(tr('等待时间'),tr('首次等待分钟数（1–60），之后逐次翻倍。\n服务端要求更长时按较长时间等待，超过 8 小时停止。'),parent=root,initialvalue=retry_minutes.get(),minvalue=1,maxvalue=60)
        if minutes is None:return
        retry_minutes.set(minutes)
    retry_max.set(count)
    retry_button.config(text=tr(f'限流重试 · {count} 次 / {retry_minutes.get()} 分' if count else '限流重试 · 关'))
retry_bar=tk.Frame(right,bg=base)
retry_bar.pack(fill='x',pady=(0,7))
panic=ttk.Button(retry_bar,text=tr('紧急停止'),style='End.TButton',command=emergency)
panic.pack(side='right',padx=3)
tk.Label(retry_bar,text=tr('本地任务    /    CODEX'),font=(font[0],11,'bold'),bg=base,fg='#a1baff').pack(side='left')
retry_button=ttk.Button(retry_bar,text=tr('限流重试 · 关'),command=retry_options)
retry_button.pack(side='right')
localbox=tk.Frame(right,bg=panel)
table=ttk.Treeview(localbox,columns=('id','task','round','state'),show='headings',height=4,selectmode='browse')
for k,name,w in zip(table['columns'],['编号','任务','轮次 / 上限','状态'],[48,195,90,160]):
    table.heading(k,text=tr(name),anchor='w')
    table.column(k,width=px(w),stretch=k=='task')
def list_panel(tv):
    wrap=tv.master
    wrap.pack(fill='x')
    scroll=ttk.Scrollbar(wrap,command=tv.yview)
    scroll.pack(side='right',fill='y')
    tv.configure(yscrollcommand=scroll.set)
    tv.pack(in_=wrap,fill='x',expand=True)
    for key,col in colors.items():tv.tag_configure(key,foreground=col)
    return wrap
localbox=list_panel(table)
empty_local=tk.Label(localbox,text=tr('暂无本地任务    ·    从左侧新建，或试用离线演示'),bg=panel,fg=muted)
empty_local.place(relx=.49,rely=.60,anchor='center')
table.bind('<<TreeviewSelect>>',refresh)
bar=tk.Frame(right,bg='#0b0d15')
bar.pack(fill='x',pady=9)
toggle=ttk.Button(bar,width=-1,command=lambda:selected().pause(not selected().paused))
stop=ttk.Button(bar,text=tr('停止任务'),width=-1,style='End.TButton',command=lambda:askstop(selected()))
toggle.configure(style='Go.TButton')
for btn in [toggle,stop]:btn.pack(side='left',padx=2)
def copy_session():
    j=selected()
    if not j or not j.sid or j.mode=='demo':return
    root.clipboard_clear()
    root.clipboard_append(j.sid)
    copy_id.config(text=tr('已复制'))
    root.after(1400,lambda:copy_id.config(text=tr('复制会话 ID')))
copy_id=ttk.Button(bar,text=tr('复制会话 ID'),width=-1,command=copy_session)
copy_id.pack(side='left',padx=2)
for v,title in [(False,'全部恢复'),(True,'全部暂停')]:
    ttk.Button(bar,text=tr(title),width=-1,command=lambda value=v:both(value)).pack(side='right',padx=2)
webbar=tk.Frame(right,bg='#0b0d15')
webbar.pack(fill='x')
note=tk.Label(webbar,text=tr('网页续发    /    WEB'),bg=base,fg='#a1baff',font=(font[0],11,'bold'))
note.pack(side='left')
try:
    server=bridge.serve()
    ttk.Button(webbar,text=tr('复制配对码'),width=-1,command=copycode).pack(side='right')
except OSError:note.config(text=tr('本机端口被占用，网页联动不可用'))
def webstate(k):
    with bridge.lock:
        info=bridge.tabs.get(k)
        if not info or time.monotonic()-info[0]>=8:return 'offline'
        return 'pending' if k in bridge.commands else info[-1]
def webbuttons(*args):
    st=webstate(next(iter(web.selection()),''))
    for w in [wp,we]:w.config(state='normal' if st in ('paused','running') else 'disabled')
    wp.config(text=tr('恢复' if st=='paused' else '等待响应' if st=='pending' else '暂停'))
def sendweb(cmd):
    webcmd(cmd)
    webbuttons()
we=ttk.Button(webbar,text=tr('停止'),width=-1,style='End.TButton',command=lambda:sendweb('stop'))
wp=ttk.Button(webbar,width=-1,command=lambda:sendweb('resume' if wp['text']==tr('恢复') else 'pause'))
for w in (we,wp):w.pack(side='right',padx=3)
webbox=tk.Frame(right,bg=panel)
web=ttk.Treeview(webbox,columns=('tab','n','state'),show='headings',height=2,selectmode='browse')
for col,title,width in [('tab','网页对话',140),('n','已续发',66),('state','状态',230)]:
    web.heading(col,text=tr(title),anchor='w')
    web.column(col,width=width)
web.bind('<<TreeviewSelect>>',webbuttons)
webbox=list_panel(web)
webbox.pack_configure(pady=(6,3))
empty_web=tk.Label(webbox,text=tr('尚无连接    ·    在扩展中输入配对码'),bg=panel,fg=muted)
sync()
heading('本轮记录    /    OUTPUT')
logbox=tk.Frame(right,bg=field)
log=tk.Text(logbox,width=1,height=5,wrap='char',bg='#101523',fg='#d6daf1',padx=16,pady=14,relief='flat')
logbox.pack(fill='both',expand=True)
logscroll=ttk.Scrollbar(logbox,command=log.yview)
logscroll.pack(side='right',fill='y')
log.configure(yscrollcommand=logscroll.set,spacing1=2,spacing3=2)
log.pack(in_=logbox,fill='both',expand=True)
prefsfile=Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'KeepGoing'/'settings.json'
if '--selftest' in sys.argv:prefsfile=None
try:
    prefs=json.loads(prefsfile.read_text('utf8')) if prefsfile else {}
except (OSError,ValueError):prefs={}
templates=prefs.setdefault('templates',{})
history=prefs.setdefault('history',[])
notices=prefs.setdefault('notices',[])
try:options=activity.validate(prefs.get('options'))
except ValueError:options=activity.DEFAULTS.copy()
prefs['options']=options
activity_revision=0
last_notice=None
def changed():
    global activity_revision
    activity_revision+=1
def trim_activity():
    changed()
    del history[options['retain']:]
    del notices[options['retain']:]
def stamp():
    return time.strftime('%Y-%m-%d %H:%M:%S')
def notice(source,status):
    global last_notice
    now=time.time()
    if notices and notices[0] is last_notice and notices[0][1:3]==[source,status] and 0<=now-notices[0][3]<30:
        changed()
        notices[0][4]+=1
        notices[0][0]=stamp()
        notices[0][3]=now
        save()
        return False
    last_notice=[stamp(),source,status,now,1]
    notices.insert(0,last_notice)
    trim_activity()
    save()
    return True
def save():
    if not prefsfile:return True
    try:
        prefsfile.parent.mkdir(parents=True,exist_ok=True)
        import tempfile
        temp=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=prefsfile.parent,delete=False) as stream:
                temp=Path(stream.name)
                json.dump(prefs,stream,ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            temp.replace(prefsfile)
        finally:
            if temp is not None:temp.unlink(missing_ok=True)
        return True
    except OSError:
        stats.set(tr('本地设置未保存'))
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
    if not valid(k):return messagebox.showinfo(tr('窗口已关闭'),tr('请重新绑定窗口。'),parent=root)
    h=linked[k][0]
    if u32.IsIconic(h):u32.ShowWindow(h,9)
    if not u32.SetForegroundWindow(h):messagebox.showinfo(tr('系统未允许切换'),tr('请从任务栏切换到目标窗口。'),parent=root)
def bindings():
    win=tk.Toplevel(root)
    win.title(tr('窗口绑定 · 仅切换窗口'))
    win.transient(root)
    win.grab_set()
    f=ttk.Frame(win,padding=16)
    f.pack(fill='both',expand=True)
    ttk.Label(f,text=tr('选择已打开的 AI 窗口。仅本次运行有效，不读取对话或自动操作。')).pack(anchor='w',pady=6)
    view=ttk.Treeview(f,columns=('app','status'),show='headings',height=12,selectmode='browse')
    view.heading('app',text=tr('窗口标题'))
    view.heading('status',text=tr('状态'))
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
            view.insert('', 'end', iid=k, values=(v[2],tr('未绑定' if k not in linked else '已绑定' if valid(k) else '已关闭')))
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
        ttk.Button(row,text=tr(text),command=lambda a=cmd:act(a)).pack(side='left',padx=3)
    ttk.Button(row,text=tr('刷新'),command=scan).pack(side='right')
    scan()

categories=['依赖安装需要审核','文件变更需要审核','网络访问需要审核','外部发布需要审核','权限请求需要审核','遇到阻塞或需要确认','完成或达到上限','失败或重复回复','阶段检查']
alerts=prefs.setdefault('alerts',{})
def alert(job,state):
    if job.mode=='demo' or state=='已停止':return
    category=state if state in categories else ('失败或重复回复' if any(w in state for w in ('额度等待','系统已联网','网络检测','重复','失败','循环','相同','额度不足','临时限流','上下文超限','网络中断','执行超时')) else '遇到阻塞或需要确认' if '问题' in state or '请人工核对' in state else '完成或达到上限')
    fresh=notice('任务 #'+job.key,state)
    if fresh and alerts.get(category,True) and not activity.quiet(options):
        if options['sound']:root.bell()
        if tray and options['tray']:
            try:tray.notify(tr(f'任务 #{job.key} · {state}'),tr('KeepGoing'))
            except Exception:pass
def alert_options():
    win=tk.Toplevel(root)
    win.title(tr('提醒与数据设置'))
    win.transient(root)
    win.grab_set()
    f=ttk.Frame(win,padding=18)
    f.pack()
    ttk.Label(f,text=tr('桌面通知'),font=(font[0],13,'bold')).pack(anchor='w')
    ttk.Label(f,text=tr('未勾选的事件仍会在通知中心记录。'),foreground=muted).pack(anchor='w',pady=(3,8))
    values={}
    for name in categories:
        values[name]=tk.BooleanVar(value=alerts.get(name,True))
        tk.Checkbutton(f,text=tr(name),variable=values[name],bg=panel,fg=ink,selectcolor=field,activebackground=panel,activeforeground=ink).pack(anchor='w')
    row=ttk.Frame(f)
    row.pack(fill='x',pady=8)
    fields={}
    for key,text in [('sound','响铃'),('tray','托盘通知'),('quiet','免打扰')]:
        fields[key]=tk.BooleanVar(value=options[key])
        ttk.Checkbutton(row,text=tr(text),variable=fields[key]).pack(side='left',padx=3)
    times=ttk.Frame(f)
    times.pack(fill='x',pady=3)
    for key,label in [('start','从'),('end','至')]:
        fields[key]=tk.StringVar(value=options[key])
        ttk.Label(times,text=tr(label)).pack(side='left')
        ttk.Entry(times,width=7,textvariable=fields[key]).pack(side='left',padx=5)
    ttk.Label(times,text=tr('本机时间')).pack(side='left')
    ttk.Label(f,text=tr('急停反馈不静音。浏览器通知由扩展独立控制。'),foreground=muted).pack(anchor='w',pady=5)
    row=ttk.Frame(f)
    row.pack(fill='x')
    fields['retain']=tk.IntVar(value=options['retain'])
    ttk.Label(row,text=tr('历史和通知各保留')).pack(side='left')
    ttk.Combobox(row,textvariable=fields['retain'],width=5,state='readonly',values=[50,100,300]).pack(side='left',padx=6)
    ttk.Label(row,text=tr('条')).pack(side='left')
    def read_form():
        return dict(format='keepgoing-preferences/1',options=activity.validate({k:v.get() for k,v in fields.items()}),alerts={k:v.get() for k,v in values.items()})
    def backup():
        try:
            data=read_form()
            name=filedialog.asksaveasfilename(parent=win,initialfile='KeepGoing-preferences.json',defaultextension='.json')
            if name:Path(name).write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
        except (ValueError,OSError) as e:messagebox.showerror(tr('导出失败'),tr(str(e)),parent=win)
    def restore():
        name=filedialog.askopenfilename(parent=win,filetypes=[('提醒设置','*.json')])
        if not name:return
        try:
            if Path(name).stat().st_size>32768:raise ValueError
            data=json.loads(Path(name).read_text('utf-8-sig'))
            restored=activity.validate(data['options'])
            flags=data['alerts']
            if data['format']!='keepgoing-preferences/1' or set(flags)!=set(categories) or not all(type(flags[k]) is bool for k in categories):raise ValueError
        except (OSError,KeyError,ValueError,TypeError):
            return messagebox.showerror(tr('导入失败'),tr('请选择有效的 KeepGoing 提醒设置文件。'),parent=win)
        for k,v in fields.items():v.set(restored[k])
        for k,v in values.items():v.set(flags[k])
        win.title(tr('已载入设置 · 请核对后保存'))
    def done():
        try:data=read_form()
        except ValueError as e:return messagebox.showerror(tr('请检查设置'),tr(str(e)),parent=win)
        if max(len(history),len(notices))>data['options']['retain'] and not messagebox.askyesno(tr('缩短保留范围'),tr('超出保留数量的旧记录将删除。继续吗？'),parent=win):return
        old=(options.copy(),alerts.copy(),history[:],notices[:])
        alerts.update(data['alerts'])
        options.update(data['options'])
        trim_activity()
        if save():win.destroy()
        else:
            options.update(old[0]);alerts.clear();alerts.update(old[1])
            history[:],notices[:]=old[2:]
            messagebox.showerror(tr('保存失败'),tr('设置未更改，请检查本地目录。'),parent=win)
    row=ttk.Frame(f)
    row.pack(fill='x',pady=(10,0))
    for text,cmd in [('导入设置',restore),('导出设置',backup),('保存规则',done)]:
        ttk.Button(row,text=tr(text),command=cmd,width=-1,style='Go.TButton' if cmd==done else 'TButton').pack(side='left',padx=3)
def cycle(e):
    render()
    if targets:
        pick.current((pick.current()+(-1 if getattr(e,'delta',0)>0 else 1))%len(targets))
        render()
    return 'break'
def choose(e):
    render()
    menu=tk.Menu(root,tearoff=False,bg=panel,fg=ink,activebackground='#4e52c8',activeforeground='white')
    def select(k):
        if k in targets:
            pick.current(targets.index(k))
            render()
    for k,label in zip(targets,pick['values'] or ()):
        menu.add_command(label=tr(('● ' if current()==k else '   ')+label),command=lambda key=k:select(key))
    if targets:menu.add_separator()
    menu.add_command(label=tr('返回完整窗口'),command=full)
    try:menu.tk_popup(e.x_root,e.y_root)
    finally:menu.grab_release()
    return 'break'


def record(job,state):
    if job.mode=='demo':return
    start=job.started_at
    started=time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(start[0])) if start else '—'
    duration=max(0,int(job.ended-start[1])) if start else '—'
    history.insert(0,[stamp(),('观察 · 单轮只读','标准 · 只读续发','托管 · 工作区写入')[profiles.index(job.profile)],str(job.round),state,started,duration,job.retry_count-job.initial_retries])
    trim_activity()
    save()

def showhistory(inbox=False):
    win=tk.Toplevel(root)
    win.title(tr('KeepGoing  /  通知与历史'))
    frame=ttk.Frame(win,padding=16)
    frame.pack(fill='both',expand=True)
    title=tk.StringVar()
    ttk.Label(frame,textvariable=title,font=(font[0],11,'bold'),foreground='#b7c9ff').pack(anchor='w',pady=(0,12))
    tools=ttk.Frame(frame)
    tools.pack(fill='x',pady=(0,8))
    query=tk.StringVar()
    kind=tk.StringVar(value=tr('全部'))
    current=tk.BooleanVar(value=inbox)
    def toggle():
        current.set(not current.get());query.set('');kind.set(tr('全部'));draw()
    switcher=ttk.Button(tools,command=toggle)
    switcher.pack(side='left')
    ttk.Label(tools,text=tr('搜索')).pack(side='left',padx=(14,5))
    ttk.Entry(tools,textvariable=query,width=22).pack(side='left')
    select=ttk.Combobox(tools,values=list(map(tr,('全部',)+activity.KINDS)),textvariable=kind,width=10,state='readonly')
    select.pack(side='left',padx=5)
    box=ttk.Frame(frame)
    box.pack(fill='both',expand=True)
    tv=ttk.Treeview(box,show='headings',height=11,selectmode='browse')
    scroll=ttk.Scrollbar(box,command=tv.yview)
    scroll.pack(side='right',fill='y')
    tv.config(yscrollcommand=scroll.set)
    tv.pack(fill='both',expand=True)
    detail=tk.StringVar()
    ttk.Label(frame,textvariable=detail,wraplength=px(720),foreground=muted).pack(anchor='w',pady=10)
    visible=[]
    revision=-1
    def describe(*args):
        selected=tv.selection()
        if selected:
            row=visible[int(selected[0])]
            detail.set(tr(row[2] if current.get() else f'开始 {row[4]}   ·   重试排期 {row[6]} 次   ·   {row[3]}'))
    tv.bind('<<TreeviewSelect>>',describe)
    def draw(*args):
        nonlocal revision
        revision=activity_revision
        tv.delete(*tv.get_children())
        term=query.get().strip().casefold()
        if current.get():
            visible[:]=[[a,b,c,str(n)] for a,b,c,_,n in notices if term in (a+b+c).casefold()]
            columns=[('时间',161),('来源',100),('通知',402),('次数',60)]
            indices=(0,1,2,3)
            title.set(tr(f'通知中心    {len(visible)} 条'))
            switcher.config(text=tr('查看历史'))
            select.pack_forget()
            detail.set(tr('相邻的相同提醒在 30 秒内合并。免打扰期间仍会记录。'))
        else:
            filtered=activity.search(history,'',('全部',*activity.KINDS)[max(0,select.current())])
            visible[:]=[[tr(v) for v in row] for row in filtered if term in tr(' '.join(row)).casefold()]
            columns=[('结束时间',156),('模式',130),('轮次',50),('秒',50),('分类',85),('结果',252)]
            indices=(0,1,2,5,7,3)
            title.set(tr(activity.summary([row for row in filtered if term in tr(' '.join(row)).casefold()])))
            switcher.config(text=tr('查看通知'))
            select.pack(side='left',padx=5)
            detail.set(tr('选中记录查看详情。用时从启动算起，包含暂停，旧记录缺失的时长不计入总和。'))
        tv.configure(columns=list(range(len(columns))))
        for i,(label,width) in enumerate(columns):
            tv.heading(str(i),text=tr(label),anchor='w')
            tv.column(str(i),width=px(width))
        for i,row in enumerate(visible):tv.insert('', 'end',iid=str(i),values=[tr(row[n]) for n in indices])
        if current.get():export_button.pack_forget()
        else:
            export_button.pack(side='right')
            export_button.config(state='normal' if visible else 'disabled')
        clear_button.config(text=tr('清空全部通知' if current.get() else '清空全部历史'))
    def clear():
        rows=notices if current.get() else history
        if not rows or not messagebox.askyesno(tr('清空记录'),tr('删除这一类的全部记录，包括当前筛选未显示的记录？'),parent=win):return
        old=rows[:]
        rows.clear()
        changed()
        if not save():
            rows[:]=old
            messagebox.showerror(tr('删除失败'),tr('无法保存更改。'),parent=win)
        draw()
    def export():
        name=filedialog.asksaveasfilename(parent=win,initialfile='KeepGoing-history.csv',defaultextension='.csv')
        if name:
            try:activity.export(name,visible,tr);detail.set(tr(f'已导出 {len(visible)} 条记录。'))
            except OSError as e:messagebox.showerror(tr('导出失败'),tr(str(e)),parent=win)
    row=ttk.Frame(frame)
    row.pack(fill='x')
    clear_button=ttk.Button(row,command=clear,style='End.TButton')
    clear_button.pack(side='left')
    export_button=ttk.Button(row,text=tr('导出筛选结果'),command=export)
    export_button.pack(side='right')
    ttk.Button(row,text=tr('提醒设置'),command=alert_options).pack(side='left',padx=6)
    query.trace_add('write',draw)
    kind.trace_add('write',draw)
    def sync_rows():
        if revision!=activity_revision:
            picked=tv.selection()
            old=visible[int(picked[0])] if picked else None
            pos=tv.yview()[0]
            draw()
            if old in visible:tv.selection_set(str(visible.index(old)))
            if pos>0:tv.yview_moveto(pos)
        win.after(750,sync_rows)
    sync_rows()
    return win

def versions():
    win=tk.Toplevel(root)
    win.title(tr('版本与更新'))
    box=ttk.Frame(win,padding=20);box.pack()
    ttk.Label(box,text=tr('KeepGoing  '+activity.VERSION+'  候选版'),font=(font[0],14,'bold')).pack(anchor='w')
    label=tk.StringVar(value=tr('手动查询 GitHub 正式发布，不上传任务、不自动安装。'))
    ttk.Label(box,textvariable=label,wraplength=380).pack(anchor='w',pady=12)
    results=queue.SimpleQueue()
    def poll_result():
        if results.empty():win.after(200,poll_result);return
        label.set(tr(results.get()))
        button.config(state='normal')
    def check():
        label.set(tr('正在查询 GitHub…'))
        button.config(state='disabled')
        threading.Thread(target=lambda:results.put(activity.check_release()),daemon=True).start()
        win.after(200,poll_result)
    button=ttk.Button(box,text=tr('检查更新'),command=check,style='Go.TButton')
    button.pack(side='left')
    def copy_url():
        root.clipboard_clear();root.clipboard_append(activity.RELEASES)
        copy.config(text=tr('已复制'))
    copy=ttk.Button(box,text=tr('复制发布页链接'),command=copy_url)
    copy.pack(side='right')
    return win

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
    win.title(tr('Codex  /  条件与动作'))
    win.transient(parent)
    win.grab_set()
    f=ttk.Frame(win,padding=16)
    f.pack(fill='both',expand=True)
    ttk.Label(f,text=tr('回复规则    ·    仅应用于新启动的 Codex 任务'),font=(font[0],12,'bold')).pack(anchor='w')
    ttk.Label(f,text=tr('内置保护优先。多条命中时依次选择停止、暂停、回复。同类按列表顺序。')).pack(anchor='w',pady=6)
    tree=ttk.Treeview(f,columns=('match','term','action','reply'),show='headings',height=5,selectmode='browse')
    for k,title,w in zip(tree['columns'],['条件','触发词','动作','续发内容'],[108,165,80,248]):
        tree.heading(k,text=tr(title))
        tree.column(k,width=w)
    tree.pack(fill='x')
    data=[list(row) for row in prefs.get('responses',[])]
    row=ttk.Frame(f)
    row.pack(fill='x',pady=8)
    kind,word,act,reply=[tk.StringVar(value=tr(v)) for v in ['包含','','暂停','']]
    ttk.Combobox(row,values=list(map(tr,['包含','完全匹配','末行等于'])),textvariable=kind,state='readonly',width=9).pack(side='left')
    ttk.Entry(row,textvariable=word,width=18).pack(side='left',padx=4)
    ttk.Combobox(row,values=list(map(tr,['暂停','停止','回复'])),textvariable=act,state='readonly',width=6).pack(side='left')
    replybox=ttk.Entry(row,textvariable=reply,width=25)
    replybox.pack(side='left',padx=4,fill='x',expand=True)
    def raw(v):return next((k for k in ('暂停','停止','回复','包含','完全匹配','末行等于') if tr(k)==v),v)
    def sync_reply_field(*args):replybox.configure(state='normal' if act.get()==tr('回复') else 'disabled')
    act.trace_add('write',sync_reply_field)
    sync_reply_field()
    def redraw():
        tree.delete(*tree.get_children())
        for i,r in enumerate(data):tree.insert('', 'end',iid=str(i),values=(tr(r[0]),r[1],tr(r[2]),r[3]))
    def select(*args):
        if tree.selection():
            for var,v in zip([kind,word,act,reply],data[int(tree.selection()[0])]):var.set(tr(v) if var is act or var is kind else v)
    tree.bind('<<TreeviewSelect>>',select)
    def change(cmd):
        selected=tree.selection()
        if cmd!='新增' and not selected:return
        if cmd=='删除':data.pop(int(selected[0]))
        else:
            item=[raw(kind.get()),word.get().strip(),raw(act.get()),reply.get().strip() if act.get()==tr('回复') else '']
            if not item[1] or (item[2]=='回复' and not item[3]):return messagebox.showwarning(tr('规则不完整'),tr('请填写触发词及对应的回复内容。'),parent=win)
            if cmd=='新增':
                if len(data)>=12:return messagebox.showwarning(tr('数量上限'),tr('最多 12 条规则。'),parent=win)
                data.append(item)
            else:data[int(selected[0])]=item
        redraw()
    redraw()
    tools=ttk.Frame(f)
    tools.pack(fill='x')
    for cmd in ['新增','更新选中','删除']:
        ttk.Button(tools,text=tr(cmd),command=lambda c=cmd:change(c)).pack(side='left',padx=2)
    ttk.Label(f,text=tr('模拟回复 · 仅预览列表匹配，不发送消息')).pack(anchor='w',pady=(12,5))
    sample=tk.Text(f,height=3,width=60,bg=field,fg=ink,insertbackground=ink,relief='flat')
    sample.pack(fill='x')
    result=tk.StringVar()
    def test():
        hit=rule_match(sample.get('1.0','end'),data)
        result.set(tr(('  ·  '.join(filter(None,hit)))[:50] if hit else '未命中'))
    ttk.Label(f,textvariable=result,foreground='#bdb6ff',wraplength=500).pack(anchor='w')
    def close_rules():
        win.destroy()
        parent.grab_set()
    def commit():
        prefs['responses']=data
        save()
        close_rules()
    win.protocol('WM_DELETE_WINDOW',close_rules)
    ttk.Button(f,text=tr('测试列表'),command=test).pack(side='left')
    ttk.Button(f,text=tr('保存列表'),style='Go.TButton',command=commit).pack(side='right')


flow=[]
branch=tk.IntVar(value=-1)
enabled=tk.BooleanVar(value=False)
flow_label=tk.StringVar(value=tr('指令队列  ·  未启用'))
def flow_status():
    if flow and enabled.get() and branch.get()>=0:
        flow_label.set(tr(f'条件队列 · 修复 ≤ {branch.get()} 次'))
        return
    flow_label.set(tr(f'指令队列  ·  {len(flow)} 步  /  '+('已启用' if enabled.get() else '未启用') if flow else '指令队列  ·  新建'))
personal=prefs.setdefault('personal',[])
records=prefs.setdefault('checkpoints',{})
track_enabled=tk.BooleanVar(value=prefs.get('track',False))
def save_tracking():
    prefs['track']=track_enabled.get()
    save()
import uuid
def validate_pack(pack):
    def valid(s,size):return isinstance(s,str) and s.strip() and len(s)<=size and '\0' not in s
    if not isinstance(pack,dict) or pack.get('format')!='keepgoing/1' or not isinstance(pack.get('items'),list) or not 1<=len(pack['items'])<=30:raise ValueError(tr('仅接受 KeepGoing 模板 JSON，最多 30 个。'))
    result=[]
    for item in pack['items']:
        if not isinstance(item,dict) or not valid(item.get('name'),48) or not valid(item.get('initial'),6000):raise ValueError(tr('请填写模板名（48 字以内）和初始指令（6000 字以内）。'))
        rows=item.get('steps')
        if not isinstance(rows,list) or not 1<=len(rows)<=30:raise ValueError(tr('每个模板需要 1–30 条后续指令。'))
        if any(not isinstance(r,dict) or not valid(r.get('text'),2000) or type(r.get('gate'))!=bool for r in rows):raise ValueError(tr('请核对指令长度（1–2000 字）与检查点格式。'))
        result.append(dict(name=item['name'].strip(),initial=item['initial'].strip(),steps=[dict(text=r['text'].strip(),gate=r['gate']) for r in rows]))
    return result

def pack_items(items):return {'format':'keepgoing/1','items':items}
def rows_of(steps):return [dict(text=t,gate=g) for t,g in steps]
def checkpoint_label(it):
    if it.get('reset_at',0)>time.time():
        return '额度等待至 '+time.strftime('%m-%d %H:%M',time.localtime(it['reset_at']))
    if it['phase']=='waiting':
        until=it['until']
        return '限流至 '+time.strftime('%m-%d %H:%M:%S',time.localtime(until)) if until>time.time() else '等待已结束 · 请核对'
    if it['phase']=='ready':return '待发送'
    return (it.get('cause')+' · ' if it.get('cause') else '')+'结果未知'

def checkpoint(job,phase,cause=''):
    if not getattr(job,'track',False):return True
    if phase=='done':records.pop(job.ticket,None)
    else:
        records[job.ticket]=dict(budget=job.budget,attempts=job.retry_count,cause=cause,reset_at=job.reset_at,
            until=time.time()+max(0,job.retry_until-time.monotonic()) if phase=='waiting' else None,
            initial=job.prompt,steps=rows_of(job.steps),sid=job.sid,path=str(job.path),
            stamp=time.strftime('%Y-%m-%d %H:%M'),index=job.round if phase=='ready' else job.round-1,phase=phase)
    if save():return True
    job.log+=tr('断点保存失败，请勿依赖自动恢复。\n')
    return False

def restore_plan(item,index=0):
    prompts=[item['initial']]+[r['text'] for r in item['steps']]
    task.delete('1.0','end')
    task.insert('1.0',prompts[index])
    flow[:]=[(r['text'],r['gate']) for r in item['steps'][index:]]
    budget=workflow.remaining(item.get('budget'),index)
    branch.set(-1 if budget is None else budget)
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
    win.title(tr('我的工作流  /  KeepGoing'))
    win.transient(root)
    win.grab_set()
    f=ttk.Frame(win,padding=16)
    f.pack(fill='both',expand=True)
    tabs=ttk.Notebook(f)
    tabs.pack(fill='both',expand=True)
    custom=ttk.Frame(tabs,padding=12)
    recovery=ttk.Frame(tabs,padding=12)
    tabs.add(custom,text=tr(' 我的模板 '))
    tabs.add(recovery,text=tr(' 中断恢复 '))
    def listbox(parent):
        lb=tk.Listbox(parent,bg=field,fg=ink,selectbackground='#4e52c8',selectforeground=ink,exportselection=False,width=65,height=6,relief='flat')
        lb.pack(fill='x',pady=6)
        return lb
    def preview(parent):
        area=tk.Text(parent,wrap='char',height=8,width=64,relief='flat',bg=field,fg=ink,padx=8,pady=6)
        area.pack(fill='both',expand=True,pady=6)
        return area
    def display(area,item):
        text=tr('初始任务  ·  ')+item['initial'] if item else tr('暂无记录')
        if item:
            for n,row in enumerate(item['steps'],1):text+=f"\n\n{n:02}  "+tr('检查后发送' if row['gate'] else '自动')+'  ·  '+row['text']
        area.config(state='normal')
        area.delete('1.0','end');area.insert('1.0',text)
        area.config(state='disabled')
    ttk.Label(custom,text=tr('将主窗口的初始任务和已启用队列存为模板。导入后请核对所有指令。')).pack(anchor='w')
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
        if len(items)+len(personal)>30:raise ValueError(tr('个人模板库最多 30 个。'))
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
        if enabled.get() and branch.get()>=0:
            return messagebox.showinfo(tr('条件队列'),tr('通用模板不支持条件分支。请在指令队列中点「保存到本机」，避免丢失条件。'),parent=win)
        if not flow or not enabled.get():return messagebox.showinfo(tr('需要队列'),tr('请先在主窗口应用工作流模板或启用指令队列。'),parent=win)
        name=simpledialog.askstring(tr('另存模板'),tr('模板名称（指令将明文保存在本机）'),parent=win)
        if name is None:return
        try:add([dict(name=name,initial=task.get('1.0','end').strip(),steps=rows_of(flow))])
        except ValueError as ex:messagebox.showerror(tr('未保存'),tr(str(ex)),parent=win)
    def import_file():
        src=filedialog.askopenfilename(parent=win,filetypes=[('KeepGoing JSON','*.json')])
        if not src:return
        try:
            if Path(src).stat().st_size>8000000:raise ValueError(tr('文件超过 8 MB。'))
            add(validate_pack(json.loads(Path(src).read_text('utf-8-sig'))))
        except (ValueError,OSError,RecursionError) as ex:messagebox.showerror(tr('无法导入'),tr(str(ex)),parent=win)
    def export_file():
        if not personal:return messagebox.showinfo(tr('空模板库'),tr('请先保存模板。'),parent=win)
        dst=filedialog.asksaveasfilename(parent=win,initialfile='KeepGoing-templates.json',defaultextension='.json',filetypes=[('JSON','*.json')])
        if dst:
            try:Path(dst).write_text(json.dumps(pack_items(personal),ensure_ascii=False,indent=2),'utf8')
            except OSError as ex:messagebox.showerror(tr('无法导出'),tr(str(ex)),parent=win)
    def remove():
        if picked() and messagebox.askyesno(tr('删除模板'),picked()['name'],parent=win):
            personal.remove(picked());save();populate()
    def replace_ok():
        return not (task.get('1.0','end').strip() or flow) or messagebox.askyesno(tr('替换草稿'),tr('替换主窗口任务与队列并恢复只读？不会自动发送。'),parent=win)
    def apply():
        if picked() and replace_ok():
            restore_plan(picked())
            win.destroy()
    populate()
    tools=ttk.Frame(custom)
    tools.pack(fill='x')
    for text,fn in [('另存当前',capture),('导入',import_file),('导出全部',export_file),('删除',remove),('应用',apply)]:
        ttk.Button(tools,text=tr(text),width=-1,command=fn,style='Go.TButton' if fn==apply else 'TButton').pack(side='left',padx=2)
    ttk.Label(custom,text=tr('导出文件包含完整指令，不包含会话 ID、路径设置或恢复记录。'),foreground=muted).pack(anchor='w',pady=5)
    tk.Checkbutton(recovery,text=tr('为新队列保存断点（本机明文记录指令、目录和会话 ID）'),variable=track_enabled,command=save_tracking,bg=panel,fg=ink,selectcolor=field,activebackground=panel,activeforeground=ink).pack(anchor='w')
    tickets=[]
    saved=listbox(recovery)
    detailbox=preview(recovery)
    ttk.Label(recovery,text=tr('先核对原对话和项目，选择首个未完成的步骤。结果未知时不默认重发。'),foreground='#ffcb87').pack(anchor='w')
    resume_from=ttk.Combobox(recovery,state='readonly',width=58)
    resume_from.pack(fill='x',pady=6)
    def ticket():
        return tickets[saved.curselection()[0]] if saved.curselection() else None
    def show(*_):
        item=records.get(ticket())
        display(detailbox,item)
        resume_from.set('')
        if not item:return
        resume_from['values']=[tr('初始任务  ')+item['initial'][:28]]+[tr(f"第 {i} 步  ")+row['text'][:28] for i,row in enumerate(item['steps'],1)]
        if item.get('budget') is not None:
            ui_step='初始任务' if not item['index'] else '第 '+str(item['index'])+' 步'
            detailbox.config(state='normal')
            detailbox.insert('1.0',tr(f'条件队列 · 断点在{ui_step}，请核对是否已执行。\n'))
            detailbox.config(state='disabled')
        if item['phase']=='ready':resume_from.current(item['index'])
    def reload():
        tickets[:]=[k for k in reversed(records) if not any(getattr(j,'ticket',None)==k and j.active for j in jobs.values())]
        saved.delete(0,'end')
        for k in tickets:
            it=records[k]
            point=checkpoint_label(it)+' · '+('第 '+str(it['index'])+' 步' if it['index'] else '初始任务')
            saved.insert('end',it['stamp']+'  '+tr(point)+'  '+it['initial'][:18])
        if tickets:saved.selection_set(0)
        show()
    def forget():
        if ticket() and messagebox.askyesno(tr('删除断点'),tr('只移除本机断点，不删除项目或对话。'),parent=win):
            del records[ticket()];save();reload()
    def stage():
        item=records.get(ticket())
        i=resume_from.current()
        if item and item.get('reset_at',0)>time.time():
            return messagebox.showinfo(tr('仍在等待'),tr(checkpoint_label(item)+'，请到时再核对。'),parent=win)
        if item and item.get('phase')=='waiting' and item['until']>time.time():
            return messagebox.showinfo(tr('仍在等待'),tr(checkpoint_label(item)+'，请到时再核对。'),parent=win)
        if not item or i<0:return messagebox.showinfo(tr('先核对进度'),tr('请选择要继续的步骤。'),parent=win)
        if item.get('budget') is not None and i!=item['index']:
            return messagebox.showinfo(tr('条件队列'),tr('请从断点所在轮次继续，避免跳过检查或重复修复。若已执行，请核对原会话后另建任务。'),parent=win)
        if not replace_ok():return
        for job in jobs.values():
            if job.ticket==ticket():job.cancel_reminder()
        restore_plan(item,i)
        win.destroy()
        resume_dialog(item)
    saved.bind('<<ListboxSelect>>',show)
    reload()
    ttk.Button(recovery,text=tr('删除断点'),command=forget).pack(side='left')
    ttk.Button(recovery,text=tr('核对会话与指令  →'),command=stage,style='Go.TButton').pack(side='right')
    if recover:tabs.select(recovery)


def load_library():
    source=(BASE/'KeepGoing'/('workflows-en.js' if EN else 'workflows.js')).read_text('utf-8-sig')
    return json.loads(source.split('=',1)[1])

def library():
    try:catalog=load_library()
    except (OSError,ValueError,IndexError):
        return messagebox.showerror(tr('模板库不可用'),tr('请完整解压，保留 KeepGoing/workflows.js。'))
    win=tk.Toplevel(root)
    win.title(tr('工作流模板库  /  KeepGoing'))
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=18)
    frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=tr('工作流模板库'),font=(font[0],15,'bold')).pack(anchor='w')
    toolbar=ttk.Frame(frame)
    toolbar.pack(fill='x',pady=8)
    summary=tk.StringVar()
    ttk.Label(frame,textvariable=summary,foreground='#bdb6ff').pack(anchor='w')
    ttk.Label(frame,text=tr('任务目标')).pack(anchor='w',pady=(10,3))
    goal=tk.Text(frame,height=3,width=62,wrap='char',relief='flat',bg=field,fg=ink,insertbackground=ink,padx=8,pady=6)
    goal.pack(fill='x')
    existing=task.get('1.0','end').strip()
    if existing and not existing.startswith(tr('本次工作目标：')):goal.insert('1.0',existing)
    example=tk.StringVar()
    ttk.Label(frame,textvariable=example,foreground=muted).pack(anchor='w',pady=4)
    tabs=ttk.Notebook(frame)
    tabs.pack(fill='both',expand=True,pady=6)
    hint=tk.StringVar()
    ttk.Label(frame,textvariable=hint,wraplength=560,foreground='#ffcb87').pack(anchor='w',pady=4)
    ttk.Label(frame,text=tr('应用后仅填入初始任务和队列，重置为只读，保留停止词和回复规则。')).pack(anchor='w')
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
                    tk.Checkbutton(page,text=tr('发送此步骤前暂停，等待人工检查'),variable=flag,bg=panel,fg=ink,selectcolor=field,activebackground=panel,activeforeground=ink).pack(anchor='w',pady=4)
                else:ttk.Label(page,text=tr('启动时会把上方目标与本段指令合并。')).pack(anchor='w',pady=5)
                drafts[i].append((page,box,flag))
        for n,(page,box,flag) in enumerate(drafts[i]):
            tabs.add(page,text=tr(' 初始任务 ' if not n else f' 第 {n} 步 '+('· 检查 ' if flag.get() else '')))
            def update(*_,p=page,v=flag,k=n,j=i):
                if j==current[0]:tabs.tab(p,text=tr(f' 第 {k} 步 '+('· 检查 ' if v.get() else '')))
            if n and not flag.trace_info():flag.trace_add('write',update)
        summary.set(tr(item['desc']+f"   /   共 {len(drafts[i])} 轮"))
        example.set(tr('例如  '+item['example']))
        hint.set(tr('需要修改文件时，请在主窗口明确选择 workspace-write 再启动。' if item['write'] else '只读模板 · 可在各步骤中编辑指令和检查点。'))
    for i,item in enumerate(catalog):
        btn=ttk.Button(toolbar,text=tr(item['name']),width=-1,command=lambda j=i:show(j))
        btn.pack(side='left',expand=True,fill='x',padx=2)
        buttons.append(btn)
    def apply():
        target=goal.get('1.0','end').strip()
        rows=[(box.get('1.0','end').strip(),gate.get()) for _,box,gate in drafts[current[0]]]
        if not target or not all(t for t,_ in rows):
            return messagebox.showwarning(tr('内容不完整'),tr('请填写目标，检查各步指令是否为空。'),parent=win)
        if (existing or flow) and not messagebox.askyesno(tr('替换草稿'),tr('用此模板替换主窗口的任务和队列草稿？已启动的任务不受影响。'),parent=win):return
        prompt=tr('本次工作目标：')+target+'\n'+tr('分步执行，仅完成本轮要求。')+'\n'+rows[0][0]
        task.delete('1.0','end')
        task.insert('1.0',prompt)
        branch.set(-1)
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
    ttk.Button(bottom,text=tr('取消'),command=win.destroy).pack(side='left')
    ttk.Button(bottom,text=tr('应用到主窗口   →'),style='Go.TButton',command=apply).pack(side='right')
    show(0)
    goal.focus_set()


def edit_flow():
    win=tk.Toplevel(root)
    win.title(tr('指令队列  /  Codex'))
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=16)
    frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=tr('初始任务   →   检查结果   →   执行下一步'),font=(font[0],12,'bold'),foreground='#c7c0ff').pack(anchor='w')
    ttk.Label(frame,text=tr('初始任务来自主窗口或会话对话框。队列只填写后续步骤，最多 30 步。')).pack(anchor='w',pady=6)
    items=list(flow)
    conditional=tk.BooleanVar(value=branch.get()>=0)
    attempts=tk.StringVar(value=str(max(0,branch.get())) if conditional.get() else '2')
    def budget():
        if not conditional.get():return -1
        if attempts.get() not in [str(n) for n in range(0,6)]:return None
        n=int(attempts.get())
        return n if n<len(items) else None
    tree=ttk.Treeview(frame,columns=('n','text','check'),show='headings',height=5,selectmode='browse')
    for c,title,width in [('n','步骤',56),('text','续发指令',394),('check','发送前',105)]:
        tree.heading(c,text=tr(title))
        tree.column(c,width=width)
    tree.pack(fill='x')
    row=ttk.Frame(frame)
    row.pack(fill='x',pady=6)
    def index():
        return int(tree.selection()[0]) if tree.selection() else None
    def draw(i=None):
        tree.delete(*tree.get_children())
        for n,(msg,gate) in enumerate(items):
            tree.insert('', 'end',iid=str(n),values=((tr('修') if n<(budget() or 0) else '')+str(n+1),' '.join(msg.split())[:45],tr('人工检查' if gate else '自动')))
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
        ttk.Button(row,text=tr(name),command=lambda n=by:move(n),width=-1).pack(side='left',padx=2)
    def example():
        if items and not messagebox.askyesno(tr('替换草稿'),tr('用示例替换当前队列草稿？'),parent=win):return
        conditional.set(False)
        items[:]=[('根据上一轮的分析，列出风险并按优先级排序。',False),('根据风险清单提出修复方案，等待我审核，不修改文件。',True),('汇总前两步的结论，给出验收清单。',False)]
        items[:]=[(tr(t),g) for t,g in items]
        draw(0)
    def sample():
        if items and not messagebox.askyesno(tr('替换队列'),tr('载入两次修复和一次汇总？初始任务仍取自主窗口。'),parent=win):return
        conditional.set(True)
        attempts.set('2')
        items[:]=[('根据上轮失败依据实施最小修复，重新执行相同检查并报告实际结果。不要扩大修改范围。',True)]*2+[('汇总实际检查结果、改动、剩余风险和人工验收步骤。',False)]
        items[:]=[(tr(t),g) for t,g in items]
        draw(0)
    ttk.Button(row,text=tr('检查修复示例'),command=sample).pack(side='right',padx=3)
    ttk.Button(row,text=tr('载入示例'),command=example).pack(side='right')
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
        if not text:return messagebox.showwarning(tr('空步骤'),tr('请输入指令。'),parent=win)
        if new:
            if len(items)>=30:return messagebox.showwarning(tr('队列已满'),tr('最多 30 步。'),parent=win)
            items.append((text,gate.get()))
            draw(len(items)-1)
        elif index() is not None:
            i=index()
            items[i]=(text,gate.get())
            draw(i)
    controls=ttk.Frame(frame)
    controls.pack(fill='x',pady=6)
    tk.Checkbutton(controls,text=tr('发送这一步前暂停'),variable=gate,bg=panel,fg=ink,selectcolor=field,activebackground=panel,activeforeground=ink).pack(side='left')
    ttk.Button(controls,text=tr('更新选中'),command=lambda:change(False)).pack(side='right')
    ttk.Button(controls,text=tr('追加步骤'),command=lambda:change(True)).pack(side='right',padx=5)
    conditions=ttk.Frame(frame)
    conditions.pack(fill='x')
    ttk.Checkbutton(conditions,text=tr('按末行分支'),variable=conditional,command=lambda:draw(index())).pack(side='left')
    ttk.Label(conditions,text=tr('前')).pack(side='left')
    choices=ttk.Combobox(conditions,textvariable=attempts,values=list(range(6)),state='readonly',width=3)
    choices.pack(side='left',padx=4)
    choices.bind('<<ComboboxSelected>>',lambda _:draw(index()))
    ttk.Label(conditions,text=tr('步用于修复，其余为通过后的步骤')).pack(side='left')
    ttk.Label(frame,text=tr('【通过】跳过剩余修复；【未通过】执行下一次修复。标记不明或次数耗尽则停止。'),foreground='#c7c0ff').pack(anchor='w')
    def validate():
        if budget() is not None:return True
        messagebox.showwarning(tr('检查条件队列'),tr('修复次数需为 0–5，且至少保留一个通过后的步骤。'),parent=win)
        return False
    ttk.Label(frame,text=tr('仅对之后启动的任务生效。应用不会发送消息，保存到本机会明文记录指令。'),foreground=muted).pack(anchor='w',pady=4)
    line=ttk.Frame(frame)
    line.pack(side='left',fill='x',expand=True)
    def commit(on):
        if on and not validate():return
        if on and not items:return messagebox.showwarning(tr('缺少步骤'),tr('请先追加步骤。'),parent=win)
        if on and (not limit.get().isdecimal() or len(limit.get())>2 or int(limit.get())<len(items)):
            if not messagebox.askyesno(tr('续发上限不足'),tr(f'是否将主窗口的续发上限调至 {len(items)} 次？'),parent=win):return
            limit.set(str(len(items)))
        branch.set(budget() if budget() is not None else -1)
        flow[:]=items
        enabled.set(on)
        flow_status()
        win.destroy()
    def store():
        if not validate():return
        prefs['savedBudget']=budget()
        prefs['savedFlow']=list(items)
        save()
        saved.config(text=tr('已保存'))
    def load():
        n=prefs.get('savedBudget',-1)
        conditional.set(n>=0)
        attempts.set(str(n if n>=0 else 2))
        items[:]=[tuple(v) for v in prefs.get('savedFlow',[])]
        draw(0)
    saved=ttk.Button(line,text=tr('保存到本机'),command=store)
    saved.pack(side='left')
    ttk.Button(line,text=tr('读取本机'),command=load).pack(side='left',padx=4)
    ttk.Button(line,text=tr('停用队列'),command=lambda:commit(False)).pack(side='right')
    ttk.Button(line,text=tr('应用队列'),command=lambda:commit(True),style='Go.TButton').pack(side='right',padx=4)
    draw(0)
flow_status()


def rules():
    win=tk.Toplevel(root)
    win.title(tr('Codex · 规则与模板'))
    win.transient(root)
    win.grab_set()
    frame=ttk.Frame(win,padding=18)
    frame.pack()
    def title(t):ttk.Label(frame,text=tr(t)).pack(anchor='w',pady=(8,4))
    ttk.Button(frame,text=tr('回复规则   /   条件与动作   →'),style='Go.TButton',command=lambda:edit_responses(win)).pack(fill='x')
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
        ttk.Radiobutton(frame,text=tr(text),variable=access,value=key).pack(anchor='w')
    title('识别到授权请求即停止。规则仅影响新任务。')
    def apply(store=False):
        if not delay.get().isdecimal() or not 3<=int(delay.get())<=300 or not check.get().isdecimal() or not 0<=int(check.get())<=30:
            return messagebox.showwarning(tr('检查数字'),tr('请输入范围内的整数'),parent=win)
        n=name.get().strip()
        if store:
            if not n:return messagebox.showwarning(tr('模板'),tr('请填写名称'),parent=win)
            if n in templates and not messagebox.askyesno(tr('覆盖模板'),tr(n),parent=win):return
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
        if n in templates and messagebox.askyesno(tr('删除模板'),tr(n),parent=win):
            del templates[n]
            name.set('')
            name.config(values=list(templates))
            save()
    row=ttk.Frame(frame)
    row.pack(pady=10)
    for t,fn in [('加载',load),('删除',remove),('保存模板',lambda:apply(True)),('应用规则',apply)]:
        ttk.Button(row,text=tr(t),command=fn,width=-1).pack(side='left',padx=2)

tools16=tk.Frame(left,bg=panel)
tools16.pack(fill='x',pady=6,before=launchbar)
ttk.Button(tools16,textvariable=flow_label,command=edit_flow,width=-1).pack(side='left',fill='x',expand=True)
ttk.Button(tools16,text=tr('我的模板'),command=vault,width=-1).pack(side='right',padx=(4,0))
ttk.Button(bar,text=tr('恢复断点'),command=lambda:vault(True),width=-1).pack(side='left',padx=2)
seconds=tk.StringVar(value='5')
interval=tk.StringVar(value='0')
keywords=tk.StringVar()
for var in (follow,mode,limit,interval,seconds,keywords):var.trace_add("write",describe)
describe()
compact=False
pin=tk.BooleanVar(value=True)
import tkinter.font as tkfont
mini_font=tkfont.Font(font=font)
mini=tk.Frame(root,bg='#151928',padx=12,pady=9)
head=tk.Frame(mini,bg='#151928')
head.pack(fill='x')
logo(head)
tk.Label(head,text=tr('KeepGoing'),font=(font[0],12,'bold'),bg='#151928',fg='white').pack(side='left')
tk.Checkbutton(head,text=tr('置顶'),variable=pin,command=lambda:root.attributes('-topmost',pin.get()),bg='#151928',fg='#c3bdff',selectcolor='#151928',activebackground=panel,activeforeground='white',cursor='hand2').pack(side='right')
pick=ttk.Combobox(mini,state='readonly',width=26)
pick.pack(fill='x',pady=5)
info_row=tk.Frame(mini,bg=panel)
info_row.pack(fill='x')
clock_label=tk.Label(info_row,text=tr(''),bg=panel,fg=muted,font=('Consolas',10))
clock_label.pack(side='right')
line=tk.Label(info_row,text=tr(''),bg='#151928',fg='#c3bdff',anchor='w')
line.pack(side='left',fill='x',expand=True)
meter=tk.Canvas(mini,bg='#303650',height=4,width=1,highlightthickness=0)
meter.pack(fill='x',pady=(4,2),ipady=0)
style.configure('Horizontal.TProgressbar',thickness=4)
buttons=tk.Frame(mini,bg='#151928')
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
        webcmd('stop' if stop else ('resume' if pausebtn['text']==tr('恢复') else 'pause'))
    render()
def render():
    old=current()
    labels=[]
    targets.clear()
    for j in reversed(list(jobs.values())):
        targets.append(j.key)
        labels.append('#'+j.key+'  '+(tr(j.prompt) if j.mode=='demo' else j.prompt).replace('\n',' ')[:(35 if EN else 22)])
    for k in web.get_children():
        targets.append(k)
        labels.append(str(web.item(k,'values')[0]))
    for k,v in linked.items():
        targets.append(k)
        labels.append('窗口 · '+v[2][:24])
    if tuple(labels)!=tuple(pick['values']):pick.config(values=labels)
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
    kind=tone(state,active,paused)
    shade=colors[kind]
    clock_label.config(text=tr(''))
    if targets and k in jobs:
        j=jobs[k]
        elapsed=int((j.ended or time.monotonic())-j.created)
        clock_label.config(text=tr(f'{elapsed//3600:02}:{elapsed//60%60:02}:{elapsed%60:02}'))
        meter.create_rectangle(0,0,max(meter.winfo_width(),px(300))*j.round/(j.limit+1),4,fill=shade,outline='')
    available=max(px(160),mini.winfo_width()-px(40)-clock_label.winfo_reqwidth())
    text='●  '+tr(state)
    face=mini_font
    if face.measure(text)>available:
        while len(text)>2 and face.measure(text+'…')>available:text=text[:-1]
        text+='…'
    line.config(text=tr(text),fg=shade)
    pausebtn.config(text=tr('恢复' if paused else '暂停'))
    for b in (pausebtn,endbtn):b.config(state='normal' if active else 'disabled')
    if current() in linked:pausebtn.config(text=tr('切换'),state='normal' if valid(current()) else 'disabled')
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
        root.minsize(px(336),px(176))
        root.geometry(f'{px(356)}x{px(184)}')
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
        root.minsize(*minimum)
        fw,fh=map(int,fullsize.split('x'))
        x,y=location(root.winfo_x(),root.winfo_y(),fw,fh+px(40))
        root.geometry(f'{fullsize}+{x}+{y}')
        if wasmax:root.state('zoomed')
    compact=not compact
pausebtn=ttk.Button(buttons,text=tr('暂停'),command=control,width=-1,style='Go.TButton')
endbtn=ttk.Button(buttons,text=tr('停止'),style='End.TButton',command=lambda:control(True),width=-1)
for b in (pausebtn,endbtn,ttk.Button(buttons,text=tr('展开'),command=switch,width=-1)):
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
class MonitorInfo(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('monitor',wintypes.RECT),('work',wintypes.RECT),('flags',wintypes.DWORD)]
def area(x,y):
    api=ctypes.windll.user32
    api.MonitorFromRect.restype=wintypes.HANDLE
    api.GetMonitorInfoW.argtypes=[wintypes.HANDLE,ctypes.POINTER(MonitorInfo)]
    region=wintypes.RECT(x,y,x+1,y+1)
    handle=api.MonitorFromRect(ctypes.byref(region),2)
    info=MonitorInfo()
    info.size=ctypes.sizeof(info)
    if handle and api.GetMonitorInfoW(handle,ctypes.byref(info)):
        rect=info.work
        return rect.left,rect.top,rect.right,rect.bottom
    return 0,0,root.winfo_screenwidth(),root.winfo_screenheight()-48
def location(x,y,w,h):
    l,t,r,b=area(x+w//2,y+h//2)
    return max(l,min(x,r-w)),max(t,min(y,b-h))
def position(x,y):
    global anchor
    anchor=location(x,y,px(294),px(42))
    x,y=anchor
    if folded and rightdot:x+=px(252)
    root.geometry(f'{px(42 if folded else 294)}x{px(42)}+{x}+{y}')
def dock():
    global rightdot
    x,y=anchor
    l,t,r,b=area(x+px(147),y+px(21))
    horizontal=vertical=''
    if snap.get():
        if x-l<=px(22):x=l+px(5);horizontal='left'
        elif r-x-px(294)<=px(22):x=r-px(299);horizontal='right'
        if y-t<=px(22):y=t+px(5);vertical='top'
        elif b-y-px(42)<=px(22):y=b-px(47);vertical='bottom'
    rightdot=x+px(147)>(l+r)/2
    position(x,y)
    settings.update(x=anchor[0],y=anchor[1],side=horizontal,edge=vertical)
    save()
    paint()
def restore_position():
    global rightdot
    x=settings.get('x',root.winfo_x())
    y=settings.get('y',root.winfo_y())
    l,t,r,b=area(x+px(147),y+px(21))
    if settings.get('side')=='right':x=r-px(299)
    if settings.get('side')=='left':x=l+px(5)
    if settings.get('edge')=='bottom':y=b-px(47)
    if settings.get('edge')=='top':y=t+px(5)
    rightdot=x+px(147)>(l+r)/2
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
    win.title(tr('悬浮外观'))
    win.transient(root)
    win.grab_set()
    f=ttk.Frame(win,padding=20)
    f.pack()
    ttk.Label(f,text=tr('状态栏与圆点  /  不透明度 %')).pack(anchor='w')
    slider=tk.Scale(f,from_=45,to=100,orient='horizontal',length=280,variable=opacity,bg=panel,fg=ink,troughcolor=field,highlightthickness=0,activebackground='#9589ff',bd=0)
    slider.pack(fill='x')
    for text,var in [('拖动到屏幕边缘时吸附',snap),('运行中显示呼吸光效',pulse)]:
        tk.Checkbutton(f,text=tr(text),variable=var,bg=panel,fg=ink,activebackground=panel,activeforeground=ink,selectcolor=field).pack(anchor='w',pady=5)
    ttk.Label(f,text=tr('悬浮时滚动鼠标滚轮也可调节透明度'),foreground=muted).pack(pady=6)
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
    ttk.Button(row,text=tr('重置外观与位置'),command=reset).pack(side='left')
    ttk.Button(row,text=tr('完成'),style='Go.TButton',command=done).pack(side='right')
    win.protocol('WM_DELETE_WINDOW',done)
def drawglow():
    live=floating and pulse.get() and orbit.find_withtag('glow')
    if live:
        a=(1+math.sin(time.monotonic()*2.25))/2
        x=273 if rightdot and not folded else 21
        radius=12+4*a
        orbit.coords('glow',*((v*density) for v in (x-radius,21-radius,x+radius,21+radius)))
        orbit.itemconfigure('glow',fill='#%02x%02x%02x'%(int(51+44*a),int(48+30*a),int(85+86*a)))
    return live
def breathe():
    root.after(50 if drawglow() else 350,breathe)
breathe()

def paint():
    if not floating:return
    key=current()
    active=key not in linked and not pausebtn.instate(['disabled'])
    paused=pausebtn['text']==tr('恢复')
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
    kind=tone(title,active,paused)
    color=colors[kind]
    c=orbit
    c.delete('all')
    if not folded:
        c.create_line(21,21,273,21,width=px(40),capstyle='round',fill='#414f78')
        c.create_line(21,21,273,21,width=px(38),capstyle='round',fill='#10172a')
    dx=273 if rightdot and not folded else 21
    shift=36 if rightdot else 0
    for radius,fill in [(19,'#22263c'),(14,'#353352'),(9,color),(4,'#efeeff')]:
        c.create_oval(dx-radius,21-radius,dx+radius,21+radius,fill=fill,outline='',tags=('glow',) if pulse.get() and radius==14 and kind in ('live','wait') else ())
    if kind in ('error','paused','done'):
        c.delete(c.find_all()[-1])
        c.create_text(dx,21,text={'error':'!','paused':'Ⅱ','done':'✓'}[kind],fill='#101522',font=('Segoe UI',9,'bold'))
    if folded:
        c.scale('all',0,0,density,density)
        drawglow()
        return
    if key in jobs:
        title={'live':'运行中','paused':'已暂停','done':'已完成','error':'需检查','wait':'等待中'}.get(kind,title)
        if j.start_at is not None and j.active and not paused:title='已预约'
        if j.mode=='demo':number=tr('演示')+' '+number
        else:number='#'+key+' '+number
    c.create_text(11 if rightdot else 42,21,text=({'live':'Run','paused':'Paused','wait':'Wait','done':'Done','error':'Check'}.get(kind,tr(title)[:6]) if EN else title[:4]),anchor='w',font=(font[0],9,'bold'),fill=ink)
    c.create_text(152-shift,21,text=number,anchor='e',font=('Consolas',8),fill='#b0c9ff')
    for action,x in [('toggle',173),('stop',205),('fold',237),('expand',269)]:
        x-=shift
        enabled=active or (action=='toggle' and valid(key)) or action in ('fold','expand')
        fg=('#ff9bb2' if action=='stop' else '#d8d6ff') if enabled else '#555b75'
        c.create_oval(x-14,7,x+14,35,fill=('#77384e' if action=='stop' else '#485add') if drag and drag[4]==action and enabled else ('#573049' if action=='stop' else '#344579') if hover==action and enabled else '#1e2943',outline='')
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
    c.scale('all',0,0,density,density)
    drawglow()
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
    root.minsize(px(42),px(42))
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
    root.minsize(px(336),px(176))
    x,y=location(root.winfo_x(),root.winfo_y(),px(356),px(224))
    root.geometry(f'{px(356)}x{px(184)}+{x}+{y}')
    mini.pack(fill='both',expand=True)
    root.deiconify()
    root.update_idletasks()
    render()
def hit(e):
    if not folded and 6<=e.y/density<=36:
        for i,name in enumerate(('toggle','stop','fold','expand')):
            if abs(e.x/density+(36 if rightdot else 0)-173-32*i)<=14:return name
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
    paint()
def move(e):
    global anchor
    if drag and drag[4]=='move':
        x,y,a,b,_,_=drag
        anchor=(a+e.x_root-x,b+e.y_root-y)
        if not folded:
            root.geometry(f'{px(294)}x{px(42)}+{anchor[0]}+{anchor[1]}')
        else:position(*anchor)
def release(e):
    global drag,transient
    old=drag
    drag=None
    paint()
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
ttk.Button(head,text=tr('极简'),width=-1,command=floatmode).pack(side='right',padx=4)


def explain(widget,description):
    tip=None
    timer=None
    def clear(event=None):
        nonlocal timer,tip
        if timer:root.after_cancel(timer)
        if tip:tip.destroy()
        timer=tip=None
    def display():
        nonlocal timer,tip
        timer=None
        if not widget.winfo_ismapped():return
        tip=tk.Toplevel(root)
        tip.withdraw()
        tip.overrideredirect(True)
        tip.attributes('-topmost',True)
        text=description() if callable(description) else description
        tk.Label(tip,text=tr(text),wraplength=px(320),justify='left',font=(font[0],9),bg='#283354',fg=ink,padx=10,pady=6).pack()
        tip.update_idletasks()
        x,y=location(widget.winfo_rootx(),widget.winfo_rooty()+widget.winfo_height()+4,tip.winfo_reqwidth(),tip.winfo_reqheight())
        tip.geometry(f'+{x}+{y}')
        tip.deiconify()
    def enter_tip(event):
        nonlocal timer
        clear()
        timer=root.after(550,display)
    widget.bind('<Enter>',enter_tip,add='+')
    for sequence in ('<Leave>','<ButtonPress>','<Unmap>','<FocusOut>'):widget.bind(sequence,clear,add='+')
explain(panic,'立即取消本地续发与预约，尝试终止进程并通知配对网页。不会回滚文件。')
explain(retry_button,'仅在只读任务明确未执行且被限流时重试。默认关闭。')
explain(stop,'停止选中的任务。已写入的改动会保留。')
explain(profile_box,'观察只执行一轮；标准模式允许只读续发；托管模式会在启动前确认项目写入范围。')
explain(line,lambda: jobs[current()].state if current() in jobs else line['text'])
explain(clock_label,'任务从创建起的总时长，包含预约和暂停时间。')
def more_menu():
    menu=tk.Menu(root,tearoff=0,bg=panel,fg=ink,activebackground='#354886',activeforeground='white',bd=0)
    for title,fn in [('Language / 语言',switch_language),('绑定窗口',bindings),('提醒与数据',alert_options),('版本与更新',versions),('悬浮外观',appearance),('使用帮助',guide)]:
        menu.add_command(label=tr(title),command=fn)
    try:menu.tk_popup(more.winfo_rootx(),more.winfo_rooty()+more.winfo_height())
    finally:menu.grab_release()
for t,fn in [('中文' if EN else 'EN',switch_language),('规则与模板',rules),('通知',lambda:showhistory(True)),('历史',showhistory),('设置  ▾',more_menu),('小窗',switch),('极简',floatmode)]:
    nav=ttk.Button(top,text=t if fn==switch_language else tr(t),command=fn,width=-1,style='Go.TButton' if t=='小窗' else 'Nav.TButton')
    nav.pack(side='left',padx=2)
    if fn==switch_language:explain(nav,'中文 / English · Restart to apply')
    if fn==more_menu:more=nav
    if fn==switch:explain(nav,'Ctrl+M  切换完整窗口和小窗')
    if fn==floatmode:explain(nav,'Ctrl+J  切换悬浮状态栏，点击圆形按钮收起成圆点')
root.bind('<Control-m>',lambda e:switch())
mini_timer()

root.protocol('WM_DELETE_WINDOW',close)
refresh()
poll()
if __name__=='__main__':
    if '--selftest' not in sys.argv:threading.Thread(target=listen_hotkey,daemon=True).start()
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
    elif records:
        def offer_restore():
            if messagebox.askyesno(tr('中断恢复'),tr(f'发现 {len(records)} 条队列断点。现在核对进度吗？不会自动发送。'),parent=root):
                vault(True)
        root.after(250,offer_restore)
    elif not prefs.get('intro10'):root.after(200,guide)
    if lease:
        def check_restore():
            try:
                if lease.requested():
                    full()
                    root.deiconify()
                    window=root.grab_current() or root
                    window.lift()
                    window.focus_force()
            except (OSError,tk.TclError):
                pass
            root.after(500,check_restore)
        root.after(500,check_restore)
    root.mainloop()






