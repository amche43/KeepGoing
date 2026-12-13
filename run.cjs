const {spawn}=require('node:child_process')
const {createInterface}=require('node:readline')
const reason=require('./KeepGoing/policy.js')
const mark='【全部完成】'
function turn(prompt,id,mode){
 return new Promise((resolve,reject)=>{
 const args=['exec','--sandbox',mode,...(id?['resume']:[]),'--json',...(id?[id]:[]),'-']
 const p=spawn(process.env.KEEPGOING_CLI || (process.platform==='win32'?'codex.exe':'codex'),args,{stdio:['pipe','pipe','pipe'],timeout:1800000})
 let thread,answer='',done=false,failed=false,issue='',stderr=''
 p.stderr?.on('data',chunk=>{stderr=(stderr+chunk.toString()).slice(-16000)})
 p.on('error',reject)
 p.stdin.on('error',()=>{failed=true})
 createInterface({input:p.stdout}).on('line',line=>{
 try{
 const e=JSON.parse(line)
 if(e.type==='thread.started')thread=e.thread_id
 if(e.type==='item.completed'&&e.item?.type==='agent_message')answer=e.item.text
 if(e.type==='turn.completed')done=true
 if(['error','turn.failed'].includes(e.type)||e.type==='item.completed'&&e.item?.type==='error'){
   failed=true
   issue=reason.limitReason(JSON.stringify(e),true)||issue
 }
 }catch{failed=true}
 })
 p.on('close',code=>{
 const failure=code!==0||failed||!done||!answer
 const interrupted=failure&&(issue||reason.limitReason(stderr,true)||reason.limitReason(answer))
 if(interrupted){
   const safeId=/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(thread)&&(!id||thread===id)?thread:id||null
   return resolve({id:safeId,answer:'',interrupted})
 }
 if(failure||!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(thread)||(id&&thread!==id))
 return reject(Error('未确认本轮成功或会话不匹配，已停止'+(stderr?'\n'+stderr.slice(-1200):'')))
 resolve({id:thread,answer})
 })
 p.stdin.end(prompt)
 })
}
async function run(task,limit=3,mode='read-only',next='继续完成原任务中尚未完成的部分。'){
 if(!task?.trim()||!Number.isInteger(+limit)||limit<0||limit>30||!['read-only','workspace-write'].includes(mode)||!next.trim())
 throw Error('用法：node run.cjs "任务" 3 read-only "续发语句"')
 let id,last
 for(let i=0;i<=+limit;i++){
 console.log('第 '+(i+1)+' 轮 · '+mode)
 const result=await turn((i?next:task)+'\n若已完成所有要求，末行单独写【全部完成】。若需要授权或人工决定，末行写【待确认】。若无法推进，末行写【阻塞】。',id,mode)
 if(result.interrupted)throw Error(result.interrupted)
 id=result.id
 console.log(id,result.answer)
 const stop=reason(result.answer,mark,last)
 if(stop||i===+limit){console.log('\x07'+(stop||'已达到续发上限'));return}
 last=result.answer.trim()
 console.log('5 秒后继续，按 Ctrl+C 取消')
 await new Promise(r=>setTimeout(r,5000))
 }
}
if(process.argv[2]==='--desktop-turn') desktop().catch(e=>{console.error(e.message);process.exitCode=1}); else run(...process.argv.slice(2)).catch(e=>{console.error(e.message);process.exitCode=1})

async function desktop(){
 let data=''
 process.stdin.setEncoding('utf8')
 for await(const part of process.stdin)data+=part
 const {prompt,id,mode,last,remaining}=JSON.parse(data)
 if(id!=null&&!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(id))throw Error('无效会话 ID')
 if(!['workspace-write','read-only'].includes(mode))throw Error('invalid sandbox')
 const instruction=remaining>0?'\n这是多步任务的一部分。只完成当前步骤，汇报本步结果，等待下一条指令，不要输出全局完成标记。':'\n若已完成所有要求，末行单独写【全部完成】。'
 const result=await turn(prompt+instruction+'若需要授权或人工决定，末行写【待确认】。若无法推进，末行写【阻塞】。',id,mode)
 console.log(JSON.stringify({...result,stop:result.interrupted||reason(result.answer,mark,last)}))
}
