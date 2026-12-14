(async()=>{
const lang=(await chrome.storage.local.get('kgLanguage')).kgLanguage||chrome.i18n.getMessage('language')
const en=lang==='en'
const {tr,localize}=kgLocale(en)
const library=en?KG_LIBRARY_EN:KG_LIBRARY

const adapter=createChatAdapter(location,document)
if(!adapter)return
const {service,beta,chat,visible,stopSelector,busy,box,sendButton,userCount,latest}=adapter
const storageKey=beta?'prefs_'+service.name:'prefs'
const settingsKey=storageKey+(en?'_en':'')
let connection='尚未同步',initialUsers=0


const host=document.createElement('div')
host.style.cssText='all:initial;position:fixed;right:18px;bottom:90px;z-index:2147483646'
document.body.append(host)
const root=host.attachShadow({mode:'closed'})
root.innerHTML=`
<style>
#open::before,header b::before{content:"";display:inline-block;width:19px;height:19px;background:url("${chrome.runtime.getURL('icon32.png')}") center/contain no-repeat;vertical-align:middle;margin-right:5px}

*{box-sizing:border-box}section,button,input,textarea,select{font:14px/1.5 system-ui,"Microsoft YaHei";color:#f1f3ff}
section{width:min(322px,93vw);max-height:75vh;overflow:auto;padding:18px;background:#171b2b;border:1px solid #373e59;border-radius:20px;box-shadow:0 14px 54px #06061477}
header,footer,div{display:flex;gap:10px;align-items:center}header{justify-content:space-between;font-size:18px}
small,label{display:block;font-size:12px;color:#b3bdd9}label{margin-top:12px;flex:1}
textarea,input,select,button{width:100%;padding:8px;border:1px solid #363c54;border-radius:9px;background:#101422;margin-top:4px}
button{cursor:pointer;font-weight:600}button:disabled{opacity:.45;cursor:default}
#open,#start{background:#6554e7;color:white;border:none}#open{padding:10px 16px;box-shadow:0 3px 15px #100b4455;border-radius:24px}
#close{width:32px;margin:0;padding:3px}p{background:#28264e;padding:10px;border-radius:9px;margin:12px 0 6px}
footer{margin-top:14px}textarea{resize:vertical}
section{color-scheme:dark}button{transition:background .14s,transform .12s,filter .14s}
button:enabled:hover{filter:brightness(1.25);background:#353e5e}
button:enabled:active{transform:scale(.96);filter:brightness(.85)}
:focus-visible{outline:2px solid #a79aff;outline-offset:2px}
#stop{background:#382131;color:#ffacbe;border-color:#553349}
#open,#start{background:linear-gradient(115deg,#5044cd,#7659e9)}
#pause{background:#343c60}#state{color:#cfc9ff}footer{gap:8px}
details{background:#101422;border-radius:10px;margin-top:10px;padding:10px;color:#c1baff}summary{cursor:pointer}pre{font:12px/1.7 system-ui;white-space:pre-wrap;color:#d5d9ed}footer{position:sticky;bottom:0;background:#171b2b;padding:6px 0}
fieldset{min-width:0;border:1px solid #363c54;margin:8px 0;border-radius:9px;padding:7px}fieldset button{width:65px}#preview{overflow-wrap:anywhere}#rules{display:block}#rules select{min-width:0}
#steps{display:block}#steps strong{white-space:nowrap;font-size:12px}#steps button{width:auto;font-size:12px;padding:4px 6px}input[type=checkbox]{width:auto;accent-color:#9482ff}#flowTitle{font-weight:600}#steps fieldset[data-next]{border-color:#9e91ff}
#library{border:1px solid #6257ad;background:#1c1e37}#library summary{font-weight:bold;color:#d5cdff}#libraryDraft,.draftGroup{display:block}#initialPanel{display:block}#initialPanel[hidden]{display:none}#libraryStatus{color:#ffce96}#applyLibrary{background:#6452da}#library small{margin-top:6px}#initialPanel button{font-size:12px}
#myPreview,#recInfo{max-height:145px;overflow:auto;overflow-wrap:anywhere;white-space:pre-wrap}#myInfo{color:#ffcf97}#mine select,#recover select{max-width:100%}
</style>
<button id="open">KeepGoing</button>
<section hidden>
<header><b>KeepGoing</b><button id="close" aria-label="收起">−</button></header>
<small>${service.name} · 2.0 RC2 · ${beta?'实验适配，未在线验证':'仅当前对话'}</small>
<p id="state">未启动</p><small id="count">已续发 0 次</small>
<details id="mine"><summary>我的模板 · 导入与导出</summary>
<small>各网站共用个人模板。先填写初始指令并编排队列，再命名保存。文件含完整指令，请勿填写密钥。</small>
<button id="newInitial">编辑初始指令</button><input id="myName" maxlength="48" placeholder="模板名称"><button id="mySave">另存当前任务与队列</button>
<select aria-label="个人模板" id="myList"></select><pre id="myPreview"></pre>
<div><button id="myApply">载入草稿</button><button id="myDelete">删除</button></div>
<label>导入 JSON<input type="file" id="myFile" accept=".json,application/json"></label><button id="myExport">导出全部个人模板</button><small id="myInfo"></small></details>
<details id="recover"><summary>中断恢复 · 当前对话</summary>
<label><input type="checkbox" id="track"> 保存本次队列断点（本机明文）</label>
<small>只保存后续步骤及进度。新断点将替换本对话的旧记录。先核对原对话，再选首个未完成步骤。</small>
<small id="recInfo"></small><select id="fromStep" aria-label="恢复起点"></select><div><button id="restore">恢复为草稿</button><button id="forget">删除断点</button></div></details>
<details id="library"><summary>工作流模板库 · 7 个场景</summary>
<select id="libraryChoice" aria-label="工作流场景"></select><small id="description"></small>
<label>工作目标<textarea id="goal" rows="2" maxlength="1800"></textarea></label><small id="example"></small>
<div id="libraryDraft"></div><small id="libraryStatus"></small>
<button id="applyLibrary">应用到队列 · 不发送</button></details>
<div id="initialPanel" hidden><label>初始指令 · 由你手动发送<textarea rows="4" id="initial"></textarea></label>
<div><button id="fillFirst">填入空白聊天框</button><button id="clearFirst">移除初始指令</button></div></div>
<details id="diag"><summary>状态诊断</summary><pre id="report"></pre></details>
<details id="flow"><summary id="flowTitle">指令队列 · 新建</summary>
<label><input type="checkbox" id="useFlow"> 启用队列，替代续发语和回复动作</label>
<small>先手动发初始任务。每次收到回复后发下一步，最后一步收到回复即停。队列长度不能超过下方续发上限。</small>
<div id="steps"></div><button id="addStep">＋ 追加步骤</button>
<div><button id="saveSteps">保存到本机</button><button id="loadSteps">读取本机</button></div>
</details>
<details><summary>回复规则 · 条件与动作</summary>
<small>仅自动续发时生效。停止优先于暂停，暂停优先于回复。启动时保存。</small>
<div id="rules"></div><button id="addRule">＋ 添加规则</button>
<textarea id="sample" placeholder="粘贴模拟回复，仅在本页预览"></textarea><button id="testRule">测试规则</button><small id="preview"></small></details>
<label>执行预设<select id="preset"><option value="">自定义</option><option value="watch">单轮检查 · 仅提醒</option><option value="1">逐轮审核</option><option value="0">连续执行</option><option value="2">每两轮检查</option></select></label>
<label>运行方式<select id="mode"><option value="auto">自动续发</option><option value="watch">仅提醒一次</option></select></label>
<label>续发内容<textarea rows="3" id="msg" maxlength="2000">继续完成剩余任务。全部完成时，请在最后单独一行写【全部完成】。</textarea></label>
<div><label>最多续发（次）<input type="number" id="limit" min="1" max="30" value="3"></label>
<label>延迟（秒）<input type="number" id="delay" min="3" max="300" value="5"></label></div>
<label>每隔几轮暂停检查 · 0 关闭<input id="every" type="number" min="0" max="30" value="0"></label>
<label>结束标记 · 回复末行完全匹配时停止<input id="mark" value="【全部完成】" maxlength="100"></label>
<label>权限请求或弹窗<select id="review"><option value="alert">停止并通知</option><option value="silent">停止，仅面板提示</option></select></label>
<label>额外停止词 · 用 | 分隔<input id="terms" maxlength="256"></label>
<footer><button id="start">启动</button><button id="pause" disabled>暂停</button><button id="stop" disabled>停止</button></footer>
</section>`
localize(root)
if(en)root.getElementById("mark").value="[DONE]"
const ui=Object.fromEntries([...root.querySelectorAll('[id]')].map(e=>[e.id,e]))
const panel=root.querySelector('section')
function show(on){panel.hidden=!on;ui.open.hidden=on}
ui.open.onclick=()=>show(true)
ui.close.onclick=()=>show(false)
function stepList(){
 return [...ui.steps.children].map(row=>({text:row.querySelector('textarea').value.trim(),gate:row.querySelector('input').checked}))
}
function renumber(){
 const rows=[...ui.steps.children]
 rows.forEach((row,i)=>{
 row.querySelector('strong').textContent=tr('第 '+(i+1)+' 步')
 row.querySelector('.up').disabled=i===0
 row.querySelector('.down').disabled=i===rows.length-1
 })
 ui.flowTitle.textContent=tr('指令队列 · '+rows.length+' 步'+(ui.useFlow.checked?' · 已启用':''))
}
function addStep({text='',gate=false}={}){
 if(ui.steps.children.length>=30)return status('队列最多 30 步')
 const row=document.createElement('fieldset')
 row.innerHTML='<div><strong></strong><button class="up">上移</button><button class="down">下移</button><button class="del">删除</button></div><textarea rows="2" placeholder="本轮回复后发送的指令" maxlength="2000"></textarea><label><input type="checkbox"> 发送这一步前暂停</label>'
 localize(row)
 row.querySelector('textarea').value=text
 row.querySelector('input').checked=gate
 row.querySelector('.up').onclick=()=>{if(row.previousElementSibling)ui.steps.insertBefore(row,row.previousElementSibling);renumber()}
 row.querySelector('.down').onclick=()=>{if(row.nextElementSibling)ui.steps.insertBefore(row.nextElementSibling,row);renumber()}
 row.querySelector('.del').onclick=()=>{row.remove();renumber()}
 ui.steps.append(row)
 renumber()
}
ui.useFlow.onchange=()=>{
 if(ui.useFlow.checked){
 ui.mode.value='auto';ui.preset.value=''
 if(!ui.steps.children.length)addStep()
 }
 renumber()
}
ui.addStep.onclick=()=>addStep()
ui.saveSteps.onclick=async()=>{
 const steps=stepList()
 if(steps.some(step=>!step.text))return status('请补全队列空白步骤')
 await chrome.storage.local.set({[storageKey+'_flow']:steps})
 status('队列已保存到本机')
}
ui.loadSteps.onclick=async()=>{
 const key=storageKey+'_flow'
 const data=await chrome.storage.local.get(key)
 if(running||paused)return
 if(!data[key]?.length)return status('本机没有已保存的队列')
 if(ui.steps.children.length&&!confirm(tr('替换当前队列草稿？')))return
 ui.steps.replaceChildren()
 data[key].forEach(addStep)
 renumber()
}


const drafts=new Map()
function showLibrary(){
 const i=Number(ui.libraryChoice.value),item=library[i]
 ui.example.textContent=tr('例如：'+item.example)
 ui.description.textContent=tr(item.desc+' · 共 '+(item.steps.length+1)+' 轮')
 if(!drafts.has(i)){
  const group=document.createElement('div')
  group.className='draftGroup'
  for(const [index,[text,check]] of [[item.first,false],...item.steps].entries()){
    const row=document.createElement('fieldset')
    const label=document.createElement('label')
    label.textContent=tr(index?'第 '+index+' 步':'初始指令 · 自动附上目标')
    const area=document.createElement('textarea')
    area.rows=3
    area.maxLength=2000
    area.value=text
    label.append(area)
    row.append(label)
    if(index){
     const gate=document.createElement('label')
     const input=document.createElement('input')
     input.type='checkbox'
     input.checked=check
     gate.append(input,tr(' 发送此步骤前暂停'))
     row.append(gate)
    }
    group.append(row)
  }
  drafts.set(i,group)
 }
 ui.libraryDraft.replaceChildren(drafts.get(i))
 ui.libraryStatus.textContent=tr('可直接修改各步，切换模板会保留本页编辑。')
}
library.forEach((item,i)=>ui.libraryChoice.add(new Option(item.name,String(i))))
ui.libraryChoice.onchange=showLibrary
showLibrary()
let libraryApplied=false
const personalKey='KG_personal_v1'
const flowPack=items=>({format:'keepgoing/1',items})
function validatePack(data){
 const valid=(x,n)=>typeof x==='string'&&x.trim()&&Array.from(x).length<=n&&!x.includes('\0')
 if(data?.format!=='keepgoing/1'||!Array.isArray(data.items)||!data.items.length||data.items.length>30)throw Error('需要 1–30 个 KeepGoing 模板')
 return data.items.map(x=>{
  if(!valid(x?.name,48)||!valid(x.initial,6000)||!Array.isArray(x.steps)||!x.steps.length||x.steps.length>30)throw Error('检查模板名、初始任务和队列（1–30 步）')
  return {name:x.name.trim(),initial:x.initial.trim(),steps:x.steps.map(r=>{
   if(!valid(r?.text,2000)||typeof r.gate!=='boolean')throw Error('检查步骤和暂停点格式')
   return {text:r.text.trim(),gate:r.gate}
  })}
 })
}
let personal=[]
function showMy(){
 const x=personal[+ui.myList.value]
 ui.myPreview.textContent=x?[x.initial,...x.steps.map((r,i)=>(i+1)+(r.gate?tr(' · 检查  '):tr(' · 自动  '))+r.text)].join('\n\n'):tr('请先填写初始任务并编排队列。')
}
async function refreshMy(index=0){
 personal=(await chrome.storage.local.get(personalKey))[personalKey]||[]
 ui.myList.replaceChildren(...personal.map((x,i)=>new Option(x.name,String(i))))
 ui.myList.selectedIndex=personal.length?Math.min(index,personal.length-1):-1
 showMy()
}
async function addPersonal(data){
 const rows=validatePack(data)
 const items=(await chrome.storage.local.get(personalKey))[personalKey]||[]
 if(items.length+rows.length>30)throw Error('个人模板库最多 30 个')
 const index=items.length
 for(const row of rows){
  const base=Array.from(row.name).slice(0,42).join('')
  let n=1
  while(items.some(x=>x.name===row.name))row.name=base+' ('+(++n)+')'
  items.push(row)
 }
 await chrome.storage.local.set({[personalKey]:items})
 await refreshMy(index)
 ui.myInfo.textContent=tr('已保存 '+rows.length+' 个模板 · 未启动')
}
function stage(first,steps,key=''){
 if(running||paused)return
 if((ui.steps.children.length||ui.initial.value)&&!confirm(tr('替换插件内的初始指令及队列？网页聊天框不会改动。')))return
 restoredFrom=key
 ui.initial.value=first
 ui.initialPanel.hidden=false
 libraryApplied=true
 ui.steps.replaceChildren()
 steps.forEach(addStep)
 ui.useFlow.checked=!!steps.length
 ui.useFlow.onchange()
 ui.mode.value=steps.length?'auto':'watch'
 ui.preset.value=''
 ui.limit.value=String(Math.max(1,steps.length))
 ui.every.value='0';ui.delay.value='5'
 ui.mine.open=ui.recover.open=false
 status('已载入草稿 · 请核对后手动启动和发送')
 ui.initialPanel.scrollIntoView({block:'nearest'})
 return true
}
ui.myList.onchange=showMy
ui.mine.ontoggle=()=>{if(ui.mine.open)refreshMy()}
ui.newInitial.onclick=()=>{ui.initialPanel.hidden=false;ui.initial.focus()}
ui.mySave.onclick=async()=>{
 try{await addPersonal(flowPack([{name:ui.myName.value,initial:ui.initial.value,steps:stepList()}]))}
 catch(e){ui.myInfo.textContent=tr(e.message)}
}
ui.myApply.onclick=()=>{
 const x=personal[ui.myList.selectedIndex]
 if(x)stage(x.initial,x.steps)
}
ui.myDelete.onclick=async()=>{
 const x=personal[ui.myList.selectedIndex]
 if(!x||!confirm(tr('删除个人模板 ')+x.name+'?'))return
 const all=(await chrome.storage.local.get(personalKey))[personalKey]||[]
 await chrome.storage.local.set({[personalKey]:all.filter(v=>v.name!==x.name)})
 await refreshMy()
 ui.myInfo.textContent=tr('已删除')
}
ui.myFile.onchange=async()=>{
 const file=ui.myFile.files[0]
 ui.myFile.value=''
 if(!file)return
 try{
  if(file.size>8000000)throw Error('文件不能超过 8 MB')
  await addPersonal(JSON.parse((await file.text()).replace(/^\uFEFF/,'')))
 }catch(e){ui.myInfo.textContent=tr('导入失败 · '+(e instanceof SyntaxError?'JSON 无效':e.message))}
}
ui.myExport.onclick=()=>{
 if(!personal.length)return ui.myInfo.textContent=tr('暂无个人模板')
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(flowPack(personal),null,2)],{type:'application/json'}))
 a.download='KeepGoing-templates.json';a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),8000)
}
let restoredFrom='',progressKey='',point=null,loadedKey='',lastPoint='',saving=false
const progressForChat=()=>storageKey+'_progress_'+chat()
async function inspectPoint(){
 const key=progressForChat()
 const rec=(await chrome.storage.local.get(key))[key]
 if(key!==progressForChat())return
 point=rec;loadedKey=key
 ui.fromStep.replaceChildren(new Option(tr('请选择首个未完成步骤'),''))
 if(!point){ui.recInfo.textContent=tr('本对话暂无队列断点');return}
 ui.recInfo.textContent=tr((point.phase==='ready'?'待发送':'结果未知，请核对')+' · 第 '+(point.i+1)+' 步 · '+new Date(point.at).toLocaleString())
 point.steps.forEach((r,i)=>ui.fromStep.add(new Option((i+1)+' · '+r.text.slice(0,32),String(i))))
 ui.fromStep.value=point.phase==='ready'?String(point.i):''
}
function checkpoint(phase){
 if(!progressKey)return true
 const sig=phase+count
 if(saving)return false
 if(sig===lastPoint)return true
 saving=true
 const key=progressKey,run=revision
 const data={phase,i:count,steps:cfg.steps,at:Date.now()}
 chrome.storage.local.set({[key]:data}).then(()=>{
  if(revision===run)lastPoint=sig
 }).catch(()=>{if(run===revision)finish('断点保存失败，已停止')}).finally(()=>{saving=false})
 return false
}
ui.recover.ontoggle=()=>{if(ui.recover.open)inspectPoint()}
ui.fromStep.onchange=()=>{if(point&&ui.fromStep.value!=='')ui.recInfo.textContent=point.steps[+ui.fromStep.value].text}
ui.restore.onclick=()=>{
 if(!point||loadedKey!==progressForChat()||ui.fromStep.value==='')return ui.recInfo.textContent=tr('请核对原对话并选择首个未完成步骤')
 const i=+ui.fromStep.value
 if(!stage(point.steps[i].text,point.steps.slice(i+1),loadedKey))return
 if(restoredFrom===loadedKey){
 ui.track.checked=true
 const record={...point,i,phase:'unknown',at:Date.now()}
 chrome.storage.local.set({[loadedKey]:record}).catch(()=>status('断点更新失败，请核对原对话'))
 }
}
ui.forget.onclick=async()=>{
 if(loadedKey===progressForChat()&&confirm(tr('删除本对话的断点？'))){
 await chrome.storage.local.remove(loadedKey);await inspectPoint()
 }
}


