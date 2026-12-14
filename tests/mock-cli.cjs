// Loaded only by test_concurrency.py. No Codex calls.
const cp=require('node:child_process'),assert=require('node:assert/strict')
const {PassThrough}=require('node:stream')
cp.spawn=(exe,args)=>{
 assert.equal(exe,'fake-cli-only')
 assert.equal(args[2],'read-only')
 const p=new PassThrough()
 for(const k of ['stdin','stdout','stderr'])p[k]=new PassThrough()
 let prompt=''
 p.stdin.on('data',chunk=>prompt+=chunk)
 p.stdin.on('end',()=>{
  const [,job,step]=/^task-(\d+)-step-(\d+)/.exec(prompt)
  const id='11111111-1111-1111-1111-'+job.padStart(12,'0')
  if(+step)assert.equal(args.at(-2),id)
  else assert(!args.includes('resume'))
  const emit=e=>p.stdout.write(JSON.stringify(e)+'\n')
  emit({type:'thread.started',thread_id:id})
  emit({type:'turn.started'})
  emit({type:'item.completed',item:{type:'agent_message',text:'reply-'+job+'-'+step}})
  emit({type:'turn.completed'})
  p.stdout.end();p.stderr.end();p.emit('close',0)
 })
 return p
}
