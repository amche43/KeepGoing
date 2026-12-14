// Shared by the browser content script and the Codex JSONL runner.
function limitReason(input,system=false){
 const raw=String(input||'').trim()
 const text=(system?raw:raw.replace(/```[\s\S]*?```/g,'').replace(/`[^`\n]*`/g,'')).replace(/[ _-]+/g,' ').toLowerCase()
 const lines=text.split(/\r?\n/).filter(line=>system||(!/^(?:例如|示例|测试用例|如何|如果|假如|example|how to|if |when )/.test(line.trim())&&line.length<=420))
 for(const line of lines){
  if(/context (?:length exceeded|window (?:is )?(?:full|exceeded)|limit exceeded)|maximum context length|exceeds? (?:the )?context window|prompt is too long|input is too long|(?:ran out of|exceeded the) context|上下文(?:窗口|长度)?(?:已满|超限|过长|已达上限|超出)|超出.{0,6}上下文|输入(?:内容)?过长/.test(line))return '上下文超限 · 请缩短输入或新建会话'
  if(/usage limit reached|usage limit exceeded|insufficient (?:quota|credits|balance)|billing hard limit|quota (?:has been |is )?(?:exceeded|exhausted|depleted)|exceeded your current quota|(?:usage|message|token|credit|spending|weekly|daily|monthly) limit (?:has been |is )?(?:reached|exceeded|exhausted)|(?:hit|reached|exceeded) (?:the |your |a )?(?:[a-z0-9.]+ ){0,4}(?:usage |message |weekly |daily |token |plan )?limit\b|you.{0,10}(?:have )?no credits left|(?:out of|no more) (?:tokens|credits|messages)|(?:额度|配额|余额|用量|使用次数|消息次数|tokens?) *(?:已|已经)? *(?:不足|用完|耗尽|用尽|用光|超限|超出|达(?:到)?上限)|(?:已达|已达到|超出|超过).{0,18}(?:用量|使用|消息|次数|额度|配额|tokens?).{0,8}(?:限制|上限)|剩余(?:次数|额度|用量)[:： ]*0\b/.test(line))return '额度不足 · 请核对用量与重置时间'
 }
 if(lines.some(line=>/rate limit(?:ed|ing| exceeded| reached| error)|too many requests|(?:http|status|error)[: ]+429\b|请求过于频繁|请求频繁|已被限流|请求太频繁|触发限流|访问频率过高|请求频率超限/.test(line)||(system&&/\b429\b|rate limit\b/.test(line))))return '临时限流 · 请稍后核对再继续'
 return ''
}

function stopReason(text,mark,last){
 const t=text.trim(),end=t.split(/\r?\n/).at(-1).trim()
 const exhausted=limitReason(t)
 if(exhausted)return exhausted
 if(!t)return '未收到有效回复'
 if(/请求权限|允许我|请允许|can i (?:install|delete|push|deploy|access)|may i (?:install|delete|push|deploy|access)|需要.{0,8}(授权|批准|权限)|是否允许|请.{0,4}(授权|批准)|permission (required|denied)|approval required|do you (want to )?allow/i.test(t)){
  if(/部署|发布|推送|push|deploy/i.test(t))return '外部发布需要审核'
  if(/删除|覆盖|delete|overwrite/i.test(t))return '文件变更需要审核'
  if(/安装|依赖|install|npm i\b|pip install/i.test(t))return '依赖安装需要审核'
  if(/网络|联网|访问网址|network/i.test(t))return '网络访问需要审核'
  return '权限请求需要审核'
 }
 if(/\[(?:REVIEW|BLOCKED)\]|something went wrong|出错了|无法继续|【阻塞】|【待确认】|请(你)?(选择|确认|提供)|需要你决定/i.test(t))return '遇到阻塞或需要确认'
 if(/[?？]$/.test(end)&&! /^(是否继续|要继续吗|继续吗|shall i continue)[?？]$/i.test(end))return '回复包含待回答的问题'
 if(t===last)return '连续两轮回复相同'
 if(end===mark)return '检测到结束标记'
 if(/^(所有任务已完成|全部任务已完成|已完成全部任务|无剩余任务|all tasks completed)[。.!！]?$/i.test(end))return '回复表示任务已完成，请验收'
 return ''
}
if(typeof module!=='undefined')module.exports=Object.assign(stopReason,{limitReason})
;
