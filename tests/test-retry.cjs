const cp=require('node:child_process'),assert=require('node:assert/strict')
const id='12345678-1234-1234-1234-123456789abc'
if(process.env.KG_TEST_CASE){
 const {PassThrough}=require('node:stream')
 const scenario=process.env.KG_TEST_CASE
 cp.spawn=()=>{
  const p=new PassThrough()
  for(const k of ['stdin','stdout','stderr'])p[k]=new PassThrough()
  process.nextTick(()=>{
   const emit=e=>p.stdout.write(JSON.stringify(e)+'\n')
   emit({type:'thread.started',thread_id:id})
   if(scenario==='duplicate')emit({type:'thread.started',thread_id:id})
   if(scenario==='started')emit({type:'turn.started'})
   if(scenario==='unknown')p.stdout.write('???\n')
   if(scenario==='stderr')p.stderr.write('quota exceeded')
   emit({type:'turn.failed',error:{code:scenario==='network'?'ECONNRESET':scenario==='quota'?'insufficient_quota':'rate_limit_exceeded',retry_after:90}})
   p.killed=scenario==='timeout';p.stdout.end();p.stderr.end();p.emit('close',1)
  })
  return p
 }
 process.argv[2]='--desktop-turn'
 require('../run.cjs')
}else{
 for(const k of ['timeout','network','safe','started','unknown','stderr','quota','write','mismatch','duplicate']){
  const input=JSON.stringify({prompt:'test',mode:k==='write'?'workspace-write':'read-only',id:k==='mismatch'?id.replace('1','2'):id})
  if(['mismatch','duplicate'].includes(k)){
    const failure=cp.spawnSync(process.execPath,[...process.execArgv,__filename],{input,env:{...process.env,KG_TEST_CASE:k}})
    assert.equal(failure.status,1)
    assert.match(failure.stderr.toString(),/会话标识冲突/)
    continue
  }
  const r=JSON.parse(cp.execFileSync(process.execPath,[...process.execArgv,__filename],{input,env:{...process.env,KG_TEST_CASE:k}}))
  if(k==='timeout')assert.match(r.interrupted,/执行超时/)
  if(k==='quota')assert.ok(r.resetAt>Date.now()/1000)
  else assert.equal(r.resetAt,0)
  if(k==='network')assert.match(r.interrupted,/网络中断/)
  assert.equal(r.retryable,k==='safe',k)
  assert.equal(r.retryAfter,k==='safe'?90:0)
 }
 console.log('10 CLI retry checks passed')
}
