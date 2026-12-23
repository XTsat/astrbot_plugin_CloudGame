# astrbot_plugin_CloudGame

AstrBot 版 **云游戏统一自动化助手**（原 [CloudGameUID](https://github.com/XTsat/CloudGameUID)）。

对接 [CloudGameManager](https://github.com/Neroliu/CloudGameManager) 统一云游戏后端，支持 **鸣潮 (`okww`)**、**崩坏：星穹铁道 (`m7a`)**、**明日方舟：终末地 (`okef`)**、**异环 (`oknte`)**、**原神 BetterGI (`bgi`)** 五款云游戏的统一安装、全局共享串行队列、群聊/私聊安全网页登录与每用户独立的每日任务配置网页。

> [!WARNING]
> **账号风险与安全免责声明**
> 1. 本插件用于对接 CloudGameManager 托管的云游戏自动化服务端。**自动化脚本可能违反游戏服务条款并存在账号风控/封禁风险**，使用即表示由用户自行承担全部风险。
> 2. 玩家登录后的 Cookie 与会话**持久化存储于 Bot 部署者自建的 CloudGameManager 服务端**，并非官方服务器。**强烈建议仅在自己或完全信任的私人/亲友 Bot 上使用**，切勿在不可信的公共群 Bot 中绑定主力账号。

---

## 功能

- **统一对接 CloudGameManager**：全部任务与登录会话进入全局串行队列与共享 Chromium 调度。
- **群聊与私聊统一安全网页登录**：群聊发起登录会 `@本人` 发送一次性 HTTPS 链接；支持扫码 / 手机号验证码 / 账号密码 / 完美通行证 / 人机验证滑块；首次打开需设置 4 位数字密码锁定浏览器会话；可选 4 位群聊确认码二次校验。
- **每用户独立每日任务配置网页**：发送 `<游戏>任务配置` 或 `cg配置 [游戏]` 获取个人专属链接，自由勾选/排序每日任务与参数。
- **自动每日定时任务**：按游戏配置每日执行时间与超时时间，到点自动入队并推送通知。
- **管理控制台（WebUI 视图）**：在 AstrBot 插件详情页打开「云游戏管理控制台」视图 —— 连接配置与连通测试、游戏商店一键安装/更新/启停/卸载、分游戏每日时间与超时配置、已绑定账号管理、CloudGameManager 自更新、旧版绑定迁移。
- **旧版直连 SRA / OK-WW 适配器**（已废弃，默认关闭）：兼容未迁移用户，配置 `CGMServerUrl` 后自动停用以免 `okww` 指令冲突。

---

## 安装

1. 部署并启动 [CloudGameManager](https://github.com/Neroliu/CloudGameManager)（默认监听 `15080` 端口，建议仅监听 `127.0.0.1` 或受控内网，并配置高强度 `CGM_ACCESS_TOKEN`）。
2. 在 AstrBot 中安装本插件（WebUI 插件市场/上传，或把本仓库克隆到 `AstrBot/data/plugins/astrbot_plugin_CloudGame`），依赖 `httpx>=0.27.2`。
3. 在 AstrBot 插件详情页的「设置」中配置：
   - **CloudGameManager 服务端地址（`CGMServerUrl`）**：如 `http://127.0.0.1:15080`
   - **CloudGameManager 访问令牌（`CGMAccessToken`）**：CloudGameManager 的 `CGM_ACCESS_TOKEN`
   - **对外 HTTPS 反代地址（`CGMPublicUrl`）**：内置用户网页服务的对外地址（如 `https://bot.example.com`）。留空将拒绝生成网页登录与个人配置外链。
4. 打开插件详情页里的 **「云游戏管理控制台」** 视图：
   - 在云游戏商店下拉框中选择游戏并点击安装；
   - 在每日调度里配置各游戏的执行时间、超时时间、触发词与默认任务。

### 内置用户网页服务

群聊登录页与个人任务配置页是匿名访问的外链，因此插件会在进程内启动一个独立网页服务（默认 `0.0.0.0:15081`，由 `CGMWebHost` / `CGMWebPort` 控制，端口设 `0` 可关闭）。

- 直接访问：`CGMPublicUrl` 填 `http://<服务器IP>:15081`
- 反代部署（推荐）：用 Nginx/Caddy 把 `https://bot.example.com` 反代到 `http://127.0.0.1:15081`，`CGMPublicUrl` 填 `https://bot.example.com`

登录/配置网页的路径前缀为 `/api/cloudgameuid/u`（CloudGameManager 用户页）和 `/api/cloudgameuid/okww`（旧版 OK-WW 页）。

### 数据目录

插件数据保存在 `AstrBot/data/plugin_data/astrbot_plugin_CloudGame/`（绑定、用户 4 位网页密码哈希、每日调度、任务 Schema 缓存、自动每日推送订阅等），重装插件不会丢。

---

## 配置

### 基础

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| 全局队列指令触发词（`CGTrigger`） | string | `cg` | 全局总控指令触发词（`cg队列` / `cg登录` / `cg配置` / `cg强停` / `cg帮助`），修改后需重载插件 |
| 帮助图配色主题（`CGHelpTheme`） | string | `红黑` | 帮助图配色：红黑（高级简约）或 蓝紫（深空蓝紫），即时生效 |
| CloudGameManager 服务端地址（`CGMServerUrl`） | string | `""` | CloudGameManager HTTP 地址；填写后自动接管全部云游戏 |
| CloudGameManager 访问令牌（`CGMAccessToken`） | string | `""` | `CGM_ACCESS_TOKEN` Bearer 令牌（已脱敏） |
| 对外 HTTPS 反代地址（`CGMPublicUrl`） | string | `""` | 群聊登录页与个人任务配置页的对外地址（必填才能生成外链） |
| 内置用户网页服务监听地址（`CGMWebHost`） | string | `0.0.0.0` | 内置网页服务监听地址，反代部署建议 `127.0.0.1` |
| 内置用户网页服务监听端口（`CGMWebPort`） | int | `15081` | 内置网页服务端口，`0` 表示关闭 |
| 一次性网页登录有效期(秒)（`CGMLoginTTL`） | int | `300` | 登录链接有效期（60~1800 秒） |
| 登录链接附带二维码图片（`CGMLoginQR`） | bool | `false` | 开启后登录链接附带二维码 |
| 群聊登录开启4位确认码二次校验（`CGMGroupLoginRequireConfirm`） | bool | `false` | 群聊登录完成后需发送 `cg确认 <4位码>` 才写入绑定 |
| 个人每日任务配置链接有效期(秒)（`CGMConfigTTL`） | int | `600` | 个人配置链接有效期（120~3600 秒） |

### 高级

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| CloudGameManager 任务轮询间隔(秒)（`CGMPollInterval`） | float | `5.0` | 后台轮询队列任务状态的间隔 |
| CloudGameManager 请求超时(秒)（`CGMRequestTimeout`） | float | `30.0` | CloudGameManager HTTP 接口超时 |
| 启用旧版直连 SRA / OK-WW 适配器（已废弃）（`EnableLegacyDirectAdapters`） | bool | `false` | 强制启用已废弃的旧版直连适配器 |

### 旧版直连配置（已废弃）

<details>
<summary>[已废弃] 旧版直连 SRA / OK-WW 配置（21 项）</summary>

旧版直连 StarRailAssistant（`SRAServerUrl` / `SRAAccessToken` / `SRATrigger` / `SRATemplateConfig` / `SRAPollInterval` / `SRAQrPollInterval` / `SRARequestTimeout` / `SRATaskTimeoutMinutes` / `SRAAutoDailyTime`）与旧版直连 OK-WW（`OKWWServerUrl` / `OKWWAccessToken` / `OKWWTrigger` / `OKWWLoginUrl` / `OKWWLoginForward` / `OKWWLoginQR` / `OKWWLoginTTL` / `OKWWDefaultTasks` / `OKWWPollInterval` / `OKWWRequestTimeout` / `OKWWTaskTimeoutMinutes` / `OKWWAutoDailyTime`）配置项全部保留在最下方分组中，仅用于未迁移用户的过渡兼容。

</details>

---

## 指令

命令触发词可在管理控制台按游戏修改；Bot 主人指 AstrBot 配置中的管理员（`admins_id`）。

### 全局总控（默认 `cg`）

| 指令 | 权限 | 说明 |
|------|------|------|
| `cg游戏` | 全部 | 查看 CloudGameManager 支持的云游戏及安装/调度状态 |
| `cg登录 <游戏> [别名]` / `cg重新登录 <游戏> [别名]` | 全部 | 获取一次性安全网页登录链接（群聊/私聊均支持） |
| `cg任务配置 [游戏]` / `cg配置 [游戏]` | 全部 | 获取个人专属每日任务网页配置链接 |
| `cg运行 <游戏> [别名]` | 全部 | 按个人配置提交每日任务至共享队列 |
| `cg确认 <4位码>` | 全部 | 开启群聊二次确认时提交确认码 |
| `cg重置密码` / `cg忘记密码` | 全部 | 无需验证重置 4 位网页安全密码 |
| `cg队列` / `cg状态` | 全部 | 查看全局共享队列（非主人自动脱敏他人 QQ） |
| `cg取消 [序号/#ID]` / `cg停止` / `cg强停` | 全部 | 取消排队或停止当前任务 |
| `cg清空队列` / `cg强停全部` / `cg立即自动每日` | 主人 | 全局队列与定时控制 |
| `cg帮助` | 全部 | 帮助图（渲染失败时回退文字帮助） |

### 分游戏快捷指令（默认触发词：`okww` / `m7a` / `okef` / `oknte` / `bgi`）

| 指令 | 权限 | 说明 |
|------|------|------|
| `<触发词>登录 [别名]` / `<触发词>重新登录 [别名]` | 全部 | 网页登录（群聊与私聊） |
| `<触发词>任务配置` / `<触发词>配置` | 全部 | 打开个人专属每日任务配置网页 |
| `<触发词>用户列表 [全部]` / `<触发词>切换 <序号/别名>` / `<触发词>解绑 <序号/别名>` | 全部 | 管理已绑定账号 |
| `<触发词>运行 [序号/别名]` / `<触发词>单任务 <任务ID> [别名]` | 全部 | 运行每日或单个任务 |
| `<触发词>开启自动每日 [别名]` / `<触发词>关闭自动每日 [别名]` / `<触发词>自动每日列表` | 全部 | 自动每日订阅 |
| `<触发词>状态` / `<触发词>停止` / `<触发词>取消排队` / `<触发词>截图` | 全部 | 查看状态、停止或查看实时画面 |
| `<触发词>立即自动每日`、`<触发词>日志 [条数]` | 主人 | 手动触发自动每日、查看日志 |

> 旧版直连 `sra*` / `okww*` 指令在启用旧版适配器时可用，说明见对应 `<触发词>帮助`。

---

## 测试

```bash
python3 -m unittest discover -s tests -v
```

---

## 许可证

GPL-3.0-or-later（沿用原 CloudGameUID 的 LICENSE）。
