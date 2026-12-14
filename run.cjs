const {spawn}=require('node:child_process')
const {createInterface}=require('node:readline')
const reason=require('./KeepGoing/policy.js')
const english=process.argv[2]==='--en'
const mark=english?'[DONE]':'【全部完成】'
const labels=english?require('./en.json'):{}
const local=s=>english?s.split(' · ').map(t=>labels[t]||t).join(' · '):s
function turn(prompt,id,mode){
 return new Promise((resolve,reject)=>{
 const args=['exec','--sandbox',mode,...(id?['resume']:[]),'--json',...(id?[id]:[]),'-']
 const p=spawn(process.env.KEEPGOING_CLI || (process.platform==='win32'?'codex.exe':'codex'),args,{stdio:['pipe','pipe','pipe'],timeout:1800000})
 const offline=s=>/\b(?:ENETUNREACH|ECONNRESET|EHOSTUNREACH|ENOTFOUND|EAI_AGAIN|ETIMEDOUT)\b|network is unreachable|网络连接已断开/i.test(s)
 let disconnected=false,resetAt=0
 let eligible=mode==='read-only',rejected=false,retryAfter=0
 let ambiguous=false
 let thread,answer='',done=false,failed=false,issue='',stderr=''
 p.stderr?.on('data',chunk=>{stderr=(stderr+chunk.toString()).slice(-16000)})
 p.on('error',reject)
 p.stdin.on('error',()=>{failed=true;eligible=false})
 createInterface({input:p.stdout}).on('line',line=>{
 try{
 const e=JSON.parse(line)
 if(e.type==='thread.started'&&thread){ambiguous=true;eligible=false}
 else if(e.type==='thread.started'&&!thread)thread=e.thread_id
 else if(e.type==='turn.failed'&&!rejected){
   const err=e.error||{}
   rejected=err.code==='rate_limit_exceeded'||err.status===429
   retryAfter=err.retry_after??0
   if(!rejected||!Number.isSafeInteger(retryAfter)||retryAfter<0)eligible=false
 }else eligible=false
 if(e.type==='item.completed'&&e.item?.type==='agent_message')answer=e.item.text
 if(e.type==='turn.completed')done=true
 if(['error','turn.failed'].includes(e.type)||e.type==='item.completed'&&e.item?.type==='error'){
   failed=true
   const t=e.error?.reset_at
   const seconds=e.error?.retry_after
   const now=Math.floor(Date.now()/1000)
   const deadline=Number.isSafeInteger(t)?t:Number.isSafeInteger(seconds)?now+seconds:0
   if(deadline>now&&deadline<=now+31*86400)resetAt=Math.max(resetAt,deadline)
   disconnected ||= offline(JSON.stringify(e))
   issue=reason.limitReason(JSON.stringify(e),true)||issue
 }
 }catch{failed=true;eligible=false}
 })
 p.on('close',code=>{
 if(ambiguous||id&&thread&&thread!==id)return reject(Error('会话标识冲突，已停止，请核对原会话'))
 const failure=code!==0||failed||!done||!answer
 const interrupted=p.killed?'执行超时 · 请核对原会话和项目':failure&&(issue||reason.limitReason(stderr,true)||reason.limitReason(answer)||((disconnected||offline(stderr))?'网络中断 · 请检查连接并核对进度':''))
 if(interrupted){
   const safeId=/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(thread)&&(!id||thread===id)?thread:id||null
   const rateOnly=interrupted.startsWith('临时限流')&&!/额度不足|上下文超限/.test(reason.limitReason(stderr,true))
   const retryable=eligible&&!disconnected&&rejected&&rateOnly&&code!==null&&!!safeId&&thread===safeId&&!stderr.trim()
   return resolve({id:safeId,answer:'',interrupted,resetAt:interrupted.startsWith('额度不足')?resetAt:0,retryable,retryAfter:retryable?retryAfter:0})
 }
 if(failure||!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(thread)||(id&&thread!==id))
 return reject(Error('未确认本轮成功或会话不匹配，已停止'+(stderr?'\n'+stderr.slice(-1200):'')))
 resolve({id:thread,answer})
 })
 p.stdin.end(prompt)
 })
}
async function run(task,limit=3,mode='read-only',next=local('继续完成原任务中尚未完成的部分。')){
 if(!task?.trim()||!Number.isInteger(+limit)||limit<0||limit>30||!['read-only','workspace-write'].includes(mode)||!next.trim())
 throw Error(english?'Usage: node run.cjs --en "task" 3 read-only "follow-up"':'用法：node run.cjs "任务" 3 read-only "续发语句"')
 let id,last
 for(let i=0;i<=+limit;i++){
 console.log(english?'Turn '+(i+1)+' · '+mode:'第 '+(i+1)+' 轮 · '+mode)
 const result=await turn((i?next:task)+(english?'\nPut [DONE] alone on the last line when complete. End with [REVIEW] for approvals or [BLOCKED] if unable to proceed.':'\n若已完成所有要求，末行单独写【全部完成】。若需要授权或人工决定，末行写【待确认】。若无法推进，末行写【阻塞】。'),id,mode)
 if(result.interrupted)throw Error(result.interrupted)
 id=result.id
 console.log(id,result.answer)
 const stop=reason(result.answer,mark,last)
 if(stop||i===+limit){console.log('\x07'+local(stop||'已达到续发上限'));return}
 last=result.answer.trim()
 console.log(local('5 秒后继续，按 Ctrl+C 取消'))
 await new Promise(r=>setTimeout(r,5000))
 }
}
if(process.argv[2]==='--desktop-turn') desktop().catch(e=>{console.error(e.message);process.exitCode=1}); else run(...process.argv.slice(english?3:2)).catch(e=>{console.error(local(e.message));process.exitCode=1})

async function desktop(){
 let data=''
 process.stdin.setEncoding('utf8')
 for await(const part of process.stdin)data+=part
 const {prompt,id,mode,last,remaining,language}=JSON.parse(data)
 if(id!=null&&!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(id))throw Error('无效会话 ID')
 if(!['workspace-write','read-only'].includes(mode))throw Error('invalid sandbox')
 const instruction=remaining>0?'\n这是多步任务的一部分。只完成当前步骤，汇报本步结果，等待下一条指令，不要输出全局完成标记。':'\n若已完成所有要求，末行单独写【全部完成】。'
 const en=language==='en'
 const suffix=en?(remaining>0?'\nComplete only this step and wait for the next instruction. Do not use a global completion marker.':'\nWhen all requirements are met, put [DONE] alone on the last line.')+' If approval is needed, end with [REVIEW]. If blocked, end with [BLOCKED].':instruction+'若需要授权或人工决定，末行写【待确认】。若无法推进，末行写【阻塞】。'
 const result=await turn(prompt+suffix,id,mode)
 console.log(JSON.stringify({...result,stop:result.interrupted||reason(result.answer,en?'[DONE]':mark,last)}))
}
