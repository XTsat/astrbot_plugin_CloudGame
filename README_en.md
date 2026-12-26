<div align="center">
<img src="logo.png" alt="Cloud Game" width="160" />
<h1>Cloud Game</h1>
<p><strong>Connects to the CloudGameManager unified cloud-gaming backend (Wuthering Waves / Honkai: Star Rail / Endfield / Neverness to Everness / Genshin BetterGI), with secure web login for group and private chats, per-user daily task configuration pages, a shared serial queue, scheduled daily tasks and a built-in admin console.</strong></p>
<p><sub>Cloud gaming &nbsp;&nbsp; Daily tasks &nbsp;&nbsp; Web login &nbsp;&nbsp; Shared queue &nbsp;&nbsp; Automation</sub></p>
<p><a href="README.md">中文</a> &nbsp;/&nbsp; <strong>English</strong></p>
</div>

> [!IMPORTANT]
> This plugin does not work out of the box: deploy and start [CloudGameManager](https://github.com/Neroliu/CloudGameManager) first (default port `15080`; bind to `127.0.0.1` or an internal network and set a strong `CGM_ACCESS_TOKEN`), then fill in the CloudGameManager server URL (`CGMServerUrl`) and access token (`CGMAccessToken`) in the plugin config.
> Web login and personal task config links also need the public HTTPS reverse-proxy URL (`CGMPublicUrl`) to point at the plugin's built-in user web server (`CGMWebHost` / `CGMWebPort`, default `0.0.0.0:15081`, set `0` to disable); otherwise no link is generated.

> [!WARNING]
> Cloud-gaming automation may violate game terms of service and risks account suspension; use at your own risk. Login credentials are stored on the self-hosted CloudGameManager server — use this only on your own or fully trusted private bots.

## Features

- **Unified CloudGameManager integration**: tasks and login sessions for Wuthering Waves (`okww`), Honkai: Star Rail (`m7a`), Arknights: Endfield (`okef`), Neverness to Everness (`oknte`), Genshin BetterGI (`bgi`) and Zenless Zone Zero OneDragon (`zod`) — six cloud games — all go through one global serial queue.
- **Wallet / free playtime switch**: send `<game>钱包时长` or `<game>免费时长` to make an account prefer its wallet/paid playtime or free playtime (e.g. `zod钱包时长`).
- **Queue dedupe and queue progress**: submitting the same run command again for the same user and game no longer enqueues a duplicate; `<trigger>截图` falls back to showing cloud and local queue progress when a screenshot cannot be taken.
- **Secure web login for groups and private chats**: a login started in a group @-mentions the sender with a one-time HTTPS link. The page supports QR scan, phone SMS, account password, Perfect World pass and CAPTCHA. First visit asks for a 4-digit PIN to lock the browser session; an optional 4-digit group confirmation code is available.
- **Per-user daily task configuration page**: send `<game>任务配置` or `cg配置 [game]` to get a personal link and freely toggle / reorder daily tasks and their options.
- **Scheduled daily tasks**: set a daily time, per-task timeout and cloud queue timeout per game; tasks are queued automatically and notifications are pushed.
- **Built-in admin console**: open the “Cloud Game Assistant” console view from the AstrBot plugin detail page, now with a refreshed light/dark theme. The left sidebar has Home, Game Console, Accounts & Auto-Daily, Global Queue, and System & Settings, and the top of the page shows the current page’s title and description. Home shows the overview of connection, version, installed/running counts, accounts and queue, plus a card grid of every game’s schedule; click any game to open it in Game Console. Game Console uses official icon cards to pick a game (icon on the left, Chinese/English names, start/stop switch on the right). The selected game’s runtime, install / update / restart / uninstall, transport mode and daily schedule are grouped in one stage card, whose background uses a game-coloured gradient fading out to the left; installed games are checked for new versions automatically, highlighting “Update Game” with the current and remote versions when an update is available; the game description collapses line breaks and flows to the right in full without truncation; install / update / uninstall jobs are shown together with new jobs on top instead of replacing older panels, and switching games keeps the job panels; “Install Game” only appears when the game is not installed and “Update Game” only when it is installed. System & Settings lets you configure the CloudGameManager connection, migrate legacy bindings, check self-updates, and edit plugin settings. Opening the console checks for a new CloudGameManager version automatically and shows a top banner when one is available, with go-to-update and remind-later actions.
- **Legacy direct SRA / OK-WW adapters** (deprecated, off by default): compatibility for users who have not migrated; they turn off automatically once `CGMServerUrl` is set so the `okww` commands do not conflict.

## Commands

“Admin” means an AstrBot administrator (`admins_id`) or a user listed in the plugin's “Admin user IDs” setting (`CGAdminIds`). Per-game trigger words can be edited per game in the admin console.

### Global control (default `cg`)

| Command | Permission | Description |
|---------|-----------|-------------|
| `cg游戏` | everyone | Show supported cloud games and their install / schedule status |
| `cg登录 <game> [alias]` / `cg重新登录 <game> [alias]` | everyone | Get a one-time secure web login link (group and private chat) |
| `cg任务配置 [game]` / `cg配置 [game]` | everyone | Get the personal daily task configuration page link |
| `cg运行 <game> [alias]` | everyone | Submit daily tasks to the shared queue using the personal config |
| `cg确认 <4-digit code>` | everyone | Submit the confirmation code when group confirmation is enabled |
| `cg重置密码` / `cg忘记密码` | everyone | Reset the 4-digit web PIN without verification |
| `cg队列` / `cg状态` | everyone | Show the global queue status (other users' QQ numbers are masked for non-admins) |
| `cg取消 [index/#ID]` / `cg停止` / `cg强停` | everyone | Cancel a queued task or stop the current task |
| `cg清空队列` / `cg强停全部` / `cg立即自动每日` | admin | Global queue and schedule control |
| `cg帮助` | everyone | Show the help card |

### Per-game shortcuts (default triggers: `okww` / `m7a` / `okef` / `oknte` / `bgi` / `zod`)

| Command | Permission | Description |
|---------|-----------|-------------|
| `<trigger>登录 [alias]` / `<trigger>重新登录 [alias]` | everyone | Web login (group and private chat) |
| `<trigger>任务配置` / `<trigger>配置` | everyone | Open the personal daily task configuration page |
| `<trigger>用户列表 [all]` / `<trigger>切换 <index/alias>` / `<trigger>解绑 <index/alias>` | everyone | Manage bound accounts |
| `<trigger>运行 [index/alias]` / `<trigger>单任务 <task ID> [alias]` | everyone | Run daily or single tasks |
| `<trigger>开启自动每日 [alias]` / `<trigger>关闭自动每日 [alias]` / `<trigger>自动每日列表` | everyone | Auto-daily subscription |
| `<trigger>钱包时长 [alias]` / `<trigger>免费时长 [alias]` | everyone | Switch the account to prefer wallet/paid playtime or free playtime |
| `<trigger>状态` / `<trigger>停止` / `<trigger>取消排队` / `<trigger>截图` | everyone | Check status, stop, or take a screenshot |
| `<trigger>立即自动每日` / `<trigger>日志 [count]` | admin | Trigger auto-daily manually or view logs |

Legacy `sra*` / `okww*` commands work when the legacy adapters are enabled; send `<trigger>帮助` for the full list.

## Configuration

### Basic

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| CloudGameManager server URL (`CGMServerUrl`) | string | empty | CloudGameManager HTTP address, e.g. `http://127.0.0.1:15080`; once set it takes over all cloud games |
| CloudGameManager access token (`CGMAccessToken`) | string | empty | `CGM_ACCESS_TOKEN` Bearer token of CloudGameManager |
| Public HTTPS reverse-proxy URL (`CGMPublicUrl`) | string | empty | External URL for login / task config links; links are refused when empty |
| Global control trigger word (`CGTrigger`) | string | `cg` | Trigger word for global commands; reload the plugin after changing |
| Admin user IDs (`CGAdminIds`) | list | empty | Users listed here can use admin commands just like AstrBot administrators; one user ID per item |

### Web login &amp; personal config

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| Built-in web server host (`CGMWebHost`) | string | `0.0.0.0` | Listen address of the built-in web server; use `127.0.0.1` behind a reverse proxy |
| Built-in web server port (`CGMWebPort`) | int | `15081` | Listen port of the built-in web server; `0` disables it |
| One-time login link TTL (seconds) (`CGMLoginTTL`) | int | `300` | Login link lifetime (60–1800 s) |
| Attach QR code to login link (`CGMLoginQR`) | bool | `false` | Attach a QR code image to the login link message |
| Require 4-digit group confirmation code (`CGMGroupLoginRequireConfirm`) | bool | `false` | After group login, require `cg确认 <4-digit code>` in the group before binding |
| Personal task config link TTL (seconds) (`CGMConfigTTL`) | int | `600` | Task config link lifetime (120–3600 s) |

### Help card

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| Help card color theme (`CGHelpTheme`) | string | `红黑` | `红黑` (red-black) or `蓝紫` (blue-purple) |
| Help card font file path (`CGHelpFontPath`) | string | empty | Empty uses the bundled Source Han Sans SC; or an absolute path to a custom Chinese font file |

### Advanced

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| CloudGameManager poll interval (seconds) (`CGMPollInterval`) | float | `5.0` | Polling interval for queue task status |
| CloudGameManager request timeout (seconds) (`CGMRequestTimeout`) | float | `30.0` | HTTP timeout for CloudGameManager calls |

### Deprecated

The legacy direct SRA / OK-WW adapters are deprecated and only kept for users who have not migrated yet; use CloudGameManager instead.

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| Enable legacy SRA / OK-WW adapters (deprecated) (`EnableLegacyDirectAdapters`) | bool | `false` | Force-enable the deprecated legacy direct adapters |

<details>
<summary>Legacy direct SRA (9 items)</summary>

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| [deprecated] SRA server URL (`SRAServerUrl`) | string | empty | StarRailAssistant server HTTP address |
| [deprecated] SRA access token (`SRAAccessToken`) | string | empty | SRA X-Access-Token |
| [deprecated] SRA trigger word (`SRATrigger`) | string | `sra` | SRA command trigger word |
| [deprecated] SRA template config name (`SRATemplateConfig`) | string | `Default` | SRA template config copied for QR-login users |
| [deprecated] SRA task poll interval (seconds) (`SRAPollInterval`) | float | `10.0` | Poll interval for daily task status |
| [deprecated] SRA QR poll interval (seconds) (`SRAQrPollInterval`) | float | `3.0` | QR code poll interval during login |
| [deprecated] SRA request timeout (seconds) (`SRARequestTimeout`) | float | `15.0` | Request timeout for the SRA server |
| [deprecated] SRA task timeout (minutes) (`SRATaskTimeoutMinutes`) | int | `30` | Max runtime of a single task |
| [deprecated] SRA auto-daily time (`SRAAutoDailyTime`) | list | `[6, 0]` | Daily time [hour, minute] for SRA auto-daily |

</details>

<details>
<summary>Legacy direct OK-WW (12 items)</summary>

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| [deprecated] OK-WW server URL (`OKWWServerUrl`) | string | empty | ok-wuthering-waves Headless server HTTP address |
| [deprecated] OK-WW access token (`OKWWAccessToken`) | string | empty | `OKWW_ACCESS_TOKEN` of the OK-WW server |
| [deprecated] OK-WW trigger word (`OKWWTrigger`) | string | `okww` | OK-WW command trigger word |
| [deprecated] OK-WW web login domain (`OKWWLoginUrl`) | string | empty | Legacy OK-WW login reverse-proxy address |
| [deprecated] OK-WW login uses forward message (`OKWWLoginForward`) | bool | `true` | Use a merged-forward message for private login links |
| [deprecated] OK-WW login sends QR code (`OKWWLoginQR`) | bool | `false` | Render the login link as a QR code image |
| [deprecated] OK-WW login link TTL (seconds) (`OKWWLoginTTL`) | int | `300` | One-time login link lifetime |
| [deprecated] OK-WW default daily tasks (`OKWWDefaultTasks`) | list | `["DailyTask"]` | Default tasks for `okww运行` and auto-daily |
| [deprecated] OK-WW task poll interval (seconds) (`OKWWPollInterval`) | float | `10.0` | Poll interval for OK-WW task status |
| [deprecated] OK-WW request timeout (seconds) (`OKWWRequestTimeout`) | float | `30.0` | Request timeout for the OK-WW server |
| [deprecated] OK-WW task timeout (minutes) (`OKWWTaskTimeoutMinutes`) | int | `30` | Max runtime of a single OK-WW task |
| [deprecated] OK-WW auto-daily time (`OKWWAutoDailyTime`) | list | `[4, 30]` | Daily time [hour, minute] for OK-WW auto-daily |

</details>

## Other

**Built-in web server**: group login pages and personal task configuration pages are anonymous one-time links served by a web server inside the plugin process; path prefixes: `/api/cloudgameuid/u` (CloudGameManager) and `/api/cloudgameuid/okww` (legacy OK-WW). Set `CGMPublicUrl` to `http://<server-ip>:15081` or a reverse proxy to `https://bot.example.com`.
