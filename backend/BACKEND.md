# SIG 后端设计文档

> 维护规则：后端任何文件的新增、删除、改名，以及接口、调用链、数据表、测试的变化，都要**在同一次改动里**更新本文件。状态列如实标注：✅ 已实现 ／ 📝 计划中。测试状态标注：⬜ 未运行 ／ ✅ 通过 ／ ❌ 失败。
>
> 最近更新：2026-12-02 · 阶段 0 完成；阶段 2a 完成（表结构、迁移、演示数据；23 项测试通过）；阶段 2b 完成（读取类接口；共 37 项测试通过）。开发命令见 [../docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md)。

## 1. 概览

后端负责所有数据与 AI 能力：信息源管理、内容采集与 AI 整理、文章与收藏存储、sig 对话、活动搜索。前端只通过 `/api/*` 访问它；密钥只存在后端环境变量中。SIG 的定位是用户与所有信息源之间的 AI 编辑层。

| 项目 | 选择 |
|---|---|
| 语言 / 运行时 | Python 3.12（uv 管理依赖与虚拟环境） |
| Web 框架 | FastAPI（自动文档：`/docs`） |
| 数据库访问 | SQLAlchemy 2.1（同步）+ psycopg 3 驱动 |
| 数据库 | PostgreSQL 16 + pgvector；开发时在 Docker 中（宿主机端口 5433），上线用云端托管 PostgreSQL |
| 迁移 | Alembic 1.20（`alembic/versions/`） |
| 配置 | pydantic-settings：环境变量优先，其次仓库根目录 `.env` |
| 定时任务 | APScheduler（阶段 4 引入） |
| 测试 | pytest + httpx（FastAPI TestClient）；数据库测试用独立库 `sig_test` |

运行方式：开发时后端**直接在本机**运行（`uv run uvicorn app.main:app --reload --port 8001`；8000 常被本机其他项目占用），只有数据库在 Docker 中。阶段 0 的后端 Dockerfile 与 compose 中的 backend 服务已删除，阶段 6 部署时按目标平台重新编写。

## 2. 目录结构

```
backend/
├─ BACKEND.md                 本文档
├─ .python-version            固定 Python 3.12
├─ pyproject.toml / uv.lock   依赖与 pytest 配置
├─ alembic.ini                Alembic 配置（连接串不写在这里）
├─ alembic/
│  ├─ env.py                  选择数据库（显式传入 > app 配置）与模型元数据
│  ├─ script.py.mako          新迁移文件模板
│  └─ versions/0001_core_tables.py   阶段 2a 的 10 张表
├─ app/
│  ├─ main.py                 应用入口
│  ├─ core/                   config.py 配置、clock.py 当前时间、errors.py 业务错误
│  ├─ db/session.py           Engine、Session 工厂、数据库检查
│  ├─ api/                    路由：deps、errors、health、domains、feed、articles、collections
│  ├─ schemas/                Pydantic 接口模型（camelCase 输出）
│  ├─ services/               业务逻辑：freshness、headlines、feed、articles、collections
│  ├─ repositories/           查询：domains、articles、analyses、collections、refresh_runs
│  ├─ models/                 ORM 模型（每个文件一组表）
│  ├─ demo/                   演示内容（纯数据）与幂等种子写入
│  └─ scripts/seed_demo.py    命令行：写入演示数据
└─ tests/
   ├─ conftest.py             测试库夹具（sig_test，事务回滚）
   ├─ test_health.py          B1、B2
   ├─ test_config.py          B3、B4
   ├─ test_session.py         B5
   ├─ test_demo_content.py    DC1
   ├─ test_freshness.py       FR1
   ├─ test_headlines.py       HL1–HL4
   ├─ test_schemas.py         SC1
   ├─ api/                    接口测试（conftest：演示数据 + 固定时间 + 依赖覆盖）
   │  ├─ test_domains_and_feed.py           A1–A4
   │  └─ test_articles_and_collections.py   A5–A8
   └─ db/                     需要数据库的测试
      ├─ factories.py         造数据与"期望违反约束"辅助
      ├─ test_database_env.py I1、I2
      ├─ test_migrations.py   M1–M3
      ├─ test_constraints.py  DB1–DB8
      └─ test_seed.py         SD1–SD4
```