ui.applyLibrary.onclick=()=>{
 if(running||paused)return
 const target=ui.goal.value.trim()
 const rows=[...ui.libraryDraft.querySelectorAll('fieldset')].map(el=>({text:el.querySelector('textarea').value.trim(),gate:!!el.querySelector('input')?.checked}))
 if(!target||rows.some(r=>!r.text))return ui.libraryStatus.textContent=tr('请填写工作目标和各步指令。')
 if((ui.steps.children.length||ui.initial.value)&&!confirm(tr('替换当前队列和模板初始指令？聊天框内容不会更改。')))return
 restoredFrom=''
 ui.initial.value=tr('本次工作目标：')+target+tr('\n分步执行，仅完成本轮要求。\n')+rows.shift().text
 ui.initialPanel.hidden=false
 ui.steps.replaceChildren()
 rows.forEach(addStep)
 ui.useFlow.checked=true
 ui.useFlow.onchange()
 ui.limit.value=String(rows.length)
 ui.every.value='0'
 ui.delay.value='5'
 libraryApplied=true
 ui.library.open=false
 ui.flow.open=false
 ui.initialPanel.scrollIntoView({block:'nearest'})
 status('模板已应用 · 请核对初始指令和队列')
}
ui.fillFirst.onclick=()=>{
 const b=box(),text=ui.initial.value.trim()
 if(restoredFrom&&restoredFrom!==progressForChat())return status('断点属于其他对话，请返回原对话')
 if(!text||!chat()||!b||busy()||read(b)||hasAttachment(b))return status('未填入 · 请检查对话、生成状态、草稿或附件')
 b.focus()
 if(document.activeElement!==b||read(b)||hasAttachment(b))return status('未能定位空白输入框')
 inserting=true
 try{document.execCommand('insertText',false,text)}finally{inserting=false}
 status(read(b)===text?'已填入 · 点击启动后再手动发送':'请核对聊天框，必要时手动复制初始指令')
}
ui.clearFirst.onclick=()=>{
 ui.initial.value=''
 ui.initialPanel.hidden=true
 restoredFrom=''
 libraryApplied=false
 status('已移除初始指令 · 已编排的队列仍保留')
}


