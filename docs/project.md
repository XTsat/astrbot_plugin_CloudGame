# 项目结构与本项目细则

> 本文件是 [`../AGENTS.md`](../AGENTS.md) 的项目补充：目录结构、模块分工、数据流与运行时约定。模板通用细则见 `agent-docs/`。

---

## 目录

```
astrbot_plugin_CloudGame/
├── main.py                         # AstrBot 入口：CloudGameCommandFilter + 生命周期 + 装配
├── metadata.yaml                   # 插件元数据（version 为唯一版本源）
├── _conf_schema.json               # 由 cloudgameuid_config/config_default.py 生成
├── README.md / README_en.md        # 用户文档（中文为源，英文同步）
├── CHANGELOG.md                    # 变更日志
├── logo.png / LICENSE
├── assets/fonts/                   # 帮助图内置中文字体（思源黑体 SC + OFL 许可证）
├── views/console/                  # 「云游戏助手」管理控制台视图（AstrBot plugin_page）：左侧导航分页（概览 / 连接与更新 / 云游戏商店 / 每日调度 / 账号与自动每日 / 全局队列 / 设置 / 旧版控制台）
├── CloudGameUID/
│   ├── compat/                     # gsuid_core 调用面的 AstrBot 兼容层
│   │   ├── logger.py               #   转发 astrbot.api.logger
│   │   ├── config.py               #   StringConfig / GSC：读写 AstrBotConfig 嵌套分组
│   │   ├── event.py / bot.py       #   旧 Event / Bot 适配
│   │   ├── sv.py                   #   正则指令注册表（SV.on_regex）与 dispatch
│   │   ├── scheduler.py            #   按 时:分 的每日 cron 调度器
│   │   ├── subscribe.py            #   自动每日推送订阅（JSON 存储）
│   │   ├── segment.py / qr.py      #   消息段 / 二维码
│   │   └── paths.py                #   插件数据目录 data/plugin_data/astrbot_plugin_CloudGame
│   ├── cloudgameuid_config/        # 配置默认值（config_default.py）+ 读取函数（cg_config.py）
│   ├── cloudgameuid_core/          # 全局共享串行队列（coordinator）、适配器注册表
│   ├── cloudgameuid_manager/       # CloudGameManager 后端：客户端、会话、绑定、调度、网页控制器、管理台 API
│   ├── cloudgameuid_okww/          # [已废弃] 旧版直连 OK-WW 适配器
│   ├── cloudgameuid_sra/           # [已废弃] 旧版直连 SRA 适配器
│   ├── cloudgameuid_help/          # 帮助图（help.json + Pillow 本地渲染）
│   ├── cloudgameuid_webserver.py   # 内置用户网页服务（群聊登录页 / 任务配置页 / OK-WW 登录页）
│   └── utils/                      # sender、RESOURCE_PATH 等
├── docs/project.md                 # 本文件
├── agent-docs/                     # 模板细则页（随模板复制）
└── tests/                          # 随 CloudGameUID 移植的业务测试
```

## 模块分工

- `main.py`：`CloudGameUIDPlugin(Star)`。`initialize()` 绑定 `AstrBotConfig` / `Context`，导入 `cloudgameuid_core/manager/okww/sra` 注册指令，注册管理台 Web API（`astrobot_admin_api.py`，前缀 `/astrbot_plugin_CloudGame/admin/...`）、启动调度器与内置网页服务。
- 消息进入 `CloudGameCommandFilter`（只对命中 `compat.sv` 正则表的文本返回 True）→ `on_cloudgame_message` → `compat.sv.dispatch(bot, ev)` 按 priority 依次调用原 gsuid 风格的处理函数。
- `cloudgameuid_manager` 是主功能：CloudGameManager HTTP 客户端（client.py）、登录/任务网页控制器（user_web.py）、会话与排队（session.py）、绑定（bindings.py）、每日调度（schedules.py）、管理台控制器（admin_api.py）。
- `cloudgameuid_webserver.UserWebServer`：FastAPI + hypercorn，端口由 `CGMWebPort`（默认 15081）/ `CGMWebHost` 控制；承载需要匿名访问的一次性外链页面。

## 数据文件（`data/plugin_data/astrbot_plugin_CloudGame/`）

| 文件 | 内容 |
|---|---|
| `cgm_bindings.json` | 账号绑定与用户任务配置档 |
| `cgm_user_pins.json` | 网页 4 位密码哈希 |
| `cgm_game_schedules.json` | 各游戏每日调度与超时 |
| `cgm_schema_cache.json` | 任务 Schema 缓存 |
| `subscriptions.json` | 自动每日推送订阅（`compat.subscribe`） |
| `okww_bindings.json` / `sra_bindings.json` | [已废弃] 旧版直连绑定 |
| `temp/` | 临时二维码等 |

## 配置

- 默认值 / 描述唯一来源：`CloudGameUID/cloudgameuid_config/config_default.py`（`GSC` 子类）。
- `_conf_schema.json` 由它生成，按功能分五组：`basic`（基础）5 项、`web`（网页登录与个人配置）6 项、`help`（帮助图）2 项、`advanced`（高级，collapsed）2 项、`legacy`（已废弃）里放旧版总开关 + `sra` / `okww` 两个子组（各 collapsed）。
- 运行时读取走 `cg_config.cgconfig.get_config(KEY).data`（`compat.config.StringConfig` 在 `AstrBotConfig` 的嵌套分组里按叶子 key 递归查找）；写入走 `cgconfig.set_config(KEY, value)` → `AstrBotConfig.save_config()`。
- 新增配置项：`config_default.py` → 重新生成 `_conf_schema.json` → README 配置表 → 代码读取，四处同步。
