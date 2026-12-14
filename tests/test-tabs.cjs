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

 const site=sites[0][0]
 const tabs=await Promise.all([ctx.newPage(),ctx.newPage()])
 for(const page of tabs){
   page.setDefaultTimeout(9000)
   await page.goto('https://'+site+'same-thread')
   await page.locator('#open').click()
   await page.locator('#mode').selectOption('auto')
   await page.locator('#delay').fill('3')
 }
 const start=page=>page.locator('#start').click()
 await start(tabs[0])
 await tabs[0].locator('#state').filter({hasText:/已就绪|Ready/i}).waitFor()
 await start(tabs[1])
 for(const page of tabs)await page.evaluate(()=>{add('same user',true);add('same answer')})
 await tabs[0].waitForTimeout(8500)
 const counts=await Promise.all(tabs.map(page=>page.evaluate(()=>window.sent)))
 console.log('Same thread sends:',counts)
 assert.deepEqual(counts,[1,0])
 assert.match(await tabs[1].locator('#state').innerText(),/其他标签|another tab/i)
 await tabs[0].locator('#pause').click()
 await start(tabs[1])
 await tabs[1].locator('#state').filter({hasText:/其他标签|another tab/i}).waitFor()
 await tabs[0].locator('#stop').click()
 await start(tabs[1])
 await tabs[1].locator('#state').filter({hasText:/已就绪|Ready/i}).waitFor()
 await tabs[1].close()
 await start(tabs[0])
 await tabs[0].locator('#state').filter({hasText:/已就绪|等待本轮回复|Ready|Waiting for a reply/}).waitFor()
 console.log('PASS duplicate-tab exclusion, pause ownership, stop and close release')
 }finally{await ctx.close()}
}
run().catch(e=>{console.error(e.message.slice(0,500));process.exitCode=1}).finally(()=>fs.rmSync(base,{recursive:true,force:true}))