function rulesList(){
 return [...ui.rules.children].map(row=>[...row.querySelectorAll('select,input')].map(x=>x.value.trim()))
}
function addRule([kind='包含',word='',action='暂停',reply='']=[]){
 if(ui.rules.children.length>=12)return status('最多 12 条回复规则')
 const row=document.createElement('fieldset')
 row.innerHTML='<div><select aria-label="匹配条件"><option>包含</option><option>完全匹配</option><option>末行等于</option></select><button title="移除规则" type="button">移除</button></div><input placeholder="触发词" maxlength="160"><select aria-label="执行动作"><option>暂停</option><option>停止</option><option>回复</option></select><input placeholder="自定义续发内容" maxlength="2000">'
 localize(row)
 const [k,w,a,r]=row.querySelectorAll('select,input')
 k.value=kind;w.value=word;a.value=action;r.value=reply
 a.onchange=()=>{r.hidden=a.value!=='回复'}
 a.onchange()
 row.querySelector('button').onclick=()=>row.remove()
 ui.rules.append(row)
}
ui.addRule.onclick=()=>addRule()
function matchRule(t,rules){
 const text=t.trim().toLowerCase()
 const matches=rules.filter(([kind,word])=>{
 const v=word.toLowerCase()
 return kind==='包含'?text.includes(v):kind==='完全匹配'?text===v:text.split('\n').at(-1).trim()===v
 })
 return ['停止','暂停','回复'].map(a=>matches.find(r=>r[2]===a)).find(Boolean)
}
ui.testRule.onclick=()=>{
 const rules=rulesList()
 if(!ui.sample.value.trim())return ui.preview.textContent=tr('请填写一段模拟回复')
 if(rules.some(([,w,a,r])=>!w||(a==='回复'&&!r)))return ui.preview.textContent=tr('请补全规则')
 const result=matchRule(ui.sample.value,rules)
 const why=stopReason(ui.sample.value,ui.mark.value,null)
 ui.preview.textContent=why?tr('内置停止条件 · '+why):result?tr(result[2])+(result[2]==='回复'?' · '+result[3]:''):tr('未命中回复规则')
}


