# KeepGoing 2.0 RC2 · 验收记录

2026-12-14 中英文 EXE 启动、窗口图标、五站本地模拟和多标签锁测试通过。两种语言各模拟 100 轮并发，未发现重复发送。真实账号和 24 小时长测待完成。安装包测试结果见文末。[复测命令与英文记录](RC-CHECKS.en.md)

# KeepGoing 2.0 RC1 · 第一轮验收

2026-12-13，Windows 11，Python 3.12，Node.js 22.14.0。Codex CLI 0.177.4 仅核对本机版本和命令帮助。未发送付费模型请求。

## 已验证

- 桌面端 5 个并行只读队列，每队列 20 轮。真实运行 Node.js 进程，用 mock-cli.cjs 模拟 CLI 事件。测试注入重复启动和过期返回，检查 100 个步骤各提交一次、会话对应、结束清理和断点清除。快速测试 4.09 秒，间隔 3 秒的测试 60.19 秒。两次均通过。
- 间隔测试中 Python 桌面测试进程工作集从 41.8 MiB 到 53.5 MiB，峰值 53.7 MiB，CPU 时间 0.59 秒。未计入 Node 子进程、浏览器或真实模型客户端。短测无法判断长时间资源增长。
- Edge 本地模拟页面覆盖 ChatGPT、Claude、Gemini、DeepSeek、Grok。双标签页专项测试仅用 ChatGPT 模拟页面。修复前同一对话两个标签页各发送一次，修复后只有一个发送，暂停保留控制权，停止或关闭页面可释放。
- 桌面队列、条件分支、限流重试、恢复、急停事件、历史与通知、模拟版本检查和布局测试通过。测试时全局快捷键注册不可用，未验证本次 RC 的物理快捷键。急停可使用界面按钮。

## 源码目录下复测

以下测试需 Windows、Python 和 Node.js。网页测试另需 playwright-core 和本机 Edge，默认使用隔离配置与模拟页面。

```powershell
python -B -m unittest discover -s tests -p "test_workflow.py"
python -B -m unittest discover -s tests -p "test_activity.py"
python -B tests/test_layout.py
python -B tests/test_concurrency.py
python -B tests/test_concurrency.py --paced
node tests/test-limits.cjs
node tests/test-monitor.cjs
node tests/test-permissions.cjs
node tests/test-retry.cjs
node tests/test-sites.cjs
node tests/test-tabs.cjs
```

## 发布前待验收

- 24 小时稳定性及资源趋势，真实 Codex 会话和五个平台登录态，Chrome 实机。
- 旧版本退出后的热键实测，Windows 10、混合缩放多屏、新环境安装与升级。打包文件已校验，尚未在独立干净系统运行。
- 签名、安装程序、正式发布说明与 GitHub Release。

复测磁盘写入失败、旧断点拦截和有效断点恢复，请运行 python -B tests/test_recovery.py --zh 和 python -B tests/test_recovery.py --en。两种语言均已通过模拟测试。
单实例测试：python -B tests/test_instance.py --exe 在临时配置目录验证八进程竞争、异常退出释放、目录隔离及双语重复启动请求。仅测试源码时省略 --exe。
运行 python -B tests/test_offline.py --zh 和 --en 模拟两分钟心跳中断、离线到期、联网及手动恢复。预约、续发、限流重试均通过。测试未更改实际系统网络。

## 稳定性和安装包

运行 `python -B tests/test_soak.py --minutes 1440 --interval 60 --report soak.csv`，使用未占用的报告文件名，保持机器唤醒。每分钟在同一桌面进程中运行一个双轮模拟任务，记录 Python 工作集、句柄数和 CPU 时间，不包含 Node 子进程。保留已完成的任务。两分钟短测（间隔 5 秒）完成 24 个任务、48 次模拟发送。末次工作集 54.8 MiB，490 个句柄。尚无 24 小时结果。
Windows Installer 管理解包后，25 个文件与源文件逐字节一致，中英文 EXE 自检通过。正式产品编号未在本机注册。

## 安装生命周期

在 Windows x64 Python 3.12 环境运行 `python -B tests/test_msi.py --run` 会为当前用户实际安装、升级和卸载随机命名的临时测试产品。使用同一 RC2 程序，测试包的 MSI 版本分别为 1.99.1、1.99.2，启动脚本带有不同标记。已验证快捷方式创建、旧脚本替换、旧产品移除、拒绝降级、卸载清理和保留自建文件。未覆盖运行中升级或真实历史版本数据迁移。
