# SIG 日常开发命令

> 维护规则：开发命令、端口、启动方式有任何变化，都要同步更新本文件。
>
> 最近更新：2026-12-14 · 阶段 4b-2：演示 / 真实模式开关 `NEWS_MODE`、切换到真实新闻的步骤（第 5 节）与 `clear_demo` 清理命令；没有新迁移。此前 · 阶段 4b-1：新增迁移 `0004`、AI 处理命令 `run_pipeline`（第 5 节，会花钱，先用 `--dry-run`）与 `.env` 中的筛选 / 撰写模型配置；后端新增依赖 trafilatura，拉代码后跑 `uv sync`。此前 · 2026-12-07 · 阶段 4a：新增迁移 `0003` 与抓取命令（第 5 节）；后端新增依赖，拉代码后跑 `uv sync`。此前 · 2026-12-03 · 阶段 3b：填了 OpenAI key 后 sig 对话调用真实模型（说明见第 2 节）。此前 · 阶段 3a：新增迁移 `0002`（拉代码后跑 `alembic upgrade head`）、大模型配置（`.env` 中的 `OPENAI_*`，可不填）与月度用量命令。此前 · 阶段 2d-2：`pnpm dev` 改连真实后端（需先启动后端）；演示数据模式与集成测试命令；e2e 端口 5175 / 5174 / 8002。

## 1. 概览

| 部分 | 怎么运行 | 地址 / 端口 |
|---|---|---|
| 数据库 | Docker：PostgreSQL 16 + pgvector | `localhost:5433`（避开本机 Homebrew PostgreSQL 占用的 5432） |
| 后端 | 本机运行：`uv run uvicorn` | `http://127.0.0.1:8001`（接口文档 `/docs`；避开本机其他项目常用的 8000） |
| 前端 | 本机运行：`pnpm dev` | `http://127.0.0.1:5173`（`/api` 代理到 8001） |
| 测试专用 | Playwright 自动启动，跑完自动关闭 | 5175（演示数据 e2e）；5174 + 8002 + 库 `sig_e2e`（集成 e2e） |

- 开发库的数据存在 Docker 数据卷 `sig_pgdata` 里，**不在项目文件夹中**；随时可以用种子脚本重建。
- `pnpm dev` 默认连接真实后端（`frontend/.env.development` 设置了 `VITE_SIG_API=http`），所以**先启动后端**。只想看演示数据、不开后端：`cd frontend && VITE_SIG_API=mock pnpm dev`。
- 所有命令都从仓库根目录 `SIG/` 出发；需要进入子目录时写在命令里。

## 2. 第一次在这台电脑上准备环境

```bash
# 1. 必备工具（已安装可跳过）：Docker Desktop、uv、Node.js、pnpm
brew install uv pnpm node
#    Docker Desktop 从官网安装：https://www.docker.com/products/docker-desktop/

# 2. 本地环境变量（只需一次；.env 不进 git）
cp .env.example .env
#    可选（阶段 3 起）：在 OpenAI 后台自行创建 API key，填入 .env 的 OPENAI_API_KEY，并按当时定价选 OPENAI_MODEL。
#    不填也能开发：sig 对话保持演示回复；自动化测试从不联网。
#    填了以后（3b 起）sig 对话会真实调用 OpenAI、按 token 计费；用 python -m app.scripts.llm_usage 查用量。
#    4b-1 起可另设 OPENAI_FILTER_MODEL（筛选，建议便宜模型）与 OPENAI_WRITER_MODEL（撰写），不填都用 OPENAI_MODEL。
#    改了 .env 要重启后端才生效。集成测试（pnpm test:integration）启动的后端会清空 key，始终是演示回复。

# 3. 安装依赖
cd backend && uv sync && cd ..
cd frontend && pnpm install && pnpm exec playwright install chromium && cd ..
```

## 3. 每天开始开发

```bash
# 1. 打开 Docker Desktop（或命令行启动），等它就绪
open -a Docker

# 2. 只启动数据库（不要用不带服务名的 docker compose up）
docker compose up -d db
docker compose ps                     # db 显示 healthy 即可

# 3. 把数据库表结构升级到最新（拉了新代码后尤其要跑；4b-1 起最新为 0004）
cd backend && uv run alembic upgrade head

# 4. 写入 / 补齐演示数据（重复执行不会产生重复数据）
uv run python -m app.scripts.seed_demo
#    演示新闻超过 24 小时会从信息流消失；想让它们回到"最近"就加 --reset（已收藏的不受影响）
uv run python -m app.scripts.seed_demo --reset

# 5. 启动后端（改代码自动重启；新开一个终端窗口运行）
uv run uvicorn app.main:app --reload --port 8001
#    检查：curl http://127.0.0.1:8001/api/health    → {"status":"ok","database":"ok"}

# 6. 启动前端（再新开一个终端窗口；数据来自第 5 步的后端）
cd frontend && pnpm dev
#    浏览器打开 http://127.0.0.1:5173
#    不想开后端、只看演示数据：VITE_SIG_API=mock pnpm dev
```

## 4. 跑测试

