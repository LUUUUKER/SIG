# SIG 项目说明

## 概览

SIG 是个人使用的 AI 新闻与活动阅读空间，助手名为 sig。设计基线与原始交接文档在 `sig-handoff/`（`prototype/index.html` 为唯一视觉基线）。本文件记录项目结构、已确认决策和协作规则；后续用户明确指令优先。

## 目录

| 路径 | 内容 |
|---|---|
| `sig-handoff/` | 设计交接包（只读参考；其中早晚报相关内容已被下方决策取代） |
| `frontend/` | React + TS + Vite；设计文档见 `frontend/FRONTEND.md` |
| `backend/` | FastAPI + SQLAlchemy + PostgreSQL（uv 管理依赖）；设计与测试清单见 `backend/BACKEND.md` |
| `docker-compose.yml` | 只运行开发数据库（Postgres 16 + pgvector，宿主机端口 5433）；后端在本机用 uv 运行 |
| `docs/DEVELOPMENT.md` | **日常开发命令**（按步骤：启动、迁移、演示数据、测试、提交、常见问题） |

## 已确认决策（2026-09-29）

- 网页应用；本地部署；暂不做登录；推送只做站内。
- **取消早晚报**，改为滚动 24h 信息流：打开网页时距上次更新超过 8h 自动更新（以后服务器每 8h 定时）；久未打开只抓最近 24h；新闻与名人动态限最近 24h，精选文章例外但不重复。
- 同一事件聚类；看过的事件有重大新进展标「更新」，上次访问后的新内容标「新」。
- 列表摘要在更新时批量生成；深度分析在打开详情时生成并缓存。
- 主题按洛杉矶时间自动（06:00–18:00 浅色），页眉可切 浅 / 深 / 自动。
- LLM 暂用 OpenAI，经 `LLMProvider` 适配层调用；每次调用记录 token 用量，上线前测算月成本并比价。
- 窄屏助手面板从页眉下方开始，页眉开关始终可达。
- 技术栈：React + Vite + TypeScript、React Router、TanStack Query、Zustand、CSS 变量 + CSS Modules；FastAPI、SQLAlchemy 2、Alembic、PostgreSQL + pgvector、APScheduler；Docker Compose；Vitest、RTL、Playwright、pytest。

## 已确认决策（2026-12-02，阶段 2 起）

- **定位**：SIG 是用户与所有信息源之间的 AI 编辑层——原始信息先经 SIG 筛选、蒸馏、整理、分类，再进入各板块；详情页可点开原文。
- **领域模块化**：领域（`domains`）由用户增删改查，默认预置 AI、科技、GitHub、金融、中美政治、体育、影视；`description` 供 AI 分类参考。删除＝归档（隐藏领域及其文章，可恢复，信息源上的该标签自动解除）。
- **信息源**（`sources`）：总表，用户增删改查；标签为 `general`（`is_general`）或领域（`source_domains` 多对多）。领域标签是**优先提示**而非硬限制；`general` 源可进入任一启用领域；不属于任何启用领域的内容被过滤并记录原因。
- 每篇文章只属于**一个主领域**；内容类型固定为新闻 / 精选文章 / 名人动态，由 AI 判断。
- 抓取频率沿用每 8 小时；阶段 4 先支持 RSS / Atom，原始条目（`raw_items`，含被过滤条目与原因）全部保留可追溯。
- 管理入口：左栏 MY EDITION 下新增"信息源与领域"管理页（表格增删改查）；阶段 3 起也可通过 sig 对话管理。
- **收藏夹**：稍后阅读与收藏合并为"收藏"，"稍后阅读"是系统默认文件夹（不可删）；◇ 一键存入稍后阅读，"收藏到…"可勾选多个文件夹并当场新建。一篇文章可在多个文件夹；文件夹先只做一层；每条收藏可写备注 `note`。删除文件夹只解除关系，不删文章。**收藏的文章永久保留**，不受 24h 窗口与领域归档影响。
- 阶段 2 数据：演示种子 + 演示采集器（DemoCollector），阶段 4 换成真实采集；看过的事件 / 上次访问 / 主题暂留浏览器本地；演示对话回复移到后端 `POST /api/chat`；后端测试用同一 Postgres 容器中的独立库 `sig_test`。
- 开发环境：数据库用 Docker（数据在 Docker 数据卷 `sig_pgdata`，不在项目文件夹），后端用 `uv run uvicorn --reload` 直接本机运行；最终数据库放云端托管 PostgreSQL，只需改 `DATABASE_URL`。

