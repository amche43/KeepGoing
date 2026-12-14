# <img src="KeepGoing/icon48.png" width="36" alt=""> KeepGoing

**简体中文** · [English](README.en.md)　｜　Windows · Chrome · Edge　｜　**2.0 RC2**

让 AI 在一轮回复结束后，按你的计划继续下一步。你可以只收提醒、每轮审核，或安排一组任务，在指定步骤前暂停。

![KeepGoing 桌面端，离线演示](screens/full.png)

## 从一次离线演示开始

**已有 Windows 成品包**　完整解压，运行 `KeepGoingDesktop.exe`。点「离线演示」体验暂停、小窗和悬浮栏，不需要登录，不消耗模型额度。旧版本请先核对任务并退出。成品包尚未签名。

**从 GitHub 下载源码**　下载 ZIP 后解压，在项目根目录执行以下命令。源码不含 EXE。需要 Windows、Python 3.10+ 和 Tk。

```powershell
python -m pip install -r requirements.txt
python -X utf8 desktop.py --zh
```

**切换语言**　桌面顶部点击 **EN** 或 **中文**，正常重启后生效。也可双击 `Start-ZH.cmd` 或 `Start-EN.cmd` 指定本次语言。桌面和扩展可分别选择语言，保存的个人指令保持原文。

## 选择入口

| 入口 | 如何使用 |
| --- | --- |
| Windows 桌面 | 安装 Node.js 22+ 和已登录的 Codex CLI。选择可信的 Git 目录，先试「观察 · 单轮只读」。这会发送一次真实请求，使用模型额度。 |
| 浏览器扩展 | 在 Chrome 或 Edge 的扩展管理页打开开发者模式，加载本仓库的 **KeepGoing 子目录**。刷新已有对话。建议先用「仅提醒一次」。 |
| 桌面联动 | 在桌面复制配对码，在扩展工具栏弹窗里验证。重启桌面后重新配对。独立网页任务不会随桌面关闭而停止。 |

扩展默认随浏览器语言。点扩展工具栏弹窗右上角 **EN / 中文** 可切换。先核对正在运行的任务，随后刷新聊天页。两种语言各自保存网页续发设置。ChatGPT、Claude、Gemini、DeepSeek、Grok 均已在模拟页面测试，尚未逐一验证真实账号。

## 一次检查与修复

比如，你想检查某个导出功能。先填写“运行现有测试，报告失败证据，暂不修改文件”，再从「指令队列」载入「检查修复示例」。

1. 模型在末行报告 **【通过】**，跳过剩余修复，进入汇总。
2. 报告 **【未通过】**，进入下一次修复。示例会在每次修复前暂停。要允许修改文件，需要启动前选择托管，并核对写入范围。
3. 标记不明、次数耗尽或需要额外授权时停止。标记来自模型，核验结果时请查看实际证据。

桌面支持一次性预约、0–5 次修复和可选断点。网页支持顺序队列和回复规则。七套模板覆盖开发、修复、审查、研究、写作、回归和发布核对。

## 只看进度

![小窗](screens/mini.png)　![悬浮状态栏](screens/float.png)

- **Ctrl+M** 切换小窗，**Ctrl+J** 切换悬浮栏，点圆形按钮收成圆点。悬停展开，右键返回完整窗口。
- **Ctrl+Alt+F8** 紧急停止。快捷键被占用时使用桌面按钮。程序会取消本地续发和预约，尝试停止进程，并通知已配对的活动页面。网页可能延迟接收。停止不会回滚文件或撤回已提交的请求。
- 「通知」与「历史」提供搜索、筛选和 CSV 导出。免打扰和保留数量在「设置 → 提醒与数据」。

## 运行边界与隐私

- 额度耗尽或上下文超限时停止，无法预知剩余额度。只读 CLI 请求明确在执行前被限流时才可选择有限重试。结果未知时请先核对原会话。
- 同一浏览器配置、同一站点内，一个对话只允许一个标签页自动续发。暂停保留控制权。跨设备、跨浏览器不互斥。
- 桌面设置存放在 `%LOCALAPPDATA%\KeepGoing`。模板和可选断点是本机明文，可能包含提示词、目录和会话 ID。扩展可读取受支持的聊天页。实际请求会发送给选定的 AI 平台。请勿公开配对码、密钥或未脱敏日志。
- 手动检查更新会访问 GitHub 正式发布接口。当前候选版为源码提交，和正式发布分开。

[中文使用指南](快速开始.txt) · [扩展说明](KeepGoing/使用说明.txt) · [模板示例](示例模板.json) · [验收记录](RC-CHECKS.md) · [提交问题](https://github.com/amche43/KeepGoing/issues)

## 本地打包

```powershell
python -m pip install pyinstaller
python -m PyInstaller --onefile --windowed --name KeepGoingDesktop --icon KeepGoing/KeepGoing.ico desktop.py
```

将生成的 EXE 放回项目根目录，保留 `en.json`、`run.cjs` 与整个 `KeepGoing/` 文件夹。测试命令见验收记录。

## Windows 便携包

解压全部文件后双击 Start.cmd，使用已保存的语言。便携版无需安装 Python。运行真实桌面任务仍需 Node.js 和 Codex CLI。便携包不含开发源码，源码与测试见 [GitHub](https://github.com/amche43/KeepGoing)。

维护者在重新构建并替换根目录的 EXE 后，运行 `python -X utf8 package_portable.py`。脚本会测试启动入口，在临时目录解压并自检中英文程序，通过后在上一级目录生成 ZIP 和 SHA-256 校验文件。需要 Windows PowerShell 5.1 允许运行本地测试脚本。
