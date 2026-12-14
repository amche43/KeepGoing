(async()=>{
const current=(await chrome.storage.local.get('kgLanguage')).kgLanguage||chrome.i18n.getMessage('language')
const {tr,localize}=kgLocale(current==='en')
localize(document.body)
const change=document.querySelector('#language')
change.textContent=current==='en'?'中文':'EN'
change.onclick=async()=>{
 await chrome.storage.local.set({kgLanguage:current==='en'?'zh':'en'})
 location.reload()
}
const hint=document.createElement('small')
hint.textContent=current==='en'?'Refresh chat tabs after switching languages. Check running tasks first.':'切换语言后，请先核对运行中的任务，再刷新聊天页。'
document.body.append(hint)
const q=s=>document.querySelector(s)
async function verify(token,store){
 const result=q('#result')
 if(!/^[1-9][0-9]{3,4}-[a-f0-9]{24}$/.test(token))return result.textContent=tr('请检查配对码')
 const [port,secret]=token.split('-')
 if(+port<1024||+port>65535)return result.textContent=tr('请检查配对码')
 q('#save').disabled=q('#off').disabled=true
 result.textContent=tr('正在验证桌面连接…')
 try{
  const r=await fetch('http://127.0.0.1:'+port+'/sync',{method:'POST',redirect:'error',headers:{Authorization:'Bearer '+secret},body:JSON.stringify({type:'probe'}),signal:AbortSignal.timeout(3000)})
  if(!r.ok||!(await r.json()).ready){
   result.textContent=tr('验证未通过，请从当前桌面端重新复制配对码。')
   return
  }
  if(store)await chrome.storage.session.set({token})
  q('input').value=''
  result.textContent=tr('已连接桌面端 · 请在对话页面启动任务')
 }catch{result.textContent=tr('无法连接，请检查桌面端并重新配对。')}
 finally{q('#save').disabled=q('#off').disabled=false}
}
q('#save').onclick=()=>verify(q('input').value.trim(),true)
q('#off').onclick=async()=>{
 await chrome.storage.session.remove('token')
 q('#result').textContent=tr('已断开，网页任务仍独立运行。')
}
chrome.storage.session.get('token').then(({token})=>{if(token)verify(token,false)})



})()