## 已确认决策（2026-12-07，阶段 4）

- **分批**：4a RSS 抓取与 `raw_items` → 4b AI 筛选与撰写（真实新闻上线）→ 4c 事件聚类与「更新」→ 4d 真实深度分析。每步单独存盘，一个源或一条失败不影响其他。
- **模型**：用 ChatGPT Pro 订阅每月附送的 API 额度（仍走 API key，不开自动充值）；筛选与聚类用便宜模型（gpt-6-luna），撰写、深度分析、聊天用 gpt-6.2-sol，流水线与聊天的模型分开配置。
- **同一事件**：向量（pgvector）找出相近的旧事件，再由 AI 判断；没有新内容只给原文章加来源链接，重大进展另成一篇并标「更新」。
- **原文**：列表摘要优先用 RSS 内容；通过筛选但 RSS 正文太短（约 300 字符以内）的，抓一次原文再写，抓不到就只写一句话、不编造。打开详情时抓原文写深度分析，抓不到就注明。不绕付费墙。
- **每源上限**：每次最多存最新 20 条，4b 上线后看是否漏掉重要内容再调。
- **精选文章**：信息流只显示最近 14 天（收藏的永久保留）；抓取时回看 7 天。
- **演示 / 真实**：用单独的开关切换，默认演示，填了 key 也不会自动开始抓取；切到真实时用脚本清掉未收藏的演示文章与演示信息源。
- **定时更新**（APScheduler）推迟到阶段 6。

## 协作规则

- 中文沟通，代码与专有名词用英文。
- 流程：讨论方案 → 文件职责、函数、调用链 → 测试设计 → 用户明确说"开始写代码"才实现 → 用户 review → 用户同意后才运行测试。测试失败先定位原因并说明方案，获许可再改。
- 每个文件开头写中英双语概览；每个函数写输入、输出、功能、步骤，步骤在代码旁标注。
- 变量名贴近真实含义。不擅自扩大范围或重构。
- **前端有任何结构、文件、状态、调用链变化，同步更新 `frontend/FRONTEND.md`；后端的文件、接口、调用链、数据表、测试变化，同步更新 `backend/BACKEND.md`（含测试运行状态）。**
- 不得把演示内容当真实新闻；不得宣称接入了未接入的服务；密钥只放后端 `.env`，不进 git。
- 不授权上线、付费、开通账户或执行真实推送。

## 常用命令

完整步骤见 [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)（命令或端口有变化时同步更新）。最常用的：

```bash
docker compose up -d db                                   # 只启动数据库（端口 5433）
cd backend && uv run alembic upgrade head                 # 升级表结构
cd backend && uv run python -m app.scripts.seed_demo      # 写入演示数据（--reset 刷新时间）
cd backend && uv run python -m app.scripts.llm_usage      # 大模型月度用量（--month YYYY-MM）
cd backend && uv run python -m app.scripts.fetch_sources   # 抓取一次 RSS（add_starter_sources 添加推荐源）
cd backend && uv run python -m app.scripts.run_pipeline --limit 10 --dry-run   # AI 筛选与撰写（花钱；去掉 --dry-run 才写入）
cd backend && uv run python -m app.scripts.clear_demo      # 切到 NEWS_MODE=live 后清理演示数据（预览；--apply 执行）
cd backend && uv run uvicorn app.main:app --reload --port 8001   # 后端 :8001
cd backend && uv run pytest                               # 后端测试（需要 db 在运行）
cd frontend && pnpm dev | pnpm test | pnpm test:e2e | pnpm test:integration   # 前端（dev 连后端；integration 需 db）
```

## 总结

先对齐方案，再分阶段实现。阶段：0 骨架 ✅ → 1 前端界面（演示数据）✅ → 2 后端数据层（2a–2f：表结构与演示数据、读取接口、增删改查、前端接入、管理页、收藏夹）→ 3 sig 对话 → 4 AI 编辑流水线 → 5 真实活动搜索 → 6 上线部署。
