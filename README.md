# Pulse · Codex 用量与对话回放

**简体中文** · [English](README.en.md) · [下载 Windows x64 版](https://github.com/qzqzqzqzqzq/Pulse/releases/download/v4.2/Pulse-v4.2.exe)

在 Windows 上查看本机 Codex 用量，从项目总览一路追到**哪一轮对话花了多少钱**。Pulse 从本地日志读取记录，按你设置的费率估算费用，无需提供 API 密钥。

![Pulse 用量面板，展示项目、用量趋势、缓存命中率和请求明细](docs/dashboard.png)

> 两张截图均由实际界面使用虚构数据生成。图中的项目、对话和费率仅作演示。

## 从一笔费用找到对应的对话

1. 在左侧搜索项目或对话，选择今天、近 7 天、近 30 天或全部。点趋势图上方的选项，可在费用、缓存率和 Token 之间切换。
2. 在「请求明细」中点**时间**，直接定位到该请求所在的轮次。想从头阅读，选中一条对话后点**查看对话**。
3. 点每轮旁边的金额，查看这轮包含的请求、模型、Token 和费用。点「用时」展开进度说明，点图片放大，按 Esc 返回。

![Pulse 对话回放，第一轮展开了三笔请求，第二轮显示合计](docs/conversation.png)

上图的两轮对话产生了五次请求。第一轮合计 **$0.12103**，第二轮合计 **$0.06522**。Pulse 按日志中的轮次归集请求，隐藏环境说明和工具原始输出，保留用户消息、图片、进度说明和最终回复。

## 快速启动

在 Windows x64 上[下载 Pulse-v4.2.exe](https://github.com/qzqzqzqzqzq/Pulse/releases/download/v4.2/Pulse-v4.2.exe)，双击运行。需要 Microsoft Edge WebView2 Runtime，无需安装 Python。界面为简体中文。可用 PowerShell 执行 `Get-FileHash .\Pulse-v4.2.exe -Algorithm SHA256`，与[发布校验值](https://github.com/qzqzqzqzqzq/Pulse/releases/download/v4.2/SHA256SUMS.txt)核对。

首次启动会索引本机日志。若 Codex 数据放在自定义目录，请在启动前设置环境变量 `CODEX_HOME`，指向包含 `sessions` 的目录。空心圆表示该对话没有可计费的用量记录。

### 从源码启动

需要 Windows x64、Python 3.14 和 Microsoft Edge WebView2 Runtime。仓库包含编译好的窗口外壳及其运行依赖。在 PowerShell 中运行以下命令。

```powershell
git clone https://github.com/qzqzqzqzqzq/Pulse.git
cd Pulse
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe Pulse.py
```

## 费用怎么算

先打开「计费方案」，按实际渠道设置价格。默认方案使用示例费率。支持按 Token、按请求固定收费，以及订阅内无额外费用三种模式。订阅月费不计入面板。

按 Token 计费时，三个单价的单位均为美元 / 百万 Token。

```text
未缓存输入 = 输入 Token − 缓存读取 Token
估算费用 = (未缓存输入 × 输入单价 + 缓存读取 × 缓存单价 + 输出 × 输出单价)
           × 渠道倍率 ÷ 1,000,000
```

- **缓存命中率**按缓存读取 Token 总数除以输入 Token 总数计算。
- **历史费用**按对话当前绑定的方案重算。修改已有方案会影响所有使用它的对话。修改默认方案只影响后续新增绑定。
- **跨日对话**只汇总所选时段内的请求。金额先求和再舍入，因此逐项相加可能与合计有末位差异。
- **估算范围**取决于本机日志完整性。当前按整段对话绑定费率，不自动区分同一对话里的不同模型价格，也不单独计算缓存写入费。实际扣费请以供应商账单为准。

## 数据与隐私

Pulse 的本地服务监听 `127.0.0.1`。默认读取用户目录下的 `.codex`，包括 `sessions`、`archived_sessions` 中的 JSONL 和 Zstandard 压缩日志，以及对话标题和项目索引。

| 位置 | 用途 |
| --- | --- |
| `%LOCALAPPDATA%\PulseCodex\billing-v2.json` | 计费方案、对话绑定和界面设置 |
| `%LOCALAPPDATA%\PulseCodex\usage-v4.sqlite` | 压缩日志路径、文件状态和用量数据 |
| `%LOCALAPPDATA%\PulseCodex\WebView` | WebView2 用户数据 |

打开回放时才读取对应聊天正文，正文不写入用量缓存。仅显示日志中内嵌的常见图片，单个日志最多载入 24 MiB 编码图片。外部图片不会自动下载。缺失的正文无法通过用量数字恢复。

反馈问题时请使用脱敏截图，避免公开原始会话、账单配置或本机路径。

## 测试与打包

在完成源码启动步骤中的依赖安装后执行以下命令。构建产物位于 `dist\Pulse-v4.2.exe`。

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.0
.\.venv\Scripts\python.exe -m PyInstaller -y Pulse.spec
```

<details>
<summary>从源码重新编译 Windows 窗口外壳</summary>

在安装了 .NET Framework 4.8 的 Windows x64 环境中，从仓库根目录执行。

```powershell
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /target:winexe /platform:x64 /out:shell\PulseWindow.exe /win32icon:pulse.ico /r:shell\Microsoft.Web.WebView2.Core.dll /r:shell\Microsoft.Web.WebView2.WinForms.dll Window.cs
```

</details>

### 代码导航

| 文件 | 职责 |
| --- | --- |
| [Pulse.py](Pulse.py) | 日志索引、用量去重、配置和本地服务 |
| [index.html](index.html) | 用量面板、计费计算与请求明细 |
| [conversation.py](conversation.py) · [conversation.html](conversation.html) | 对话解析、Markdown 渲染与逐轮费用 |
| [Window.cs](Window.cs) | Windows 窗口与 WebView2 |
| [test_conversation.py](test_conversation.py) | 普通和压缩日志、请求去重与消息过滤测试 |

Pulse 是独立项目。第三方组件许可见 [Mistune](LICENSE-mistune.txt) 和 [Microsoft WebView2](shell/LICENSE.txt)。