分层：`api/`（路由）→ `services/`（业务）→ `repositories/`（查询）→ `models/`（表），只能沿箭头方向依赖；`schemas/` 供 api 使用，`core/` 可被任何层使用。业务错误定义在 `core/errors.py`，因此 services 不依赖 api。

## 3. 文件职责

| 文件 | 状态 | 主要函数 / 对象 | 职责 |
|---|---|---|---|
| `app/main.py` | ✅ | `create_app()`、`app` | 创建 FastAPI 实例并注册路由；不连数据库 |
| `app/core/config.py` | ✅ | `Settings`、`get_settings()`、`REPO_ROOT_ENV_FILE` | 读 `DATABASE_URL`（必填）、`TEST_DATABASE_URL`（可选）、`DB_CONNECT_TIMEOUT_SECONDS`（默认 3）；环境变量优先，其次仓库根目录 `.env`；缺必填项立即报错 |
| `app/db/session.py` | ✅ | `make_engine()`、`get_engine()`、`check_db()`、`make_session_factory()` | Engine（带连接超时、全进程共用）；`check_db` 执行 `SELECT 1` 不抛异常；Session 工厂 `expire_on_commit=False` |
| `app/api/health.py` | ✅ | `HealthResponse`、`get_db_checker()`、`health()` | `GET /api/health`，数据库检查经 `Depends` 注入 |
| `app/models/base.py` | ✅ | `Base`、`NAMING_CONVENTION`、`created_at_column()`、`updated_at_column()` | 声明式基类；约束命名规范（迁移中的约束名稳定）；带时区的时间戳列 |
| `app/models/domain.py` | ✅ | `Domain` | 领域（用户增删改查，删除＝归档） |
| `app/models/source.py` | ✅ | `Source`、`source_domains`、`SOURCE_KINDS`、`FETCH_STATUSES` | 信息源总表与领域标签 |
| `app/models/article.py` | ✅ | `EventCluster`、`Article`、`ArticleSource`、`ArticleAnalysis`、`CONTENT_TYPES` | 事件聚类、文章、原文链接、深度分析缓存 |
| `app/models/collection.py` | ✅ | `Collection`、`CollectionItem`、`SYSTEM_COLLECTION_NAME` | 收藏文件夹与其中的文章（含备注） |
| `app/models/refresh_run.py` | ✅ | `RefreshRun`、`RUN_STATUSES`、`RUN_TRIGGERS` | 后台更新记录 |
| `app/models/__init__.py` | ✅ | 汇总导出 | 让 Alembic 与测试看到全部表 |
| `alembic/env.py` | ✅ | `resolve_database_url()`、`run_migrations_online()` | 迁移连接：显式传入的 `sqlalchemy.url`（测试）优先，否则读 app 配置 |
| `alembic/versions/0001_core_tables.py` | ✅ | `upgrade()`、`downgrade()` | 建 / 删 10 张表与全部约束、索引（autogenerate 后人工审阅） |
| `app/demo/demo_content.py` | ✅ | `DEFAULT_DOMAINS`、`DEMO_SOURCES`、`build_demo_articles(now)`、`demo_cluster_id()`、`CONTENT_TYPE_CODES` | 纯数据：7 个默认领域（含 AI 分类说明）、8 个演示信息源、17 篇演示文章（与前端 mockData 一致，时间相对 now） |
| `app/demo/seed.py` | ✅ | `seed_demo()`、`ensure_default_domains()`、`ensure_system_collection()`、`ensure_demo_sources()`、`upsert_demo_articles()`、`SeedSummary` | 幂等写入；`reset` 只刷新未收藏的演示文章；不动用户自建数据与归档状态 |
| `app/scripts/seed_demo.py` | ✅ | `main(argv)` | `uv run python -m app.scripts.seed_demo [--reset]`，一个事务内写入并打印摘要 |
| `app/core/clock.py` | ✅ | `get_now()` | 当前 UTC 时间；作为依赖注入，测试可固定 |
| `app/core/errors.py` | ✅ | `AppError`、`NotFoundError` | 业务错误（带状态码与稳定错误代码） |
| `app/api/deps.py` | ✅ | `get_db()`、`DbSession`、`Now` | 每请求一个 Session（结束关闭、未提交回滚）；写库的 service 自行 `commit()`，保证响应前已落库 |
| `app/api/errors.py` | ✅ | `register_error_handlers()`、`error_response()` | 统一 `{"error": {code, message, details?}}`：AppError、422 validation_error（含逐项 loc）、框架 404 not_found、未预料 500 internal_error |
| `app/api/domains.py` · `feed.py` · `articles.py` · `collections.py` | ✅ | 各路由函数 | 只做参数校验与调用 service，再转成接口模型 |
| `app/schemas/common.py` | ✅ | `CamelModel` | 输出 camelCase、可从 ORM 读取、代码中仍用 snake_case |
| `app/schemas/domain.py` · `article.py` · `feed.py` · `collection.py` · `errors.py` | ✅ | `DomainOut`、`DomainRef`、`ArticleOut`、`article_to_out()`、`AnalysisOut`、`ArticleCollectionsOut`、`FeedOut`、`CollectionOut`、`CollectionItemOut`、`ErrorResponse` | 接口模型；内容类型返回代码 news / curated / people，领域返回 `{slug, name, mark}`，中文显示由前端映射 |
| `app/services/freshness.py` | ✅ | `is_within_24h()`、`feed_window()` | 与前端 `lib/freshness.ts` 相同规则（含 24h、容忍未来 5 分钟） |
| `app/services/headlines.py` | ✅ | `pick_headlines(articles, now, domain_order)` | 与前端 `lib/headlines.ts` 相同规则，按启用领域顺序 |
| `app/services/feed.py` | ✅ | `get_feed()`、`list_domains()`、`FeedResult` | 组装信息流：SQL 窗口过滤 → 头版 → 上次成功更新时间 |
| `app/services/articles.py` | ✅ | `get_article()`、`get_or_create_analysis()`、`AnalysisGenerator`、`DemoAnalysisGenerator`、`get_analysis_generator()` | 文章读取；分析懒生成并缓存（生成器可替换，阶段 3 换 LLM） |
| `app/services/collections.py` | ✅ | `list_collections()`、`list_items()`、`collection_ids_for_article()` | 收藏夹读取（增删改在 2c） |
| `app/repositories/*.py` | ✅ | `domains.list_active`、`articles.list_feed_candidates / get / with_relations`、`analyses.get / insert_if_absent`、`collections.list_with_item_counts / get / list_items / collection_ids_for_article`、`refresh_runs.latest_succeeded_finished_at` | 只写查询；文章一律预加载领域、聚类、原文链接（避免 N+1）；分析写入用 ON CONFLICT DO NOTHING |

