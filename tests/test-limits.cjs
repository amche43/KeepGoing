const assert = require('node:assert/strict')
const policy = require('../KeepGoing/policy.js')
const {limitReason} = policy
for(const [text,expected] of [
 ['You have hit your usage limit.','额度不足'],
 ["You've reached the free plan limit for GPT-5",'额度不足'],
 ['insufficient_quota','额度不足'],
 ['余额不足','额度不足'],
 ['Token 已耗尽','额度不足'],
 ['已达到本周使用上限','额度不足'],
 ['usage_limit_reached','额度不足'],
 ['HTTP 429 Too Many Requests','临时限流'],
 ['rate_limit_exceeded','临时限流'],
 ['请求过于频繁，请稍后再试','临时限流'],
 ['context_length_exceeded','上下文超限'],
 ['Your input exceeds the context window','上下文超限'],
 ['上下文过长','上下文超限'],
 ['429 insufficient_quota','额度不足'],
 ['如何处理额度不足？',null],
 ['示例：请求过于频繁',null],
 ['已使用 429 个 token',null],
 ['第一阶段完成',null],
 ['`insufficient_quota`',null]
]){
 const result=limitReason(text)
 if(expected)assert.ok(result.startsWith(expected),text+' => '+result)
 else assert.equal(result,'',text)
}
assert.match(limitReason('{"status":429}',true),/临时限流/)
assert.match(policy('额度已用完\n【全部完成】','【全部完成】',null),/额度不足/)
assert.match(policy('是否允许联网','END',null),/审核/)
console.log('22 limit and policy checks passed')
