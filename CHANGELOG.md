# Changelog

## [Unreleased]

### 修复
- 帮助图在缺少中文字体的环境中文字会显示为方块：改为使用随插件内置的思源黑体，并可用 `CGHelpFontPath` 指定自定义字体

### 变更
- 管理控制台视图在 AstrBot 插件页的显示名称改为「云游戏助手」

## v0.1.0 (2026-12-23)

> 首个版本：CloudGameUID 的 AstrBot 版

### 新增

- **CloudGameManager 统一云游戏后端**：接入 CloudGameManager 后支持鸣潮（`okww`）、崩坏：星穹铁道（`m7a`）、明日方舟：终末地（`okef`）、异环（`oknte`）、原神 BetterGI（`bgi`）五款云游戏，全部任务进入全局共享串行队列。
- **安全网页登录**：群聊或私聊发送登录指令获得一次性 HTTPS 链接，网页端支持扫码 / 手机号验证码 / 账号密码 / 完美通行证 / 人机验证，首次打开需设置 4 位数字密码；可选群聊 4 位确认码二次校验（`CGMGroupLoginRequireConfirm`）。
- **每用户每日任务配置网页**：发送 `<游戏>任务配置` / `cg配置` 获取个人专属链接，自由勾选与排序每日任务并修改任务参数；链接有效期可配（`CGMConfigTTL`）。
- **自动每日定时任务**：按游戏配置每日执行时间与超时时间，到点自动入队并推送通知。
- **云游戏管理控制台视图**：在 AstrBot 插件详情页打开，可配置 CloudGameManager 连接、安装 / 更新 / 启停 / 卸载云游戏、修改各游戏每日时间与超时、管理绑定账号、迁移旧版绑定、检查 CloudGameManager 自更新。
- **内置用户网页服务**：网页登录与个人任务配置页面由插件内置服务提供，可通过 `CGMWebHost` / `CGMWebPort` 配置监听地址与端口，`CGMPublicUrl` 填写对外地址。
- **帮助图**：`cg帮助` 返回帮助图，支持红黑 / 蓝紫两套配色（`CGHelpTheme`）。
- **旧版直连 SRA / OK-WW 适配器**（已废弃，默认关闭）：`EnableLegacyDirectAdapters` 打开后兼容旧版直连服务端。