## 4. 数据表（阶段 2a，迁移 `0001`）

| 表 | 字段 | 约束与删除规则 |
|---|---|---|
| `domains` | `id` uuid、`slug`、`name`、`description`、`mark`、`sort_order`、`archived_at`、`created_at`、`updated_at` | `slug` 唯一；未归档领域 `name` 唯一（部分唯一索引 `uq_domains_active_name`）。默认 slug：`ai / tech / github / finance / us-china / sports / film` |
| `sources` | `id`、`name`、`url`、`kind`、`enabled`、`is_general`、`notes`、`last_fetched_at`、`last_fetch_status`、`last_fetch_error`、`created_at`、`updated_at` | `url` 唯一；`kind ∈ {rss, github, web, other}`；`last_fetch_status` 为空或 `ok / failed` |
| `source_domains` | `source_id`、`domain_id` | 复合主键；两端删除均 CASCADE |
| `event_clusters` | `id`、`latest_development_at`、`created_at` | 向量字段阶段 4 再加 |
| `articles` | `id` 文本、`domain_id`、`content_type`、`title`、`summary`、`key_points` jsonb、`published_at`、`first_seen_at`、`event_cluster_id`、`importance_score`、`reading_minutes`、`is_demo`、`created_at` | `content_type ∈ {news, curated, people}`；重要度 0–10；阅读时长 > 0；领域与聚类外键 RESTRICT；索引 (content_type, published_at)、domain_id、event_cluster_id |
| `article_sources` | `id`、`article_id`、`source_id`、`url`、`publisher`、`title`、`published_at`、`retrieved_at` | 随文章 CASCADE；信息源删除时 `source_id` SET NULL |
| `article_analyses` | `article_id`（主键）、`analysis`、`open_questions`、`generator`、`is_demo`、`created_at` | 随文章 CASCADE |
| `collections` | `id`、`name`、`description`、`is_system`、`sort_order`、`created_at`、`updated_at` | `name` 唯一；最多一个系统文件夹（`uq_collections_single_system`），即"稍后阅读" |
| `collection_items` | `collection_id`、`article_id`、`added_at`、`note` | 复合主键；随文件夹 CASCADE；**被收藏的文章不可删除**（RESTRICT）。ORM 上有只读的 `article` 关系（2b 加入，不改表结构） |
| `refresh_runs` | `id`、`status`、`triggered_by`、`started_at`、`finished_at`、`new_article_count`、`error_message` | `status ∈ {running, succeeded, failed}`；`triggered_by ∈ {auto, manual}`；同时最多一条 running（`uq_refresh_runs_single_running`） |

