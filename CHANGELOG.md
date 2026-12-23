# 更新日志

## v0.1.0

- 首次发布 AstrBot 版本：CloudGameUID 从 gsuid_core 插件移植为 AstrBot 插件（`astrbot_plugin_CloudGame`）。
- 全部指令改为 AstrBot 消息事件处理，触发词与别名保持不变（`cg` / `okww` / `m7a` / `okef` / `oknte` / `bgi` / 旧版 `sra`、`okww`）。
- 管理控制台改为 AstrBot 插件视图（`云游戏管理控制台`），通过插件 Web API 管理连接、游戏商店、每日调度与绑定账号。
- 群聊登录页与个人任务配置页改由插件内置网页服务提供（`CGMWebHost` / `CGMWebPort` 配置），`CGMPublicUrl` 指向对外地址。
- 帮助图改为本地 Pillow 渲染（红黑 / 蓝紫两套主题），渲染失败回退文字帮助。
- 数据迁移到 `data/plugin_data/astrbot_plugin_CloudGame/`；配置改为 AstrBot 插件配置（`_conf_schema.json`）。
- 自动每日推送订阅改为插件本地存储并通过 AstrBot 主动消息发送。
