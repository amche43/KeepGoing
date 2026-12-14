const platforms={
 'chatgpt.com':{name:'ChatGPT',path:'/c/',edit:'#prompt-textarea',send:'button[data-testid="send-button"]',stop:'[data-testid="stop-button"]'},
 'chat.deepseek.com':{name:'DeepSeek',path:'/a/chat/s/',edit:'textarea#chat-input,textarea[placeholder],textarea[data-testid="chat-input"]',send:'button[aria-label="Send"],button[aria-label="发送"],[role="button"][aria-label="发送"],[role="button"][aria-label="Send"],[data-testid="send-button"]',stop:'[aria-label="Stop"],[aria-label="停止"],[data-testid="stop-button"]',user:'.ds-user-message,[data-testid="user-message"]',answer:'.ds-markdown,[data-testid="assistant-message"]'},
 'grok.com':{name:'Grok',path:'/c/',edit:'textarea[placeholder],.ProseMirror[contenteditable="true"],[role="textbox"][contenteditable="true"]',send:'button[aria-label="Send"],button[aria-label="Submit"],button[aria-label="发送"],button[aria-label="Send message"],button[data-testid="send-button"]',stop:'button[aria-label="Stop"],button[aria-label="Stop response"],button[data-testid="stop-button"]',user:'[data-testid="user-message"],.message-bubble[aria-label="You"]',answer:'[data-testid="assistant-message"],.message-bubble[aria-label="Grok"]'},
 'claude.ai':{name:'Claude',path:'/chat/',edit:'[contenteditable="true"].ProseMirror,[data-testid="chat-input"][contenteditable="true"]',send:'button[aria-label="Send message"],button[data-testid="send-button"],button[aria-label="发送消息"]',stop:'button[aria-label="Stop response"],button[data-testid="stop-button"]',user:'[data-testid="user-message"]',answer:'.font-claude-response,[data-is-streaming][data-testid="assistant-message"],[data-testid="assistant-message"]'},
 'gemini.google.com':{name:'Gemini',path:'/app/',edit:'rich-textarea [contenteditable="true"],.ql-editor[contenteditable="true"]',send:'button.send-button,button[aria-label="Send message"],button[aria-label="发送消息"]',stop:'button[aria-label="Stop response"],button[aria-label="停止回答"]',user:'user-query',answer:'model-response'}
}

function createChatAdapter(location,document){
 const service=platforms[location.hostname]
 if(!service)return null
 const beta=!!service.user
 const chat=()=>{
   const paths=service.name==='Grok'?[service.path,'/chat/']:[service.path]
   const path=service.name==='ChatGPT'?location.pathname.replace(/^\/g\/[a-zA-Z0-9_-]+\/c\//,'/c/'):location.pathname
   const prefix=paths.find(p=>path.startsWith(p))
   const id=prefix?path.slice(prefix.length).replace(/\/$/,''):''
   return /^[a-zA-Z0-9_-]+$/.test(id)?id:''
 }
 const visible=selector=>[...document.querySelectorAll(selector)].filter(el=>
   el.getClientRects().length&&!el.closest('[hidden],[aria-hidden="true"],[inert]')&&getComputedStyle(el).visibility!=='hidden')
 const one=selector=>{
   const list=visible(selector)
   return list.length===1?list[0]:null
 }
 const stopSelector=service.stop+',button[aria-label="Stop generating" i],button[aria-label="停止生成"],button[aria-label="停止回答"],button[aria-label="Stop response" i]'
 const streaming='[data-is-streaming="true"],[data-streaming="true"],[data-is-thinking="true"],[data-testid="thinking-indicator"],model-response[aria-busy="true"],model-response [aria-busy="true"],[data-testid="assistant-message"][aria-busy="true"]'
 const busy=()=>visible(stopSelector+','+streaming).length>0
 const box=()=>one(service.edit)
 const sendButton=()=>{
   const button=one(service.send),input=box()
   const form=input?.closest('form')
   return form&&button?.closest('form')!==form?null:button
 }
 const userCount=()=>visible(service.user||'main [data-message-author-role="user"]').length
 function latest(){
   if(!beta){
     const e=visible('main [data-message-author-role]').at(-1)
     return e?.dataset.messageAuthorRole==='assistant'?e:null
   }
   const nodes=visible(service.user+','+service.answer)
   const start=nodes.findLastIndex(el=>el.matches(service.user))
   if(start<0)return null
   const parts=nodes.slice(start+1).filter(el=>!el.closest(service.user)&&!el.parentElement?.closest(service.answer))
   if(!parts.length)return null
   return {dataset:{messageId:'turn-'+userCount()},innerText:parts.map(el=>el.innerText).join('\n')}
 }
 return {service,beta,chat,visible,stopSelector,busy,box,sendButton,userCount,latest}
}
if(typeof module!=='undefined')module.exports=createChatAdapter