内容类型在库中与接口中都用英文代码（news / curated / people），中文显示名由前端映射（2b 确认）。

## 5. 接口

错误统一为 `{"error": {"code", "message", "details"?}}`；`code` 取值：`not_found`、`validation_error`、`method_not_allowed`、`internal_error`。

| 方法 | 路径 | 状态 | 返回 |
|---|---|---|---|
| GET | `/api/health` | ✅ | 200 `{"status":"ok","database":"ok"}`；数据库不可用 503 |
| GET | `/api/domains` | ✅ | `DomainOut[]`：未归档领域，按 `sort_order`、名称 |
| GET | `/api/feed` | ✅ | `FeedOut`：`lastRunAt`（最近一次**成功**更新的完成时间，没有则 null）、`articles`（24h 内新闻与名人动态 + 全部精选文章，排除归档领域，时间倒序）、`headlines`（按领域顺序每领域一条） |
| GET | `/api/articles/{id}` | ✅ | `ArticleOut`（含原文链接、`latestDevelopmentAt`）；归档领域的文章仍可读；不存在 404 |
| GET | `/api/articles/{id}/analysis` | ✅ | `AnalysisOut`；首次请求生成并缓存（2b 为演示生成器）；不存在 404 |
| GET | `/api/articles/{id}/collections` | ✅ | `{collectionIds: []}`；文章不存在 404 |
| GET | `/api/collections` | ✅ | `CollectionOut[]`（含 `itemCount`）：系统文件夹在前，其余按 `sort_order`、名称 |
| GET | `/api/collections/{id}/items` | ✅ | `CollectionItemOut[]`：文章 + `addedAt` + `note`，最近加入在前；ID 非 UUID → 422；不存在 → 404 |

2c 计划（📝）：领域 / 信息源 / 收藏夹增删改查、`POST /api/refresh-runs`、`GET /api/refresh-runs/{id}`、`POST /api/events/search`、`POST /api/chat`。

## 6. 调用链

