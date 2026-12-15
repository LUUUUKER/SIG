# SIG 后端设计文档

> 维护规则：后端任何文件的新增、删除、改名，以及接口、调用链、数据表、测试的变化，都要**在同一次改动里**更新本文件。状态列如实标注：✅ 已实现 ／ 📝 计划中。测试状态标注：⬜ 未运行 ／ ✅ 通过 ／ ❌ 失败。
>
> 最近更新：2026-12-02 · 阶段 0 完成；阶段 2a 完成（表结构、迁移、演示数据；23 项测试通过）；阶段 2b 完成（读取类接口，37 项测试通过）；阶段 2c-1 完成（增删改查，52 项测试通过）；阶段 2c-2 完成（后台更新、活动搜索、演示对话；共 63 项测试通过）。2026-12-03 · 阶段 2d-2：新增集成 e2e 后端入口 `app.scripts.e2e_backend` 与共用的数据库管理工具 `app/db/admin.py`（PE1–PE2 通过，共 66 项测试通过；conftest 改用共用函数后原有数据库测试全部通过）。2026-12-03 · 阶段 3a 完成（78 项测试通过）：大模型适配层 `app/llm/`（`LLMProvider` 接口、OpenAI 实现、测试用假实现、按配置创建）、`llm_calls` 用量表（迁移 `0002`）、`call_llm` 带用量记录的调用入口与月度用量脚本；此阶段还没有任何接口调用模型（3b 接入对话）。2026-12-03 · 阶段 3b 完成（87 项测试通过，新增 9 项）：`POST /api/chat` 接入模型——按页面组装编号材料、带最近 10 条历史、解析 [n] 引用、标注演示内容；未配置模型仍为演示回复；模型失败 → 503 `model_unavailable`；接口测试与集成 e2e 后端固定不调用真实模型。2026-12-03 · 阶段 3c-1 完成（97 项测试通过，新增 10 项；首次运行 MG2 的 3 项因测试辅助函数 `call(name, **arguments)` 与工具参数 `name` 重名而失败，改为只能按位置传的 `call(tool_name, /, **arguments)` 后全部通过）：对话管理的后端——适配层支持工具调用（严格模式），每次对话附 D / S 编号的管理清单与 7 个管理工具，模型的工具调用经校验后变成回复中的确认卡 `proposal`（可执行项 + 被拦下的项与原因）；后端不写数据，确认与执行在 3c-2 的前端完成；演示回复加上"对话管理需要连接模型"的说明。2026-12-07 · 阶段 4a 完成（115 项测试通过；真实抓取 14 个源全部成功，共 210 条）：抓取 RSS / Atom 存进 `raw_items`（迁移 `0003`，命令行 `fetch_sources`），推荐信息源脚本 `add_starter_sources`；不调用模型、网页暂无变化；OpenAI 重试 2 次改为 1 次（配合前端等 75 秒）。开发命令见 [../docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md)。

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
| 定时任务 | APScheduler（推迟到阶段 6 部署时引入；本地由"打开网页超过 8 小时自动更新"代替） |
| 大模型 | 官方 `openai` Python SDK（Responses API），经 `app/llm/` 适配层调用；key 与模型名只在后端 `.env`（3a） |
| 抓取（4a） | `httpx` 下载、`feedparser` 解析 RSS / Atom；`trafilatura` 从文章网页提取正文（4b-1） |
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
│  └─ versions/                0001_core_tables.py（阶段 2a 的 10 张表）、0002_llm_calls.py（3a 用量表）、0003_raw_items.py（4a 原始条目）、0004_raw_item_article.py（4b-1 条目指向文章）
├─ app/
│  ├─ main.py                 应用入口
│  ├─ core/                   config.py 配置、clock.py 当前时间、errors.py 业务错误
│  ├─ db/session.py           Engine、Session 工厂、数据库检查
│  ├─ api/                    路由：deps、errors、health、domains、sources、feed、articles、collections、refresh、events、chat
│  ├─ schemas/                Pydantic 接口模型（camelCase 输出）
│  ├─ services/               业务逻辑：common、freshness、headlines、feed、articles、domains、sources、collections、refresh、events、chat、llm_usage（3a）、chat_context / chat_prompt / citations（3b）、chat_tools / chat_management（3c-1）、fetching（4a）、news_filter / news_writer / news_pipeline（4b-1）
│  ├─ repositories/           查询：domains、sources、articles、analyses、collections、refresh_runs、raw_items（4a）
│  ├─ models/                 ORM 模型（每个文件一组表）
│  ├─ llm/                    大模型适配层（3a）：provider 接口与数据结构、openai_provider、fake_provider、factory
│  ├─ pipeline/               新闻流水线中不依赖数据库的步骤（4a）：feed_client 下载、feed_parser 解析、page_text 抓原文正文（4b-1）
│  ├─ demo/                   演示内容（纯数据）、幂等种子写入、演示采集器
│  ├─ db/admin.py             建库 / 重建一次性库 / Alembic 配置（测试与 e2e 共用）
│  └─ scripts/                命令行：seed_demo（写入演示数据）、e2e_backend（重建 sig_e2e 并启动后端）、llm_usage（月度用量，3a）、fetch_sources（抓取一次，4a）、add_starter_sources（添加推荐信息源，4a）、run_pipeline（AI 处理待处理条目，4b-1）
└─ tests/
   ├─ conftest.py             测试库夹具（sig_test，事务回滚）
   ├─ test_health.py          B1、B2
   ├─ test_config.py          B3、B4、CF3（4b-2）
   ├─ test_session.py         B5
   ├─ test_demo_content.py    DC1
   ├─ test_freshness.py       FR1
   ├─ test_headlines.py       HL1–HL4
   ├─ test_schemas.py         SC1
   ├─ test_e2e_backend.py     PE1、PE2
   ├─ test_llm_providers.py   LP1–LP3、CF1（3a）、LP4（3c-1）、LP5、CF2（4b-1，不联网）
   ├─ test_chat_prompt.py     CP1、CI1（3b）、CP2（3c-1，不联网）
   ├─ test_chat_management.py MG2–MG3（3c-1，不联网）
   ├─ test_feed_parser.py     FP1–FP2（4a，不联网）
   ├─ test_feed_client.py     FC1（4a，不联网）
   ├─ test_page_text.py       PT1（4b-1，不联网）
   ├─ test_news_filter.py     NF1–NF2（4b-1，不联网）
   ├─ test_news_writer.py     NW1（4b-1，不联网）
   ├─ api/                    接口测试（conftest：演示数据 + 固定时间 + 依赖覆盖）
   │  ├─ test_domains_and_feed.py           A1–A4
   │  ├─ test_articles_and_collections.py   A5–A8
   │  ├─ test_domains_write.py              DM1–DM5
   │  ├─ test_sources.py                    SR1–SR4
   │  ├─ test_collections_write.py          CL1–CL6
   │  ├─ test_refresh.py                    RF1–RF7
   │  ├─ test_events_and_chat.py            EV1–EV2、CH1–CH2
   │  └─ test_chat_llm.py                   CH3–CH6（3b）、CH7–CH8（3c-1，假模型）
   └─ db/                     需要数据库的测试
      ├─ factories.py         造数据与"期望违反约束"辅助
      ├─ test_database_env.py I1、I2
      ├─ test_migrations.py   M1–M4
      ├─ test_constraints.py  DB1–DB8
      ├─ test_seed.py         SD1–SD4
      ├─ test_llm_usage.py    LU1–LU3（3a）
      ├─ test_chat_context.py CT1–CT2（3b）
      ├─ test_chat_management.py MG1（3c-1）
      ├─ test_fetching.py     FS1–FS4（4a，不联网）
      ├─ test_starter_sources.py SS1（4a）
      ├─ test_news_pipeline.py NP1–NP4（4b-1，假模型，不联网）
      ├─ test_live_collector.py LC1（4b-2，假网络 + 假模型）
      └─ test_clear_demo.py   CD1、SD5（4b-2）
