<div align="center">
<img src="logo.png" alt="云游戏助手" width="160" />
<h1>云游戏助手</h1>
<p><strong>对接 CloudGameManager 统一云游戏后端（鸣潮 / 星穹铁道 / 终末地 / 异环 / 原神），提供群聊与私聊安全网页登录、每用户独立每日任务配置网页、全局共享串行队列、自动每日定时任务与内置管理控制台。</strong></p>
<p><sub>云游戏 &nbsp;&nbsp; 每日任务 &nbsp;&nbsp; 网页登录 &nbsp;&nbsp; 共享队列 &nbsp;&nbsp; 自动化</sub></p>
<p><strong>中文</strong> &nbsp;/&nbsp; <a href="README_en.md">English</a></p>
</div>

> [!IMPORTANT]
> 本插件不能开箱即用，需要先部署并启动 [CloudGameManager](https://github.com/Neroliu/CloudGameManager)（默认监听 `15080`，建议仅监听 `127.0.0.1` 或受控内网并配置高强度 `CGM_ACCESS_TOKEN`），再在插件配置里填好 CloudGameManager 服务端地址（`CGMServerUrl`）与访问令牌（`CGMAccessToken`）。
> 网页登录与个人任务配置链接还需要把对外 HTTPS 反代地址（`CGMPublicUrl`）指向插件内置用户网页服务（`CGMWebHost` / `CGMWebPort`，默认 `0.0.0.0:15081`，端口设 `0` 关闭），否则不会生成外链。

> [!WARNING]
> 云游戏自动化可能违反游戏服务条款并存在账号风控 / 封禁风险，使用即表示由用户自行承担全部风险；登录凭证保存在 Bot 部署者自建的 CloudGameManager 服务端，请仅在信任的私人 Bot 上使用。

## 功能

- **统一对接 CloudGameManager**：鸣潮（`okww`）、崩坏：星穹铁道（`m7a`）、明日方舟：终末地（`okef`）、异环（`oknte`）、原神 BetterGI（`bgi`）、绝区零 OneDragon（`zod`）六款云游戏的任务与登录会话统一进入全局串行队列。
- **钱包 / 免费时长切换**：发送 `<游戏>钱包时长` 或 `<游戏>免费时长` 切换该账号优先使用钱包/付费时长或免费时长（如 `zod钱包时长`）。
- **重复排队去重与队列进度**：同一用户对同一游戏重复提交运行指令不会重复入队；`<触发词>截图` 在截图不可用时改为显示云端与本地队列进度。
- **群聊与私聊安全网页登录**：群聊发起登录会 @ 本人发送一次性 HTTPS 链接；网页端支持扫码 / 手机号验证码 / 账号密码 / 完美通行证 / 人机验证；首次打开需设置 4 位数字密码锁定浏览器会话，可选 4 位群聊确认码二次校验。
- **每用户独立每日任务配置网页**：发送 `<游戏>任务配置` 或 `cg配置 [游戏]` 获取个人专属链接，自由勾选 / 排序每日任务与参数。
- **自动每日定时任务**：按游戏配置每日执行时间、单任务超时与云游戏排队超时，到点自动入队并推送通知。
- **内置管理控制台**：在 AstrBot 插件详情页打开「云游戏助手」管理控制台视图即可使用，全新浅色 / 深色界面主题。左侧导航分为首页、游戏控制台、账号与自动每日、全局队列、系统与设置，原单页控制台完整保留为「旧版控制台」；首页展示运行概览（连接、版本、安装与运行数量、账号与队列状态）与全部游戏调度概览卡片网格，点击任意游戏可进入游戏控制台；游戏控制台用官方图标卡片切换游戏（图标在左、中英文名在右、启停开关在最右），所选游戏的运行状态、安装 / 更新 / 重启 / 卸载、传输模式与每日调度集中在同一舞台卡片（未安装只显示「安装游戏」、已安装只显示「更新游戏」），舞台背景使用对应游戏的主题色渐变并向左渐隐；系统与设置页可配置 CloudGameManager 连接、迁移旧版绑定、检查自更新，并修改插件设置。进入控制台会自动检查 CloudGameManager 新版本，有更新时在页面顶部横幅提示，可前往更新或稍后提醒。
- **旧版直连 SRA / OK-WW 适配器**（已废弃，默认关闭）：兼容未迁移用户，配置 `CGMServerUrl` 后自动停用以免 `okww` 指令冲突。

## 指令

管理员指 AstrBot 配置中的管理员（`admins_id`）或插件配置「管理员用户 ID」（`CGAdminIds`）里的用户；各游戏的触发词可在管理控制台按游戏修改。

### 全局总控（默认 `cg`）

| 指令 | 权限 | 说明 |
|------|------|------|
| `cg游戏` | 全部 | 查看 CloudGameManager 支持的云游戏及安装 / 调度状态 |
| `cg登录 <游戏> [别名]` / `cg重新登录 <游戏> [别名]` | 全部 | 获取一次性安全网页登录链接（群聊 / 私聊均支持） |
| `cg任务配置 [游戏]` / `cg配置 [游戏]` | 全部 | 获取个人专属每日任务网页配置链接 |
| `cg运行 <游戏> [别名]` | 全部 | 按个人配置提交每日任务至共享队列 |
| `cg确认 <4位码>` | 全部 | 开启群聊二次确认时提交确认码 |
| `cg重置密码` / `cg忘记密码` | 全部 | 无需验证重置 4 位网页安全密码 |
| `cg队列` / `cg状态` | 全部 | 查看全局共享队列状态（非管理员自动脱敏他人 QQ） |
| `cg取消 [序号/#ID]` / `cg停止` / `cg强停` | 全部 | 取消排队或停止当前任务 |
| `cg清空队列` / `cg强停全部` / `cg立即自动每日` | 管理员 | 全局队列与定时控制 |
| `cg帮助` | 全部 | 查看帮助图 |

### 分游戏快捷指令（默认触发词：`okww` / `m7a` / `okef` / `oknte` / `bgi` / `zod`）

| 指令 | 权限 | 说明 |
|------|------|------|
| `<触发词>登录 [别名]` / `<触发词>重新登录 [别名]` | 全部 | 网页登录（群聊与私聊） |
| `<触发词>任务配置` / `<触发词>配置` | 全部 | 打开个人专属每日任务配置网页 |
| `<触发词>用户列表 [全部]` / `<触发词>切换 <序号/别名>` / `<触发词>解绑 <序号/别名>` | 全部 | 管理已绑定账号 |
| `<触发词>运行 [序号/别名]` / `<触发词>单任务 <任务ID> [别名]` | 全部 | 运行每日或单个任务 |
| `<触发词>开启自动每日 [别名]` / `<触发词>关闭自动每日 [别名]` / `<触发词>自动每日列表` | 全部 | 自动每日订阅 |
| `<触发词>钱包时长 [别名]` / `<触发词>免费时长 [别名]` | 全部 | 切换该账号优先使用钱包/付费时长或免费时长 |
| `<触发词>状态` / `<触发词>停止` / `<触发词>取消排队` / `<触发词>截图` | 全部 | 查看状态、停止或查看实时画面 |
| `<触发词>立即自动每日` / `<触发词>日志 [条数]` | 管理员 | 手动触发自动每日、查看日志 |

旧版直连的 `sra*` / `okww*` 指令在启用旧版适配器时可用，发送 `<触发词>帮助` 查看完整说明。

## 配置

### 基础

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| CloudGameManager 服务端地址（`CGMServerUrl`） | string | 空 | CloudGameManager HTTP 地址，如 `http://127.0.0.1:15080`；填写后自动接管全部云游戏 |
| CloudGameManager 访问令牌（`CGMAccessToken`） | string | 空 | CloudGameManager 的 `CGM_ACCESS_TOKEN` Bearer 令牌 |
| 对外 HTTPS 反代地址（`CGMPublicUrl`） | string | 空 | 网页登录与个人任务配置链接的对外地址，留空将拒绝生成外链 |
| 全局队列指令触发词（`CGTrigger`） | string | `cg` | 全局总控指令触发词，修改后需重载插件 |
| 管理员用户 ID（`CGAdminIds`） | list | 空 | 填写的用户与 AstrBot 管理员一样可使用管理指令，每项一个用户 ID |

### 网页登录与个人配置

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| 内置用户网页服务监听地址（`CGMWebHost`） | string | `0.0.0.0` | 内置网页服务监听地址，反代部署建议填 `127.0.0.1` |
| 内置用户网页服务监听端口（`CGMWebPort`） | int | `15081` | 内置网页服务端口，`0` 表示关闭 |
| 一次性网页登录有效期(秒)（`CGMLoginTTL`） | int | `300` | 登录链接有效期（60~1800 秒） |
| 登录链接附带二维码图片（`CGMLoginQR`） | bool | `false` | 开启后登录链接附带二维码 |
| 群聊登录开启4位确认码二次校验（`CGMGroupLoginRequireConfirm`） | bool | `false` | 群聊登录完成后需发送 `cg确认 <4位码>` 才写入绑定 |
| 个人每日任务配置链接有效期(秒)（`CGMConfigTTL`） | int | `600` | 个人配置链接有效期（120~3600 秒） |

### 帮助图

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| 帮助图配色主题（`CGHelpTheme`） | string | `红黑` | 帮助图配色：`红黑` 或 `蓝紫` |
| 帮助图字体文件路径（`CGHelpFontPath`） | string | 空 | 留空使用内置思源黑体；可填自定义中文字体文件绝对路径 |

### 高级

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| CloudGameManager 任务轮询间隔(秒)（`CGMPollInterval`） | float | `5.0` | 后台轮询队列任务状态的间隔 |
| CloudGameManager 请求超时(秒)（`CGMRequestTimeout`） | float | `30.0` | CloudGameManager HTTP 接口超时 |

### 已废弃

旧版直连 SRA / OK-WW 适配器已废弃，仅用于未迁移用户过渡，建议改用 CloudGameManager。

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| 启用旧版直连 SRA / OK-WW 适配器（已废弃）（`EnableLegacyDirectAdapters`） | bool | `false` | 强制启用已废弃的旧版直连适配器 |

<details>
<summary>旧版直连 SRA（9 项）</summary>

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| [已废弃] SRA服务端地址（`SRAServerUrl`） | string | 空 | StarRailAssistant 服务端 HTTP 地址 |
| [已废弃] SRA访问令牌（`SRAAccessToken`） | string | 空 | SRA 服务端 X-Access-Token 鉴权令牌 |
| [已废弃] SRA指令触发词（`SRATrigger`） | string | `sra` | SRA 助手指令触发词 |
| [已废弃] SRA模板配置名（`SRATemplateConfig`） | string | `Default` | 为扫码用户自动创建配置时复制的模板配置名 |
| [已废弃] SRA任务轮询间隔(秒)（`SRAPollInterval`） | float | `10.0` | 轮询每日任务状态的间隔 |
| [已废弃] SRA扫码轮询间隔(秒)（`SRAQrPollInterval`） | float | `3.0` | 扫码登录期间轮询二维码与登录状态的间隔 |
| [已废弃] SRA请求超时(秒)（`SRARequestTimeout`） | float | `15.0` | 请求 SRA 服务端的超时秒数 |
| [已废弃] SRA每日任务超时时间(分钟)（`SRATaskTimeoutMinutes`） | int | `30` | 单个每日/单项任务最长运行分钟数 |
| [已废弃] SRA自动每日时间设置（`SRAAutoDailyTime`） | list | `[6, 0]` | 每天自动执行 SRA 每日任务的时间 [时, 分] |

</details>

<details>
<summary>旧版直连 OK-WW（12 项）</summary>

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| [已废弃] OK-WW服务端地址（`OKWWServerUrl`） | string | 空 | ok-wuthering-waves Headless 服务端 HTTP 地址 |
| [已废弃] OK-WW访问令牌（`OKWWAccessToken`） | string | 空 | OK-WW 服务端 `OKWW_ACCESS_TOKEN` 鉴权令牌 |
| [已废弃] OK-WW指令触发词（`OKWWTrigger`） | string | `okww` | OK-WW 助手指令触发词 |
| [已废弃] OK-WW网页登录域名（`OKWWLoginUrl`） | string | 空 | 旧版 OK-WW 网页登录对外反代地址 |
| [已废弃] OK-WW登录使用合并转发（`OKWWLoginForward`） | bool | `true` | 私聊发送网页登录链接时是否采用合并转发消息 |
| [已废弃] OK-WW登录发送二维码（`OKWWLoginQR`） | bool | `false` | 开启后将网页登录链接渲染为二维码图片发送 |
| [已废弃] OK-WW网页登录有效期(秒)（`OKWWLoginTTL`） | int | `300` | 一次性网页登录链接的有效秒数 |
| [已废弃] OK-WW默认每日任务列表（`OKWWDefaultTasks`） | list | `["DailyTask"]` | 执行 okww运行 或自动每日时默认执行的任务列表 |
| [已废弃] OK-WW任务轮询间隔(秒)（`OKWWPollInterval`） | float | `10.0` | 轮询 OK-WW 任务状态的间隔 |
| [已废弃] OK-WW请求超时(秒)（`OKWWRequestTimeout`） | float | `30.0` | 请求 OK-WW 服务端的超时秒数 |
| [已废弃] OK-WW任务超时时间(分钟)（`OKWWTaskTimeoutMinutes`） | int | `30` | 单个 OK-WW 任务最长运行分钟数 |
| [已废弃] OK-WW自动每日时间设置（`OKWWAutoDailyTime`） | list | `[4, 30]` | 每天自动执行 OK-WW 每日任务的时间 [时, 分] |

</details>

## 其它

**内置用户网页服务**：群聊登录页与个人任务配置页是匿名访问的外链，由插件进程内的网页服务提供，页面路径前缀 `/api/cloudgameuid/u`（CloudGameManager）与 `/api/cloudgameuid/okww`（旧版 OK-WW）；`CGMPublicUrl` 可直接填 `http://<服务器IP>:15081`，或反向代理到 `https://bot.example.com`。