1. **健康检查**：`GET /api/health` → `get_db_checker()` → `get_engine()`（首次读取配置并建 Engine）→ `check_db(engine)` → 200 或 503。测试用 `dependency_overrides` 替换检查函数。
2. **建表 / 升级**：`uv run alembic upgrade head` → `alembic/env.py` 的 `resolve_database_url()`（未显式传入则用 `get_settings().database_url`）→ `0001_core_tables.upgrade()`。
3. **演示数据**：`uv run python -m app.scripts.seed_demo [--reset]` → `main()` → `make_engine` + `make_session_factory` → 一个事务内 `seed_demo(session, now=UTC 当前, reset)`：`ensure_default_domains` → `ensure_system_collection` → `ensure_demo_sources` → `upsert_demo_articles(build_demo_articles(now))` → 提交 → 打印摘要。
4. **信息流**：`GET /api/feed` → 依赖 `get_db`、`get_now` → `feed_service.get_feed(session, now)`：`feed_window(now)` → `articles_repo.list_feed_candidates`（SQL：窗口内 news / people + 全部 curated，排除归档领域，预加载关系）→ `pick_headlines(articles, now, 启用领域顺序)` → `refresh_runs_repo.latest_succeeded_finished_at` → 路由用 `article_to_out` 组装 `FeedOut`。
5. **深度分析**：`GET /api/articles/{id}/analysis` → 依赖 `get_analysis_generator`（2b 为 `DemoAnalysisGenerator`）→ `get_or_create_analysis`：`get_article`（不存在抛 `NotFoundError` → 处理器返回 404）→ 有缓存直接返回；否则 `generator.generate` → `insert_if_absent`（ON CONFLICT DO NOTHING）→ `commit` → 重新读取。
6. **收藏夹文章**：`GET /api/collections/{id}/items` → FastAPI 校验 UUID（失败 → 422 validation_error）→ `collections_service.list_items`（文件夹不存在 → 404）→ `collections_repo.list_items`（预加载文章与关系，最近加入在前）→ `CollectionItemOut[]`。
7. **数据库测试**：会话开始 `test_database_url` 夹具 → `resolve_test_database_url()`（`TEST_DATABASE_URL` 或把库名换成 `sig_test`）→ `ensure_test_database()`（连不上时提示先启动数据库并失败）→ Alembic 迁移到 head；每个测试 `db_session` 在外层事务中以保存点方式运行，结束回滚。

## 7. 测试清单

运行：先 `docker compose up -d db`，再 `cd backend && uv run pytest`。不请求数据库夹具的测试（B1–B5、DC1、FR1、HL1–HL4、SC1）不需要数据库。接口测试（A1–A8）用 `tests/api/conftest.py`：在回滚事务中写入演示数据（时间 2026-12-02 19:00 UTC），并覆盖 `get_db` 与 `get_now`。

### 7.1 不需要数据库

| 编号 | 文件 | 场景 | 期望 | 状态 |
|---|---|---|---|---|
| B1 | `tests/test_health.py` | 数据库检查被替换为"可用" | 200 ok/ok | ✅ 2026-12-02 |
| B2 | `tests/test_health.py` | 数据库检查被替换为"不可用" | 503 degraded/unreachable | ✅ 2026-12-02 |
| B3 | `tests/test_config.py` | 设置 `DATABASE_URL`，不设超时 | 读到该连接串（环境变量优先于 `.env`）；超时 3 | ✅ 2026-12-02 |
| B4 | `tests/test_config.py` | 环境变量与 `.env` 都没有 `DATABASE_URL`（`_env_file=None`） | `ValidationError` | ✅ 2026-12-02 |
| B5 | `tests/test_session.py` | 连接 `127.0.0.1:1`，超时 1 秒 | `check_db` 为 False，< 5 秒，不抛异常 | ✅ 2026-12-02 |
| FR1 | `tests/test_freshness.py` | 23h59m / 恰好 24h / 24h+1s / 未来 5 分钟 / 未来 5 分 1 秒；`feed_window` | 是 / 是 / 否 / 是 / 否；窗口为 (now−24h, now+5min) | ✅ 2026-12-02 |
| HL1 | `tests/test_headlines.py` | 同领域多条 | 每领域最高分一条，按领域顺序 | ✅ 2026-12-02 |
| HL2 | `tests/test_headlines.py` | 只有部分领域有内容 | 缺失领域跳过 | ✅ 2026-12-02 |
| HL3 | `tests/test_headlines.py` | 同分 | 较新者胜 | ✅ 2026-12-02 |
| HL4 | `tests/test_headlines.py` | 过期新闻 / 精选 / 名人动态 / 空输入 | 只选 24h 内新闻；空输入 → [] | ✅ 2026-12-02 |
| SC1 | `tests/test_schemas.py` | `DomainRef`、`FeedOut` 输出 | camelCase；可从普通对象读取属性 | ✅ 2026-12-02 |
| DC1 | `tests/test_demo_content.py` | `build_demo_articles(now)` | 17 篇、覆盖 7 个领域、ID 不重复；新闻与名人动态仅 1 条超出 24h（`news-github-stale`）；都链接到演示信息源；聚类 ID 固定可复现；无时区的时间抛 `ValueError` | ✅ 2026-12-02 |