const fields=['mode','msg','limit','delay','mark','review','terms','every']
let armed=false,confirming=null
let checked='',gateReply=null
ui.preset.onchange=()=>{
 const p=ui.preset.value
 if(!p)return
 ui.mode.value=p==='watch'?'watch':'auto'
 ui.every.value=p==='watch'?'0':p
 ui.delay.value=p==='2'?'8':'5'
 ui.limit.value=p==='2'?'8':'5'
}
for(const k of ['mode','every','delay','limit'])ui[k].onchange=()=>{ui.preset.value=''}
let recent=[],historyLog=[]
if(beta)ui.mode.value='watch'
let lastReply
let revision=0,syncKey,sessionURL,pending=false
let running=false,paused=false,count=0,cfg,url,previous,seenBusy,deadline,candidate='',due,writing=null
chrome.storage.local.get(settingsKey).then(data=>{
 const prefs=data[settingsKey]
 if(!cfg&&!ui.rules.children.length)for(const row of prefs?.rules||[])addRule(row)
 if(prefs&&!cfg&&!root.activeElement) for(const k of fields)ui[k].value=prefs[k]??ui[k].value
})
let rawState='未启动'
function status(s){
 rawState=s
 if(ui.state.textContent!==tr(s)&&!/^\d+ 秒后/.test(s)){
 historyLog.unshift(new Date().toLocaleTimeString()+'  '+s)
 historyLog.length=Math.min(5,historyLog.length)
 }
 ui.state.textContent=tr(s)
 ui.open.textContent=tr(running?'» '+s.slice(0,26):paused?'Ⅱ 已暂停':'KeepGoing')
 ui.count.textContent=tr(cfg?.steps?.length?'队列 · 已点击发送 '+count+' / '+cfg.steps.length+' 步':'已点击续发 '+count+' 次')
 for(const k of ['newInitial','myApply','mySave','restore','forget','track','useFlow','addStep','saveSteps','loadSteps','fillFirst','clearFirst','applyLibrary','initial'])ui[k].disabled=running||paused
 for(const [i,el] of [...ui.steps.children].entries()){
 el.disabled=running||paused
 el.toggleAttribute('data-next',!!cfg?.steps?.length&&(running||paused)&&i===count)
 }
 ui.start.textContent=tr(paused?'恢复':'启动')
 ui.addRule.disabled=running||paused
 for(const el of ui.rules.querySelectorAll("fieldset"))el.disabled=running||paused
 ui.preset.disabled=running||paused
 ui.start.disabled=running
 ui.pause.disabled=!running
 ui.stop.disabled=!running&&!paused
 for(const k of fields)ui[k].disabled=running||paused
}
let owner=null
function releaseOwner(){
 const old=owner
 owner=null
 old?.release?.()
}
function claimOwner(){
 const request={ready:false}
 owner=request
 if(!navigator.locks?.request)return finish('浏览器无法锁定对话，请使用仅提醒模式',false)
 navigator.locks.request('keepgoing-auto:'+chat(),{ifAvailable:true},lock=>{
   if(owner!==request)return
   if(!lock)return finish('其他标签页已在此对话自动续发，请先停止原任务',false)
   if(url!==location.href)return finish('对话已切换，已停止',false)
   return new Promise(resolve=>{
     request.release=resolve
     request.ready=true
     if(running)status(armed?'已就绪 · 请发送第一条任务':'等待本轮回复')
   })
 }).catch(()=>{if(owner===request)finish('无法锁定对话，已停止',false)})
}
function finish(s,notify=true){
 releaseOwner()
 if(restoredFrom&&url===location.href&&(s==='检测到回复结束'||s==='队列结束 · 末步已回复'||s==='检测到结束标记'||s.includes('表示任务已完成'))){chrome.storage.local.remove(restoredFrom);restoredFrom=''}
 if(progressKey&&(s==='队列结束 · 末步已回复'||s==='检测到结束标记'||s.includes('表示任务已完成')))chrome.storage.local.remove(progressKey)
 progressKey=''
 running=paused=false;armed=false;confirming=null;writing=null;status(s);show(true)
 if(notify&&!(cfg?.review==='silent'&&/审核|弹窗/.test(s)))chrome.runtime.sendMessage(tr(s)).catch(()=>{})
}
ui.stop.onclick=()=>finish('已停止',false)
ui.pause.onclick=()=>{
 if(writing)return finish('已停止，请检查草稿',false)
 running=false;paused=true;candidate='';status('已暂停')
}
const q=s=>document.querySelector(s)
const read=e=>(e.value??e.innerText??'').trim()
const hasAttachment=b=>!!(b?.closest('form,fieldset,input-area-v2')||document).querySelector('[data-testid*="attachment"],[data-testid*="file-preview"],[data-testid*="remove-file"],button[aria-label="Remove file"],button[aria-label="移除文件"]')
function inspect(){
 const b=box(),e=latest(),button=sendButton()
 const rows=[
 '对话地址  ·  '+(chat()?'已识别':'请打开已有对话'),
 '当前回复  ·  '+(busy()?'正在生成':e?.dataset.messageId?'已识别':'未识别或正在等待'),
 '输入框  ·  '+(!b?'未找到或存在多个':hasAttachment(b)?'发现附件':read(b)?'已有草稿':'空白'),
 '发送按钮  ·  '+(!button?'未显示或存在多个':button.disabled||button.getAttribute('aria-disabled')==='true'?'不可用':'可见'),
 '桌面连接  ·  '+connection
 ]
 const state=rawState
 let hint='输入框为空时，发送按钮可能暂时隐藏。'
 if(!chat())hint='先进入具体聊天，再点启动。'
 else if(/额度不足|临时限流|上下文超限/.test(state))hint='已停止，不自动重试。核对原对话与平台提示；若开启了队列断点，请检查中断恢复。'
 else if(/审核|阻塞|问题|弹窗/.test(state))hint='请在原对话处理请求，再手动启动。'
 else if(/草稿|附件|未确认/.test(state))hint='先核对最后一条消息与草稿，避免重复发送。'
 else if(paused)hint='点恢复后继续。停止会结束本次监控。'
 else if(!b)hint='关闭多余编辑器或刷新页面。若仍未识别，请勿开启自动续发。'
 else if(running&&armed)hint='等待你发送第一条任务，不处理旧回复。'
 else if(running&&busy())hint='生成结束后再检查回复是否稳定。'
 ui.report.textContent=tr(rows.join('\n')+'\n\n'+hint+'\n\n最近状态\n'+(historyLog.join('\n')||'尚未启动'))
}
ui.diag.ontoggle=()=>{if(ui.diag.open)inspect()}
setInterval(()=>{if(ui.diag.open&&!panel.hidden)inspect()},1000)


