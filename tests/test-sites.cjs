const {chromium}=require('playwright-core'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const base=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'keepgoing-edge-'))
const ext=path.join(base,'extension')
fs.cpSync(path.join(__dirname,'..','KeepGoing'),ext,{recursive:true})
const js=path.join(ext,'panel.js')
const english=process.argv.includes('--en')
fs.writeFileSync(js,fs.readFileSync(js,'utf8').replace("mode:'closed'","mode:'open'").replace("chrome.i18n.getMessage('language')",english?"'en'":"'zh'"))
const sites=[
 ['chatgpt.com/c/','<div id="prompt-textarea" contenteditable="true"></div>','article data-message-author-role="user"','article data-message-author-role="assistant"'],
 ['claude.ai/chat/','<div class="ProseMirror" contenteditable="true"></div>','article data-testid="user-message"','article class="font-claude-response"'],
 ['gemini.google.com/app/','<div class="ql-editor" contenteditable="true"></div>','user-query','model-response'],
 ['chat.deepseek.com/a/chat/s/','<textarea id="chat-input"></textarea>','article class="ds-user-message"','article class="ds-markdown"'],
 ['grok.com/chat/','<div class="ProseMirror" contenteditable="true"></div>','article data-testid="user-message"','article data-testid="assistant-message"']
]
function fixture([site,editor,user,answer]){
 return `<!doctype html><meta charset=utf-8><style>article,user-query,model-response,[contenteditable]{display:block;min-height:40px}</style>
 <main></main><form>${editor}<button type="button" data-testid="send-button" aria-label="Send message">send</button></form>
 <script>
 const editor=document.querySelector('textarea,[contenteditable]'),main=document.querySelector('main')
 window.sent=0
 window.add=(text,user=false)=>{
 const tag=user?'${user}':'${answer}'
 main.insertAdjacentHTML('beforeend','<'+tag+'></'+tag.split(' ')[0]+'>')
 const el=main.lastElementChild;el.dataset.messageId=crypto.randomUUID();el.textContent=text;return el
 }
 add('old user',true);add('old response')
 document.querySelector('button').onclick=()=>{sent++;add(editor.value||editor.innerText,true);editor.textContent='';editor.value=''}
 </script>`
}
async function run(){
 const ctx=await chromium.launchPersistentContext(path.join(base,'profile'),{executablePath:process.env.EDGE_EXE||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true,args:['--headless=new','--disable-background-networking','--no-first-run','--disable-extensions-except='+ext,'--load-extension='+ext]})
 try{
 await ctx.route('**/*',r=>{
 const s=sites.find(x=>r.request().url().startsWith('https://'+x[0]))
 return s&&r.request().isNavigationRequest()?r.fulfill({contentType:'text/html',body:fixture(s)}):r.abort()
 })
 const results=await Promise.allSettled(sites.map(async ([site])=>{
 const p=await ctx.newPage()
 p.setDefaultTimeout(8000)
 p.on('pageerror',e=>console.error(site,e.message))
 await p.goto('https://'+site+'example')
 const state=()=>p.locator('#state').innerText()
 const sent=()=>p.evaluate(()=>window.sent)
 const wait=async pattern=>{
   try{await p.locator('#state').filter({hasText:pattern}).waitFor({timeout:18000})}
   catch(e){throw Error(site+' expected '+pattern+' got '+await state()+' sent='+await sent())}
 }
 await p.locator('#open').click()
 assert.equal(await p.locator('#start').innerText(),english?'Start':'启动')
 assert.equal(await p.locator('#mark').inputValue(),english?'[DONE]':'【全部完成】')
 await p.locator('#mode').selectOption('auto')
 await p.locator('#delay').fill('3')
 await p.locator('#start').click()
 await p.evaluate(()=>{add('new',true);add('partial').dataset.isThinking='true'})
 await wait(/正在生成|Generating/i)
 await p.waitForTimeout(6000)
 assert.equal(await sent(),0)
 await p.evaluate(()=>{main.lastElementChild.dataset.isThinking='false';main.lastElementChild.textContent='first part'})
 await p.waitForFunction(()=>window.sent===1,null,{timeout:18000}).catch(async()=>{throw Error(site+' missing send: '+await state())})
 assert.equal(await sent(),1)
 await p.evaluate(marker=>add(marker),english?'[DONE]':'【全部完成】')
 await wait(/结束标记|Completion marker/i)
 await p.locator('#start').click()
 await p.evaluate(()=>{add('second',true);add('second part');history.pushState({},'',location.pathname+'-other')})
 await wait(/对话已切换|Chat changed/i)
 await p.locator('#start').click()
 await p.evaluate(()=>{add('third',true);add('third part');if(editor.tagName==='TEXTAREA')editor.value='draft';else editor.textContent='draft'})
 await wait(/输入框|composer/i)
 assert.equal(await sent(),1)
 assert.equal(await p.evaluate(()=>editor.value||editor.innerText),'draft')
 await p.evaluate(()=>{editor.textContent='';editor.value='';editor.parentElement.append(editor.cloneNode(true))})
 await p.locator('#start').click()
 await p.evaluate(()=>{add('fourth',true);add('fourth part')})
 await wait(/未识别|输入框|not recognized|composer/i)
 await p.evaluate(()=>editor.parentElement.lastElementChild.remove())
 await p.locator('#start').click()
 await p.evaluate(()=>{add('fifth',true);add('是否允许安装依赖？')})
 await wait(/依赖安装需要审核|Review dependency installation/i)
 await p.locator('#start').click()
 await p.evaluate(()=>{const el=document.createElement('div');el.role='alert';el.textContent='额度已耗尽';document.body.append(el)})
 await wait(/额度不足|Quota exhausted/i)
 assert.equal(await sent(),1)
 console.log('PASS',site,await state())
 }))
 for(const r of results)if(r.status==='rejected')console.error(r.reason.message.slice(0,400))
 assert(results.every(r=>r.status==='fulfilled'))
 }finally{await ctx.close()}
}
run().catch(e=>{console.error(e.message.slice(0,500));process.exitCode=1}).finally(()=>fs.rmSync(base,{recursive:true,force:true}))