### 7.2 需要数据库（`sig_test`）

| 编号 | 文件 | 场景 | 期望 | 状态 |
|---|---|---|---|---|
| I1 | `tests/db/test_database_env.py` | 测试库在运行 | `check_db` 为 True | ✅ 2026-12-02 |
| I2 | `tests/db/test_database_env.py` | `CREATE EXTENSION IF NOT EXISTS vector`（随事务回滚） | 能查到 `vector` 扩展 | ✅ 2026-12-02 |
| M1 | `tests/db/test_migrations.py` | 迁移到 head | 10 张表都存在 | ✅ 2026-12-02 |
| M2 | `tests/db/test_migrations.py` | `downgrade base` 后再 `upgrade head` | 两步都成功；中间 10 张表全部不存在 | ✅ 2026-12-02 |
| M3 | `tests/db/test_migrations.py` | autogenerate 对比模型与数据库 | 差异为空 | ✅ 2026-12-02 |
| DB1 | `tests/db/test_constraints.py` | 领域重复 slug / 未归档重名 / 归档后同名 | 前两者被拒；归档后可建同名 | ✅ 2026-12-02 |
| DB2 | `tests/db/test_constraints.py` | 信息源重复 url / 非法 kind | 都被拒 | ✅ 2026-12-02 |
| DB3 | `tests/db/test_constraints.py` | 删除有标签、被原文链接引用的信息源 | 标签删除；链接保留且 `source_id` 为空 | ✅ 2026-12-02 |
| DB4 | `tests/db/test_constraints.py` | 非法类型 / 重要度 11 / 阅读时长 0 / 无领域 | 各自被拒 | ✅ 2026-12-02 |
| DB5 | `tests/db/test_constraints.py` | 一篇文章进两个文件夹；同夹重复；删除已收藏文章；删除文件夹 | 多文件夹可以；重复被拒；删文章被拒；删文件夹只删关系 | ✅ 2026-12-02 |
| DB6 | `tests/db/test_constraints.py` | 第二个系统文件夹 | 被拒 | ✅ 2026-12-02 |
| DB7 | `tests/db/test_constraints.py` | 第二条 running / 多条 succeeded | 前者被拒，后者可以 | ✅ 2026-12-02 |
| DB8 | `tests/db/test_constraints.py` | 删除未收藏且有分析的文章 | 分析一起删除 | ✅ 2026-12-02 |
| SD1 | `tests/db/test_seed.py` | 空库写入 | 7 个领域顺序与 slug 正确；"稍后阅读"系统文件夹；8 个信息源各带 1 个领域标签；17 篇演示文章、17 个聚类、17 条原文链接且都关联信息源；摘要计数正确 | ✅ 2026-12-02 |
| SD2 | `tests/db/test_seed.py` | 连续写入两次 | 行数不变，第二次计数全为 0 | ✅ 2026-12-02 |
| SD3 | `tests/db/test_seed.py` | 收藏 1 篇后两天后 `reset` | 已收藏的时间不变；其余刷新（16 篇）；总数不变 | ✅ 2026-12-02 |
| SD4 | `tests/db/test_seed.py` | 自建领域 / 信息源 / 文件夹 + 归档默认领域"影视"后再 seed 与 reset | 全部保留；归档状态不变；不新增重复领域 | ✅ 2026-12-02 |

### 7.3 接口测试（需要数据库）

