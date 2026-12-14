# 构建与签名

[返回首页](../README.md) · [English](BUILD.en.md) · [验收记录](RC-CHECKS.md)

以下命令均从仓库根目录运行。

## 本地打包

```powershell
python -m pip install pyinstaller
python -m PyInstaller --onefile --windowed --name KeepGoingDesktop --icon KeepGoing/KeepGoing.ico desktop.py
```

将生成的 EXE 放回项目根目录，保留 `en.json`、`run.cjs` 与整个 `KeepGoing/` 文件夹。测试命令见验收记录。

## Windows 便携包

解压全部文件后双击 Start.cmd，使用已保存的语言。便携版无需安装 Python。运行真实桌面任务仍需 Node.js 和 Codex CLI。便携包不含开发源码，源码与测试见 [GitHub](https://github.com/amche43/KeepGoing)。

维护者在重新构建并替换根目录的 EXE 后，运行 `python -X utf8 tools/package_portable.py`。脚本会测试启动入口，在临时目录解压并自检中英文程序，通过后在上一级目录生成 ZIP 和 SHA-256 校验文件。需要 Windows PowerShell 5.1 允许运行本地测试脚本。

## Windows x64 安装包候选版

使用 64 位 Python 3.12，在构建并复制新版 EXE 后运行 `python -B tools/package_msi.py`。生成的未签名 MSI 面向当前用户，目标目录为 `%LOCALAPPDATA%\Programs\KeepGoing`。开始菜单入口使用保存的语言。浏览器扩展需手动加载安装目录内的 KeepGoing 子目录。安装前退出旧版。同一构建脚本生成的独立测试包已通过安装、升级、阻止降级和卸载检查。日常使用也可选择便携版。

## Windows 签名

在源码根目录准备好新构建的 EXE，使用 Windows PowerShell 5.1 和 x64 Python 3.12。脚本在临时目录签署 EXE，再构建 ZIP 和 MSI，最后签署 MSI，计算最终 SHA-256。ZIP 本身不含 Authenticode 签名。私钥必须留在证书提供程序内。

- 本地测试使用 `.\tools\sign_windows.ps1 -TestOnly -Thumbprint <测试证书指纹>`，要求当前用户个人证书库中的自签名代码签名证书，主题为 `CN=KeepGoing RC Test Only`。仅接受预期的不受信任根状态。测试包不可作为正式版发布。
- 正式构建使用 `.\tools\sign_windows.ps1 -Thumbprint <证书指纹> -TimestampUrl <HTTPS时间戳地址>`，需在 PATH 中提供 Windows SDK SignTool，并使用当前用户个人证书库中受信任的代码签名证书和提供方指定的 RFC 3161 服务。脚本核对签名指纹、信任状态和时间戳。正式签名流程尚未实测。
