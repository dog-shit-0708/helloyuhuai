# Hello 余淮 — 微信陪伴角色聊天机器人

一个基于记忆系统的微信角色扮演聊天机器人，扮演《最好的我们》中的余淮。

## 核心功能

- **微信聊天** — 扫码登录后，在微信上跟机器人聊天
- **记忆系统** — 自动记住你说过的话，下次主动提起
- **人设稳定** — 按需加载余淮人设资料，不乱编剧情
- **回复简短** — 每条1-2句话，10-30字，像真人聊天

## 目录结构

```
helloyuhaui/
├── main.py                 # 主入口
├── src/
│   ├── config.py           # 配置加载
│   ├── role.py             # 余淮人设prompt
│   ├── memory.py           # 用户记忆（JSON存储）
│   ├── llm.py              # LLM调用（DeepSeek）
│   ├── ilink_adapter.py    # 微信iLink对接
│   └── references.py       # 按需加载人设资料
├── data/
│   ├── memory/             # 用户对话记录
│   ├── accounts/           # 微信登录凭证
│   └── reference/          # 人设参考资料
│       └── research/
├── .env                    # 配置文件（API Key等）
├── .env.example            # 配置模板
├── requirements.txt        # Python依赖
├── test_quick.py           # 快速测试
└── README.md
```

## 快速开始

### 1. 安装依赖

```powershell
pip install openai requests python-dotenv
```

### 2. 配置API Key

复制 `.env.example` 为 `.env`，填入你的DeepSeek API Key：

```
LLM_API_KEY=你的API_KEY
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-chat
LLM_BASE_URL=https://api.deepseek.com
```

> 没有DeepSeek Key？去 https://platform.deepseek.com 注册获取。也可以换成其他模型（OpenAI、OpenRouter等），改 `.env` 里的配置就行。

### 3. 本地聊天测试

```powershell
python main.py
```

输入你想说的话，跟余淮聊天。输入 `/quit` 退出，`/clear` 清空记忆。

### 4. 接入微信

```powershell
python main.py --weixin
```

首次运行会弹出二维码，用微信扫码登录。之后会自动进入监听模式，别人给你的机器人发微信消息，它就会自动回复。

> 如果之前登录过，第二次启动不用再扫码。想重新登录加 `--login` 参数：
> ```powershell
> python main.py --weixin --login
> ```

## 微信模式说明

### iLink 微信对话开放平台

本项目通过腾讯官方的 [iLink 微信对话开放平台](https://ilinkai.weixin.qq.com) 接入微信，不是非官方框架，不会被封号。

- Bot Token 有效期30天，到期需要重新扫码
- 每次收消息需要保存 `context_token` 才能回复
- 消息同步游标会自动持久化，重启不丢消息

### 回复长度控制

- 每条回复控制在1-2句话（10-30字）
- 超过30字自动拆成多条发送
- 括号动作描述（如「（笑）」「（挑眉）」）自动过滤

## 人设系统

### 按需加载

不会每次对话都加载全部资料。流程是：

```
用户发消息 → LLM判断是否涉及人设问题
  ├─ 日常聊天 → 不加载，省token
  └─ 问到人设 → 自动决定查哪份资料
       → 用LLM做摘要，提取最相关的3-5条
       → 注入回答prompt，约束回答以资料为准
```

### 参考资料文件

放在 `data/reference/research/` 下，共7份：

| 文件名 | 内容 |
|--------|------|
| 01-writings.md | 核心观点与思维模式 |
| 02-conversations.md | 对话模式与即兴反应 |
| 03-expression-dna.md | 表达方式与用词风格 |
| 04-external-views.md | 他人视角（耿耿、同学等眼中的余淮） |
| 05-decisions.md | 决策方式与行为逻辑 |
| 06-timeline.md | 人物时间线 |
| 07-framework-synthesis.md | 性格综合分析 |

## 主要命令

| 命令 | 说明 |
|------|------|
| `python main.py` | 本地聊天模式 |
| `python main.py --weixin` | 微信对接模式 |
| `python main.py --weixin --login` | 微信模式，强制重新登录 |

### 本地模式内部命令

| 输入 | 说明 |
|------|------|
| `/quit` | 退出 |
| `/clear` | 清空当前用户记忆 |
| `/info` | 查看记忆概览 |

## 技术栈

- Python 3.10+
- DeepSeek API（默认，可换）
- iLink 微信对话开放平台
- 本地JSON文件存储（无需数据库）
- requests + openai SDK

## 常见问题

**Q: 机器人答非所问怎么办？**
A: 检查 `.env` 里的 `LLM_API_KEY` 是否正确。默认用 `deepseek-chat` 模型，可以换成其他模型试试。

**Q: 微信消息收不到回复？**
A: 检查终端是否有 `[微信消息] xxx: xxx` 的日志。如果有消息进来但没回复，通常是网络问题或Bot Token过期，重新 `--login` 即可。

**Q: 机器人话太多怎么办？**
A: 代码里已经做了三层限制：prompt约束（10-30字）+ max_tokens=50 + 分段发送（每段30字）。如果还是太长，可以调小 `max_tokens` 参数。

**Q: 换到其他电脑怎么迁移？**
A: 复制整个 `helloyuhaui/` 文件夹，在新电脑安装依赖、配置 `.env` 即可。记忆文件和人设资料都在项目目录内，路径是相对路径。