```bash
# 后端：数据库测试需要 db 在运行（docker compose up -d db）
cd backend && uv run pytest                     # 全部
cd backend && uv run pytest tests/db -v         # 只跑数据库相关
cd backend && uv run pytest -k "SD or seed"     # 按名字筛选

# 前端
cd frontend && pnpm test                        # 单元 / 组件 / 页面测试
cd frontend && pnpm test:e2e                    # 端到端·演示数据（自动在 5175 启动 mock 模式，不需要后端和 Docker）
cd frontend && pnpm test:integration            # 集成·真实后端：需要 db 在运行；自动重建 sig_e2e、启动后端 8002 与前端 5174
cd frontend && pnpm exec tsc -b && pnpm lint    # 类型检查与代码检查
```

## 5. 数据库常用操作

```bash
# 进入数据库命令行（\dt 看表，\q 退出）
docker compose exec db psql -U sig -d sig

# 改了 backend/app/models/ 之后，生成新的迁移文件（生成后一定要人工检查再提交）
cd backend && uv run alembic revision --autogenerate -m "描述这次改动"

# 查看当前版本 / 回退一步 / 回到空库
cd backend && uv run alembic current
cd backend && uv run alembic downgrade -1
cd backend && uv run alembic downgrade base

# 查看某月大模型用量（UTC；不写 --month 为本月）：调用次数、失败次数、输入 / 输出 token
cd backend && uv run python -m app.scripts.llm_usage --month 2026-12

# 真实信息源（4a）：添加 14 个推荐的 RSS 源（重复运行不会重复添加），再抓取一次
# 只存进 raw_items 表，不调用模型、不花钱，网页暂无变化；结果也显示在管理页的"上次抓取"
cd backend && uv run python -m app.scripts.add_starter_sources
cd backend && uv run python -m app.scripts.fetch_sources

# AI 处理（4b-1）：筛选 → 需要时抓原文 → 撰写 → 存成文章。会调用真实模型并花钱（需要 .env 里的 key 与模型名）
# 先用 --dry-run 小批量试跑：照常调用模型（用量照记），但不写文章、不改条目状态，只把结果打印出来
cd backend && uv run python -m app.scripts.run_pipeline --limit 10 --dry-run
cd backend && uv run python -m app.scripts.run_pipeline --limit 10    # 确认质量后再真正写入
cd backend && uv run python -m app.scripts.llm_usage                  # 看看花了多少 token

# 切换到真实新闻（4b-2，只需一次）：
# 1) 在仓库根目录 .env 加 NEWS_MODE=live（需要已填好 OPENAI_* 模型配置）
# 2) 预览要删除的演示数据，确认后加 --apply 执行（已收藏的演示文章保留在收藏夹）
cd backend && uv run python -m app.scripts.clear_demo
cd backend && uv run python -m app.scripts.clear_demo --apply
# 3) 先用命令行处理积压的待处理条目（第一次可能要 10 分钟左右，终端里能看到每一条的结果）
cd backend && uv run python -m app.scripts.run_pipeline
# 4) 重启后端；以后点网页页眉的"更新"（或打开网页时超过 8 小时自动更新）= 抓取 RSS + AI 处理新条目
#    更新失败时，把鼠标停在页眉的"更新失败 · 重试"上可以看到原因（例如额度不足）
# 想回到演示数据：把 NEWS_MODE 改回 demo（或删掉这一行），重启后端，再运行 seed_demo（真实模式下 seed_demo 会拒绝运行）

# 彻底清空开发库重来（会删除全部开发数据！）
docker compose down -v && docker compose up -d db
cd backend && uv run alembic upgrade head && uv run python -m app.scripts.seed_demo
```

## 6. 每天结束

```bash
# 停掉后端 / 前端：在各自终端按 Ctrl+C
docker compose stop        # 停数据库，数据保留（下次 docker compose up -d db 即可）
```

## 7. 提交代码

```bash
git status                       # 看改了什么
git add -A
git commit -m "feat: 简要描述"
git push
```

## 8. 常见问题

| 现象 | 原因与解决 |
|---|---|
| `Cannot connect to the Docker daemon` | Docker Desktop 没开：`open -a Docker`，等几秒再试 |
| `port 5433 ... already in use` | 有别的服务占用 5433：`lsof -nP -iTCP:5433` 查是谁 |
| 后端测试提示"无法连接测试数据库" | 先 `docker compose up -d db` |
| `relation "xxx" does not exist` | 表结构没升级：`cd backend && uv run alembic upgrade head` |
| 信息流是空的 | 演示内容超过 24 小时：`uv run python -m app.scripts.seed_demo --reset` |
| 页面显示"信息流加载失败"、"领域加载失败" | `pnpm dev` 连的是后端：确认第 5 步的后端在跑（`curl http://127.0.0.1:8001/api/health`）；或改用 `VITE_SIG_API=mock pnpm dev` |
| `pnpm test:integration` 启动失败 | 先 `docker compose up -d db`；确认 8002、5174 没被占用（`lsof -nP -iTCP:8002`） |
| 8001 或 5173 端口被占用 | `lsof -nP -iTCP:8001`（或 5173）找到进程；若是别的项目，关掉它或给 SIG 换端口（同时改 `frontend/vite.config.ts` 的代理） |
| 健康检查返回奇怪的 404 | 访问的端口上跑的不是 SIG（例如别的项目占用 8000）；确认用的是 8001 |

## 9. 总结

日常顺序：**打开 Docker → 启动数据库 → 升级表结构 → 写演示数据 → 启动后端 → 启动前端**（前端默认连后端；`VITE_SIG_API=mock` 可只看演示数据）。测试前确保数据库在运行；改了数据模型就生成迁移并人工检查。
