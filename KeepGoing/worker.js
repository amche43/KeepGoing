chrome.runtime.onMessage.addListener(message=>{
  if(typeof message==='string') chrome.notifications.create({
    type:'basic',title:'KeepGoing',message,iconUrl:'icon128.png'
  })
})
chrome.runtime.onMessage.addListener((m,s,reply)=>{
 if(m?.type!=='sync'||!s.tab)return
 chrome.storage.session.get('token').then(async({token})=>{
 if(!/^[1-9][0-9]{3,4}-[a-f0-9]{24}$/.test(token))return reply({})
 const [port,secret]=token.split('-')
 if(+port<1024||+port>65535)return reply({})
 const r=await fetch('http://127.0.0.1:'+port+'/sync',{method:'POST',redirect:'error',headers:{Authorization:'Bearer '+secret},body:JSON.stringify(m),signal:AbortSignal.timeout(3000)})
 reply(r.ok?{...await r.json(),connected:true}:{})
 }).catch(()=>reply({}))
 return true
})