```

分层：`api/`（路由）→ `services/`（业务）→ `repositories/`（查询）→ `models/`（表），只能沿箭头方向依赖；`schemas/` 供 api 使用，`core/` 可被任何层使用，`pipeline/`（4a）不依赖数据库，供 repositories 与 services 使用。业务错误定义在 `core/errors.py`，因此 services 不依赖 api。

## 3. 文件职责

| 文件 | 状态 | 主要函数 / 对象 | 职责 |
|---|---|---|---|
| `app/main.py` | ✅ | `create_app()`、`lifespan()`、`recover_on_startup()`、`app` | 创建 FastAPI 实例（创建时不连数据库）；lifespan 在启动时把遗留的 running 更新标为失败，数据库不可用时只记日志、不阻止启动 |
| `app/core/config.py` | ✅ | `Settings`、`get_settings()`、`REPO_ROOT_ENV_FILE`、`NewsMode`、`is_demo_mode()`（4b-2） | 读 `DATABASE_URL`（必填）、`TEST_DATABASE_URL`（可选）、`E2E_DATABASE_URL`（可选，2d-2）、`DB_CONNECT_TIMEOUT_SECONDS`（默认 3）、`DEMO_REFRESH_DELAY_SECONDS`（默认 2）；3a 起：`OPENAI_API_KEY`（`SecretStr`，打印配置时不显示）、`OPENAI_MODEL`（无默认，用户按当时定价自选）、`LLM_TIMEOUT_SECONDS`（默认 30）、`LLM_MAX_OUTPUT_TOKENS`（默认 4000，4b-1 由 800 改来：思考过程也计入上限）；4b-1 起：`OPENAI_FILTER_MODEL`、`OPENAI_WRITER_MODEL`（可选，没填用 `OPENAI_MODEL`）、`NEWS_MIN_IMPORTANCE`（默认 5，范围 0–10）；4b-2 起：`NEWS_MODE`（demo 默认 / live，其他值报错），`is_demo_mode()` 作为路由依赖；环境变量优先，其次仓库根目录 `.env`；缺必填项立即报错 |
| `app/db/session.py` | ✅ | `make_engine()`、`get_engine()`、`check_db()`、`make_session_factory()` | Engine（带连接超时、全进程共用）；`check_db` 执行 `SELECT 1` 不抛异常；Session 工厂 `expire_on_commit=False` |
| `app/db/admin.py` | ✅ | `alembic_config(url)`、`ensure_database(url)`、`recreate_database(url)`、`BACKEND_DIR`、`DISPOSABLE_DATABASE_SUFFIXES` | 2d-2 从 `tests/conftest.py` 移出，测试与 e2e 共用：指向某库的 Alembic 配置；库不存在则创建（返回是否新建）；整库重建一次性库——库名不以 `_test` / `_e2e` 结尾时在连接前就拒绝，防止误删开发库 |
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
| `app/demo/demo_content.py` | ✅ | `DEFAULT_DOMAINS`、`DEMO_SOURCES`、`build_demo_articles(now)`、`build_refresh_articles(now, run_tag)`、`demo_cluster_id()`、`CONTENT_TYPE_CODES` | 纯数据：7 个默认领域（含 AI 分类说明）、8 个演示信息源、17 篇演示文章（与前端 mockData 一致，时间相对 now） |
| `app/demo/seed.py` | ✅ | `seed_demo()`、`ensure_default_domains()`、`ensure_system_collection()`、`ensure_demo_sources()`、`upsert_demo_articles()`、`write_demo_article()`、`SeedSummary` | 幂等写入；`reset` 只刷新未收藏的演示文章；不动用户自建数据与归档状态 |
| `app/scripts/seed_demo.py` | ✅ | `main(argv)`、`LIVE_MODE_REFUSAL_MESSAGE`（4b-2） | `uv run python -m app.scripts.seed_demo [--reset]`，一个事务内写入并打印摘要；4b-2 起返回退出码，真实模式（`NEWS_MODE=live`）下拒绝运行、返回 1 |
| `app/scripts/e2e_backend.py` | ✅ | `resolve_e2e_database_url()`、`prepare_e2e_database(url, now)`、`main(argv)`、`E2E_DATABASE_NAME` | 2d-2 集成 e2e 入口：`E2E_DATABASE_URL` 或把 `DATABASE_URL` 库名换成 `sig_e2e` → 整库重建 → 迁移 → 写入演示数据并记录一次"刚刚成功"的基线更新（避免打开网页就自动更新）→ 把 `DATABASE_URL` 指向 e2e 库、`OPENAI_API_KEY` 置空（3b：集成测试永远是演示回复，不因 `.env` 有 key 而联网）、清配置缓存 → `uvicorn.run`（默认 127.0.0.1:8002；`--prepare-only` 只准备）。由前端 `playwright.integration.config.ts` 的 webServer 调用；准备与启动放同一进程，是因为 Playwright 先启动 webServer、后执行 globalSetup；4b-2 起同时把 `NEWS_MODE` 设为 demo（`.env` 设了 live 也不影响集成测试） |
| `app/core/clock.py` | ✅ | `get_now()`、`Clock`、`get_clock()` | 当前 UTC 时间；`get_clock` 返回可多次调用的时钟，供后台任务在结束时取时间；均可在测试中替换 |
| `app/core/errors.py` | ✅ | `AppError`、`NotFoundError`、`ConflictError`、`ForbiddenError`、`InvalidInputError`、`ModelUnavailableError`（3b） | 业务错误：404 not_found、409 conflict、403 forbidden、422 validation_error（格式正确但违反业务规则）、503 model_unavailable（模型调用失败，3b）；3b 起 `AppError` 可带 `details`，原样放进错误响应 |
| `app/api/deps.py` | ✅ | `get_db()`、`DbSession`、`Now`、`IncludeDemo`（4b-2） | 每请求一个 Session（结束关闭、未提交回滚）；写库的 service 自行 `commit()`，保证响应前已落库；`IncludeDemo` = `is_demo_mode()`（测试可覆盖） |
| `app/api/errors.py` | ✅ | `register_error_handlers()`、`error_response()` | 统一 `{"error": {code, message, details?}}`：AppError（3b 起带上它的 details）、422 validation_error（含逐项 loc）、框架 404 not_found、未预料 500 internal_error |
| `app/api/domains.py` · `sources.py` · `feed.py` · `articles.py` · `collections.py` | ✅ | 各路由函数 | 只做参数校验与调用 service，再转成接口模型；PATCH 用 `model_dump(exclude_unset=True)` 只取请求中出现的字段（显式 null 忽略） |
| `app/schemas/common.py` | ✅ | `CamelModel`、`Name`、`Mark`、`ShortText`、`LongText`、`OrderUpdate` | 输出 / 输入均为 camelCase、可从 ORM 读取；字符串类型自动去首尾空白并限长（名称 1–64、标记 1–8、说明 ≤500、备注 ≤2000） |
| `app/schemas/domain.py` · `source.py` · `article.py` · `feed.py` · `collection.py` · `errors.py` | ✅ | 输出：`DomainOut`（2c-1 增加 `archivedAt`）、`DomainRef`、`SourceOut`、`SourceDomainTag`、`ArticleOut`、`article_to_out()`、`AnalysisOut`、`ArticleCollectionsOut`、`FeedOut`、`CollectionOut`、`CollectionItemOut`、`ErrorResponse`；输入：`DomainCreate / Update`、`SourceCreate / Update`（url 为 http(s)）、`CollectionCreate / Update`、`CollectionItemWrite`、`CollectionItemNoteUpdate`、`ArticleCollectionsUpdate` | 接口模型；内容类型返回代码 news / curated / people，领域返回 `{slug, name, mark}`，中文显示由前端映射 |
| `app/services/freshness.py` | ✅ | `is_within_24h()`、`feed_window()`、`CURATED_WINDOW`、`curated_since(now)`（4b-2） | 与前端 `lib/freshness.ts` 相同规则（含 24h、容忍未来 5 分钟）；精选文章在信息流中只留最近 14 天（含 14 天整） |
| `app/services/headlines.py` | ✅ | `pick_headlines(articles, now, domain_order)` | 与前端 `lib/headlines.ts` 相同规则，按启用领域顺序 |
| `app/services/feed.py` | ✅ | `get_feed(session, now, include_demo)`、`list_domains()`、`FeedResult` | 组装信息流：SQL 窗口过滤（4b-2：精选 14 天；`include_demo=False` 时不含演示文章）→ 头版 → 上次成功更新时间 |
| `app/services/articles.py` | ✅ | `get_article()`、`get_or_create_analysis()`、`AnalysisGenerator`、`DemoAnalysisGenerator`、`get_analysis_generator()` | 文章读取；分析懒生成并缓存（生成器可替换，阶段 3 换 LLM） |
| `app/services/refresh.py` | ✅ | `Collector`、`SessionScope`、`get_collector()`、`get_session_scope()`、`start_refresh()`、`run_refresh()`、`get_refresh_run()`、`recover_interrupted_runs()`、`INTERRUPTED_MESSAGE`、`LIVE_MODE_NEEDS_MODEL_MESSAGE`（4b-2） | 发起（已有 running 则返回它；并发时唯一约束兜底）；后台用自己的会话执行采集器，成功写 succeeded / 完成时间 / 新增数，失败先回滚再写 failed 与原因；启动修复。4b-2：`get_collector()` 按 `NEWS_MODE` 选择——demo → `DemoCollector`；live → `LiveCollector`（筛选 / 撰写模型按用途构建），缺模型 → `ModelUnavailableError`（503，不会退回演示采集器） |
| `app/services/events.py` | ✅ | `search_events()` | 返回 `not_connected`（阶段 5 接入真实来源），不伪造活动 |
| `app/services/chat.py` | ✅ | `ChatReplyResult`、`ChatResponder`（`reply(request, session, now)`）、`DemoChatResponder`、`LLMChatResponder(provider)`（3b）、`get_chat_responder()` | 未配置模型 → 演示回复（与前端 mockApi 文案一致，标注未连接模型，无引用）；已配置 → 组装材料 → 拼请求 → `call_llm`（记录用量）→ 解析引用；`LLMError` → `ModelUnavailableError`（`details: [{kind}]`，`from None`），不退回演示回复。3c-1：同时生成管理清单、请求带 7 个工具；`build_proposal` 把工具调用变成确认卡（核对网址用：历史中的用户消息 + 本条）；只有工具调用时正文用 `PROPOSAL_DEFAULT_TEXT` / `PROPOSAL_REJECTED_TEXT`；演示回复末尾加 `DEMO_MANAGEMENT_NOTE`（与前端 mockApi 一致）。4b-2：`LLMChatResponder(provider, include_demo)`，`get_chat_responder()` 传入 `is_demo_mode()` |
| `app/services/chat_context.py`（3b） | ✅ | `ChatMaterial`、`ChatContext`（`uses_demo_content`）、`build_chat_context(session, context_ref, now)`、`to_material()`、`feed_materials()`、`article_materials()`、`FEED_MATERIAL_LIMIT`（20）、`CLUSTER_SIBLING_LIMIT`（3）、`BRIEF_SUMMARY_MAX_CHARS`（200）、`ARTICLE_UNAVAILABLE_NOTE`、`EVENTS_NOTE` | 文章页：[1] 当前文章完整（摘要、要点、第一条原文出处、已缓存的深度分析）+ 同一事件其他文章最多 3 篇（简要、排除归档领域）；文章不存在 → 信息流材料 + 说明；归档领域的文章仍可讨论（收藏永久保留，与 A5 一致）。信息流页：24h 候选按重要度、发布时间倒序取前 20（简要）。活动页：无材料 + 活动未接入说明。4b-2：`build_chat_context(..., include_demo)`，信息流材料与信息流页规则一致（精选 14 天、真实模式不含演示文章） |
| `app/services/chat_prompt.py`（3b） | ✅ | `SYSTEM_RULES`、`DEMO_WARNING`、`format_local_time()`、`render_material()`、`render_materials()`、`build_llm_request(request, context, now)` | 消息顺序：system（规则 + 洛杉矶时间 + 用户所在页面）→ system（演示警告〔有演示材料时〕+ 说明 + 编号材料，演示材料标"（演示内容，不是真实新闻）"）→ 历史 → 本条消息；`purpose="chat"`。3c-1：`build_llm_request(..., snapshot=None)`——给了清单就加第三条 system（清单文本）并附 `MANAGEMENT_TOOLS`；规则第 6 条改为"用工具提出修改、等用户确认、只用清单编号、网址必须由用户给出" |
| `app/services/citations.py`（3b） | ✅ | `Citation`、`extract_citations(text, materials)`、`CITATION_PATTERN` | 解析 [n]：存在的编号保留、按首次出现排序、不重复；不存在的编号从正文删除；正文去首尾空白 |
| `app/services/chat_tools.py`（3c-1） | ✅ | `MANAGEMENT_TOOLS`、工具名常量 `CREATE_DOMAIN` 等 7 个、`object_schema()`、`nullable()` | 7 个管理工具（新建 / 修改 / 归档 / 恢复领域，新建 / 修改 / 删除信息源）；严格模式 JSON Schema：全部必填、无额外属性，null 表示不改；领域与信息源用清单编号 |
| `app/services/chat_management.py`（3c-1） | ✅ | `ManagementSnapshot`（`domain(ref)`、`source(ref)`）、`DomainEntry`、`SourceEntry`、`build_management_snapshot(session)`、`render_snapshot()`、`ProposedAction`、`RejectedAction`、`Proposal`、`build_proposal(tool_calls, snapshot, user_texts)`、`propose_*()` ×7、`MAX_PROPOSED_ACTIONS`（10） | 清单：领域按管理页顺序 D1…（启用在前、归档在后），信息源按名称 S1…。确认卡：编号换真实 ID；拦下的情况——编号不存在、已归档再归档、未归档却恢复、恢复或新建 / 改名与启用领域重名、没有改动、网址不是 http(s)、网址不在用户自己的消息里、网址与已有信息源重复、标签是已归档领域、（修改后）既非 general 又无标签、不支持的工具、必填为空、超过 10 项；`payload` 与现有接口请求体一致（camelCase）。不写数据库 |
| `app/llm/provider.py` | ✅ 3a | `LLMMessage`、`LLMRequest(purpose, messages, max_output_tokens, tools, response_format)`、`LLMResult(text, model, input_tokens, output_tokens, truncated)`、`LLMError(kind, message)`、`LLMProvider`（Protocol：`name`、`model`、`complete()`）、`LLMRole`、`LLMErrorKind` | 与具体厂商无关的接口；业务只依赖它。失败类型：`not_configured / timeout / rate_limited / auth / upstream`。3c-1：`LLMTool(name, description, parameters)`、`LLMToolCall(name, arguments)`；`LLMRequest.tools`；`LLMResult.tool_calls`（有工具调用时文字可以为空）。4b-1：`LLMResponseFormat(name, schema)`（结构化输出）；`InvalidOutputError(message)`（服务正常但这次回答不能用，只影响这一条；与 `LLMError` 区分）；`parse_json_object(result)`（被截断 → `TRUNCATED_MESSAGE`、不是 JSON 对象 → `NOT_JSON_MESSAGE`） |
| `app/llm/openai_provider.py` | ✅ 3a | `OpenAIProvider`、`to_llm_error()`、`split_messages()`、`ERROR_MESSAGES` | 调用 `client.responses.create`：system 消息合并为 `instructions`，其余为 `input`；读 `output_text`（去空白，空则 upstream 错误）、实际模型名、token 数、`status=incomplete` → 截断；SDK 内置重试 1 次（4a 由 2 次改来：最坏 60 秒，短于前端的 75 秒）；SDK 异常转成 `LLMError`（中文说明，`from None` 不带原异常，避免泄露 key）；`repr` 不含 key；client 可注入（测试用）。3c-1：`to_openai_tool()`（`strict: True` 的函数工具）、`read_tool_calls()`（读 `output` 中的 `function_call`，参数不是 JSON 对象的丢弃）；文字为空且没有有效工具调用才算 upstream 错误。4b-1：`to_text_format()`——有 `response_format` 时发送 `text={format: {type: json_schema, name, schema, strict: true}}` |
| `app/llm/fake_provider.py` | ✅ 3a | `FakeLLMProvider(replies, error, model, input_tokens, output_tokens)` | 测试用假实现：按顺序回复（用完重复最后一条）、记录收到的请求、可预设错误。3c-1：`FakeReply(text, tool_calls)` 可模拟工具调用。4b-1：`FakeReply(truncated=True)` 模拟被截断；`replies` 中可放 `LLMError`，轮到时抛出（模拟先成功后出错） |
| `app/llm/factory.py` | ✅ 3a | `build_llm_provider(settings, purpose="chat")`、`model_for(settings, purpose)`、`LLMPurpose`、`get_llm_provider()`（缓存，聊天用） | key 与该用途的模型名（去空白后）都有才返回 `OpenAIProvider`，否则 None（调用方据此保留演示回复）。4b-1：用途 chat / filter / writer，filter、writer 优先用 `OPENAI_FILTER_MODEL`、`OPENAI_WRITER_MODEL`，没填用 `OPENAI_MODEL` |
| `app/models/llm_call.py` | ✅ 3a | `LLMCall`、`LLM_CALL_STATUSES` | 每次模型调用一行（见第 4 节） |
| `alembic/versions/0002_llm_calls.py` | ✅ 3a | `upgrade()`、`downgrade()` | 建 / 删 `llm_calls` 表、约束与 `created_at` 索引 |
| `app/services/llm_usage.py` | ✅ 3a | `call_llm(session, provider, request)`、`record_call()`、`UsageRow`、`parse_month()`、`month_bounds()`、`usage_summary(session, month_start)` | 业务一律经 `call_llm` 调模型：成功写 ok（实际模型名、token、耗时），失败写 failed（失败类型、配置的模型名）后重新抛出；每次都立即提交，失败记录也保留。月度汇总按（用途、供应商、模型）分组 |
| `app/scripts/llm_usage.py` | ✅ 3a | `format_usage(month_start, rows)`、`main(argv)`、`HEADER` | `uv run python -m app.scripts.llm_usage [--month YYYY-MM]`：打印该月（UTC）调用 / 失败 / 输入输出 token 表与合计；不内置价格（费用 = token × 当时定价） |
| `app/demo/collector.py` | ✅ | `DemoCollector(delay_seconds, sleep)` | 演示采集器：每次新增 3 条（ID 带随机标记，首次收录 = 现在），领域已归档则跳过；模拟耗时 |
| `app/demo/cleanup.py`（4b-2） | ✅ | `DEMO_SOURCE_URLS`、`ClearDemoPlan`（`is_empty`）、`plan_clear_demo(session)`、`apply_clear_demo(session, plan)` | 只读算出计划：未收藏的演示文章、只被它们使用的事件聚类、按网址识别的 8 个演示信息源；按计划先删文章（链接与分析级联）、再删聚类、再删信息源（标签级联，其他链接的 `source_id` 置空）；调用方提交 |
| `app/scripts/clear_demo.py`（4b-2） | ✅ | `format_plan(plan, applied)`、`main(argv)`、`NOTHING_TO_CLEAR_MESSAGE`、`APPLY_NEEDS_LIVE_MESSAGE` | `uv run python -m app.scripts.clear_demo [--apply]`：默认只预览；`--apply` 要求 `NEWS_MODE=live`（否则返回 1）；一个事务内执行 |
| `app/services/live_collector.py`（4b-2） | ✅ | `LiveCollector(filter_provider, writer_provider, min_importance, client_factory)`、`PipelineStoppedError(message)`、`ClientFactory` | 真实模式的采集器：`fetch_all` → `run_pipeline`（不限条数、正式写入）→ 返回发布篇数；流水线因模型服务出错停下 → `PipelineStoppedError`（"原因；已发布 N 篇，其余下次继续"），更新记录为 failed 并带这句原因 |
| `app/schemas/refresh.py` · `events.py` · `chat.py` | ✅ | `RefreshRunCreate / Out`、`EventQueryIn`（地点 1–128、范围 1–500 整数、预算 ≥0 或 null、结束不早于开始）、`EventSearchOut`、`ContextRefIn`、`ChatRequestIn`（文本 1–4000；3b 加 `history`：≤10 条 `ChatHistoryMessageIn`，角色 user / assistant，内容 1–4000，省略为空）、`ChatReplyOut`（3b 加 `usesDemoContent`、`citations: CitationOut[]`；3c-1 加 `proposal: ProposalOut | null`）、`ProposalOut`（`actions: ProposedActionOut[]`〔kind、summary、targetId、payload、irreversible〕、`rejected: RejectedActionOut[]`〔summary、reason〕） | 2c-2 的接口模型（3b 扩展对话） |
| `app/services/common.py` | ✅ | `commit_or_conflict()`、`apply_order()`、`SORT_ORDER_STEP` | 提交时把并发下漏网的唯一约束冲突转成 409；批量重排校验"恰好全部且不重复"后写 10、20、30… |
| `app/services/domains.py` | ✅ | `slugify()`、`unique_slug()`、`list_domains()`、`get_domain()`、`create_domain()`、`update_domain()`、`archive_domain()`、`restore_domain()`、`reorder_domains()` | slug：英文名 → 小写连字符，中文名 → `d-` + 6 位随机十六进制，冲突加 -2、-3；创建后不变。归档时解除信息源标签并 `expire_all()`（批量删除不会更新内存中的关系）；恢复不自动加回标签 |
| `app/services/sources.py` | ✅ | `list_sources()`、`get_source()`、`create_source()`、`update_source()`、`delete_source()`、`resolve_domains()`、`ensure_tagged()` | 规则：general 或至少一个标签；标签必须是存在且启用的领域；url 唯一 |
| `app/services/collections.py` | ✅ | 读取：`list_collections()`、`list_items()`、`collection_ids_for_article()`、`get_collection()`；写：`create_collection()`、`update_collection()`、`delete_collection()`、`reorder_collections()`、`save_item()`、`update_note()`、`remove_item()`、`set_article_collections()` | 系统文件夹不能改名、不能删（403），可改说明；收藏与取消幂等（重复收藏保留原加入时间）；一次性设定保留已在文件夹的备注与时间 |
| `app/models/raw_item.py`（4a） | ✅ | `RawItem`、`RAW_ITEM_STATUSES` | 原始条目（见第 4 节） |
| `alembic/versions/0003_raw_items.py`（4a） | ✅ | `upgrade()`、`downgrade()` | 建 / 删 `raw_items` 表、约束与索引 |
| `app/pipeline/feed_client.py`（4a） | ✅ | `FeedError(message)`、`make_client(transport=None)`、`download(client, url, clock)`、`DOWNLOAD_TIMEOUT_SECONDS`（15）、`MAX_FEED_BYTES`（5 MB）、`MAX_REDIRECTS`（5） | 边下载边检查总耗时与解压后的大小；失败一律转成带中文原因的 `FeedError` |
| `app/pipeline/feed_parser.py`（4a） | ✅ | `FeedEntry`、`parse_feed(data)`、`html_to_text(html)`、`entry_key()`、`entry_text()`、`entry_time()` | RSS / Atom → 统一条目：正文取全文与摘要中较长的、去 HTML、最多 20000 字；时间为 UTC；缺标题或网址不是 http(s) 的跳过；识别不出格式 → `FeedError` |
| `app/repositories/raw_items.py`（4a） | ✅ | `insert_new(session, source, entries, fetched_at)`、`list_pending(session, limit)`（4b-1） | 一条 `INSERT … ON CONFLICT DO NOTHING`，返回新增条数；待处理条目按发布时间倒序、可限条数 |
| `app/services/fetching.py`（4a） | ✅ | `FetchOutcome`、`select_recent(entries, now)`、`fetch_source(session, source, now, client)`、`fetch_all(session, now, client)`、`LOOKBACK`（7 天）、`MAX_ENTRIES_PER_SOURCE`（20） | 抓取全部启用的 RSS 源；每个源单独提交并更新"上次抓取"；下载 / 解析失败记原因，意外错误记日志并回滚该源，都不影响其他源 |
| `app/scripts/fetch_sources.py`（4a） | ✅ | `format_outcomes(outcomes)`、`main()` | `uv run python -m app.scripts.fetch_sources`：抓取一次，打印每个源的结果与合计 |
| `app/scripts/add_starter_sources.py`（4a） | ✅ | `STARTER_SOURCES`（14 个）、`StarterSummary`、`add_starter_sources(session)`、`main()` | `uv run python -m app.scripts.add_starter_sources`：经 `create_source` 添加；已存在或领域不可用的跳过 |
| `alembic/versions/0004_raw_item_article.py`（4b-1） | ✅ | `upgrade()`、`downgrade()` | `raw_items` 加 / 删 `article_id`（外键 → `articles.id`，SET NULL） |
| `app/pipeline/page_text.py`（4b-1） | ✅ | `page_text(client, url)`、`MAX_PAGE_TEXT_CHARS`（20000） | 沿用 `download` 的限制下载网页，`trafilatura.extract` 取正文；打不开、不是网页、没有正文 → None；不重试、不绕付费墙 |
| `app/services/news_filter.py`（4b-1） | ✅ | `DomainOption`、`domain_options()`、`FilterInput`、`FilterDecision`、`FILTER_RULES`、`FILTER_FORMAT`、`build_filter_request()`、`parse_filter_decisions()`、`filter_items()`、`as_data()` | 每批最多 10 条交给筛选模型，内容放进 `<item>` 只作资料（截到 1500 字符、拆开伪造标签）；回答经校验后套硬规则：不收录 / 领域为空或不在清单 / 重要度低于门槛 / 新闻与名人动态超过 24 小时 → filtered；缺条目或格式不对 → failed；整批回答不可用（截断、非 JSON）→ 整批 failed。重要度按 5 档给例子（9–10 重大事件 … 3–4 少数人关心的细节，如普通球员或教练的人事变动），拿不准时往低打（4b-1 试跑后加强） |
| `app/services/news_writer.py`（4b-1） | ✅ | `WriteInput`、`WrittenArticle`、`WRITER_RULES`、`BRIEF_RULES`、`WRITER_FORMAT`、`build_write_request()`、`parse_written_article()`、`write_article()` | 资料放进 `<source>`（截到 8000 字符）；中文标题 ≤ 60 字、摘要 ≤ 400 字、要点恰好 3 条且每条 ≤ 150 字；资料太短（brief）只写一句话、要点一律为空；排版要求中文与英文、数字之间加半角空格（4b-1 试跑后加） |
| `app/services/news_pipeline.py`（4b-1） | ✅ | `run_pipeline()`、`publish()`、`source_text()`、`to_filter_input()`、`reading_minutes()`、`new_article_id()`、`PipelineSummary`、`ItemResult`、`ArticlePreview` | 串起全部步骤（见调用链 18）；每条单独提交；模型服务出错停止、其余保持 pending；同一网址 → merged；网址、来源、发布时间只用 RSS 的；`dry_run` 照常调用模型但不写库；`publish` 先 `flush` 写入文章再设 `article_id`（`RawItem` 没有声明关系，SQLAlchemy 不会自动排序，否则外键报错） |
| `app/scripts/run_pipeline.py`（4b-1） | ✅ | `parse_args()`、`format_summary()`、`main()`、`NOT_CONFIGURED_MESSAGE`、`NOTHING_PENDING_MESSAGE` | `uv run python -m app.scripts.run_pipeline [--limit N] [--dry-run]`；未配置模型时打印说明并退出码 1 |
| `app/repositories/*.py` | ✅ | `domains.list_active / list_all / get / list_by_ids / slug_exists / active_name_taken / max_sort_order / remove_tags`、`sources.list_all / get / list_fetchable（4a）/ url_taken`、`collections.name_taken / max_sort_order / list_non_system / list_by_ids / get_item / delete_item / items_for_article`、`articles.list_feed_candidates（4b-2 加 curated_since、include_demo） / get / with_relations / list_cluster_siblings`（3b：同一事件的其他文章，排除归档领域，最新在前）、`analyses.get / insert_if_absent`、`collections.list_with_item_counts / get / list_items / collection_ids_for_article`、`refresh_runs.latest_succeeded_finished_at / get / get_running` | 只写查询；文章一律预加载领域、聚类、原文链接（避免 N+1）；分析写入用 ON CONFLICT DO NOTHING |

## 4. 数据表（阶段 2a 迁移 `0001`；3a 迁移 `0002`；4a 迁移 `0003`；4b-1 迁移 `0004`）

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

| `llm_calls`（3a） | `id`、`created_at`、`purpose`（chat / analysis…）、`provider`、`model`、`status`、`input_tokens`、`output_tokens`、`latency_ms`、`error_kind` | `status ∈ {ok, failed}`；三个计数 ≥ 0；索引 `ix_llm_calls_created_at`（按月统计）；不存对话内容 |
| `raw_items`（4a） | `id`、`source_id`、`source_name`、`external_id`、`url`、`title`、`content`、`published_at`、`fetched_at`、`status`、`reason`、`article_id`（4b-1） | `(source_id, external_id)` 唯一（去重）；信息源删除时 `source_id` SET NULL、条目保留；`status ∈ {pending, published, merged, filtered, failed}`（4a 只产生 pending；4b-1 起由流水线改写，merged 目前表示同一网址已有文章）；`article_id` → `articles.id`，文章删除时 SET NULL；索引 (status, published_at) |

内容类型在库中与接口中都用英文代码（news / curated / people），中文显示名由前端映射（2b 确认）。

## 5. 接口

错误统一为 `{"error": {"code", "message", "details"?}}`；`code` 取值：`not_found`（404）、`conflict`（409）、`forbidden`（403）、`validation_error`（422）、`method_not_allowed`（405）、`internal_error`（500）、`model_unavailable`（503，3b，`details: [{kind}]`，kind 为 timeout / rate_limited / auth / upstream）。

| 方法 | 路径 | 状态 | 说明 |
|---|---|---|---|
| GET | `/api/health` | ✅ | 200 ok/ok；数据库不可用 503 |
| GET | `/api/domains?includeArchived=true` | ✅ | `DomainOut[]`；默认只含启用领域；包含归档时归档的排在后面 |
| POST | `/api/domains` | ✅ | `{name, description?, mark?}` → 201；启用领域重名 409；slug 自动生成 |
| PUT | `/api/domains/order` | ✅ | `{ids}` 必须恰好是全部启用领域 → 新顺序；否则 422 |
| PATCH | `/api/domains/{id}` | ✅ | name / description / mark / sortOrder；slug 不变；重名 409 |
| DELETE | `/api/domains/{id}` | ✅ | 归档 + 解除信息源标签 → 204（幂等） |
| POST | `/api/domains/{id}/restore` | ✅ | 恢复；名称被占用 409；标签不自动恢复 |
| GET | `/api/sources` | ✅ | `SourceOut[]`（含标签），按名称 |
| POST | `/api/sources` | ✅ | `{name, url, kind, isGeneral?, domainIds?, enabled?, notes?}` → 201；url 非 http(s) / 无标签 / 领域无效或已归档 → 422；url 重复 409 |
| PATCH | `/api/sources/{id}` | ✅ | 部分修改；`domainIds` 出现时整体替换 |
| DELETE | `/api/sources/{id}` | ✅ | 204；已有文章的原文链接保留，`source_id` 置空 |
| GET | `/api/feed` | ✅ | `FeedOut`：`lastRunAt`（最近一次成功更新，没有则 null）、`articles`、`headlines` |
| GET | `/api/articles/{id}` | ✅ | `ArticleOut`；归档领域的文章仍可读；不存在 404 |
| GET | `/api/articles/{id}/analysis` | ✅ | 首次请求生成并缓存（演示生成器） |
| GET | `/api/articles/{id}/collections` | ✅ | `{collectionIds}` |
| PUT | `/api/articles/{id}/collections` | ✅ | `{collectionIds}` 一次性设定所在文件夹；文件夹不存在 422，文章不存在 404 |
| GET | `/api/collections` | ✅ | `CollectionOut[]`（含 `itemCount`），系统文件夹在前 |
| POST | `/api/collections` | ✅ | `{name, description?}` → 201；重名 409 |
| PUT | `/api/collections/order` | ✅ | `{ids}` 必须恰好是全部用户文件夹 |
| PATCH | `/api/collections/{id}` | ✅ | 改名 / 说明 / 顺序；"稍后阅读"改名 403 |
| DELETE | `/api/collections/{id}` | ✅ | 204（只删关系，文章保留）；"稍后阅读" 403 |
| GET | `/api/collections/{id}/items` | ✅ | 最近加入在前；非 UUID 422；不存在 404 |
| PUT | `/api/collections/{id}/items/{articleId}` | ✅ | 收藏（幂等，请求体 `{note?}` 可省略） |
| PATCH | `/api/collections/{id}/items/{articleId}` | ✅ | `{note}`；不在该文件夹 404 |
| DELETE | `/api/collections/{id}/items/{articleId}` | ✅ | 取消收藏（幂等）→ 204 |

| POST | `/api/refresh-runs` | ✅ | `{trigger?: "auto" \| "manual"}`（默认 manual）；新建 → 202 并加入后台任务；已有 running → 200 返回它 |
| GET | `/api/refresh-runs/{id}` | ✅ | `RefreshRunOut`（id、status、triggeredBy、startedAt、finishedAt、newArticleCount、errorMessage）；不存在 404 |
| POST | `/api/events/search` | ✅ | `EventQueryIn` → `{status: "not_connected", query}`；不合法 422 |
| POST | `/api/chat` | ✅ | `{text, contextRef: {kind, id?, label}, history?: [{role, content}]（≤10）}` → `{content, isDemo, usesDemoContent, citations: [{index, articleId, title, url}]}`；未配置模型为演示回复（`isDemo: true`、无引用）；模型失败 503 `model_unavailable`（3b）；3c-1：回复加 `proposal`（确认卡或 null；后端不执行，前端确认后调用现有领域 / 信息源接口） |

## 6. 调用链

1. **健康检查**：`GET /api/health` → `get_db_checker()` → `get_engine()`（首次读取配置并建 Engine）→ `check_db(engine)` → 200 或 503。测试用 `dependency_overrides` 替换检查函数。
2. **建表 / 升级**：`uv run alembic upgrade head` → `alembic/env.py` 的 `resolve_database_url()`（未显式传入则用 `get_settings().database_url`）→ `0001_core_tables.upgrade()`。
3. **演示数据**：`uv run python -m app.scripts.seed_demo [--reset]` → `main()` → `make_engine` + `make_session_factory` → 一个事务内 `seed_demo(session, now=UTC 当前, reset)`：`ensure_default_domains` → `ensure_system_collection` → `ensure_demo_sources` → `upsert_demo_articles(build_demo_articles(now))` → 提交 → 打印摘要。
4. **信息流**：`GET /api/feed` → 依赖 `get_db`、`get_now`、`IncludeDemo`（4b-2）→ `feed_service.get_feed(session, now, include_demo)`：`feed_window(now)` + `curated_since(now)` → `articles_repo.list_feed_candidates`（SQL：窗口内 news / people + 最近 14 天的 curated，排除归档领域；真实模式排除演示文章；预加载关系）→ `pick_headlines(articles, now, 启用领域顺序)` → `refresh_runs_repo.latest_succeeded_finished_at` → 路由用 `article_to_out` 组装 `FeedOut`。
5. **深度分析**：`GET /api/articles/{id}/analysis` → 依赖 `get_analysis_generator`（2b 为 `DemoAnalysisGenerator`）→ `get_or_create_analysis`：`get_article`（不存在抛 `NotFoundError` → 处理器返回 404）→ 有缓存直接返回；否则 `generator.generate` → `insert_if_absent`（ON CONFLICT DO NOTHING）→ `commit` → 重新读取。
6. **收藏夹文章**：`GET /api/collections/{id}/items` → FastAPI 校验 UUID（失败 → 422 validation_error）→ `collections_service.list_items`（文件夹不存在 → 404）→ `collections_repo.list_items`（预加载文章与关系，最近加入在前）→ `CollectionItemOut[]`。
7. **归档领域**：`DELETE /api/domains/{id}` → `domains_service.archive_domain(session, id, now)`：取领域（404）→ 已归档则返回（幂等）→ 写 `archived_at` → `domains_repo.remove_tags` → 提交 → `expire_all()` → 204。
8. **新建信息源**：`POST /api/sources` → Pydantic 校验（名称、http(s) url、kind）→ `sources_service.create_source`：url 重复 → 409 → `resolve_domains`（不存在或已归档 → 422）→ `ensure_tagged`（既不 general 又无标签 → 422）→ 写入 → `commit_or_conflict` → 重新读取（含标签）→ 201。
9. **"收藏到…"**：`PUT /api/articles/{id}/collections` → `set_article_collections`：文章（404）→ 文件夹去重后全部存在（否则 422）→ 删除不在目标中的收藏、加入新的、保留已有的 → 提交 → 返回当前文件夹 ID。
10. **后台更新**：`POST /api/refresh-runs` → `start_refresh`（已有 running → 200 返回；否则插入并提交，并发冲突时回滚并返回已有的）→ 新建则 `background_tasks.add_task(run_refresh, run_id, session_scope, collector, clock)` → 202 → 响应发出后：`run_refresh` 用 `session_scope()` 开会话 → `collector.collect(session, clock())`（演示采集器写 3 条；4b-2 真实模式为 `LiveCollector`：抓取 + 流水线，见调用链 19）→ 成功：succeeded + 完成时间 + 新增数 → 提交；异常：回滚 → failed + 原因 → 提交。之后 `GET /api/feed` 的 `lastRunAt` 即为完成时间。
11. **启动修复**：uvicorn 启动 → `lifespan` → `recover_on_startup()` → `recover_interrupted_runs(session, now)`：所有 running → failed（原因"服务重启中断，请重新发起更新"）。BackgroundTasks 只存在于进程内存，进程退出会丢失任务，所以需要这一步。
12. **数据库测试**：会话开始 `test_database_url` 夹具 → `resolve_test_database_url()`（`TEST_DATABASE_URL` 或把库名换成 `sig_test`）→ `ensure_test_database()`（连不上时提示先启动数据库并失败）→ Alembic 迁移到 head；每个测试 `db_session` 在外层事务中以保存点方式运行，结束回滚。
13. **模型调用（3a，3b 起由对话使用）**：业务代码 → `get_llm_provider()`（未配置 key 或模型名 → None，调用方回到演示回复）→ `call_llm(session, provider, LLMRequest(purpose, messages))` → `OpenAIProvider.complete`：`split_messages` → `client.responses.create(model, instructions, input, max_output_tokens)` → 成功：组装 `LLMResult` → `record_call(status=ok)` 并提交 → 返回；SDK 异常：`to_llm_error` → `record_call(status=failed, error_kind)` 并提交 → 抛出 `LLMError`。
14. **月度用量**：`uv run python -m app.scripts.llm_usage --month 2026-12` → `parse_month` → `usage_summary`（`month_bounds` 求 UTC 起止，按用途、供应商、模型分组）→ `format_usage` → 打印。
15. **对话（3b；3c-1 起含确认卡）**：`POST /api/chat` → Pydantic 校验（含 history）→ 依赖 `get_db`、`get_now`、`get_chat_responder`（`get_llm_provider()` 为 None → `DemoChatResponder`）→ `LLMChatResponder.reply`：`build_chat_context`（文章页 `articles_repo.get` + `analyses_repo.get` + `articles_repo.list_cluster_siblings`；信息流页 `list_feed_candidates` 排序取 20；活动页无材料）→ `build_llm_request` → `call_llm`（写 `llm_calls`，purpose=chat）→ `extract_citations` → `ChatReplyOut`；`LLMError` → `ModelUnavailableError` → 处理器返回 503。
16. **对话管理（3c-1）**：`LLMChatResponder.reply` → `build_management_snapshot`（`domains_repo.list_all(include_archived=True)`、`sources_repo.list_all`）→ `build_llm_request(..., snapshot)`（第三条 system 为 `render_snapshot`，`tools=MANAGEMENT_TOOLS`）→ `call_llm` → `OpenAIProvider` 读出 `tool_calls` → `build_proposal`（逐个 `propose_*` 校验，`ProposalRejected` → 被拦下）→ `to_proposal_out` → 回复中的 `proposal`。之后由前端在用户点"确认执行"时逐项调用现有接口（3c-2）。
17. **抓取（4a）**：命令行 `fetch_sources` → `fetch_all` → `sources_repo.list_fetchable`（启用且为 rss）→ 逐个 `fetch_source`：`download` → `parse_feed` → `select_recent`（7 天内、最多 20 条）→ `raw_items_repo.insert_new` → 写信息源的 `last_fetched_at / last_fetch_status / last_fetch_error` 并提交。网页的"更新"仍走演示采集器，4b 切换。
18. **AI 编辑流水线（4b-1）**：命令行 `run_pipeline [--limit N] [--dry-run]` → `build_llm_provider(settings, "filter" / "writer")`（任一为 None → 打印说明、退出码 1）→ `run_pipeline`：`raw_items_repo.list_pending(limit)`（最新在前）+ `domain_options(domains_repo.list_active)` → 每 10 条：`to_filter_input`（信息源标签）→ `filter_items`：`build_filter_request` → `call_llm`（purpose `news_filter`）→ `parse_json_object` → `parse_filter_decisions` → 逐条：filtered / failed → `_mark` 记原因并提交；keep → `_process_kept`：`articles_repo.article_id_for_url`（或本次已写过）→ merged；否则 `source_text`（RSS 内容 ≤ 300 字符 → `page_text` 抓原文，仍 ≤ 300 → brief）→ `write_article`：`build_write_request` → `call_llm`（purpose `news_writer`）→ `parse_json_object` → `parse_written_article`（`InvalidOutputError` → failed）→ `publish`（新 `EventCluster` + `Article(id=n-xxxxxxxxxxxx, is_demo=False)` + `ArticleSource`，条目 published 并指向文章，提交）。`LLMError` → 停止，汇总写原因与未处理条数；其他异常 → 回滚该条、标 failed、继续。`dry_run` 时 `_mark` 与 `publish` 都跳过，只返回预览 → `format_summary` 打印。
19. **真实模式更新（4b-2）**：`POST /api/refresh-runs` → 依赖 `get_collector()`：`NEWS_MODE=live` → `build_llm_provider(settings, "filter" / "writer")`（缺一个 → `ModelUnavailableError` 503，不建更新记录）→ `LiveCollector` → 后台 `run_refresh` → `LiveCollector.collect`：`client_factory()` → `fetch_all`（每个源单独提交）→ `run_pipeline`（每条单独提交）→ 返回发布篇数 → succeeded；`PipelineStoppedError` → `run_refresh` 回滚未提交部分、写 failed + 原因（已发布的文章保留）→ 前端页眉悬停显示原因。切换步骤：`.env` 设 `NEWS_MODE=live` → `clear_demo`（预览）→ `clear_demo --apply` → `run_pipeline` 处理积压 → 重启后端。

## 7. 测试清单

运行：先 `docker compose up -d db`，再 `cd backend && uv run pytest`。接口测试的 `client` 还替换了后台会话工厂（复用同一测试会话）、采集器（无等待）、时钟和对话回复器（3b：固定为演示回复，即使 `.env` 配了 key 也不联网；CH3–CH4 再换成假模型）；4b-2 起 `client` 还把 `is_demo_mode` 固定为 True（`.env` 设了 `NEWS_MODE=live` 也不影响接口测试）。TestClient 不进入 lifespan，因此不会连接开发库。不请求数据库夹具的测试（B1–B5、DC1、FR1、HL1–HL4、SC1、PE1–PE2）不需要数据库。接口测试（A1–A8）用 `tests/api/conftest.py`：在回滚事务中写入演示数据（时间 2026-12-02 19:00 UTC），并覆盖 `get_db` 与 `get_now`。

### 7.1 不需要数据库

| 编号 | 文件 | 场景 | 期望 | 状态 |
|---|---|---|---|---|
| B1 | `tests/test_health.py` | 数据库检查被替换为"可用" | 200 ok/ok | ✅ 2026-12-02 |
| B2 | `tests/test_health.py` | 数据库检查被替换为"不可用" | 503 degraded/unreachable | ✅ 2026-12-02 |
| B3 | `tests/test_config.py` | 设置 `DATABASE_URL`，不设超时 | 读到该连接串（环境变量优先于 `.env`）；超时 3 | ✅ 2026-12-02 |
| B4 | `tests/test_config.py` | 环境变量与 `.env` 都没有 `DATABASE_URL`（`_env_file=None`） | `ValidationError` | ✅ 2026-12-02 |
| CF3 | `tests/test_config.py` | 不设 / 设 live / 设 real；`is_demo_mode` 读 demo 与 live 配置 | demo / live / `ValidationError`；True / False | ✅ 2026-12-14 |
| B5 | `tests/test_session.py` | 连接 `127.0.0.1:1`，超时 1 秒 | `check_db` 为 False，< 5 秒，不抛异常 | ✅ 2026-12-02 |
| FR1 | `tests/test_freshness.py` | 23h59m / 恰好 24h / 24h+1s / 未来 5 分钟 / 未来 5 分 1 秒；`feed_window` | 是 / 是 / 否 / 是 / 否；窗口为 (now−24h, now+5min) | ✅ 2026-12-02 |
| HL1 | `tests/test_headlines.py` | 同领域多条 | 每领域最高分一条，按领域顺序 | ✅ 2026-12-02 |
| HL2 | `tests/test_headlines.py` | 只有部分领域有内容 | 缺失领域跳过 | ✅ 2026-12-02 |
| HL3 | `tests/test_headlines.py` | 同分 | 较新者胜 | ✅ 2026-12-02 |
| HL4 | `tests/test_headlines.py` | 过期新闻 / 精选 / 名人动态 / 空输入 | 只选 24h 内新闻；空输入 → [] | ✅ 2026-12-02 |
| SC1 | `tests/test_schemas.py` | `DomainRef`、`FeedOut` 输出 | camelCase；可从普通对象读取属性 | ✅ 2026-12-02 |
| PE1 | `tests/test_e2e_backend.py` | 未设 / 设置 `E2E_DATABASE_URL` | 默认同服务器的 `sig_e2e`（主机、端口不变）；设置了就用它 | ✅ 2026-12-03 |
| PE2 | `tests/test_e2e_backend.py` | `recreate_database` 传入库名 `sig`（端口 1 不可连） | 抛 `ValueError`（连接前就拒绝） | ✅ 2026-12-03 |
| LP1 | `tests/test_llm_providers.py` | `FakeLLMProvider(replies=[一, 二])` 调 3 次；预设 timeout 错误 | 一、二、二，请求全部记录；抛 timeout | ✅ 2026-12-03 |
| LP2 | `tests/test_llm_providers.py` | `OpenAIProvider` + 假 client：两条 system + 三条对话；只有一条 user 且请求带上限 100、响应 incomplete 且无 usage / model；空白文本 | 参数为 model、合并的 instructions、3 条 input、上限 800；文本去空白、实际模型名、token 120/30；无 instructions、上限 100、模型回退为配置值、token 0、截断；upstream 错误 | ✅ 2026-12-03 |
| LP3 | `tests/test_llm_providers.py` | SDK 抛超时 / 429 / 401 / 403 / 连接失败 / 500（部分异常文本含 key） | timeout / rate_limited / auth / auth / upstream / upstream；说明为 `ERROR_MESSAGES` 中文且不含 key；不带原异常链 | ✅ 2026-12-03 |
| CP1 | `tests/test_chat_prompt.py` | 演示材料（要点、来源、分析）+ 普通精选材料 + 两条历史；纯普通材料；活动页无材料 | 角色顺序 system、system、user、assistant、user；规则含"2026-12-02 11:00（洛杉矶时间）"与"文章页「文章 A」"；材料以演示警告开头、[1] 带演示标记且格式正确、[2] 无标记；无演示材料时无警告；活动页为"说明 + 这次没有可引用的文章材料。" | ✅ 2026-12-03 |
| CI1 | `tests/test_chat_prompt.py` | 正文含 [2]、[1][2]、[9]、[0]、[3]；无编号；材料为空 | 引用顺序 2、1、3 且不重复（url 可为 null）；[9]、[0] 被删、首尾空白去掉；原文 + 空列表；编号被删 | ✅ 2026-12-03 |
| CF1 | `tests/test_llm_providers.py` | 无 key / 只有 key / 空白 key / 空白模型名 / 都有（模型名带空格） | 前四种 None；最后为 `OpenAIProvider`、模型名去空白、超时 30、上限 4000（4b-1 由 800 改来）；`repr` 与 `str` 都不含 key | ✅ 2026-12-14 |
| LP1+ | `tests/test_llm_providers.py` | `FakeReply(tool_calls=[归档 D6])` 后接普通回复 | 第一次文字为空、带该工具调用；第二次无工具调用 | ✅ 2026-12-03 |
| LP4 | `tests/test_llm_providers.py` | 请求带 1 个工具；返回 reasoning + 合法调用 + 坏 JSON + 数组参数；只有坏 JSON 且文字空白 | 发送 `{type: function, name, description, parameters, strict: true}`；只读出合法的那个、文字为空不报错；upstream 错误 | ✅ 2026-12-03 |
| LP5 | `tests/test_llm_providers.py` | 带 / 不带 `response_format` 各调一次；`parse_json_object` 读合法对象、被截断、非 JSON、数组；假模型回复被截断，再轮到预设的 `LLMError` | 带时发送 `text.format`（json_schema、strict）且无 tools，不带时没有 `text`；读出对象；三种 `InvalidOutputError`（截断 / 非 JSON / 非 JSON）；假模型 `truncated=True`、第二次抛出同一个错误 | ✅ 2026-12-14 |
| CF2 | `tests/test_llm_providers.py` | 三种用途各配模型 / 筛选模型为空白 / 只配筛选模型 / 只配模型没有 key；筛选门槛 | 各用各的；空白回退到 `OPENAI_MODEL`；只有 filter 可用；None；门槛默认 5、0 可以、11 报错 | ✅ 2026-12-14 |
| PT1 | `tests/test_page_text.py` | 文章网页、404、空网页、PDF 字节、很长的正文 | 只留正文（无导航、页脚）；None ×3；截到 20000 字符 | ✅ 2026-12-14 |
| NF1 | `tests/test_news_filter.py` | 3 条（含伪造 `</item>` 的内容、超长内容、空内容）+ 2 个领域（一个没有说明）；没有领域 | system 为规则与领域清单、user 为 3 个 `<item>`（标签、UTC 时间、截到 1500、伪造标签被拆开、空内容注明）；严格格式；"没有启用的领域"；规则含重要度分档与"拿不准时往低打" | ✅ 2026-12-14 |
| NF2 | `tests/test_news_filter.py` | 10 条：收录、不收录、领域为空、D9、重要度 4、重要度 11、新闻 25 小时、精选 5 天（小写编号）、名人动态 24 小时整、缺第 10 条；另有重复编号、超范围编号、非对象；门槛 4；decisions 不是列表 | 依次 keep / filtered ×4 / failed / filtered / keep / keep / failed，原因文字正确；门槛 4 时第 5 条 keep；`InvalidOutputError` | ✅ 2026-12-14 |
| NW1 | `tests/test_news_writer.py` | 正常、brief + 空正文、超长正文；合格回答、brief 时带要点、各种不合格回答 | 资料格式正确、伪造 `</source>` 被拆开、brief 多一条规则、正文截到 8000；去空白的结果、brief 要点为空；缺少 / 超长 / 要点条数不对各有中文原因；规则含中英文之间加空格的要求 | ✅ 2026-12-14 |
| CP2 | `tests/test_chat_prompt.py` | 带清单 / 不带清单 | 角色 system ×3 + user、第三条为清单文本、规则含"调用对应的工具提出修改"与"确认执行"；7 个工具依次为 create_domain … delete_source，参数全部必填、无额外属性；不带清单 → 无工具 | ✅ 2026-12-03 |
| MG2 | `tests/test_chat_management.py` | 7 种合法调用；12 种不合规调用；11 次新建；没有调用 | 说明、目标 ID、请求内容逐项正确（编号大小写无关、标签去重、只收有变化的字段）；各自拦下且原因正确；10 项 + 1 项"一次最多 10 项"；None | ✅ 2026-12-03 |
| MG3 | `tests/test_chat_management.py` | 手工清单；空清单 | 逐行文本正确（说明、已归档、已停用、general 标签）；空时"（还没有领域）""（还没有信息源）" | ✅ 2026-12-03 |
| DC1 | `tests/test_demo_content.py` | `build_demo_articles(now)` | 17 篇、覆盖 7 个领域、ID 不重复；新闻与名人动态仅 1 条超出 24h（`news-github-stale`）；都链接到演示信息源；聚类 ID 固定可复现；无时区的时间抛 `ValueError` | ✅ 2026-12-02 |
| FP1 | `tests/test_feed_parser.py` | RSS（带全文、HTML、EST 时间）与 Atom；`html_to_text` | 统一的条目；正文去掉标签与脚本；时间换算成 UTC | ✅ 2026-12-07 |
| FP2 | 同上 | 空内容 / 纯文字 / 网页；缺标题、缺网址、`javascript:` 网址、缺时间、过长标识；空 RSS | 前三者 `FeedError`；无效条目跳过；时间为 None；标识用网址或哈希；空列表 | ✅ 2026-12-07 |
| FC1 | `tests/test_feed_client.py` | 成功、跳转、恰好 5 MB；404、过大、循环跳转、读超时、连不上、总耗时超 15 秒 | 返回内容；失败均为带中文原因的 `FeedError` | ✅ 2026-12-07 |

### 7.2 需要数据库（`sig_test`）

| 编号 | 文件 | 场景 | 期望 | 状态 |
|---|---|---|---|---|
| I1 | `tests/db/test_database_env.py` | 测试库在运行 | `check_db` 为 True | ✅ 2026-12-02 |
| I2 | `tests/db/test_database_env.py` | `CREATE EXTENSION IF NOT EXISTS vector`（随事务回滚） | 能查到 `vector` 扩展 | ✅ 2026-12-02 |
| M1 | `tests/db/test_migrations.py` | 迁移到 head | 11 张表都存在（3a 加 `llm_calls`） | ✅ 2026-12-03 |
| M2 | `tests/db/test_migrations.py` | `downgrade base` 后再 `upgrade head` | 两步都成功（含 `0002` 的升降）；中间 11 张表全部不存在 | ✅ 2026-12-03 |
| M3 | `tests/db/test_migrations.py` | autogenerate 对比模型与数据库 | 差异为空（含 `llm_calls`） | ✅ 2026-12-03 |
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
| LU1 | `tests/db/test_llm_usage.py` | `call_llm` + 假模型成功 | 返回结果；1 行 ok：chat / fake / 实际模型名 / token 12、7 / 耗时 ≥ 0 / 无失败类型 | ✅ 2026-12-03 |
| LU2 | `tests/db/test_llm_usage.py` | `call_llm` + 假模型抛 rate_limited | 重新抛出；1 行 failed：rate_limited、配置的模型名、token 0 | ✅ 2026-12-03 |
| CT1 | `tests/db/test_chat_context.py` | 文章页：news-ai-agents（有缓存分析）+ 同一事件 5 篇（其中最新一篇在已归档的影视）；不存在的文章；归档领域的文章 | [1] 完整（3 条要点、来源"研究阅读专题"与链接、分析"分析正文\n待观察：…"、演示）；同事件为 sibling-a/b/c（编号 2–4、简要、摘要截到 200 字）；不存在 → 16 篇信息流材料按重要度排序 + 说明；归档文章仍为 [1] | ✅ 2026-12-03 |
| CT2 | `tests/db/test_chat_context.py` | 归档影视；加 1 篇重要度 10（长摘要）+ 7 篇重要度 1；活动页 | 共 20 篇、编号 1–20、顺序正确（无影视、无过期新闻、低分只留最新 5 篇）、长摘要截断；活动页无材料、有说明、不含演示 | ✅ 2026-12-03 |
| MG1 | `tests/db/test_chat_management.py` | 演示数据 + 经服务归档影视 + 停用 NBA Stats | D1–D7 依次为 AI … 体育、影视（已归档）；S1–S8；BFI 无标签、NBA Stats 已停用且标签体育；编号查找忽略大小写与空格；清单文本含"… BFI · web · https://www.bfi.org.uk/ · 启用 · 无标签" | ✅ 2026-12-03 |
| LU3 | `tests/db/test_llm_usage.py` | 12 月 4 条（含 1 条失败、两种用途）+ 11 月末与 1 月初各 1 条；`parse_month`、`month_bounds`、`format_usage` | 只统计 12 月，analysis 在前、chat 为 3 次 1 失败 150/30；10 月为空；`2026/12` → ValueError；12 月止于 2027-01-01；表头、首行与合计 4/1/450/110；空月说明 | ✅ 2026-12-03 |
| SD4 | `tests/db/test_seed.py` | 自建领域 / 信息源 / 文件夹 + 归档默认领域"影视"后再 seed 与 reset | 全部保留；归档状态不变；不新增重复领域 | ✅ 2026-12-02 |
| FS1 | `tests/db/test_fetching.py` | 7 天边界、未来 5 分钟边界、无时间；25 条 | 边界内保留、最新在前；无时间按现在；只留最新 20 条 | ✅ 2026-12-07 |
| FS2 | 同上 | 两个源连抓两次，第二次多一条 | 只新增那一条；两源相同标识互不影响；状态 pending | ✅ 2026-12-07 |
| FS3 | 同上 | 4 个源：成功、404、解析时崩溃、成功；另有网页类型与停用的源 | 前后两个成功；失败原因写进信息源；后两者不抓；命令行文字正确 | ✅ 2026-12-07 |
| FS4 | 同上 | 抓取后删除信息源 | 条目保留，`source_id` 为空、`source_name` 还在 | ✅ 2026-12-07 |
| SS1 | `tests/db/test_starter_sources.py` | 影视已归档时添加推荐源；停用 CNBC 后再运行一次 | 新增 12、跳过 2；第二次新增 0，CNBC 仍停用 | ✅ 2026-12-07 |
| M1+ | `tests/db/test_migrations.py` | 同原有内容 + `raw_items` 表 | 12 张表都在 | ✅ 2026-12-07 |
| M4 | `tests/db/test_migrations.py` | 迁移到 head 后检查 `raw_items` | `article_id` 可为空，外键 → `articles.id`、ON DELETE SET NULL | ✅ 2026-12-14 |
| NP1 | `tests/db/test_news_pipeline.py` | 4 条：RSS 内容够长、太短（原文可抓）、为空（原文 404）、广告 | 发布 3、过滤 1；只抓后两条的原文；第二篇用原文、第三篇 brief（要点为空）；文章字段、原文链接、聚类、条目状态与 `article_id`、用量按用途正确；筛选请求带信息源标签 | ✅ 2026-12-14 |
| NP2 | `tests/db/test_news_pipeline.py` | 库里已有文章的网址 + 两个源的同一网址 | merged / published / merged，只撰写一次，两条 merged 指向对应文章 | ✅ 2026-12-14 |
| NP3 | `tests/db/test_news_pipeline.py` | 12 条；第一次撰写第二条时 429；第二次运行时抓原文意外崩溃、第二批筛选回答被截断 | 第一次：发布 1、停止原因与未处理 11、其余 pending、记一行失败用量；第二次：继续处理完，崩溃那条 failed（处理时出错）、截断那批 failed（筛选失败：…），不再有 pending | ✅ 2026-12-14 |
| NP4 | `tests/db/test_news_pipeline.py` | `limit=2` + `dry_run`（两条同一网址）；`format_summary`（试跑 / 停止 / 没有条目）；未配置模型时 `main`；`--limit 0` | 只筛选最新 2 条；可发布 1、合并 1；不写文章、条目不变、用量照记；排版文字正确；退出码 1 并打印说明；参数报错 | ✅ 2026-12-14 |
| LC1 | `tests/db/test_live_collector.py` | 假网络提供 1 个 RSS（2 条），筛选收录 1 条；另一次撰写第二篇时 429 | 返回 1、只请求 RSS、信息源 ok、文章非演示、条目 filtered + published；`PipelineStoppedError`（"原因；已发布 1 篇，其余下次继续"），已发布的保留、另一条 pending | ✅ 2026-12-14 |
| CD1 | `tests/db/test_clear_demo.py` | 演示数据 + 收藏 1 篇 + 1 篇有分析 + 1 篇真实文章共用演示聚类 + 1 篇独立真实文章；预览、执行、再算一次；演示模式下 `main(["--apply"])` | 预览不改数据；只剩已收藏演示文章与 2 篇真实文章；共用聚类与已收藏文章的聚类保留；分析删除；8 个演示信息源删除、已收藏文章链接 `source_id` 为空；再算为空；文字正确；返回 1 | ✅ 2026-12-14 |
| SD5 | `tests/db/test_clear_demo.py` | 真实模式下 `seed_demo.main([])` | 返回 1，打印拒绝说明，不连数据库 | ✅ 2026-12-14 |

### 7.3 接口测试（需要数据库）

| 编号 | 文件 | 场景 | 期望 | 状态 |
|---|---|---|---|---|
| A1 | `tests/api/test_domains_and_feed.py` | `GET /api/domains`；归档"影视"后再请求 | 7 个按顺序、字段 camelCase（2c-1 起含 `archivedAt`）；归档后 6 个 | ✅ 2026-12-02 |
| A2 | `tests/api/test_domains_and_feed.py` | `GET /api/feed`；再加一条成功和一条更晚的失败更新记录 | 16 篇（无过期新闻、7 篇精选）、时间倒序、内容类型为代码、领域为 `{slug,name,mark}`、全部演示；7 条头版按领域顺序且 AI 为 `news-ai-agents`；`lastRunAt` 先为 null，后为成功那条的完成时间 | ✅ 2026-12-02 |
| A3 | `tests/api/test_domains_and_feed.py` | 归档"影视"后 `GET /api/feed` | 文章与头版中都没有影视 | ✅ 2026-12-02 |
| A4 | `tests/api/test_domains_and_feed.py` | 插入发布于 −24h、−24h1s、+5m、+6m 的新闻 | 前后两端在窗口内的出现，其余不出现 | ✅ 2026-12-02 |
| A9 | `tests/api/test_domains_and_feed.py` | 13 / 14 / 15 天前的精选文章 + 1 小时前的真实新闻 + 收藏 1 篇演示文章；演示模式与真实模式各取信息流；真实模式的对话信息流材料 | 演示模式：13、14 天在，15 天不在，含演示文章；真实模式：只有 3 篇真实文章、头版无演示文章、收藏夹仍有那篇演示文章、对话材料也只有这 3 篇 | ✅ 2026-12-14 |
| A5 | `tests/api/test_articles_and_collections.py` | 文章详情；不存在的文章；未知路由；归档领域的文章 | 字段齐全（最新进展晚于发布）；两种 404 都是统一格式；归档领域文章仍 200 | ✅ 2026-12-02 |
| A6 | `tests/api/test_articles_and_collections.py` | 连续两次请求分析；不存在的文章 | 首次生成（demo、isDemo）；第二次内容相同且库中只有 1 行；404 | ✅ 2026-12-02 |
| A7 | `tests/api/test_articles_and_collections.py` | 文件夹列表与文件夹内文章；不存在的文件夹；非 UUID | 系统文件夹在前、数量 0 / 2；文章按加入时间倒序并带备注；404 not_found；422 validation_error（loc 指向 collection_id） | ✅ 2026-12-02 |
| DM1 | `tests/api/test_domains_write.py` | 新建 "Board Games!" / "游戏" / 与 AI 重名 / 空白名称 | slug `board-games` / `d-xxxxxx`、默认标记 ◇ / 409 conflict / 422；新领域排在最后 | ✅ 2026-12-02 |
| DM2 | `tests/api/test_domains_write.py` | 只改说明；改名；改成"科技"；不存在的 ID | 其他字段不变；slug 仍为 `ai`；409；404 | ✅ 2026-12-02 |
| DM3 | `tests/api/test_domains_write.py` | 归档 AI；再归档一次 | 默认列表无、`includeArchived` 有且 `archivedAt` 非空；AI 标签数为 0；仍 204 | ✅ 2026-12-02 |
| DM4 | `tests/api/test_domains_write.py` | 归档后恢复"影视"；再归档并新建同名"影视"后恢复 | 回到列表、BFI 不自动恢复标签；409 | ✅ 2026-12-02 |
| DM5 | `tests/api/test_domains_write.py` | 倒序重排；少一个；含未知 ID | 新顺序持久；422；422 | ✅ 2026-12-02 |
| SR1 | `tests/api/test_sources.py` | 新建带两个标签的源；非法 url；重复 url | 标签顺序与状态正确、出现在列表；422；409 | ✅ 2026-12-02 |
| SR2 | `tests/api/test_sources.py` | 无标签非 general；用已归档领域；用不存在的领域；只 general | 422；422；422；201 且标签为空 | ✅ 2026-12-02 |
| SR3 | `tests/api/test_sources.py` | 替换标签；只改备注；把标签改成空 | 标签为 finance；标签不变；422 | ✅ 2026-12-02 |
| SR4 | `tests/api/test_sources.py` | 删除 BFI；再删一次 | 204、文章链接保留且 `source_id` 为空、文章仍可读；404 | ✅ 2026-12-02 |
| CL1 | `tests/api/test_collections_write.py` | 新建、改名、重名；改"稍后阅读"名称 / 删除 / 改说明 | 201、改名生效、409；403 forbidden / 403 / 可以 | ✅ 2026-12-02 |
| CL2 | `tests/api/test_collections_write.py` | 连续收藏两次（第二次带备注）；收藏不存在的文章 / 到不存在的文件夹 | 只有 1 条、加入时间不变、备注更新；404；404 | ✅ 2026-12-02 |
| CL3 | `tests/api/test_collections_write.py` | 改备注；给不在文件夹的文章改备注；连续取消两次 | 备注更新；404；两次都 204 且文件夹为空 | ✅ 2026-12-02 |
| CL4 | `tests/api/test_collections_write.py` | 文章同时在临时文件夹与系统文件夹，删除临时文件夹 | 204；文章仍可读；只剩系统文件夹；已删文件夹的文章列表 404 | ✅ 2026-12-02 |
| CL5 | `tests/api/test_collections_write.py` | 从 {保留, 移除} 设为 {保留, 系统}；含不存在的文件夹；不存在的文章；设为空 | 结果正确且"保留"的备注还在、"移除"已清空；422；404；空列表 | ✅ 2026-12-02 |
| CL6 | `tests/api/test_collections_write.py` | 重排两个用户文件夹；只传一个 | 顺序为 稍后阅读、乙、甲；422 | ✅ 2026-12-02 |
| RF1 | `tests/api/test_refresh.py` | 发起 auto 更新并查询 | 202 running（triggeredBy=auto）→ succeeded、新增 3、完成时间 = 当前；信息流 lastRunAt 更新且出现 3 篇新文章 | ✅ 2026-12-02 |
| RF2 | `tests/api/test_refresh.py` | 已有 running 时再发起 | 200、返回同一条、记录数仍为 1 | ✅ 2026-12-02 |
| RF3 | `tests/api/test_refresh.py` | 采集器写入一篇后报错 | failed、errorMessage 为原因；文章数不变（已回滚）；lastRunAt 仍为 null | ✅ 2026-12-02 |
| RF4 | `tests/api/test_refresh.py` | 不存在的 ID / 非 UUID / trigger=cron | 404 / 422 / 422 | ✅ 2026-12-02 |
| RF5 | `tests/api/test_refresh.py` | 演示采集器连续两次；归档影视后再一次 | 各 3 条且 6 个 ID 不重复；2 条 | ✅ 2026-12-02 |
| RF6 | `tests/api/test_refresh.py` | 一条 running、一条 succeeded，执行启动修复 | 返回 1；running → failed 且原因正确；succeeded 不变 | ✅ 2026-12-02 |
| RF7 | `tests/api/test_refresh.py` | 以 `with TestClient(create_app())` 进入 lifespan | 启动修复被调用一次 | ✅ 2026-12-02 |
| RF8 | `tests/api/test_refresh.py` | demo / live（三种模型配置）/ live 无模型；通过接口发起；采集器抛 `PipelineStoppedError` | `DemoCollector` / `LiveCollector`（筛选用筛选模型、撰写回退 `OPENAI_MODEL`、门槛 5）/ `ModelUnavailableError`；接口 503 `model_unavailable` 带说明、不建更新记录；更新记录 failed 且 `errorMessage` 为该原因 | ✅ 2026-12-14 |
| EV1 | `tests/api/test_events_and_chat.py` | 合法条件（地点带空格）；预算 0 | not_connected、地点去空白、无 events 字段；预算返回 0 | ✅ 2026-12-02 |
| EV2 | `tests/api/test_events_and_chat.py` | 日期反向 / 范围 0、501、1.5 / 预算 -1 / 地点空白 | 全部 422 且带 details | ✅ 2026-12-02 |
| CH1 | `tests/api/test_events_and_chat.py` | 文章上下文；信息流上下文 | 含「文章 A」与"演示"、isDemo；3b 起还要 `citations` 为空、`usesDemoContent` 为 false；以"当前关联：…"开头 | ✅ 2026-12-03 |
| CH2 | `tests/api/test_events_and_chat.py` | 空白文本 / 缺 contextRef / kind=video | 全部 422 | ✅ 2026-12-02 |
| CH3 | `tests/api/test_chat_llm.py` | 假模型回复"…[1][7]。"，文章上下文 + 两条历史 | 200；正文 [7] 被删；`isDemo` false、`usesDemoContent` true；引用为该文章（标题、原文链接）；`llm_calls` 一行 ok（chat / fake / 实际模型名）；模型收到 5 条消息、材料含标题、历史与本条顺序正确（3c-1 起：模型收到 system ×3，回复带 `proposal: null`） | ✅ 2026-12-03 |
| CH4 | `tests/api/test_chat_llm.py` | 假模型抛 timeout | 503 `{code: model_unavailable, message: "模型响应超时，请重试", details: [{kind: timeout}]}`；`llm_calls` 一行 failed | ✅ 2026-12-03 |
| CH5 | `tests/api/test_chat_llm.py` | history 11 条 / 角色 system / 内容空白；10 条；不传 | 422 ×3；200；200 | ✅ 2026-12-03 |
| CH6 | `tests/api/test_chat_llm.py` | `get_llm_provider` 返回 None / 假模型 | `DemoChatResponder` / `LLMChatResponder` 且用的就是该模型 | ✅ 2026-12-03 |
| CH7 | `tests/api/test_chat_llm.py` | 假模型只调用：归档 D6、用用户给的网址新建信息源（标签 D1）、归档 D9 | 正文为默认文字；确认卡两项（体育的 ID / 新建请求含 AI 的 ID）+ 一项被拦下"清单里没有领域 D9"；模型收到 7 个工具、清单含"D6 ◌ 体育 · 启用"；体育未被归档、信息源数量不变 | ✅ 2026-12-03 |
| CH8 | `tests/api/test_chat_llm.py` | 演示模式说"把体育归档" | `isDemo` 为真、`proposal` 为 null、正文以对话管理说明结尾 | ✅ 2026-12-03 |
| A8 | `tests/api/test_articles_and_collections.py` | 文章在两个文件夹中 / 不在任何文件夹 / 不存在 | 返回两个 ID / 空列表 / 404 | ✅ 2026-12-02 |

### 7.4 手动验证（按 docs/DEVELOPMENT.md 第 3 节在开发库执行，2026-12-02 ✅）

| 操作 | 结果 |
|---|---|
| `uv run alembic upgrade head` | 升级到 `0001 (head)` |
| `seed_demo` 第一次 / 第二次 / `--reset` | 领域 +7、系统文件夹新建、信息源 +8、文章新增 17 → 全部 0 → 刷新 17 |
| `uvicorn --port 8001` + `curl /api/health` | 200 `{"status":"ok","database":"ok"}` |
| 2c-2：真实进程中 `POST /api/refresh-runs` → 立即再发一次 → 3 秒后查询；`/api/chat`；`/api/events/search` | 202 running → 第二次 200（同一条仍在跑）→ succeeded、新增 3；信息流 `lastRunAt` 同步更新、文章 16 → 19；演示回复正常；not_connected；启动日志无错误 |
| 3a：`alembic upgrade head`；`llm_usage`；`llm_usage --month 2026/12`（2026-12-03） | `0001 -> 0002`；"2026-12 还没有模型调用记录"；格式错误目前直接抛 `ValueError` 堆栈（可读性待改进） |
| 2b：`curl` 开发库上的 `/api/domains`、`/api/feed`、`/analysis`、不存在的文章、`/api/collections` | 7 个领域；16 篇文章、7 条头版、`lastRunAt` 为 null；分析 generator=demo；统一格式 404；只有"稍后阅读"系统文件夹 |

### 7.5 已知提示

- pytest 会出现 `StarletteDeprecationWarning`（TestClient 建议改用 `httpx2`），不影响结果。
- 4b-1 起导入 trafilatura 时 urllib3 会提示 `DependencyWarning`（SOCKS 代理需要 PySocks），不使用代理，不影响结果。

## 8. 数据库与环境

| 项目 | 说明 |
|---|---|
| 容器 | `docker compose up -d db`，镜像 `pgvector/pgvector:pg16` |
| 端口 | 宿主机 `localhost:5433`（避开本机 Homebrew PostgreSQL 的 5432） |
| 数据 | Docker 数据卷 `sig_pgdata`（不在项目文件夹；`docker compose down -v` 会删除） |
| 账号 | 根目录 `.env`（不进 git）；模板 `.env.example` |
| 开发库 / 测试库 / e2e 库 | `sig` / `sig_test`（测试自动创建并迁移）/ `sig_e2e`（每次 `pnpm test:integration` 整库重建，2d-2） |
| 表结构 | Alembic 管理，当前版本 `0004`（4b-1） |
| 大模型 | 根目录 `.env` 的 `OPENAI_API_KEY`、`OPENAI_MODEL`（由用户在 OpenAI 后台自行创建与选择；不进 git、不发给前端）；未配置时对话保持演示回复。4b-1：可另设 `OPENAI_FILTER_MODEL`、`OPENAI_WRITER_MODEL`（没填用 `OPENAI_MODEL`）与筛选门槛 `NEWS_MIN_IMPORTANCE`（默认 5）；`LLM_MAX_OUTPUT_TOKENS` 默认 4000。4b-2：`NEWS_MODE`（默认 demo；live 时更新按钮走真实抓取 + 流水线、信息流与对话不含演示文章；切换步骤见 `docs/DEVELOPMENT.md`）。自动化测试一律用假实现，不联网 |

## 9. 总结

阶段 2a 打好数据地基：领域与信息源可由用户管理，文章只属于一个主领域，收藏永久保留，更新记录同一时间只有一条在跑——这些规则由数据库约束直接保证。演示数据可重复写入，为 2b 的读取接口提供真实的数据库数据。阶段 3a 加上大模型地基：业务只依赖 `LLMProvider` 接口，换厂商只需新增一个实现；每次调用（含失败）都记入 `llm_calls`，上线前可按月统计 token 并比价。