ui.start.onclick=()=>{
 if(running)return
 if(!chat())return status('请先打开已有对话，再启动')
 if(paused&&url!==location.href)return finish('对话已切换')
 if(paused&&gateReply){
 const e=latest()
 if(busy()||e?.dataset.messageId!==gateReply.id||e?.innerText.trim()!==gateReply.text)return finish('检查期间对话已变化，队列已停止')
 gateReply=null
 }
 if(!paused){
 if(restoredFrom&&restoredFrom!==progressForChat())return status('断点属于其他对话，请返回原对话')
 if(libraryApplied&&(ui.useFlow.checked||restoredFrom)&&(busy()||!latest()))return status('请先等待当前对话空闲，再启动模板')
 if(libraryApplied&&(ui.useFlow.checked||restoredFrom)&&box()&&read(box())&&read(box())!==ui.initial.value.trim())return status('草稿与初始指令不同，请先核对，未启动')
 if(ui.mode.value==='auto'&&(!ui.every.value||!ui.every.checkValidity()))return status('检查间隔应为 0–30 的整数')
 const p=Object.fromEntries(fields.map(k=>[k,(ui[k].value||"").trim()]))
 if(p.mode==='auto'&&((!ui.useFlow.checked&&!p.msg)||!p.mark||!ui.limit.checkValidity()||!ui.delay.checkValidity()||!+p.limit||!+p.delay))return status('请检查指令、标记和数字范围')
 const queueSteps=ui.useFlow.checked?stepList():[]
 if(ui.useFlow.checked&&p.mode!=='auto')return status('队列需要自动续发模式，请先切换或停用队列')
 if(ui.useFlow.checked&&(!queueSteps.length||queueSteps.some(step=>!step.text)))return status('请添加步骤并补全指令')
 if(queueSteps.length>+p.limit)return status('队列超过续发上限，请调整下方次数')
 p.rules=rulesList()
 if(p.rules.some(([,w,a,r])=>!w||(a==='回复'&&!r)))return status('请补全回复规则，或移除空白行')
 initialUsers=userCount()
 if(beta&&p.mode==='auto'&&(!box()||!initialUsers))return status('页面结构未识别，请查看状态诊断')
 if(saving)return status('正在写入上一任务的断点，请稍后启动')
 progressKey=ui.track.checked&&queueSteps.length?progressForChat():''
 lastPoint=''
 checked='';gateReply=null;revision++
 cfg={...p,steps:queueSteps};chrome.storage.local.set({[settingsKey]:p})
 recent=[];lastReply=null;count=0;url=location.href;previous=latest()?.dataset.messageId;seenBusy=busy()||(!previous&&initialUsers>0)
 armed=!seenBusy&&!!previous
 confirming=null
 }
 resetMonitor()
 paused=false;running=true;deadline=Date.now()+1800000;candidate=''
 if(cfg.mode==='auto'&&!owner){
   status('正在核对标签页')
   return claimOwner()
 }
 status(armed?'已就绪 · 请发送第一条任务':'等待本轮回复')
}
document.addEventListener('beforeinput',e=>{
 if(!running||!e.isTrusted||inserting||!box()?.contains(e.target))return
 if(armed&&!busy()&&latest()?.dataset.messageId===previous)return
 finish('检测到手动输入，已停止',false)
},true)
document.addEventListener('click',e=>{
 if(!running||!e.isTrusted)return
 if(e.target.closest?.(stopSelector))finish('你已中止生成，续发已停止',false)
},true)
let inserting=false
let manualResume=false
let heartbeat=0,lastChange=0,snapshot='',warned=false,hintKey=''
function resetMonitor(){
 manualResume=false
 heartbeat=lastChange=Date.now();snapshot='';warned=false
}
function interruptMonitor(){
 if(!running)return
 if(writing||confirming)return finish('监控中断 · 请核对草稿和发送结果')
 manualResume=true
 ui.pause.onclick()
 status('监控中断 · 核对对话后手动恢复')
 show(true)
}
window.addEventListener('offline',interruptMonitor)
window.addEventListener('pagehide',()=>{interruptMonitor();if(owner)finish('离开页面，已释放对话',false)})
document.addEventListener('freeze',interruptMonitor)
async function recoveryHint(){
 const key=chat()&&progressForChat()
 if(!key){hintKey='';return}
 if(key===hintKey||running||paused||saving)return
 hintKey=key
 const rec=(await chrome.storage.local.get(key))[key]
 if(rec&&key===progressForChat()&&!running&&!paused&&!cfg){
   status('本对话有队列断点 · 请打开中断恢复核对')
   ui.open.textContent=tr('有中断任务')
 }
}
function tick(){
 if(!running&&!paused)return
 if(location.href!==url)return finish('对话已切换，已停止',false)
 if(paused||cfg?.mode==='auto'&&!owner?.ready)return
 const now=Date.now()
 if(now-heartbeat>=60000||now<heartbeat||navigator.onLine===false)return interruptMonitor()
 heartbeat=now
 if(now>deadline)return finish('等待超时，请检查对话')
 const notice=visible('[role="alert"],[role="dialog"],[role="status"],[data-testid*="error"],[data-testid*="limit"],.toast,.ds-toast').map(el=>limitReason(el.innerText,true)).find(Boolean)
 if(notice)return finish(notice)
 if(q('[role="dialog"][aria-modal="true"],dialog[open],main [role="alert"]'))return finish('发现弹窗或警告，请检查')
 const e=latest(),id=e?.dataset.messageId,t=e?.innerText.trim(),b=box()
 const signature=JSON.stringify([id,t,busy()])
 if(armed||snapshot!==signature){snapshot=signature;lastChange=now;warned=false}
 else if(!warned&&now-lastChange>=300000){
   warned=true
   chrome.runtime.sendMessage(tr('5 分钟未检测到回复变化，请检查对话')).catch(()=>{})
 }
 if(userCount()<initialUsers||userCount()>initialUsers+1)return finish("对话轮次异常，请核对消息")
 if(t&&!busy()&&(writing||confirming||seenBusy||id!==previous)&&limitReason(t))return finish(limitReason(t))
 if(armed&&(busy()||id!==previous))armed=false
 if(confirming){
 if(busy()||id!==previous){confirming=null}
 else if(now>=confirming){return finish('未确认发送成功，请检查对话和草稿')}
 else return
 }
 if(writing){
 if(userCount()!==writing.users||hasAttachment(b)||b!==writing.box||busy()||id!==writing.id||t!==writing.text||read(b)!==writing.msg)return finish('页面发生变化，请检查草稿')
 const send=sendButton()
 if(!send||send.disabled||send.getAttribute('aria-disabled')==='true'||!send.getClientRects().length){
 if(now>writing.until)finish('发送按钮不可用，请检查草稿')
 return
 }
 if(send.matches(stopSelector)||send.type==='reset'||send.closest('[aria-disabled="true"]'))return finish('发送按钮状态异常，请检查草稿')
 if(!checkpoint("unknown"))return
 recent.push(t.replace(/\s+/g,' ').toLowerCase())
 if(recent.length>6)recent.shift()
 lastReply=t;previous=id;seenBusy=false;candidate='';writing=null;count++;deadline=now+1800000
 initialUsers=userCount();confirming=now+15000;status('已点击发送 · 等待响应');send.click();return
 }
 if(busy()){candidate='';status(warned?'5 分钟无变化 · 仍在监控':'正在生成');return}
 if(!e&&!armed){candidate='';status('等待 AI 回复');return}
 if(beta&&userCount()<=initialUsers&&!seenBusy){candidate='';return}
 if(!id||!t||(!seenBusy&&id===previous)){candidate='';return}
 if(candidate!==id+'|'+t){candidate=id+'|'+t;due=now+2000}
 if(now<due)return status('确认回复已稳定')
 const exhausted=limitReason(t)
 if(exhausted)return finish(exhausted)
 if(cfg.mode==='watch')return finish('检测到回复结束')
 const reason=stopReason(t,cfg.mark,lastReply)
 if(reason)return finish(reason)
 if(cfg.terms.split('|').some(w=>w.trim()&&t.toLowerCase().includes(w.trim().toLowerCase())))return finish('命中自定义停止词')
 if(recent.includes(t.replace(/\s+/g,' ').toLowerCase()))return finish('检测到循环回复，已停止')
 if(cfg.steps.length&&count>=cfg.steps.length)return finish('队列结束 · 末步已回复')
 if(count>=+cfg.limit)return finish('已达到续发上限，末轮已回复')
 const match=matchRule(t,cfg.rules)
 if(match?.[2]==='停止')return finish('命中停止规则')
 const step=cfg.steps[count]
 if(step&&!checkpoint('ready'))return
 const msg=step?step.text:match?.[2]==='回复'?match[3]:cfg.msg
 if((step?.gate||match?.[2]==='暂停'||(+cfg.every&&((count+1)%+cfg.every===0)))&&checked!==id){
 checked=id
 if(step)gateReply={id,text:t}
 ui.pause.onclick()
 status(step?.gate?'已暂停 · 待发第 '+(count+1)+' 步 · '+step.text.slice(0,36):match?.[2]==='暂停'?'命中暂停规则 · 恢复后继续':'阶段检查 · 恢复后继续')
 show(true)
 chrome.runtime.sendMessage(tr('阶段检查 · 已暂停续发')).catch(()=>{})
 return
 }
 if(!b||b.disabled||b.readOnly||b.getAttribute("aria-disabled")==="true"||read(b)||hasAttachment(b))return finish('请检查输入框或附件')
 const wait=Math.ceil((due+cfg.delay*1000-now)/1000)
 if(wait>0)return status(wait+(step?' 秒后发第 '+(count+1)+' 步':match?.[2]==='回复'?' 秒后按规则回复':' 秒后续发'))
 writing={box:b,id,text:t,msg,users:userCount(),until:now+5000}
 status('准备发送')
 b.focus()
 if(root.activeElement||document.activeElement!==b)return finish('无法定位输入框')
 inserting=true
 try{document.execCommand('insertText',false,msg)}finally{inserting=false}
}
setInterval(async()=>{
 recoveryHint().catch(()=>{})
 if(ui.recover.open&&loadedKey!==progressForChat())inspectPoint()
 if(pending||!chat())return
 if(sessionURL!==location.href){sessionURL=location.href;syncKey=crypto.randomUUID()}
 const key=syncKey,run=revision
 pending=true
 try{
 const r=await chrome.runtime.sendMessage({type:'sync',key,run,label:service.name+' '+chat().slice(0,6),state:rawState,count,mode:running?'running':paused?'paused':'idle'})
 connection=r?.connected?'已连接':'未连接 · 可独立使用'
 if(run!==revision||key!==syncKey||location.href!==sessionURL||url!==location.href)return
 if(r?.cmd==='pause'&&running)ui.pause.onclick()
 if(r?.cmd==='resume'&&paused&&!manualResume)ui.start.onclick()
 if(r?.cmd==='stop'&&(paused||running))ui.stop.onclick()
 }catch{connection='同步失败，请重新配对'}finally{pending=false}
},2000)
setInterval(()=>{try{tick()}catch{finish('页面识别异常，请检查对话')}},500)
})()