| 编号 | 文件 | 场景 | 期望 | 状态 |
|---|---|---|---|---|
| A1 | `tests/api/test_domains_and_feed.py` | `GET /api/domains`；归档"影视"后再请求 | 7 个按顺序、字段 camelCase；归档后 6 个 | ✅ 2026-12-02 |
| A2 | `tests/api/test_domains_and_feed.py` | `GET /api/feed`；再加一条成功和一条更晚的失败更新记录 | 16 篇（无过期新闻、7 篇精选）、时间倒序、内容类型为代码、领域为 `{slug,name,mark}`、全部演示；7 条头版按领域顺序且 AI 为 `news-ai-agents`；`lastRunAt` 先为 null，后为成功那条的完成时间 | ✅ 2026-12-02 |
| A3 | `tests/api/test_domains_and_feed.py` | 归档"影视"后 `GET /api/feed` | 文章与头版中都没有影视 | ✅ 2026-12-02 |
| A4 | `tests/api/test_domains_and_feed.py` | 插入发布于 −24h、−24h1s、+5m、+6m 的新闻 | 前后两端在窗口内的出现，其余不出现 | ✅ 2026-12-02 |
| A5 | `tests/api/test_articles_and_collections.py` | 文章详情；不存在的文章；未知路由；归档领域的文章 | 字段齐全（最新进展晚于发布）；两种 404 都是统一格式；归档领域文章仍 200 | ✅ 2026-12-02 |
| A6 | `tests/api/test_articles_and_collections.py` | 连续两次请求分析；不存在的文章 | 首次生成（demo、isDemo）；第二次内容相同且库中只有 1 行；404 | ✅ 2026-12-02 |
| A7 | `tests/api/test_articles_and_collections.py` | 文件夹列表与文件夹内文章；不存在的文件夹；非 UUID | 系统文件夹在前、数量 0 / 2；文章按加入时间倒序并带备注；404 not_found；422 validation_error（loc 指向 collection_id） | ✅ 2026-12-02 |
| A8 | `tests/api/test_articles_and_collections.py` | 文章在两个文件夹中 / 不在任何文件夹 / 不存在 | 返回两个 ID / 空列表 / 404 | ✅ 2026-12-02 |

### 7.4 手动验证（按 docs/DEVELOPMENT.md 第 3 节在开发库执行，2026-12-02 ✅）

| 操作 | 结果 |
|---|---|
| `uv run alembic upgrade head` | 升级到 `0001 (head)` |
| `seed_demo` 第一次 / 第二次 / `--reset` | 领域 +7、系统文件夹新建、信息源 +8、文章新增 17 → 全部 0 → 刷新 17 |
| `uvicorn --port 8001` + `curl /api/health` | 200 `{"status":"ok","database":"ok"}` |
| 2b：`curl` 开发库上的 `/api/domains`、`/api/feed`、`/analysis`、不存在的文章、`/api/collections` | 7 个领域；16 篇文章、7 条头版、`lastRunAt` 为 null；分析 generator=demo；统一格式 404；只有"稍后阅读"系统文件夹 |

### 7.5 已知提示

- pytest 会出现 `StarletteDeprecationWarning`（TestClient 建议改用 `httpx2`），不影响结果。

## 8. 数据库与环境

| 项目 | 说明 |
|---|---|
| 容器 | `docker compose up -d db`，镜像 `pgvector/pgvector:pg16` |
| 端口 | 宿主机 `localhost:5433`（避开本机 Homebrew PostgreSQL 的 5432） |
| 数据 | Docker 数据卷 `sig_pgdata`（不在项目文件夹；`docker compose down -v` 会删除） |
| 账号 | 根目录 `.env`（不进 git）；模板 `.env.example` |
| 开发库 / 测试库 | `sig` / `sig_test`（测试自动创建并迁移） |
| 表结构 | Alembic 管理，当前版本 `0001` |

## 9. 总结

阶段 2a 打好数据地基：领域与信息源可由用户管理，文章只属于一个主领域，收藏永久保留，更新记录同一时间只有一条在跑——这些规则由数据库约束直接保证。演示数据可重复写入，为 2b 的读取接口提供真实的数据库数据。
