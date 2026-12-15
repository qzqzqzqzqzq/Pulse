# Pulse · Codex usage and conversation replay

[简体中文](README.md) · **English** · [Download for Windows x64](https://github.com/qzqzqzqzqzq/Pulse/releases/download/v4.2/Pulse-v4.2.exe)

See what each Codex conversation costs, down to an individual turn. Pulse reads local logs on Windows and estimates costs using rates you set. No API key is required.

![Dashboard showing projects, usage trends, cache hits and individual requests](docs/dashboard.png)

> Both screenshots show the actual interface with fictional projects, messages and rates. The app interface is in Simplified Chinese.

## Trace a cost back to a conversation

1. Search for a project or conversation in the sidebar. Choose today, the last 7 or 30 days, or all time. Switch the trend chart between cost, cache hit rate and tokens.
2. In **请求明细** (request details), click a timestamp to jump to the turn that generated the request. To start from the beginning, select a conversation and click **查看对话** (view conversation).
3. Click a turn's cost to see its requests, models, tokens and prices. Expand **用时** (elapsed time) for progress updates. Click an image to enlarge it or press Esc to close the conversation.

![Conversation replay with three requests expanded for the first turn and a total for the second](docs/conversation.png)

The two turns above generated five requests. The first cost **$0.12103** and the second **$0.06522** at the example rates. Pulse groups requests by logged turn and shows user messages, images, progress updates and final replies. It hides environment instructions and raw tool output.

## Quick start

[Download Pulse-v4.2.exe](https://github.com/qzqzqzqzqzq/Pulse/releases/download/v4.2/Pulse-v4.2.exe) and run it on Windows x64 with Microsoft Edge WebView2 Runtime. The packaged app includes Python. To verify the download, run `Get-FileHash .\Pulse-v4.2.exe -Algorithm SHA256` in PowerShell and compare the result with [SHA256SUMS.txt](https://github.com/qzqzqzqzqzq/Pulse/releases/download/v4.2/SHA256SUMS.txt).

Pulse indexes local logs on first launch. For a custom data directory, set `CODEX_HOME` to the folder containing `sessions` before starting Pulse. A hollow circle marks a conversation with no recorded billable usage.

### Run from source

Use Python 3.14 on Windows x64 with WebView2 Runtime. The repository includes the compiled window host and its dependencies. Run these commands in PowerShell.

```powershell
git clone https://github.com/qzqzqzqzqzq/Pulse.git
cd Pulse
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe Pulse.py
```

## How estimates work

Open **计费方案** (pricing plans) and replace the example rates with your provider's prices. Choose per-token pricing, a flat fee per request, or a subscription with no incremental charge. Monthly subscription fees are excluded.

For token pricing, enter each rate in USD per million tokens.

```text
uncached input = input tokens − cached input tokens
estimated cost = (uncached input × input rate + cached input tokens × cache read rate
                  + output tokens × output rate) × multiplier ÷ 1,000,000
```

- **Cache hit rate** divides total cached input tokens by total input tokens.
- **Historical estimates** use the plan currently assigned to each conversation. Editing a plan recalculates all conversations using it. Changing the default only affects new assignments.
- **Date filters** include only requests in the selected range, even when a turn crosses midnight. Pulse rounds after summing, so displayed line items may differ slightly from the total.
- **Limitations** include missing logs, one pricing plan per conversation even if the model changes, and no separate cache write fee. Use your provider's invoice for actual charges.

## Data and privacy

Pulse listens on `127.0.0.1`. By default it reads the `.codex` folder in your home directory, including JSONL and Zstandard logs under `sessions` and `archived_sessions`, conversation titles and project indexes.

| Location | Contents |
| --- | --- |
| `%LOCALAPPDATA%\PulseCodex\billing-v2.json` | Pricing plans, assignments and preferences |
| `%LOCALAPPDATA%\PulseCodex\usage-v4.sqlite` | Compressed log paths, file metadata and usage counts |
| `%LOCALAPPDATA%\PulseCodex\WebView` | WebView2 user data |

Pulse loads conversation text when you open replay and keeps it out of the usage cache. It displays supported embedded images up to 24 MiB of encoded data per log, without fetching external images. Usage counts alone cannot recover missing messages.

When reporting issues, redact screenshots and keep raw sessions, billing settings and local paths private.

## Test and build

After installing the source dependencies, run the following commands. The executable is written to `dist\Pulse-v4.2.exe`.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.0
.\.venv\Scripts\python.exe -m PyInstaller -y Pulse.spec
```

<details>
<summary>Rebuild the Windows host from source</summary>

Run this command from the repository root on Windows x64 with .NET Framework 4.8.

```powershell
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /target:winexe /platform:x64 /out:shell\PulseWindow.exe /win32icon:pulse.ico /r:shell\Microsoft.Web.WebView2.Core.dll /r:shell\Microsoft.Web.WebView2.WinForms.dll Window.cs
```

</details>

### Code map

| File | Purpose |
| --- | --- |
| [Pulse.py](Pulse.py) | Log indexing, usage deduplication, settings and local service |
| [index.html](index.html) | Dashboard, pricing and request details |
| [conversation.py](conversation.py) · [conversation.html](conversation.html) | Turn parsing, Markdown rendering and per-turn costs |
| [Window.cs](Window.cs) | Windows host and WebView2 |
| [test_conversation.py](test_conversation.py) | Plain and compressed logs, deduplication and message filtering |

Pulse is an independent project. See the third-party notices for [Mistune](LICENSE-mistune.txt) and [Microsoft WebView2](shell/LICENSE.txt).
