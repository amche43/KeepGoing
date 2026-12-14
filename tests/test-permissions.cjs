const assert=require('node:assert/strict')
const policy=require('../KeepGoing/policy.js')
for(const [input,category] of [
 ['请允许安装依赖','依赖安装'],['May I install packages?','依赖安装'],
 ['是否允许删除文件','文件变更'],['是否允许联网','网络访问'],
 ['是否允许推送到远程','外部发布'],['需要授权','权限请求']
]) assert.equal(policy(input+'\nEND','END',null),category+'需要审核')
assert.equal(policy('依赖已安装\nEND','END',null),'检测到结束标记')
console.log('7 permission checks passed')
