const assert=require('node:assert/strict'),vm=require('node:vm')
const src=require('node:fs').readFileSync(__dirname+'/../KeepGoing/panel.js','utf8')
const events={},messages=[]
let now=100,reply='partial'
const ctx={tr:s=>s,
 running:true,paused:false,url:'chat',location:{href:'chat'},navigator:{onLine:true},
 owner:null,writing:null,confirming:null,armed:false,beta:false,deadline:1800100,candidate:'',
 Date:{now:()=>now},window:{addEventListener:(k,v)=>events[k]=v},document:{addEventListener:(k,v)=>events[k]=v},
 ui:{pause:{onclick(){ctx.paused=true;ctx.running=false}},open:{}},
 chrome:{runtime:{sendMessage:async s=>messages.push(s)},storage:{local:{get:async key=>({[key]:{phase:'unknown'}})}}},
 status:s=>ctx.state=s,show(){},finish:s=>{ctx.running=false;ctx.final=s},
 visible:()=>[],q:()=>null,latest:()=>({dataset:{messageId:'1'},innerText:reply}),
 userCount:()=>1,initialUsers:1,busy:()=>true,box:()=>null,chat:()=>true,progressForChat:()=>ctx.url,saving:false,cfg:null
}
vm.runInNewContext(src.slice(src.indexOf('let inserting=false'),src.indexOf('setInterval(async()=>{',src.indexOf('function tick()'))),ctx)
async function test(){
 ctx.resetMonitor();ctx.tick()
 for(let i=0;i<11;i++){now+=30000;ctx.tick()}
 assert.equal(messages.length,1)
 reply+=' more';ctx.tick()
 assert.equal(ctx.state,'正在生成')
 now+=60000;ctx.tick()
 assert.ok(ctx.paused&&!ctx.running)
 ctx.running=true;ctx.paused=false;ctx.writing={}
 events.offline()
 assert.match(ctx.final,/草稿/)
 ctx.running=true;ctx.writing=null;ctx.confirming=1
 events.freeze()
 assert.match(ctx.final,/发送结果/)
 ctx.confirming=null;ctx.running=true
 events.pagehide()
 assert.ok(ctx.paused&&!ctx.running)
 ctx.paused=false
 await ctx.recoveryHint()
 assert.match(ctx.ui.open.textContent,/中断任务/)
 assert.equal(ctx.running,false)
 console.log('PASS inactivity, wake, offline, freeze, pagehide and recovery hint')
}
test().catch(e=>{console.error(e);process.exitCode=1})
