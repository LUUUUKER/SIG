# SIG 前端设计文档

> 维护规则：前端任何文件的新增、删除、改名，以及调用链、状态、已定规则的变化，都要**在同一次改动里**更新本文件。状态列必须如实标注：✅ 已实现 ／ 📝 计划中。
>
> 最近更新：2026-09-29 · 阶段 0 完成（F1、F2 通过）；阶段 1a 完成（L1–L23、S1–S19 通过）；阶段 1b 完成（样式、外壳、页眉、左栏、助手面板；H5、H7、C1–C9、C15、C16、F1、F2 通过），并修复首屏主题闪烁（L24、V13 通过）；阶段 1c 完成（完整页面与数据接入；H1–H4、H6、H8、H9、C10–C14、P1–P8 通过，共 87 个单元测试 + F2、V13）；阶段 1d 完成（V1–V12 在 5 种尺寸下通过：45 通过、17 按尺寸跳过；修复轮播程序滚动被中途同步打断、活动表单 751–950px 横向溢出）。**阶段 1 全部完成。** 2026-12-02 · 阶段 2d-1 代码完成（类型对齐后端、领域改由 API 提供、网址用 slug 与类型代码、收藏改走系统文件夹"稍后阅读"；仍只用演示数据），受影响测试按新约定修改并全部通过（89 个单元测试；e2e 45 通过、17 按尺寸跳过）。2026-12-03 · 阶段 2d-2 代码完成：`httpApi` 接入真实后端，`VITE_SIG_API` 切换（`pnpm dev` 默认 http，测试默认 mock）；演示数据 e2e 改到 5175；新增集成 e2e（5174 + 后端 8002 + 库 `sig_e2e`）；全部通过：单元 114（新增 HA 25 个）、演示数据 e2e 45 通过 / 17 跳过、集成 IN1–IN7 7/7。2026-12-03 · 阶段 2e-1 代码完成：管理页 `/manage`（领域管理：表格、↑↓ 排序、新建 / 行下编辑、归档可撤销、已归档可恢复；信息源子页为 2e-2 占位）；全部通过：单元 130（新增 16）、演示数据 e2e 45 通过 / 17 跳过（含 /manage/domains）、集成 IN1–IN8 8/8。2026-12-03 · 阶段 2e-2 代码完成：信息源管理 `/manage/sources`（表格、新建 / 行下编辑、标签勾选、启用开关即时保存、两步删除、无标签提示）；新增测试 L27–L29、S22–S23、HA1 +4、M5–M8、IN9，P9 与视觉路由同步修改；全部通过：单元 143（新增 13）、演示数据 e2e 45 通过 / 17 跳过（含 /manage/sources）、集成 IN1–IN9 9/9。2026-12-03 · 阶段 2f 代码完成：收藏夹界面——左栏"稍后阅读"改名"收藏"，`/saved`（系统文件夹"稍后阅读"）与 `/saved/:folderId`、文件夹标签带篇数、新建 / 编辑 / 两步删除文件夹、卡片"收藏到…"弹窗（勾选多个文件夹、当场新建、一次保存）、备注、自建文件夹"移出"带撤销；新增通用 `Dialog`；新增测试 L30–L31、S24–S26、HA1 +7、C17、CP1–CP2、SV1–SV4、V14、IN10，C5、C10、HA2、P5、V7、IN4 同步修改；全部通过：单元 162（新增 19）、演示数据 e2e 50 通过 / 17 跳过（新增 V14）、集成 IN1–IN10 10/10。2026-12-03 · 阶段 3b 代码完成（全部通过：单元 166（新增 4）、演示数据 e2e 50 通过 / 17 跳过、集成 IN1–IN10 10/10；后端 87）：sig 对话接真实模型（后端未配置 key 时仍为演示回复）——发送时附最近 10 条历史（跳过演示回复，重试沿用同一份）、回复下方列出引用（站内文章 + 原文 ↗）与"基于演示数据"提示、面板底部说明改为"sig 的回答由 AI 生成，可能有误，请点开原文核对"；新增 L32、S27–S28、C18，S5、S9、C8、C16、HA1 同步修改。2026-12-03 · 阶段 3c-1（后端）只改了 mockApi 的演示回复文字（加对话管理说明），确认卡界面在 3c-2。2026-12-06 · 阶段 3c-2 代码完成（全部通过：单元 179（新增 13）、演示数据 e2e 50 通过 / 17 跳过、集成 IN1–IN10 10/10）：确认卡界面——sig 提出修改时在回复下方列出，点「确认执行」由前端逐项执行并显示 ✓ / ✗，点「取消」不做修改；新增 L33、S29、C19–C20，S5 同步修改。2026-12-07 · 阶段 4a（后端抓取 RSS）前端只改超时：聊天与深度分析等 75 秒，其他仍 20 秒；新增 HA5；全部通过：单元 180、演示数据 e2e 50 通过 / 17 跳过、集成 10/10。2026-12-14 · 阶段 4b-2（真实模式）前端只改失败提示：页眉"更新失败 · 重试"悬停显示原因（`refreshStore.lastFailureMessage`）；C4 扩展、新增 S30。单元 181 通过、集成 10/10；演示数据 e2e 全量并行时 V2、V11 在 `networkidle` 超时（9–10 个），单独跑全部通过，改动前的代码（HEAD 9d9cf98）同样失败——属已有问题，待查。

## 1. 概览

SIG 是个人使用的 AI 新闻与活动阅读空间。前端负责展示与交互；数据、AI 调用和密钥全部在后端。

| 项目 | 选择 |
|---|---|
| 框架 | React 19 + TypeScript + Vite 8 |
| 路由 | React Router（阶段 1 引入） |
| 服务端数据 | TanStack Query（阶段 1 引入） |
| 界面状态 | Zustand（阶段 1 引入） |
| 样式 | 原生 CSS 变量 + CSS Modules；不使用组件库 |
| 测试 | Vitest + React Testing Library（单元/组件），Playwright（端到端） |
| 设计基线 | `../sig-handoff/prototype/index.html`（视觉参考，不是代码模板） |

### 已确认的产品规则（影响前端）

- **没有早晚报。** 采用"滚动 24h 信息流"：新闻、名人动态只展示最近 24 小时；精选文章不受 24h 限制但不重复推荐。
- **更新机制**：打开网页时若距上次更新超过 **8 小时**，后台自动更新；页眉显示"更新于 X 前"，可手动刷新。新结果以"有 N 条新内容"提示，点击后才刷新列表，不自动跳动。
- **头版**：每个启用中的领域（默认七个：AI、科技、GitHub、金融、中美政治、体育、影视）各取最近 24h 最重要的一条，按领域排序；某领域没有合格内容就跳过，绝不编造。
- **领域与网址（2d-1）**：领域列表来自 `GET /api/domains`（演示模式由 mockApi 提供），用户可增删改（管理页在 2e）。网址用领域 slug 与类型代码：`/domain/ai?type=curated`；类型代码 `news` / `curated` / `people` 对应 新闻 / 精选文章 / 名人动态，`news` 为默认、不写进网址。
- **标记**：「新」= 在上一次打开网页之后首次收录；「更新」= 看过的事件出现重大新进展。本次打开期间标记不消失。
- **主题**：按洛杉矶时间自动切换（06:00–18:00 浅色，其余深色），页眉可切换 浅 / 深 / 自动。浅色 = 原型早报配色，深色 = 原型晚报配色。
- **品牌 SIG**：点击回首页，内容类型重置为"新闻"。
- **收藏（2f）**：左栏入口"收藏"（◇）→ `/saved`。收藏不受 24h 限制、永久保留。"稍后阅读"是系统文件夹（不能改名、不能删），`/saved` 显示它；其他文件夹在 `/saved/:folderId`，不存在显示 404；页面顶部文件夹标签带篇数。◇ / ◆ 只表示是否在"稍后阅读"，点击只切换它；卡片"收藏到…"打开弹窗：勾选全部文件夹（初始为文章当前所在）、底部当场新建（自动勾上）、点"保存"一次提交（没改不发请求），"取消"什么都不改。文件夹管理在收藏页：新建（建好跳过去）、编辑名称与说明、两步删除（只解除关系，文章保留，删除后回到 /saved）；不做排序（新文件夹排最后）。备注只在收藏页编辑（每篇下方"写备注 / 编辑备注"，≤2000 字）。自建文件夹里每篇有"移出此文件夹"，提示带撤销（重新加入并带回备注，加入时间变为当前）；"稍后阅读"里用 ◆ 取消收藏。
- **助手**：仅页眉一个开关。窄屏时助手面板从页眉下方开始（页眉开关始终可点），点遮罩或 Esc 也可关闭。
- **对话历史**：LRU 保留最近 **10** 个对话（按最后活跃时间 `lastActiveAt`，发消息或切回都算使用）。点"新对话"开始新会话；切换文章不新开会话，每条消息各自记录关联上下文。空对话不保存、不占名额；当前对话不被淘汰。标题取首条消息前约 20 字。发送时同时冻结 `sessionId`、`ContextRef` 与历史（3b：本会话最近 10 条，跳过演示回复），回复写回原会话；后端不保存对话。会话存 localStorage（原计划阶段 3 改存数据库，3b 确认后端保持无状态，暂不迁移）。
- **引用与演示标注（3b）**：回复下方列出引用「[n] 标题」（链到 `/article/:id`）与「原文 ↗」（新窗口）；回复所依据的材料含演示文章时显示"本回答基于演示数据，不是真实新闻"；面板底部固定说明"sig 的回答由 AI 生成，可能有误，请点开原文核对"。
- **确认卡（3c-2）**：sig 想新建 / 修改 / 归档 / 恢复领域，或新建 / 修改 / 删除信息源时，回复下方出现确认卡，**点「确认执行」前不会有任何修改**。整张卡一起确认或取消，没有逐项勾选；不可恢复的项（删除信息源）标红；后端拦下的项单独列出原因。按顺序逐项执行（非原子），一项失败不影响后面的，逐项显示 ✓ / ✗ 与原因；之后只读，状态随会话保存在浏览器。执行到一半刷新页面：未完成的项标"执行被中断，请到「信息源与领域」核对"，不会回到待确认，避免重复执行。
- **助手标题栏**：头像、sig · 阅读伙伴 … [历史]（时钟图标）[新对话]（加号图标）。历史在面板内展开列表：标题、关联文章、"X 前"，可切换、可单条删除。取代原型的"重置"。
- **其他默认值**：首次访问不标「新」；24h 边界含等于 24h、容忍未来 5 分钟；`needsRefresh` 遇未来时间返回 false；活动范围为 1–500 的整数 miles；模拟更新约 2 秒并新增几条演示内容；快捷问题只作为消息发送，不跳转页面。
- **发送按钮**：输入为空或回复中时保持禁用样式（半透明），与原型"始终实心"不同，由用户于 2026-09-30 确认保留。
- **窄屏导航**：横排导航最前面放"为你精选 / 收藏 / 近期活动 / 信息源与领域"，竖线后接启用中的领域。
- **信息源与领域管理页（2e-1）**：左栏 MY EDITION 入口"信息源与领域"（▦）→ `/manage`（默认 `/manage/domains`，另有 `/manage/sources`）。领域：表格 + ↑↓ 排序 + 行下展开表单；归档立即执行并提示"已归档「X」· 撤销"，已归档的放在底部折叠区可恢复；不做乐观更新，以服务器结果为准。信息源（2e-2）：表格（名称与网址、类型、标签、启用、上次抓取、编辑 / 删除）；标签用勾选框（general + 启用领域），至少选一个；启用开关点一下即保存；删除需再点一次确认；既不 general 也没有领域标签的信息源（通常因领域被归档）在标签列标出"无标签：不会进入任何领域"，表格上方提示数量；不做搜索 / 筛选。
- **欢迎语**与时间段无关（不再提"晨间/晚间精选"）。
- 必须保留的外观：克制科技风、浮雕卡片、内凹输入；页眉为 SIG｜每日鼓励句 … 控件；无顶部方案栏、无「你的关注」、无「每日一句」标签；左栏 MY EDITION / DOMAINS，DOMAINS 上方细分割线；聊天标题栏底线与页眉底线对齐；输入框 26px 起、144px 封顶后内部滚动；活动为紧凑表单 + 放大镜按钮。

## 2. 分层规则

```
features/（页面与业务） → components/（通用界面） → state/（界面状态） → services/（数据） → lib/（纯函数）
```

- 只能沿箭头方向依赖，禁止反向引用。`app/` 位于最上层，负责组装。
- `lib/` 只放纯函数，不引用 React，最容易测试。
- `services/` 是唯一接触数据的地方。有两个实现：`httpApi`（真实后端）与 `mockApi`（演示数据），由 `VITE_SIG_API` 选择，页面代码不改。
- 测试文件与被测文件同目录（`xxx.test.ts(x)`）；Playwright 端到端测试放 `e2e/`。
- 每个文件开头写中英双语概览注释；每个函数写输入、输出、功能与步骤。

## 3. 目录结构

```
frontend/
├─ FRONTEND.md               本文档
├─ index.html                HTML 外壳（lang=zh-CN，标题 SIG）
├─ .env.development          pnpm dev 的默认环境变量：VITE_SIG_API=http（进 git，无密钥）
├─ vite.config.ts            Vite 与 Vitest 配置；/api 代理到 VITE_API_PROXY_TARGET（默认 127.0.0.1:8001）；themeBootPlugin 把 bootTheme 内联进 <head>
├─ playwright.config.ts      演示数据 e2e：在 5175 启动强制 mock 的 Vite（不复用已开的服务器）；desktop-chromium 跑 smoke / themeBoot；desktop-1440 / 1920 / 1024、tablet-768、mobile-390 五个项目跑 visual.spec.ts；忽略 e2e/integration
├─ playwright.integration.config.ts  集成 e2e：后端 8002（app.scripts.e2e_backend 先重建 sig_e2e）+ http 模式 Vite 5174；单 worker 依次执行
├─ e2e/                      Playwright 测试
│  ├─ smoke.spec.ts          F2
│  ├─ themeBoot.spec.ts      V13
│  ├─ visual.spec.ts         V1–V12、V14（视觉与布局验收，按宽度跳过不适用的用例）
│  ├─ helpers.ts             openApp、isDesktop、ensureChatOpen、chatToggle、boxOf
│  ├─ integration/app.spec.ts  IN1–IN10（真实后端，pnpm test:integration）
│  └─ screenshots/           V10 生成的新版 / 原型对比截图（不进 git）
├─ public/favicon.svg        SIG 图标
└─ src/
   ├─ main.tsx               入口
   ├─ vite-env.d.ts          VITE_SIG_API、VITE_API_PROXY_TARGET 的类型声明
   ├─ test/setup.ts          Vitest 全局准备（默认窄屏 matchMedia、每个测试后重置 store）
   ├─ test/testUtils.tsx     测试辅助：setViewportMatches、resetStores、createTestApi、TestProviders、renderApp
   ├─ app/                   组装层：布局、路由、全局 hook
   ├─ styles/                设计 token 与全局样式
   ├─ lib/                   纯函数
   ├─ services/              数据类型、API 接口与 mock 实现、Query 钩子
   ├─ state/                 Zustand 界面状态
   ├─ components/            通用组件
   └─ features/              feed / articles / saved / collections / events / chat / manage / notFound
```

## 4. 文件职责

### 4.1 入口与组装 `app/`

| 文件 | 状态 | 职责 |
|---|---|---|
| `main.tsx` | ✅ | 引入 `tokens.css`、`base.css`；`QueryClientProvider`（`createQueryClient()`）包住 `react-router/dom` 的 `RouterProvider` |
| `app/router.tsx` | ✅ | `appRoutes`（测试复用）与 `createAppRouter()`；`/` 与 `/domain/:domain` → FeedPage，`/article/:articleId` → ArticlePage，`/saved` 与 `/saved/:folderId`（2f）→ SavedPage，`/events` → EventPage，`/manage` → ManageLayout（index 跳到 `domains`；`domains` → DomainsPanel，`sources` → SourcesPanel，2e-1），`*` → NotFoundPage，全部挂在 AppShell 下；内容类型用 `?type=`。1b 的临时 `PlaceholderPage.tsx` 已在 1c 删除 |
| `app/AppShell.tsx` + `.module.css` | ✅ | 页眉 + 左栏 + `<main id="main-content">`（路由出口）+ ChatPanel + ToastHost。桌面：页面不滚动，助手打开时 workspace 右侧让出 `--chat-width`；窄屏：覆盖面板 + 遮罩。屏宽跨过 951px 时设置默认显隐；Esc（窄屏打开时或焦点在面板内）关闭；关闭后焦点回到页眉开关。页眉更新状态来自 `useAutoRefresh()` |
| `app/useMediaQuery.ts` | ✅ | `useMediaQuery(query)`（useSyncExternalStore 订阅 matchMedia）、`DESKTOP_QUERY = (min-width: 951px)` |
| `app/useTheme.ts` | ✅ | `resolveTheme(mode, now)`、`useMinuteClock()`（每分钟变化一次的分钟序号）、`useTheme()`：写入 `<html data-theme>` |
| `app/useVisitTracker.ts` | ✅ | 启动时调用 `uiStore.recordVisit()`；该动作每个会话只生效一次，StrictMode 重复执行也安全 |
| `app/useAutoRefresh.ts` | ✅ | 返回 RefreshStatus 的 props。信息流首次加载后本会话只判断一次（`refreshStore.autoRefreshAttempted`，StrictMode 安全）：`needsRefresh(lastRunAt, now, 8h)` 为真则发起；轮询到结束交给 `refreshStore.completeRun`；手动更新且无新内容提示"已是最新内容"；时间优先用最近一次成功的完成时间，`now` 来自分钟时钟。4b-2：发起失败时 `markStartFailed(error.message)`，失败状态下额外返回 `failureMessage` |

### 4.2 样式 `styles/`

| 文件 | 状态 | 职责 |
|---|---|---|
| `tokens.css` | ✅ | `:root` 为浅色（原早报）、`:root[data-theme='dark']` 为深色（原晚报）的颜色与材质变量，含 `--orb` 与按钮填充 `--fill-*`；布局变量 `--header-height`（81，≤600 为 110）、`--sidebar-width`（190 / 951–1180 为 150 / ≥1550 为 210 / ≤950 为 135）、`--chat-width`（345 / 300 / 385）、`--main-padding-x`；`--danger`（3c-2，不可恢复操作的红色，浅 / 深各一个） |
| `base.css` | ✅ | reset、`[hidden]` 强制隐藏、按钮/链接默认、焦点环、`.page-material` 背景细网格、`.visually-hidden`、细滚动条、减少动态效果；桌面时 html/body/#root 高 100% 且不滚动 |

### 4.3 纯函数 `lib/`

| 文件 | 函数 | 状态 | 作用 |
|---|---|---|---|
| `manageForms.ts` | `DomainDraft`、`DomainChanges`、`DomainFieldErrors`、`DOMAIN_LIMITS`、`DEFAULT_DOMAIN_MARK`、`emptyDomainDraft()`、`normalizeDomainDraft(draft)`、`validateDomainDraft(draft)`、`toDomainChanges(original, draft)` | ✅ | 2e-1 新增：领域表单规则。长度与后端一致（名称 1–64、符号 1–8、说明 ≤500），按字符（码点）计、先去首尾空白；`toDomainChanges` 只返回改过的字段，没改返回 `{}` |
| `sourceForms.ts` | `SOURCE_KINDS`、`SourceKind`、`SOURCE_KIND_LABELS`、`SourceDraft`、`SourceChanges`、`SourceFieldErrors`、`SOURCE_LIMITS`、`emptySourceDraft()`、`normalizeSourceDraft(draft)`、`isHttpUrl(value)`、`validateSourceDraft(draft)`、`toSourceChanges(original, draft)`、`describeFetchStatus(fields, now)` | ✅ | 2e-2 新增：信息源表单规则。名称 1–64、备注 ≤2000（按码点）；网址必须是完整的 http(s) 地址；必须勾选 general 或至少一个领域；`normalizeSourceDraft` 去首尾空白、领域 id 去重；`toSourceChanges` 只返回改过的字段，标签按集合比较（只换顺序不算改），变了就给完整 `domainIds`；`describeFetchStatus` → "尚未抓取" / "3 小时前 · 成功" / "… · 失败：原因" |
| `collectionForms.ts` | `CollectionDraft`、`CollectionChanges`、`CollectionFieldErrors`、`COLLECTION_LIMITS`、`emptyCollectionDraft()`、`normalizeCollectionDraft(draft)`、`validateCollectionDraft(draft)`、`toCollectionChanges(original, draft)`、`validateNote(note)` | ✅ | 2f 新增：文件夹表单规则（名称 1–64、说明 ≤500，按码点、先去空白）与备注长度（≤2000，空备注合法）；`toCollectionChanges` 只返回改过的字段 |
| `contentTypes.ts` | `CONTENT_TYPE_CODES`、`ContentTypeCode`、`CONTENT_TYPE_LABELS`、`DEFAULT_CONTENT_TYPE`、`parseContentType(value)` | ✅ | 2d-1 新增，取代 `domains.ts`（已删除；领域改由 API 提供）：三种内容类型代码（与后端一致）及中文名；`parseContentType` 把 `?type=` 转成合法代码，非法值回到 `news` |
| `layoutIds.ts` | `MAIN_CONTENT_ID` | ✅ | 布局元素 ID（1c 新增）。放在 lib 而不是 app，是为了让 features 引用时不违反分层 |
| `laTime.ts` | `losAngelesParts(now)` | ✅ | 当前时刻换算为洛杉矶的年月日时分（Intl 时区，自动处理夏令时） |
| | `themeForTime(now)` | ✅ | 洛杉矶 06:00–18:00 返回 `light`，其余 `dark` |
| | `dailyEncouragement(now)` | ✅ | 同一洛杉矶日期返回同一句鼓励语，相邻两天不同 |
| `freshness.ts` | `needsRefresh(lastRunAt, now, hours = 8)` | ✅ | null → true；未来时间 → false；满间隔 → true |
| | `isWithin24h(publishedAt, now)` | ✅ | 含恰好 24h；容忍未来 5 分钟，更远的未来视为异常 |
| | `formatUpdatedAgo(lastRunAt, now)` | ✅ | 刚刚 / N 分钟前 / N 小时前 / N 天前 / 尚未更新（"更新于"前缀由组件加） |
| `badges.ts` | `badgeFor(item, previousVisitAt, seenClusters)`、`BADGE_LABELS` | ✅ | 返回 `'new'` / `'update'` / `null`；看过的事件优先判断更新；首次访问不标新 |
| `headlines.ts` | `pickHeadlines(items, now, domainOrder)` | ✅ | 只看 24h 内的新闻（`contentType === 'news'`）；按 `item.domain.slug` 分组，每领域最高分（同分取更新）；按传入的 slug 顺序排列；缺失领域跳过 |
| `eventFilters.ts` | `EVENT_CATEGORIES`、`defaultFilters(now)`、`validateFilters(draft)`、`toQuery(draft)` | ✅ | 活动默认条件（LA、60、今天到下月同日，月末截断）、校验、转查询。原计划放 `features/events/`，因 `state/uiStore` 需要其类型而移到 `lib/`（分层规则禁止 state 引用 features） |
| `composerHeight.ts` | `composerHeight(scrollHeight)` | ✅ | 输入框高度限制 26–144px，超出时内部滚动。同理从 `features/chat/` 移到 `lib/` |
| `chatHistory.ts`（3b） | `buildChatHistory(messages, limit = 10)`、`MAX_HISTORY_MESSAGES`、`HISTORY_MESSAGE_MAX_CHARS` | ✅ | 跳过演示回复；取最后 10 条、保持顺序；每条按字符截到 4000（与后端校验一致）；只留 `role`、`content` |
| `proposalActions.ts`（3c-2） | `executeAction(api, action)`、`ActionApi` | ✅ | 确认卡的一项操作 → 对应的 `SigApi` 方法（7 种）；接口错误原样抛出；不认识的 kind 抛"不支持的操作"、不发请求 |
| `themeBoot.ts` | `bootTheme(storage, now, root)` | ✅ | 首屏主题：React 加载前读取 `sig-ui` 中的 `themeMode`（读取失败按自动），写入 `<html data-theme>`，消除深色时段首屏闪浅色。由 `vite.config.ts` 的 `themeBootPlugin` 以源码内联进 `<head>`，因此函数必须完全自包含；与 `resolveTheme` 的一致性由 L24 保证 |

### 4.4 数据层 `services/`

| 文件 | 状态 | 职责 |
|---|---|---|
| `types.ts` | ✅ | 2d-1 起与后端返回结构一一对应：`DomainInfo`（id、slug、name、mark、description、sortOrder、archivedAt）、`DomainRef`（slug、name、mark）、`Article`（`domain: DomainRef`、`contentType: ContentTypeCode`、标题、摘要、重点、发布时间、首次收录时间、事件 ID、最新进展时间、重要度、阅读时长、来源、是否演示）、`Source`（`publishedAt` 可为 null）、`ArticleAnalysis`（含 `generator`）、`Feed`、`Collection`（id、name、description、isSystem、sortOrder、itemCount）、`CollectionItem`（article、addedAt、note）、`RefreshTrigger`、`RefreshRun`（含 `triggeredBy`）、`EventSearchResult`、`ContextRef`、`ChatMessage`、`ChatRequest`、`ChatReply`（3b：`ChatRequest.history?: ChatHistoryMessage[]`；`ChatReply` 加 `usesDemoContent`、`citations: ChatCitation[]`（index、articleId、title、url 可为 null）；`ChatMessage` 加可选的 `citations`、`usesDemoContent`，旧会话里的消息没有这两个字段）；重新导出 `DomainDraft`、`DomainChanges`（2e-1）；2e-2：`SourceDomainTag`（id、slug、name）、`SourceInfo`（id、name、url、kind、enabled、isGeneral、notes、domains、lastFetchedAt、lastFetchStatus、lastFetchError、createdAt），重新导出 `SourceKind`、`SourceDraft`、`SourceChanges`；2f：重新导出 `CollectionDraft`、`CollectionChanges`；时间一律 ISO 字符串。3c-2：`ProposedAction`（按 `kind` 区分 payload）、`RejectedAction`、`ChatProposal`、`ActionResult`、`ProposalState`（pending / executing / done / cancelled + 按位置对应的 `results`）；`ChatReply.proposal`（可为 null）；`ChatMessage.proposal?`、`proposalState?` |
| `errors.ts` | ✅ | `ApiError`（请求失败；2d-2 起可带 HTTP 状态码 `status` 与后端错误代码 `code`）、`NotFoundError`（对象不存在） |
| `api.ts` | ✅ | `SigApi` 接口（2d-1 对齐后端）：`getDomains`、2e-1 领域管理 `listAllDomains`、`createDomain(draft)`、`updateDomain(id, changes)`、`archiveDomain(id)`、`restoreDomain(id)`、`reorderDomains(orderedIds)`、2e-2 信息源 `listSources`、`createSource(draft)`、`updateSource(id, changes)`、`deleteSource(id)`、`getFeed`、`getArticle`、`getArticleAnalysis`（打开详情才生成）、`listCollections`、`listCollectionItems(collectionId)`、`saveToCollection(collectionId, articleId)`、`removeFromCollection(collectionId, articleId)`、2f 收藏夹 `saveToCollection(…, note?)`（给了备注才改备注）、`createCollection(draft)`、`updateCollection(id, changes)`、`deleteCollection(id)`、`updateCollectionNote(collectionId, articleId, note)`、`getArticleCollections(articleId)`、`setArticleCollections(articleId, ids)`（返回文件夹 ID 数组）、`startRefresh(trigger)`、`getRefreshStatus`、`searchEvents`、`sendChat`；`selectApi(mode)`：`'http'` → `createHttpApi()`，其他或未设置 → `createMockApi()`；`api = selectApi(import.meta.env.VITE_SIG_API)`（`pnpm dev` 由 `.env.development` 设为 http；Vitest 不读该文件，默认 mock） |
| `httpApi.ts` | ✅ | 2d-2 新增。`createHttpApi({ baseUrl = '', fetchImpl = fetch, timeoutMs = 20000 })`：28 个方法各对应一个后端接口（`GET /api/domains`、2e-1：`GET /api/domains?includeArchived=true`、`POST /api/domains`、`PATCH` / `DELETE /api/domains/:id`、`POST /api/domains/:id/restore`、`PUT /api/domains/order {ids}`；2e-2：`GET` / `POST /api/sources`、`PATCH` / `DELETE /api/sources/:id`；2f：`POST /api/collections`、`PATCH` / `DELETE /api/collections/:id`、`PATCH /api/collections/:id/items/:articleId {note}`、`GET` / `PUT /api/articles/:id/collections {collectionIds}`（取出 `collectionIds` 数组），收藏带备注时 PUT 请求体为 `{note}`；`GET /api/feed`、`GET /api/articles/:id`、`GET /api/articles/:id/analysis`、`GET /api/collections`、`GET /api/collections/:id/items`、`PUT` / `DELETE /api/collections/:id/items/:articleId`、`POST /api/refresh-runs {trigger}`、`GET /api/refresh-runs/:id`、`POST /api/events/search`、`POST /api/chat`）；路径中的 id 用 `encodeURIComponent`。内部 `request`：超时中止 → "请求超时，请重试"；网络失败 → "无法连接服务器，请确认后端已启动"；非 2xx → `toApiError`（读统一错误体 `{error:{code,message}}`，404 → `NotFoundError`，其余 → `ApiError`，非 JSON 用"请求失败（状态码）"）；204 → undefined；成功但不是 JSON → "服务器返回了无法识别的数据"。4a：`modelTimeoutMs`（默认 `MODEL_TIMEOUT_MS` = 75000）用于 `sendChat` 与 `getArticleAnalysis`，长于后端等模型的最坏情况（30 秒 × 2 次） |
| `mockData.ts` | ✅ | `MOCK_DOMAINS`（与后端默认七领域一致：slug、名称、符号、顺序）、`domainRef(slug)`；`buildMockArticles(now)`（七领域新闻 + 1 条超 24h 的过期新闻 + 名人动态 + 7 篇精选）、`buildRefreshBatch(completedAt)`（模拟更新新增 3 条）、`buildDemoAnalysis(article)`（`generator: 'demo'`）；全部 `isDemo: true`；2e-2：`buildMockSources(createdAt)`（8 个演示信息源，与后端演示信息源一致：类型网页、各带一个领域标签、备注"演示信息源"、尚未抓取） |
| `mockApi.ts` | ✅ | `createMockApi({ now, latencyMs, refreshDurationMs, initialLastRunAt })`：内存状态、模拟延迟（默认 250ms）、`configureMock({ failNext })` 模拟一次失败；默认上次更新为 9 小时前，使首次打开触发模拟更新（约 2 秒）；进行中不重复发起；重复更新不重复加入内容。2d-1：内存收藏夹只有系统文件夹（`MOCK_SYSTEM_COLLECTION_ID`）；收藏 / 取消都幂等（重复收藏保留原 `addedAt`），文件夹不存在抛 `NotFoundError`；`startRefresh(trigger)` 记录 `triggeredBy`。2e-1：领域改为内存中可修改，模拟后端规则（启用领域重名 409、slug 由名称生成且不变、新建排最后、归档后从 `getDomains` 与信息流 / 头版中消失、恢复时重名 409、重排必须恰好是全部启用领域否则 422、改名同步文章里的领域名）；错误带 `status` 与 `code`。2e-2：内存信息源，模拟后端规则（按名称排序；网址规范化后重复 → 409；领域不存在或已归档 → 422；没有 general 也没有标签 → 422；`updateSource` 只有给了 `domainIds` 才替换标签；删除后再删 → NotFoundError）；归档领域时从所有信息源上解除该标签，改名同步信息源标签名。2f：文件夹可新建 / 修改 / 删除（重名 409；"稍后阅读"改名或删除 403 forbidden；新建排最后；删除只删收藏关系）；列表系统文件夹在前、再按 sortOrder；收藏给了备注才改备注；改备注时不在该文件夹 → 404、超长 → 422；`setArticleCollections` 文件夹不存在 → 422、文章不存在 → 404，已在的保留加入时间与备注。3b：`sendChat` 仍为演示回复，返回 `usesDemoContent: false`、`citations: []`（与后端演示回复一致）。3c-1：演示回复末尾加"对话管理信息源与领域需要连接模型，现在请在左栏「信息源与领域」管理页操作。"（与后端一致；S5 只检查包含上下文与"演示"，不受影响）。3c-2：`sendChat` 返回 `proposal: null` |
| `apiContext.ts` | ✅ | `ApiContext`（默认值为 `api`）与 `useApi()`：测试注入全新 mock，避免测试之间共享内存状态 |
| `queryClient.ts` | ✅ | `createQueryClient({ retry })`：数据 1 分钟内新鲜、窗口聚焦不重新获取；失败重试 1 次但 `NotFoundError` 不重试（重试规则只在这里定义）；测试传 `retry: false` |
| `queries.ts` | ✅ | `queryKeys`（含 `domains`、`domainsAll`、`collections`、`collectionItems(id)`）、`REFRESH_POLL_MS = 1000`；`useDomains`、`useFeed`、`useArticle`、`useArticleAnalysis`、`useCollections`、`useSystemCollection()`（返回 `{ systemCollection, query }`）、`useCollectionItems(collectionId \| null)`（null 时不请求）；`useToggleCollectionItem`（变量 `{ collectionId, article, saved }`；`onMutate` 乐观更新该文件夹的列表，`onError` 回滚，`onSettled` 重新获取该文件夹与文件夹列表但不等待，避免调用方的提示被推迟；不弹提示，数据层不依赖状态层）；`useStartRefresh`（`mutate(trigger)`）、`useRefreshRun(runId)`（running 时每秒轮询）；`useEventSearch(query)`（null 时不请求）；2e-1：`useAllDomains`、`useDomainMutations()` → `{ create, update, archive, restore, reorder }`，成功后（不等待）刷新 `domains`、`domainsAll`、`feed`、`article`、`collectionItems`，不做乐观更新（2e-2 起也刷新 `sources`）；2e-2：`queryKeys.sources`、`useSources`、`useSourceMutations()` → `{ create, update, remove }`，成功后（不等待）刷新 `sources`；2f：`queryKeys.articleCollections(id)`、`useArticleCollections(id \| null)`（每次打开都重新读取）、`useSetArticleCollections()`、`useCollectionMutations()` → `{ create, update, remove }`、`useCollectionItemMutations()` → `{ updateNote, remove, restore }`，成功后（不等待）刷新 `collections`、全部 `collectionItems`、全部 `articleCollections`；`useToggleCollectionItem` 结束后也刷新这篇文章的 `articleCollections`。原计划的 `useRefresh` 拆成这两个钩子，由 `useAutoRefresh` 组合。3c-2：`useProposedActions()` 返回 `{ run(action), refresh() }`（refresh = `invalidateDomainData`，一张卡执行完调用一次） |

### 4.5 界面状态 `state/`

每个 store 都提供工厂函数（`createXxxStore(options)`，测试注入存储、时钟、api）、应用实例和 React 钩子（`useXxxStore(selector)`）。选择器返回新数组时须配合 `useShallow`，否则会无限重渲染。

| 文件 | 状态 | 内容 |
|---|---|---|
| `storage.ts` | ✅ | `createSafeStorage(getStorage)`（读写全部 try/catch，失败时等同无存储）、`browserStorage`、`createMemoryStorage()` |
| `uiStore.ts` | ✅ | `themeMode`、`chatOpen`、`readingContext`（默认"为你精选 · 最近 24 小时"）、`previousVisitAt`、`lastVisitAt`、`visitRecorded`（1b 新增：本会话是否已记录访问，不持久化，使 `recordVisit` 只生效一次）、`seenClusters`、`activityDraft`、`submittedActivityQuery`、`activityCategory`；动作 `setThemeMode`、`setChatOpen`、`toggleChat`、`setReadingContext`、`recordVisit`、`markClusterSeen`、`updateActivityDraft`、`submitActivityQuery`、`setActivityCategory`。持久化键 `sig-ui`，只存 `themeMode`、`lastVisitAt`、`seenClusters` |
| `chatSessionStore.ts` | ✅ | `sessions`（LRU 上限 10）、`activeSessionId`（null = 新对话空白页）、`draft`（全局一份，不持久化）；每会话 `status`（idle / replying / error）、`errorMessage`、`pendingRequest`。动作 `setDraft`、`sendMessage(text, contextRef)`、`retry(sessionId)`、`startNewSession`、`switchSession`、`deleteSession`。3b：`pendingRequest` 带发送时冻结的 `history`（`buildChatHistory(当前会话已有消息)`），重试原样重发；回复的 `citations`、`usesDemoContent` 写进消息。工具 `makeSessionTitle`、`evictLeastRecentlyUsed`、`selectActiveSession`、`selectSessionsByRecent`。持久化键 `sig-chat-sessions`；刷新时仍在回复中的会话变为"回复被中断，可重试"。3c-2：带确认卡的回复存 `proposal` 与 `proposalState`（初始 pending）；动作 `updateProposalState(sessionId, messageId, change)`；选择器 `selectMessage`；刷新时仍在执行的卡变为 done，未完成的项为 `INTERRUPTED_ACTION_MESSAGE` |
| `toastStore.ts` | ✅ | 同一时间一条提示（新提示替换旧提示并重置计时），6.5 秒自动消失；`showToast(message, undo?)`、`dismissToast`、`undoToast` |
| `refreshStore.ts` | ✅ | 1c 新增，会话内状态、不持久化：`autoRefreshAttempted`、`activeRunId`、`activeRunIsManual`、`lastHandledRunId`、`latestRunAt`、`lastRunFailed`、`pendingNewArticleCount`；动作 `markAutoRefreshAttempted`、`beginRun`、`completeRun(run)`（同一个 run 只处理一次，成功累加待显示条数）、`markStartFailed(message?)`、`clearPending`。页眉与"有 N 条新内容"共享它。4b-2：新增 `lastFailureMessage`——发起失败存错误说明，更新记录失败存 `run.errorMessage`，`beginRun` 与成功时清空 |

### 4.6 通用组件 `components/`

| 文件 | 状态 | 职责 |
|---|---|---|
| `Header/Header.tsx` + `Header.module.css` | ✅ | `Header({ refresh })`：SIG 链接（名称"SIG 首页"，指向 `/`，因此类型回到新闻）｜每日鼓励句 … RefreshStatus、ThemeToggle、头像（LK）、ChatToggle。≤950 页眉 sticky、隐藏更新文字只留图标；≤600 两行布局、隐藏头像 |
| `Header/ThemeToggle.tsx` | ✅ | 浅 / 深 / 自动，内凹三段切换，`aria-pressed` 表示当前项 |
| `Header/RefreshStatus.tsx` | ✅ | 纯展示：`status`（idle / running / failed）、`lastRunAt`、`now`、`onRefresh`；idle"更新于 X 前"或"尚未更新"，running"更新中…"且按钮禁用、图标旋转，failed"更新失败 · 重试"。4b-2：可选 `failureMessage`，失败时按钮 `title="更新失败：{原因}"`（悬停可见，例如真实模式缺模型、额度用完） |
| `Header/ChatToggle.tsx` | ✅ | 唯一助手开关（`id="chat-toggle"`，`aria-controls="chat"`，`aria-expanded` 与面板一致，名称在"隐藏/显示 sig 助手"间切换）；导出 `CHAT_TOGGLE_ID`、`CHAT_PANEL_ID` |
| `Sidebar/SidebarNav.tsx` + `.module.css` | ✅ | MY EDITION + DOMAINS 两个 `<nav>`（DOMAINS 上方分割线）；NavLink 自动加 `aria-current="page"`；DOMAINS 由 `useDomains` 提供（2d-1，`DomainLinks` 子组件：加载中"领域加载中…"，失败"领域加载失败 · 重试"）；领域链接用 slug 并保留当前 `?type=` 代码。≤600 横排可滑动，个人入口在前、竖线后接领域 |
| `Sidebar/navLinks.ts` | ✅ | `PERSONAL_LINKS`（2f 把"稍后阅读"改名"收藏"，`/saved/*` 下保持高亮；2e-1 加"信息源与领域" `/manage`；SidebarNav 只对 `/` 用完全匹配，`/manage/*` 下该入口保持高亮）、`domainPath(domainSlug, contentType)` → `/domain/<slug>`，非默认类型加 `?type=<代码>`（从组件文件拆出，保证热更新可用） |
| `StatusView.tsx` + `.module.css` | ✅ | `StatusView({ state, message, onRetry })`：loading / empty 用 `role="status"`，error 用 `role="alert"` 并带重试 |
| `ToastHost.tsx` + `.module.css` | ✅ | 始终存在的 `role="status"` 区域，显示当前提示与"撤销" |
| `icons/Icons.tsx` | ✅ | `PanelIcon`、`SearchIcon`、`RefreshIcon`、`HistoryIcon`、`PlusIcon`、`CloseIcon`（线性 SVG，对读屏隐藏） |
| `Dialog/Dialog.tsx` + `.module.css` | ✅ | 2f 新增：`Dialog({ title, onClose, children })`，父组件渲染即打开；portal 到 body，遮罩（层级在页眉之上、提示条之下）+ 居中面板，`role="dialog"`、`aria-modal`、标题作可访问名称；打开聚焦第一个可操作元素，Tab / Shift+Tab 在面板内循环，Esc 或点遮罩（不含面板内；mousedown 先 `preventDefault()`，免得默认聚焦把焦点移到 body）关闭，卸载后焦点回到打开前的元素。不用原生 `<dialog>`（jsdom 的 showModal 支持不完整） |
| `PageHeading.tsx` + `.module.css` | ✅ | 1c 新增：紧凑页面标题 `<h1>`（24px）；首页用 `visuallyHidden` 只对读屏可见（原型首页不显示大标题） |

### 4.7 页面与业务 `features/`

| 文件 | 状态 | 职责 |
|---|---|---|
| `feed/FeedPage.tsx` | ✅ | 首页与领域页共用：领域页先等 `useDomains`（加载中"正在加载领域…"，失败可重试），加载完仍找不到该 slug 才显示 404；`?type=` 代码决定内容类型；按 `article.domain.slug` 与 `article.contentType` 筛选；阅读上下文"<领域名或为你精选> · <类型中文名>"；加载 / 失败可重试；首页 + 新闻显示头版轮播（没有头版就不显示）；NewContentBanner、ContentTypeTabs、ArticleList；首页底部 ActivityTeaser；`useScrollMemory` |
| `feed/ArticleList.tsx` | ✅ | 1c 新增，信息流与收藏页共用：用 `badgeFor` 算标记、`useSaveToggle` 处理收藏；"与 sig 深聊"＝进入详情 + 打开助手并聚焦输入框 + 提示；空列表显示传入的空状态文案；2f：记下 `pickerArticle`，打开 `Dialog`（标题"收藏到…"）+ `CollectionPicker`；可选 `renderExtra(article)` 挂到卡片下方 |
| `feed/NewContentBanner.tsx` | ✅ | "有 N 条新内容 · 点击查看"，N ≤ 0 不渲染；点击后由 FeedPage 清零并重新获取信息流 |
| `feed/HeadlineCarousel.tsx` | ✅ | 滚动吸附大卡片（hero 渐变 + 圆环 orb）、"领域 / 头版"、阅读全文（站内）与阅读来源（新标签页）；领域标签、"01 / 0N"、前后、播放 / 暂停；非当前幻灯片 `inert`；用户拖动时按位置同步；程序发起的平滑滚动进行中忽略中途滚动事件（记录目标条，到达或 1 秒后清除，用户触摸 / 滚轮立即取消），避免计数闪烁和收起助手时对齐到错误的条；ResizeObserver 在宽度变化后对齐到目标条或当前条；空列表不渲染 |
| `feed/useCarousel.ts` | ✅ | `useCarousel({ count, scrollToIndex, intervalMs })`：8 秒前进并循环；悬停 / 焦点在内 / 标签页隐藏时跳过；减少动态效果默认暂停；`goTo` / `next` / `prev` 手动切换会暂停，触摸也暂停；`syncIndex` 只同步不滚动；返回 `holdHandlers` |
| `feed/ContentTypeTabs.tsx` | ✅ | 新闻 / 精选文章 / 名人动态（值为类型代码，显示中文名），`aria-pressed` 表示当前项 |
| `feed/ArticleCard.tsx` | ✅ | 序号、领域名（`domain.name`）、类型中文名、"深读 N 分钟"、「新」「更新」、演示；标题链接到 `/article/:id`；来源外链 `target="_blank"` + `rel="noopener noreferrer"`；与 sig 深聊；收藏按钮 `aria-pressed` + 名称在"收藏文章 / 取消收藏"间切换；2f：底部加"收藏到…"按钮（`onPickCollections`），正文下方渲染可选 `extra` |
| `feed/ActivityTeaser.tsx` | ✅ | 首页活动入口；地点与范围取自 `uiStore.activityDraft`（不写死 LA），链接到 `/events` |
| `feed/useScrollMemory.ts` | ✅ | `useScrollMemory(key, ready)`：持续记录 `#main-content` 与页面的滚动位置；ready 后每个 key 只恢复一次：浏览器返回（POP）且有记录则恢复，否则回到顶部；`clearScrollMemory()` 供测试 |
| `feed/useSaveToggle.ts` | ✅ | 1c 新增，2d-1 改走系统文件夹：用 `useSystemCollection` 找到"稍后阅读"、`useCollectionItems` 判断是否已收藏，包装 `useToggleCollectionItem`；提供 `isSaved(id)` 与 `toggleSaved(article)`，负责"已加入稍后阅读 / 已取消收藏 / 收藏没有成功，已恢复原状态 / 收藏夹还在加载，请稍后再试"提示 |
| `feed/Feed.module.css` | ✅ | 头版、类型切换、卡片、标记、新内容提示、活动入口样式（取自原型最终规则） |
| `articles/ArticlePage.tsx` + `Article.module.css` | ✅ | 返回（站内后退，直接打开时回首页）、元信息、标题、导语、重点摘要；`AnalysisSection` 进入后才加载，含"AI 分析生成中…"与失败重试；还值得追问什么；原始资料外链；围绕这篇继续聊；演示说明。加载成功后设置阅读上下文、`markClusterSeen`、滚到顶部；找不到与其他失败分开显示。小节标题用 h2（原型为 h3）以保证标题层级 |
| `saved/SavedPage.tsx` | ✅ | 2f 改写：`/saved` 与 `/saved/:folderId`；标题"收藏"；`useCollections` 后按网址找当前文件夹（无 id → 系统文件夹，找不到 → `NotFoundPage`）；文件夹标签 `<nav aria-label="收藏文件夹">`（NavLink，名称"X（N 篇）"，当前文件夹 `aria-current`）+"新建文件夹"按钮；新建表单（成功跳到新文件夹 + 提示）；阅读上下文"收藏 · 文件夹名"；`<FolderView key={folder.id}>` |
| `saved/FolderView.tsx` | ✅ | 2f 新增：单个文件夹——h2 名称、说明（系统文件夹为固定说明）；自建文件夹"编辑文件夹"（只提交改过的字段）与两步删除（确认文案说明只解除 N 篇的收藏关系；成功回到 `/saved` + 提示）；`useCollectionItems` 加载 / 失败 / 空状态（系统与自建文案不同）；`ArticleList` + `renderExtra` → `SavedItemExtras`；移出 → 提示"已移出「X」"带撤销（`restore` 带回原备注）。移出与撤销放在这里而不是条目里，因为移出后条目会消失 |
| `saved/CollectionForm.tsx` | ✅ | 2f 新增：新建与编辑文件夹共用的受控表单（名称、说明）；打开时聚焦名称；`validateCollectionDraft` 错误显示在字段下；提交失败（重名 409 等）显示在表单顶部 `role="alert"`，表单保持打开 |
| `saved/SavedItemExtras.tsx` | ✅ | 2f 新增：每篇下方的备注区——有备注显示"备注 …"与"编辑备注"，没有则"写备注"；展开文本框（自动聚焦）、`validateNote` 超长报错、没改直接收起、`updateNote` 成功提示"已保存备注"（清空时"已清空备注"）；自建文件夹显示"移出此文件夹"（调用 `onRemove`） |
| `saved/Saved.module.css` | ✅ | 2f 新增：胶囊形文件夹标签（当前实心）、文件夹标题区、删除确认、文件夹表单、备注与文章操作；≤600px 标签横向滚动 |
| `collections/CollectionPicker.tsx` | ✅ | 2f 新增："收藏到…"弹窗内容——`useCollections` + `useArticleCollections` 加载 / 失败可重试；勾选框（文件夹名，右侧篇数），未改动前沿用服务器勾选；"新建文件夹"输入（回车或"新建"按钮，空名 / 重名显示在输入框下，成功自动勾上）；"保存"：没改直接关闭，否则 `setArticleCollections` 一次提交 → 关闭 + 提示"已保存到 N 个文件夹" / "已从所有文件夹移出"；失败显示在顶部；"取消"不改 |
| `collections/Collections.module.css` | ✅ | 2f 新增：选择器的文章标题、勾选列表、新建行、错误与按钮样式 |
| `events/EventPage.tsx` | ✅ | 区分草稿与已提交查询；编辑时清除对应字段错误；提交时 `validateFilters`，通过则 `submitActivityQuery(toQuery(draft))`；按已提交查询请求并映射为 idle / loading / error / not_connected；阅读上下文"近期活动 · 地点 · 范围" |
| `events/EventSearchForm.tsx` | ✅ | 受控表单（`noValidate`，用自己的校验文案）：地点、范围、开始、结束（`min` = 开始）、预算（占位"不限"）；错误显示在字段下方且位于 `<label>` 之外（否则会混进输入框的可访问名称；`role="alert"`、`aria-invalid`、`aria-describedby`）；放大镜按钮名称"搜索活动" |
| `events/EventCategoryTabs.tsx` | ✅ | 全部 / 演出 / 比赛 / 社交活动 / 展览与放映，`aria-pressed` |
| `events/EventResults.tsx` | ✅ | 加载 / 失败（条件保留）/ 尚未接入（复述已记录的条件，明确不会显示任何活动）；下方只显示标注"分类示例"的方向卡片，按分类过滤，没有任何链接或票价 |
| `events/Events.module.css` | ✅ | 紧凑表单（>1550 一行、≤1550 三列（含原型缺失断点的 751–950）、≤750 两列）、分类、提示与示例卡片样式 |
| `manage/ManageLayout.tsx` | ✅ | 2e-1 新增：标题"信息源与领域"、`<nav aria-label="管理分类">` 的 领域 / 信息源 NavLink、`<Outlet>`；阅读上下文"信息源与领域" |
| `manage/DomainsPanel.tsx` | ✅ | 2e-1 新增：`useAllDomains` 拆成启用 / 已归档；表格"启用的领域"（顺序 ↑↓（首行 ↑、末行 ↓ 禁用，进行中禁用）、符号、名称、标识 slug、说明、编辑 / 归档）；"新建领域"表单在表格上方，编辑表单在该行下方展开；编辑只提交改过的字段（没改直接收起）；归档后提示"已归档「X」"带撤销（= 恢复）；"已归档（N）"折叠列表可恢复；失败用提示条说明 |
| `manage/DomainForm.tsx` | ✅ | 2e-1 新增：新建与编辑共用的受控表单（名称、符号、说明 + 每项说明文字）；打开时聚焦名称；`validateDomainDraft` 错误显示在字段下（`aria-invalid`、`aria-describedby`，位于 `<label>` 之外）；提交失败把后端说明放在表单顶部 `role="alert"`，表单保持打开 |
| `manage/SourcesPanel.tsx` | ✅ | 2e-2 取代占位：`useSources` + `useDomains`（勾选框用）；工具栏说明 + "新建信息源"；无标签数量提示（`role="status"`）；表格"信息源"（名称 + 外链网址（新标签页、`noopener noreferrer`）、类型、标签小块（general / 领域名 / "无标签：不会进入任何领域"）、启用开关（`role="switch"`，该行保存期间禁用，成功提示已启用 / 已停用）、上次抓取（`describeFetchStatus`，以打开页面的时刻为准）、编辑 / 两步删除）；编辑只提交改过的字段（没改直接收起） |
| `manage/SourceForm.tsx` | ✅ | 2e-2 新增：新建与编辑共用的受控表单（名称、类型下拉、网址、标签勾选组（general + 启用领域）、启用、备注）；打开时聚焦名称；`validateSourceDraft` 错误显示在字段或标签组下方；提交失败（如网址重复 409）把后端说明放在表单顶部 `role="alert"`，表单保持打开、内容不丢 |
| `manage/Manage.module.css` | ✅ | 2e-1 新增：子页切换、工具栏、表格、表单、已归档折叠区；2e-2 加信息源网址、标签小块、无标签警示、启用开关、标签勾选组、类型下拉；≤600px 表格每行变卡片（`data-label` 标注） |
| `notFound/NotFoundPage.tsx` | ✅ | 1c 新增：404 标题、说明与"回到为你精选"链接；FeedPage 遇到不存在的领域 slug 也显示它 |
| `chat/useOpenChat.ts` | ✅ | 1c 新增：`useOpenChat()` 返回 `openChat()`，显示助手并在下一个事件循环把焦点放进 `#chat-input` |
| `chat/ChatPanel.tsx` | ✅ | `ChatPanel({ hidden })`：标题栏（S 标记、sig · 阅读伙伴、历史、新对话）、ContextSummary、主体三选一（历史 / 当前会话 MessageList / 欢迎页 + 3 个快捷问题）、ChatComposer、底部说明 `CHAT_DISCLAIMER`（3b："sig 的回答由 AI 生成，可能有误，请点开原文核对"）。发送时先清空草稿再以当前阅读上下文发送；回复中禁用输入。历史的"X 前"以打开历史的时刻为准 |
| `chat/ChatHistory.tsx` | ✅ | 面板内历史列表：标题、首条消息的关联上下文、"X 前"；当前会话 `aria-current`；点击切换，单条删除；空状态"还没有历史对话。" |
| `chat/ContextSummary.tsx` | ✅ | `<details>` 默认折叠为"当前 · 标题"，展开显示完整标题与说明 |
| `chat/MessageList.tsx` | ✅ | 用户消息显示"关联：…"；回复中 `role="status"`；失败 `role="alert"` + 重试；变化时滚到底部。3b：`CitationList` 在回复下方列出 `<ol aria-label="引用">`——「[n] 标题」`Link` 到 `/article/:id`（id 编码），有原文时加「原文 ↗」（`target=_blank`、`rel=noopener noreferrer`、可访问名"原文：标题"）；`usesDemoContent` 为真时显示 `DEMO_CONTENT_NOTE`。3c-2：消息带确认卡时在最下方渲染 `ProposalCard` |
| `chat/ProposalCard.tsx` | ✅ | 3c-2：`ProposalCard({ sessionId, messageId, proposal, proposalState })`，`role="group"`、名称"sig 提出的修改"；要执行的修改（`data-irreversible` 为真的标红，有结果的显示 ✓ / ✗ 与失败原因）、无法执行的修改与原因、`role="status"` 状态文字；待确认时显示「确认执行」「取消」，点击后焦点移到状态文字；全部被拦下时没有状态与按钮 |
| `chat/useProposalExecution.ts` | ✅ | 3c-2：`useProposalExecution(sessionId, messageId)` 返回 `{ confirm, cancel }`，只对待确认的卡生效（防重复点击）；confirm 逐项执行并即时写回结果，结束后刷新数据；cancel 不发请求 |
| `chat/ChatComposer.tsx` | ✅ | 受控组件（`value`、`onChange`、`onSubmit`、`disabled`），`id="chat-input"`；Enter 发送、Shift+Enter 换行、输入法组合中（`isComposing` 或 keyCode 229）不发、空白或禁用不发；每次变化用 `composerHeight` 重算高度 |
| `chat/Chat.module.css` | ✅ | 助手面板全部样式；桌面固定右侧、标题栏高 `--header-height` 与页眉底线对齐；≤950 从页眉下方开始的覆盖面板（方案 A） |

## 5. 调用链

1. **启动**：`main` → `AppShell` → `useTheme`（主题）、`useVisitTracker`（访问时间）、`useAutoRefresh`（是否后台更新）。
0. **数据来源**：`useApi()` → `ApiContext` 默认值 `api = selectApi(VITE_SIG_API)` → `'http'`：`httpApi.request` → `fetch('/api/...')` → Vite 代理 → 后端 :8001（出错 → `toApiError` → `NotFoundError` / `ApiError` → 页面的 `StatusView`）；其他：`mockApi`（测试、演示模式）。
2. **首页**：`FeedPage` → `useFeed` → `useApi().getFeed` → `HeadlineCarousel`（头版）+ `ContentTypeTabs` + `ArticleList` → `ArticleCard[]`（每张用 `badgeFor` 算标记）+ `ActivityTeaser`。
3. **自动更新**：`AppShell` → `useAutoRefresh` → 信息流加载后 `needsRefresh`（本会话一次）→ `useStartRefresh` → `api.startRefresh` → `refreshStore.beginRun` → `useRefreshRun` 每秒轮询 `api.getRefreshStatus` → 结束 → `refreshStore.completeRun` → 页眉 `RefreshStatus` 显示新时间（失败时显示"更新失败 · 重试"，悬停看 `lastFailureMessage`，4b-2）；`FeedPage` 的 `NewContentBanner` 显示待显示条数 → 点击 → `clearPending` + 使 `queryKeys.feed` 失效 → 列表重新获取。
4. **读文章**：`ArticleCard` 标题 → 路由 `/article/:id` → `ArticlePage` → `useArticle` + `AnalysisSection`（`useArticleAnalysis`）→ 设置阅读上下文 + `markClusterSeen`；返回 → `navigate(-1)` → `FeedPage` 的 `useScrollMemory` 在 POP 时恢复滚动。
5. **收藏**：`ArticleCard` ◇ → `ArticleList` → `useSaveToggle.toggleSaved` →（系统文件夹未加载则提示稍后再试）→ `useToggleCollectionItem`（乐观更新该文件夹列表）→ `api.saveToCollection` / `api.removeFromCollection(系统文件夹 id, 文章 id)` → 成功提示 / 失败回滚 + 提示 → 重新获取该文件夹与文件夹列表。
   **收藏页（2f）**：`SavedPage` → `useCollections`（`api.listCollections`）→ 按 `:folderId` 找文件夹（无 → 系统文件夹；找不到 → 404）→ `FolderView` → `useCollectionItems(id)`（`api.listCollectionItems`）→ `ArticleList`（`renderExtra` → `SavedItemExtras`）。
   **收藏到…（2f）**：`ArticleCard`"收藏到…" → `ArticleList` 打开 `Dialog` + `CollectionPicker` → `useCollections` + `useArticleCollections`（`api.getArticleCollections`）给出初始勾选 → 当场新建：`create.mutateAsync`（`api.createCollection`）→ 自动勾上 → 保存：`useSetArticleCollections`（`api.setArticleCollections`）→ 关闭 + 提示 → `invalidateCollectionData` → ◆、篇数、列表更新；关闭后焦点回到"收藏到…"。
   **文件夹管理（2f）**：新建 `CollectionForm` → `validateCollectionDraft` → `create.mutateAsync` → `navigate('/saved/:id')` + 提示；编辑 → `toCollectionChanges` → `update.mutateAsync`；删除 → 确认 → `remove.mutate` → `navigate('/saved')` + 提示。
   **备注与移出（2f）**：`SavedItemExtras` → `validateNote` → `updateNote.mutateAsync`（`api.updateCollectionNote`）；"移出此文件夹" → `FolderView.handleRemove` → `remove.mutate`（`api.removeFromCollection`）→ 提示带撤销 → `restore.mutate`（`api.saveToCollection(…, 原备注)`）。
   **领域导航**：`SidebarNav` / `FeedPage` → `useDomains` → `api.getDomains` → 链接 `domainPath(slug, 类型代码)`；FeedPage 用 slug 找到领域后筛选文章。
   **深聊**：`ArticleCard` "与 sig 深聊" → `ArticleList.discuss` → 进入 `/article/:id` + `useOpenChat`（显示助手、聚焦输入框）+ 提示。
6. **聊天**：`ChatComposer` → `chatSessionStore.sendMessage`（无会话则创建；冻结 `sessionId` + `ContextRef` + `buildChatHistory(已有消息)`）→ `api.sendChat({text, contextRef, history})` → 后端（未配置模型 → 演示回复；已配置 → 组装材料 → 模型 → 解析 [n] 引用；模型失败 → 503 `model_unavailable`，提示文字直接显示在错误条里）→ 回复（含 `citations`、`usesDemoContent`）写回冻结的会话 → `MessageList` 显示正文、引用与演示提示；失败显示重试（重发同一份历史）。
   **确认卡（3c-2）**：回复带 `proposal` → `requestReply` 存进消息（pending）→ `MessageList` → `ProposalCard` →「确认执行」→ `useProposalExecution.confirm`：`updateProposalState` 改为 executing → 逐项 `useProposedActions().run` → `executeAction` → `api.createDomain` / `updateDomain` / `archiveDomain` / `restoreDomain` / `createSource` / `updateSource` / `deleteSource` → 每项结果 `updateProposalState` → done → `refresh()`（`invalidateDomainData`）→ 左栏、管理页、信息流更新。「取消」→ `cancel` → cancelled。
   **历史**：`ChatHistory` → `switchSession(id)`（刷新 `lastActiveAt`）/ `deleteSession(id)`；`startNewSession()` 只清空当前视图，发出首条消息后才入列，超过 10 个时淘汰 `lastActiveAt` 最早的非当前会话。
7. **助手显隐**：`ChatToggle` → `uiStore.toggleChat` → 桌面释放中栏宽度；窄屏从页眉下方覆盖 + 遮罩；关闭后焦点回到开关；草稿与消息保留。
8. **活动**：`EventSearchForm` 编辑 → `uiStore.updateActivityDraft` → 提交 → `validateFilters`（有错误就显示并停止）→ `toQuery` → `uiStore.submitActivityQuery` → `useEventSearch` → `api.searchEvents` → `EventResults`（阶段 1 返回"尚未接入"，只显示分类示例）。
9. **领域管理（2e-1）**：`DomainsPanel` → `useAllDomains`（`api.listAllDomains`）。新建 / 编辑：`DomainForm` 提交 → `validateDomainDraft`（不通过显示字段错误）→ `create.mutateAsync(draft)` / `toDomainChanges` → `update.mutateAsync({ domainId, changes })` → 成功收起 + 提示；409 / 422 → 表单顶部显示后端说明。排序：↑↓ → `moveIds` → `reorder.mutate(orderedIds)`。归档：`archive.mutate(id)` → 提示带撤销 → `restore.mutate(id)`。所有成功 → `invalidateDomainData` → 左栏 `useDomains`、信息流、文章与收藏重新获取。
10. **信息源管理（2e-2）**：`SourcesPanel` → `useSources`（`api.listSources`）+ `useDomains`。新建 / 编辑：`SourceForm` 提交 → `validateSourceDraft`（不通过显示字段错误）→ `normalizeSourceDraft` → `create.mutateAsync(draft)` / `toSourceChanges` → `update.mutateAsync({ sourceId, changes })` → 成功收起 + 提示；409 / 422 → 表单顶部显示后端说明。启用开关 → `update.mutate({ sourceId, changes: { enabled } })` → 提示。删除：删除 → 确认删除 → `remove.mutate(id)` → 提示。所有成功 → 刷新 `sources`；领域归档 / 改名也会刷新 `sources`（无标签提示随之出现）。

## 6. 测试

| 层 | 工具 | 位置 |
|---|---|---|
| 纯函数、hook、store | Vitest | `src/**/xxx.test.ts` |
| 组件 | Vitest + React Testing Library + user-event | `src/**/Xxx.test.tsx` |
| 端到端、多尺寸、截图 | Playwright | `e2e/*.spec.ts` |

已有测试（状态：⬜ 未运行 ／ ✅ 通过 ／ ❌ 失败）：

| 编号 | 文件 | 场景 | 期望 | 状态 |
|---|---|---|---|---|
| F1 | `src/app/AppShell.test.tsx`（1b 由 `App.test.tsx` 迁移） | 在 `/` 渲染应用外壳；桌面默认显示助手、窄屏默认隐藏 | 有品牌链接、导航与内容区；显隐正确 | ✅ 2026-09-29 |
| F2 | `e2e/smoke.spec.ts` | Chromium 打开开发服务器首页 | 页面标题含 SIG，品牌链接"SIG 首页"可见（1b 起品牌不再是标题） | ✅ 2026-09-29 |

### 阶段 1 测试清单（2026-09-29 确认）

分批：1a = lib / services / state；1b = 样式、AppShell、Header、Sidebar、Chat；1c = Feed、轮播、详情、稍后阅读、活动；1d = Playwright。

**纯函数 L（1a）**

| 编号 | 场景 → 期望 | 状态 |
|---|---|---|
| L1 | `losAngelesParts`：UTC 2026-01-15 07:30 → LA 01-14 23:30（PST） | ✅ 2026-09-29 |
| L2 | `losAngelesParts`：UTC 2026-07-15 07:30 → LA 07-15 00:30（PDT） | ✅ 2026-09-29 |
| L3 | `themeForTime`：05:59 深、06:00 浅、17:59 浅、18:00 深 | ✅ 2026-09-29 |
| L4 | `themeForTime`：2026-03-08、2026-11-01 夏令时切换日 06:00 仍为浅色 | ✅ 2026-09-29 |
| L5 | `dailyEncouragement`：同一 LA 日期（含跨 UTC 午夜）同一句；次日换句 | ✅ 2026-09-29 |
| L6 | `needsRefresh`：null → true | ✅ 2026-09-29 |
| L7 | `needsRefresh`：7h59m → false；8h → true；9h → true | ✅ 2026-09-29 |
| L8 | `needsRefresh`：lastRunAt 在未来 → false | ✅ 2026-09-29 |
| L9 | `isWithin24h`：23h59m 前、恰 24h 前 → true；24h+1ms → false；未来 ≤5 分钟 → true；更远未来 → false | ✅ 2026-09-29 |
| L10 | `formatUpdatedAgo`：<1 分钟"刚刚"；5 分钟；60 分钟"1 小时前"；满 24h"1 天前"；null"尚未更新" | ✅ 2026-09-29 |
| L11 | `badgeFor`：首次收录晚于上次访问 → 新 | ✅ 2026-09-29 |
| L12 | `badgeFor`：首次访问（无上次访问时间）→ 无标记 | ✅ 2026-09-29 |
| L13 | `badgeFor`：看过的事件后来有新进展 → 更新 | ✅ 2026-09-29 |
| L14 | `badgeFor`：看过且无新进展 → 无标记 | ✅ 2026-09-29 |
| L15 | `pickHeadlines`：每领域最高分一条，按七领域顺序 | ✅ 2026-12-02（2d-1 改写后重跑） |
| L16 | `pickHeadlines`：缺失领域跳过，不补内容 | ✅ 2026-12-02（2d-1 改写后重跑） |
| L17 | `pickHeadlines`：同分取发布更晚者 | ✅ 2026-12-02（2d-1 改写后重跑） |
| L18 | `pickHeadlines`：只从 24h 内新闻中选；空输入 → [] | ✅ 2026-12-02（2d-1 改写后重跑） |
| L19 | `defaultFilters`：2026-09-29 → LA、60、09-29 至 10-29、预算空 | ✅ 2026-09-29 |
| L20 | `defaultFilters`：01-31 → 02-28；2028-01-31 → 02-29；12-15 → 次年 01-15 | ✅ 2026-09-29 |
| L21 | `validateFilters`：地点空、范围 0/负/小数/>500、预算负、结束早于开始 → 各自报错；预算空、0、同一天 → 通过 | ✅ 2026-09-29 |
| L22 | `toQuery`：预算空 → null；0 → 0；数字字符串转数字 | ✅ 2026-09-29 |
| L23 | `composerHeight`：20→26；100→100；144→144 不滚动；200→144 且滚动 | ✅ 2026-09-29 |
| L24 | `bootTheme`：三种模式 × 边界与夏令时时间点均与 `resolveTheme` 一致并写入 `data-theme`；存储缺失 / 损坏 / 抛错按自动；源码自包含可内联 | ✅ 2026-09-29 |

**数据层与状态 S（1a）**

| 编号 | 场景 → 期望 | 状态 |
|---|---|---|
| S1 | `getFeed`：新闻、名人动态都在 24h 内；全部标演示；头版来自 `pickHeadlines` | ✅ 2026-12-02（2d-1 改写后重跑） |
| S2 | 收藏夹（2d-1 改写）：系统文件夹"稍后阅读"存在且计数正确；收藏 / 取消幂等（重复收藏保留 `addedAt`）；模拟失败抛错且状态不变；文件夹不存在 → 未找到错误 | ✅ 2026-12-02（2d-1 改写后重跑） |
| S3 | `startRefresh(trigger)`/`getRefreshStatus`：running（记录 `triggeredBy`）→ succeeded（新增条数、更新时间刷新）；模拟失败 → failed 带原因 | ✅ 2026-12-02（2d-1 改写后重跑） |
| S4 | `searchEvents`：返回 not_connected，无任何活动 | ✅ 2026-09-29 |
| S5 | `sendChat`：回复带上下文且标演示；模拟失败抛错 | ✅ 2026-09-29 |
| S6 | `getArticle`/`getArticleAnalysis`：未知 ID → 未找到错误 | ✅ 2026-09-29 |
| S7 | `sendMessage`：空白不发送 | ✅ 2026-09-29 |
| S8 | `sendMessage`：回复未返回时切换文章 → 回复关联原文章 | ✅ 2026-09-29 |
| S9 | `sendMessage`：状态 idle → replying → idle；失败后重试用原文字与上下文，不重复用户消息 | ✅ 2026-09-29 |
| S10 | `sendMessage`：回复进行中再次提交被忽略 | ✅ 2026-09-29 |
| S11 | 会话：首条消息时才创建；`startNewSession` 不产生空会话 | ✅ 2026-09-29 |
| S12 | 会话：第 11 个会话入列时淘汰 `lastActiveAt` 最早者 | ✅ 2026-09-29 |
| S13 | 会话：切回旧会话后其 `lastActiveAt` 更新、排到最前 | ✅ 2026-09-29 |
| S14 | 会话：当前会话不被淘汰 | ✅ 2026-09-29 |
| S15 | 会话：切换后消息与上下文正确恢复；删除会话正确 | ✅ 2026-09-29 |
| S16 | 会话：A 发出后切到 B，A 的回复写回 A、不出现在 B | ✅ 2026-09-29 |
| S17 | 会话：刷新（重新加载 store）后会话仍在；新对话不影响主题等偏好 | ✅ 2026-09-29 |
| S18 | `uiStore` 持久化：localStorage 抛错时用默认值照常运行 | ✅ 2026-09-29 |
| S19 | `toastStore`：显示、撤销回调、6.5 秒自动消失 | ✅ 2026-09-29 |

**Hook H（1a–1c）**

| 编号 | 场景 → 期望 | 状态 |
|---|---|---|
| H1 | `useCarousel`：每 8 秒前进，末条后回到首条 | ✅ 2026-09-30 |
| H2 | `useCarousel`：悬停、焦点在内、标签页隐藏、减少动态效果时不前进 | ✅ 2026-09-30 |
| H3 | `useCarousel`：手动切换后暂停；播放恢复 | ✅ 2026-09-30 |
| H4 | `useCarousel`：0 条不启动计时器；1 条不前进 | ✅ 2026-09-30 |
| H5 | `useTheme`：自动模式 05:59 深色，走到 06:00 后一分钟内变浅色；手动优先；写入 `data-theme` | ✅ 2026-09-29 |
| H6 | `useAutoRefresh`：9h 前 → 只发起一次（StrictMode 下也不重复）；1h 前 → 不发起 | ✅ 2026-09-30 |
| H7 | `useVisitTracker`：存量访问时间成为上次访问时间，再写入本次；首次为空 | ✅ 2026-09-29 |
| H8 | `useScrollMemory`：离开记录、返回恢复 | ✅ 2026-09-30 |
| H9 | `useSaveToggle`（2d-1 改走系统文件夹）：立即显示已收藏；失败回滚并提示；系统文件夹未加载时提示稍后再试（新增） | ✅ 2026-12-02（2d-1 改写后重跑） |

**组件 C（1b–1c）**

| 编号 | 场景 → 期望 | 状态 |
|---|---|---|
| C1 | Header：品牌、鼓励句；无"每日一句"；开关 `aria-expanded` 与面板一致 | ✅ 2026-09-29 |
| C2 | 品牌：在 `/domain/ai?type=curated` 点击 → `/`，类型为新闻 | ✅ 2026-12-02（2d-1 改写后重跑） |
| C3 | ThemeToggle：三选项 `aria-pressed` 正确；点"深"切深色 | ✅ 2026-09-29 |
| C4 | RefreshStatus：空闲 / 更新中（按钮禁用）/ 失败可重试；4b-2：失败时悬停显示原因，没有原因时不加 title | ✅ 2026-12-14（4b-2 扩展） |
| C5 | SidebarNav：MY EDITION、DOMAINS（来自 API，顺序与 mock 一致）；`aria-current` 高亮；领域链接为 `/domain/<slug>?type=<代码>`；无"你的关注" | ✅ 2026-12-02（2d-1 改写后重跑） |
| C5b | SidebarNav：领域加载失败显示"领域加载失败"与重试按钮（2d-1 新增） | ✅ 2026-12-02 |
| C6 | StatusView：加载 / 空 / 失败，重试调用回调 | ✅ 2026-09-29 |
| C7 | ChatComposer：Enter 发送；Shift+Enter 换行；输入法组合中不发；空白禁发；发送后清空并缩回 | ✅ 2026-09-29 |
| C8 | MessageList：用户消息显示"关联：…"；回复中提示；失败有重试 | ✅ 2026-09-29 |
| C9 | ContextSummary：默认折叠，展开显示完整标题 | ✅ 2026-09-29 |
| C10 | ArticleCard：字段齐全；外链 `target=_blank` + `rel=noopener noreferrer`；新/更新标记；收藏无障碍名称随状态变 | ✅ 2026-09-30 |
| C11 | HeadlineCarousel：条数、标签、"01 / 0N"；非当前幻灯片不可聚焦 | ✅ 2026-09-30 |
| C12 | EventSearchForm：默认值；日期反向报错不提交；改正后提交；放大镜名称"搜索活动" | ✅ 2026-09-30 |
| C13 | EventResults：not_connected 显示说明，无伪造活动 | ✅ 2026-09-30 |
| C14 | NewContentBanner：显示 N；点击前列表不变，点击后刷新 | ✅ 2026-09-30 |
| C15 | ChatHistory：按 `lastActiveAt` 倒序列出标题、关联文章、"X 前"；点击切换；单条删除；空状态 | ✅ 2026-09-29 |
| C16 | ChatPanel 标题栏：有"历史""新对话"，无"重置"，无显隐开关 | ✅ 2026-09-29 |

**页面集成 P（1c）**

| 编号 | 场景 → 期望 | 状态 |
|---|---|---|
| P1 | 首页：轮播、新闻列表、活动入口；头版条数 = 有内容的领域数 | ✅ 2026-12-02（2d-1 改写后重跑） |
| P2 | 切"精选文章" → `?type=curated`，轮播隐藏 | ✅ 2026-12-02（2d-1 改写后重跑） |
| P3 | `/domain/ai` 只显示 AI；`/domain/sports?type=people` 显示空状态 | ✅ 2026-12-02（2d-1 改写后重跑） |
| P4 | 详情：重点摘要；分析先加载后显示，失败可重试；聊天上下文为本文；返回恢复列表与滚动 | ✅ 2026-09-30 |
| P5 | 稍后阅读：空状态；存入系统文件夹后出现；超过 24h 仍显示（2f 起点左栏"收藏"进入，见 2f 清单） | ✅ 2026-12-02（2d-1 改写后重跑） |
| P6 | 活动：默认值、分类切换、提交后显示尚未接入 | ✅ 2026-09-30 |
| P7 | 未知网址、不存在的领域 slug（领域加载完后）→ 404 | ✅ 2026-12-02（2d-1 改写后重跑） |
| P8 | "与 sig 深聊" → 打开详情、展开助手、焦点进入输入框 | ✅ 2026-09-30 |

**端到端 V（1d，`e2e/visual.spec.ts`）**：尺寸 1440×900、1920×1080、1024×768、768×1024、390×844，每个尺寸是一个 Playwright 项目。V1、V4、V5 只在桌面（≥951）跑，V3 只在窄屏跑，V7 只在 ≤600 跑，V9 只在 1440 跑（需真实等待 9 秒）。

| 编号 | 场景 → 期望 | 状态 |
|---|---|---|
| V1 | 桌面三尺寸：页眉底线与聊天标题栏底线误差 ≤1px | ✅ 2026-09-30 |
| V2 | 所有尺寸与页面无横向溢出 | ✅ 2026-09-30 |
| V3 | 窄屏：助手打开时页眉开关可见可点；遮罩 / Esc 关闭；焦点回到开关 | ✅ 2026-09-30 |
| V4 | 桌面：收起助手后中栏变宽、轮播对齐；展开后草稿仍在 | ✅ 2026-09-30 |
| V5 | 桌面：滚动中栏时页眉与左栏不动 | ✅ 2026-09-30 |
| V6 | 输入框长到 144px 后内部滚动，发送后缩回 | ✅ 2026-09-30 |
| V7 | 390 宽：横排导航含稍后阅读、近期活动（2f 起为"收藏"，见 2f 清单） | ✅ 2026-09-30 |
| V8 | 固定 LA 10:00 → 浅色；20:00 → 深色 | ✅ 2026-09-30 |
| V9 | 减少动态效果：9 秒内轮播不自动切换 | ✅ 2026-09-30 |
| V10 | 各尺寸 × 浅/深，新版与原型截图并存，供人工对比（不判定） | ✅ 2026-09-30（截图已生成，经人工确认） |
| V11 | 各页面无控制台错误 | ✅ 2026-09-30 |
| V12 | 刷新页面后对话历史仍在，可从历史切回 | ✅ 2026-09-30 |
| V13 | 屏蔽应用脚本后，仅靠 `<head>` 内联脚本即设置正确主题（夜间自动 → 深；已存浅色 → 浅）（`e2e/themeBoot.spec.ts`，1b 修复首屏闪烁时提前完成） | ✅ 2026-09-29 |

### 阶段 2d-2 测试清单（2026-12-03 确认）

**契约测试 HA（Vitest，假 fetch；`src/services/httpApi.test.ts`、`src/services/api.test.ts`）**

| 编号 | 场景 → 期望 | 状态 |
|---|---|---|
| HA1 | 12 个方法逐个调用：请求方法、网址、请求体正确（如 `startRefresh('auto')` → `POST /api/refresh-runs` `{"trigger":"auto"}`）；id 中的 `/ ? #` 被编码；`baseUrl` 作为前缀 | ✅ 2026-12-03 |
| HA2 | 成功响应：JSON 原样返回；204 → undefined；202 与 200 都算成功 | ✅ 2026-12-03 |
| HA3 | 失败响应：404 + 错误体 → `NotFoundError`（后端说明、status、code）；409 → `ApiError`（非 NotFoundError）；500 非 JSON → "请求失败（500）"；fetch 抛错 → "无法连接服务器"；超时 → "请求超时"；2xx 但不是 JSON → "无法识别的数据" | ✅ 2026-12-03 |
| HA4 | `selectApi`：`'http'` 经 fetch 请求 `/api/domains`；`'mock'`、未设置、`'HTTP'`、空字符串 → 演示数据且不发请求 | ✅ 2026-12-03 |

**集成 IN（Playwright + 真实后端 + `sig_e2e`；`e2e/integration/app.spec.ts`，1440×900，依次执行）**

| 编号 | 场景 → 期望 | 状态 |
|---|---|---|
| IN1 | 首页：`/api/feed` 200；左栏 7 个领域按后端顺序；头版 7 条；卡片带"演示"；无控制台错误 | ✅ 2026-12-03 |
| IN2 | `/domain/ai?type=curated` 每张卡片都是 AI + 精选文章；`/domain/no-such-domain` → 404 | ✅ 2026-12-03 |
| IN3 | `/article/news-ai-agents`：标题正确；`/analysis` 200，显示后端生成的演示分析 | ✅ 2026-12-03 |
| IN4 | 收藏首条 → 稍后阅读出现 → 刷新页面仍在（存在数据库）→ 取消后空状态，刷新仍为空 | ✅ 2026-12-03 |
| IN5 | 点"立即更新"→"更新中…"→"有 3 条新内容"（点击前列表不变）→ 点击后列表多 3 条 | ✅ 2026-12-03 |
| IN6 | 聊天：`/api/chat` 200；回复含"当前关联：为你精选"与"（演示回复：尚未连接模型。）" | ✅ 2026-12-03 |
| IN7 | 活动搜索：`/api/events/search` 200；显示"活动搜索尚未接入真实数据源" | ✅ 2026-12-03 |

演示数据 e2e（F2、V1–V13）改在 5175 端口、强制 mock 后重跑：45 通过、17 按尺寸跳过 ✅ 2026-12-03。IN4 首次运行因查找条件不唯一失败（首页头版与列表同标题、路由尚未切换完），已改为先等"稍后阅读"标题、再只在卡片里找链接；集成测试连续两次 7/7 通过。

### 阶段 2e-1 测试清单（2026-12-03 确认）

| 编号 | 位置 | 场景 → 期望 | 状态 |
|---|---|---|---|
| L25 | `src/lib/manageForms.test.ts` | `validateDomainDraft`：空名称、65 字名称、空符号、9 字符号、501 字说明 → 各自报错；64 字名称、8 个表情符号、带首尾空格的合法值 → 通过；新建初始值符号为 ◇ | ✅ 2026-12-03 |
| L26 | `src/lib/manageForms.test.ts` | `toDomainChanges`：只返回改过的字段（先去空白）；没改 → `{}` | ✅ 2026-12-03 |
| S20 | `src/services/mockApi.test.ts` | 新建：英文名生成 slug、中文名 `d-xxxxxx`、排在最后；启用领域重名 → 409 conflict；空白名称 → 422 | ✅ 2026-12-03 |
| S21 | `src/services/mockApi.test.ts` | 改名（slug 不变，文章领域名同步）；改成已有名称 → 409；不存在 → NotFoundError；重排成功，缺项或重复 → 422；归档（幂等）后从 `getDomains`、信息流、头版消失，出现在 `listAllDomains` 末尾；名称被占用时恢复 → 409；恢复后领域与文章回来 | ✅ 2026-12-03 |
| HA1+ | `src/services/httpApi.test.ts` | 6 个领域管理方法的请求方法、网址、请求体（含 id 编码） | ✅ 2026-12-03 |
| M1 | `src/features/manage/DomainsPanel.test.tsx` | 表格按顺序列出领域与 slug；首行 ↑、末行 ↓ 禁用；下移 AI → 表格与左栏顺序都变为 科技、AI | ✅ 2026-12-03 |
| M2 | 同上 | 新建：名称获得焦点、符号默认 ◇；空名称显示"请填写名称"，输入后错误消失；创建后表单收起，表格末尾与左栏出现 Board Games（slug board-games），提示"已新建领域「Board Games」" | ✅ 2026-12-03 |
| M3 | 同上 | 编辑 AI 只发送 `{ description }`；未改动保存 → 收起且不发请求；科技改名为 AI → 表单顶部显示"已有同名的启用领域"，表单保持打开 | ✅ 2026-12-03 |
| M4 | 同上 | 归档体育 → 表格与左栏消失、出现"已归档（1）"及提示；点"撤销" → 恢复到表格与左栏，折叠区消失 | ✅ 2026-12-03 |
| P9 | `src/app/pages.test.tsx` | 左栏"信息源与领域" → `/manage/domains`；标题、入口与"领域"子页 `aria-current`；阅读上下文"信息源与领域"；切到"信息源"显示 2e-2 占位，入口仍高亮（2e-2 起改为显示信息源表格，见下方） | ✅ 2026-12-03 |
| C5 | `src/components/Sidebar/SidebarNav.test.tsx` | MY EDITION 现为 4 项（含"▦信息源与领域"） | ✅ 2026-12-03 |
| IN8 | `e2e/integration/app.spec.ts` | 真实后端：新建 Board Games → 表格与左栏出现、刷新仍在；归档 → 左栏消失、刷新后"已归档（1）"；恢复 → 左栏回来 | ✅ 2026-12-03 |
| V2 / V11 | `e2e/visual.spec.ts` | 路由列表加入 `/manage/domains`：5 种尺寸无横向溢出、无控制台错误 | ✅ 2026-12-03 |

### 阶段 2e-2 测试清单（2026-12-03 确认）

| 编号 | 位置 | 场景 → 期望 | 状态 |
|---|---|---|---|
| L27 | `src/lib/sourceForms.test.ts` | `validateSourceDraft`：空名称、65 字名称、空网址、ftp / 缺协议 / 只有协议的网址、没有任何标签、2001 字备注 → 各自报错；只勾 general、只带领域、带首尾空格的 http 网址 → 通过；新建初始值为网页、启用、无标签 | ✅ 2026-12-03 |
| L28 | 同上 | `toSourceChanges`：没改 / 只换标签顺序 / 只多空格 → `{}`；减少标签 → 完整 `domainIds`；改启用与备注 → 只含这两项（备注去空白） | ✅ 2026-12-03 |
| L29 | 同上 | `describeFetchStatus`：从未抓取 → "尚未抓取"；3 小时前成功 → "3 小时前 · 成功"；失败带原因 → "… · 失败：超时"；失败无原因 → "… · 失败" | ✅ 2026-12-03 |
| S22 | `src/services/mockApi.test.ts` | 新建：网址规范化（`https://Example.com` → `https://example.com/`）、标签带 slug；规范化后重复 → 409 conflict；没有标签 → 422；只 general → 通过；已归档领域作标签 → 422；只改备注保留标签；清空标签且非 general → 422；改为只 general → 通过；改网址撞上已有 → 409；列表按名称排序 | ✅ 2026-12-03 |
| S23 | 同上 | 8 个演示信息源；归档影视 → BFI 标签清空；删除 BFI → 列表中消失，再删 → NotFoundError | ✅ 2026-12-03 |
| HA1+ | `src/services/httpApi.test.ts` | 4 个信息源方法的请求方法、网址、请求体（含 id 编码） | ✅ 2026-12-03 |
| M5 | `src/features/manage/SourcesPanel.test.tsx` | 8 个演示信息源按名称排序；类型"网页"、"尚未抓取"、开关各 8 个；标签小块；无"没有标签"提示；网址外链新标签页打开且 `rel="noopener noreferrer"` | ✅ 2026-12-03 |
| M6 | 同上 | 新建：名称获得焦点、类型默认网页；空提交显示名称 / 网址 / 标签三个错误；勾选 AI 后标签错误消失；`example.com/...` → 网址格式错误；修正后创建 → 表单收起、表格出现 Example Feed（AI、RSS / Atom）与提示；再用大小写不同的同一网址新建 → 表单顶部"已有使用该 url 的信息源"，表单与内容保留 | ✅ 2026-12-03 |
| M7 | 同上 | 编辑 Stanford HAI：AI 换成科技 → 只发送 `{ domainIds: ['mock-domain-tech'] }`，行内显示科技、提示"已保存"；点 BFI 开关 → 发送 `{ enabled: false }`，开关变为关、提示"已停用「BFI」" | ✅ 2026-12-03 |
| M8 | 同上 | 删除 NBA Stats：先出现确认 / 取消，取消后仍在；确认后消失并提示；到"领域"子页归档影视 → 回到"信息源"，BFI 显示"无标签：不会进入任何领域"，上方提示"有 1 个信息源没有标签…" | ✅ 2026-12-03 |
| P9 | `src/app/pages.test.tsx` | 同 2e-1，但切到"信息源"后显示"信息源"表格 | ✅ 2026-12-03 |
| IN9 | `e2e/integration/app.spec.ts` | 真实后端：8 个演示信息源；新建 Example Feed（RSS、AI）→ 刷新后仍在（RSS / Atom、AI、尚未抓取）；关闭启用 → 刷新后仍为关；删除 → 刷新后消失，回到 8 个 | ✅ 2026-12-03 |
| V2 / V11 | `e2e/visual.spec.ts` | 路由列表加入 `/manage/sources`：5 种尺寸无横向溢出、无控制台错误 | ✅ 2026-12-03 |

### 阶段 2f 测试清单（2026-12-03 确认）

| 编号 | 位置 | 场景 → 期望 | 状态 |
|---|---|---|---|
| L30 | `src/lib/collectionForms.test.ts` | 文件夹表单：空名、65 字名、501 字说明 → 各自报错；64 字（带空格）+ 500 字说明、64 个表情 → 通过；新建初始值为空 | ✅ 2026-12-03 |
| L31 | 同上 | `toCollectionChanges`：只多空格 → `{}`；改名 / 清空说明 → 只含该字段；`validateNote`：空、2000 字（带空格）→ null，2001 字 → 报错 | ✅ 2026-12-03 |
| S24 | `src/services/mockApi.test.ts` | 新建（去空白、排最后）；重名 → 409 conflict；空名 → 422；改名；改成已有名 → 409；"稍后阅读"改名 → 403 forbidden、改说明可以、删除 → 403；删除自建文件夹 → 列表消失、其文章列表 404、文章所在文件夹为空、文章仍可读 | ✅ 2026-12-03 |
| S25 | 同上 | 一次设定：从 {保留, 移除} 设为 {稍后阅读, 保留, 保留} → 去重、"移除"清空、"保留"的备注还在；文件夹不存在 → 422；文章不存在 → 404（两个方法）；设为空 → 空 | ✅ 2026-12-03 |
| S26 | 同上 | 改备注（去空白）；不在该文件夹 → NotFoundError；2001 字 → 422；不带备注重新收藏不改备注；移出后带备注重新收藏 → 备注回来 | ✅ 2026-12-03 |
| HA1+ | `src/services/httpApi.test.ts` | 6 个新方法 + 带备注的 `saveToCollection`（请求体 `{note}`）的请求方法、网址、请求体（含 id 编码） | ✅ 2026-12-03 |
| HA2 | 同上 | 原有内容 + `getArticleCollections` / `setArticleCollections` 从 `{collectionIds}` 取出数组 | ✅ 2026-12-03 |
| C10 | `src/features/feed/ArticleCard.test.tsx` | 原有内容 + "收藏到…"回调带文章、`extra` 显示在卡片里 | ✅ 2026-12-03 |
| C17 | `src/components/Dialog/Dialog.test.tsx` | 打开后聚焦第一个按钮、`aria-modal`；Tab 到末尾回到第一个，Shift+Tab 反向；点面板内文字不关；Esc 关闭且焦点回到打开按钮；点遮罩关闭且焦点回到打开按钮 | ✅ 2026-12-03 |
| CP1 | `src/features/collections/CollectionPicker.test.tsx` | 首页卡片"收藏到…"：初始勾选与服务器一致；勾了再取消 → 不发请求、焦点回到按钮、下次打开仍是原状态；没改就保存 → 不发请求；取消稍后阅读、勾研究后保存 → 只调用一次 `setArticleCollections(文章, [研究])`、弹窗关闭、提示"已保存到 1 个文件夹"、卡片变回 ◇ | ✅ 2026-12-03 |
| CP2 | 同上 | Esc 关闭；空名点"新建" → "请填写名称"；输入"旅行"回车 → 出现并勾上、输入框清空、弹窗未提交；再建"旅行" → "已有同名的收藏文件夹"；保存 → 文章在"旅行"里 | ✅ 2026-12-03 |
| SV1 | `src/features/saved/SavedPage.test.tsx` | `/saved`：h1"收藏"、h2"稍后阅读"、标签"稍后阅读（0 篇）"为当前、"研究（1 篇）"、系统文件夹无编辑、空状态、左栏"收藏"高亮；点研究 → 网址 `/saved/:id`、h2 与说明、文章出现、左栏仍高亮、阅读上下文"收藏 · 研究"；`/saved/no-such-folder` → 404 | ✅ 2026-12-03 |
| SV2 | 同上 | 新建：聚焦名称、空名报错、创建"旅行" → 跳到新文件夹、提示、自建空状态；再建"旅行" → 表单顶部 409；编辑改名"旅行计划" → 只发送 `{ name }`、标题更新、提示；删除：确认文案、取消收起；确认 → 回到 `/saved`、提示、只剩一个标签 | ✅ 2026-12-03 |
| SV3 | 同上 | "稍后阅读"里没有"移出此文件夹"；写备注：文本框聚焦，2001 字 → 报错且不发请求；输入" 第二节最有用 "保存 → 发送去空白的备注、显示、按钮变"编辑备注"、提示 | ✅ 2026-12-03 |
| SV4 | 同上 | 自建文件夹：移出带备注"重要"的文章 → 空状态 + 提示"已移出「研究」"；点撤销 → 文章回来、备注仍为"重要" | ✅ 2026-12-03 |
| C5 | `src/components/Sidebar/SidebarNav.test.tsx` | MY EDITION 第二项改为"◇收藏" | ✅ 2026-12-03 |
| P5 | `src/app/pages.test.tsx` | 同原有内容，改为点左栏"收藏"进入 | ✅ 2026-12-03 |
| V7 | `e2e/visual.spec.ts` | 390 宽：横排导航含"收藏"、近期活动，无横向溢出 | ✅ 2026-12-03 |
| V14 | 同上 | 5 种尺寸：首页第一张卡片"收藏到…"弹窗完整在视口内、无横向溢出；新建长名文件夹并保存 → 进入该文件夹页，显示"写备注"，无横向溢出 | ✅ 2026-12-03 |
| IN4 | `e2e/integration/app.spec.ts` | 同原有内容，改为点左栏"收藏"、等 h2"稍后阅读" | ✅ 2026-12-03 |
| IN10 | 同上 | 真实后端：新建文件夹"研究"；首页第一篇"收藏到…"勾稍后阅读与研究 → ◆；刷新后标签为"稍后阅读（1 篇）""研究（1 篇）"、研究里有这篇；写备注 → 刷新仍在；删除研究 → 回到 /saved、标签消失、文章仍在稍后阅读；最后取消收藏还原 | ✅ 2026-12-03 |

首次运行 3 项失败，已修复后全部重跑通过：C17 点遮罩关闭后焦点落到 body（遮罩在 mousedown 里关闭，随后的默认聚焦抢走了还给打开按钮的焦点）→ `Dialog` 在遮罩 mousedown 里先 `preventDefault()` 再关闭；SV1 空状态在标题之后才加载 → 改用 `findByText`；IN10 `getByLabel('备注')` 同时匹配表单"编辑备注" → 改用 `getByRole('textbox', { name: '备注' })`。

### 阶段 3b 测试清单（2026-12-03 确认）

| 编号 | 位置 | 场景 → 期望 | 状态 |
|---|---|---|---|
| L32 | `src/lib/chatHistory.test.ts` | 1 条演示回复 + 13 条普通消息 → 10 条、从"问 2"到"答 6"、无演示回复；空 → 空；limit 1 → 只剩最后一条；4005 字 → 截到 4000 | ✅ 2026-12-03 |
| S27 | `src/state/chatSessionStore.test.ts` | 第一问 history 为空；演示回复不进入第二问的 history；第三问 history 为 [第一问, 第二问, 真实回复]；回复的 `isDemo`、`usesDemoContent`、`citations` 写进消息 | ✅ 2026-12-03 |
| S28 | 同上 | 第二问失败后重试 → 重发的请求与原请求相同（同一份 history） | ✅ 2026-12-03 |
| S9 | 同上 | 同原有内容，重试请求多了 `history: []` | ✅ 2026-12-03 |
| S5 | `src/services/mockApi.test.ts` | 同原有内容 + `citations` 为空、`usesDemoContent` 为 false | ✅ 2026-12-03 |
| HA1 | `src/services/httpApi.test.ts` | `sendChat` 请求体带 `history` 原样发送 | ✅ 2026-12-03 |
| C8 | `src/features/chat/MessageList.test.tsx` | 同原有内容（改为在 `MemoryRouter` 中渲染，因为引用用 `Link`） | ✅ 2026-12-03 |
| C18 | 同上 | 两条引用 → 链接依次为"[1] 文章一""原文 ↗""[2] 文章二"；站内链接 `/article/news%20ai%2F1`；原文新窗口、`noopener noreferrer`、可访问名"原文：文章一"；无原文的不显示"原文"；有演示数据提示；旧消息（无 `citations` 字段）不出现引用列表 | ✅ 2026-12-03 |
| C16 | `src/features/chat/ChatPanel.test.tsx` | 同原有内容 + 底部说明为新文字、不再出现"回复为预设示例" | ✅ 2026-12-03 |

演示数据 e2e 与集成 e2e 不改：两者都走演示回复（集成后端启动时清空 `OPENAI_API_KEY`），原有断言"（演示回复：尚未连接模型。）"仍成立；视觉测试只保存截图、不做像素比对，底部说明变化不影响结果。

### 阶段 3c-2 测试清单（2026-12-06）

| 编号 | 位置 | 场景 → 期望 | 状态 |
|---|---|---|---|
| L33 | `src/lib/proposalActions.test.ts` | 7 种操作各自只调用对应的一个接口方法、参数正确；接口错误原样抛出；不认识的操作抛"不支持的操作" | ✅ 2026-12-06 |
| S29 | `src/state/chatSessionStore.test.ts` | 带确认卡的回复存为 pending，普通回复没有这两个字段；`updateProposalState` 只改指定的卡，会话不存在或没有卡时无效；执行到一半刷新 → done，未完成的项提示核对；待确认的卡刷新后保留 | ✅ 2026-12-06 |
| S30 | `src/state/refreshStore.test.ts` | 发起失败带说明 → `lastFailureMessage` 为该说明；`beginRun` 清空；更新记录 failed → 存 `errorMessage`；之后成功 → 清空 | ✅ 2026-12-14 |
| S5 | `src/services/mockApi.test.ts` | 同原有内容 + `proposal` 为 null | ✅ 2026-12-06 |
| C19 | `src/features/chat/ProposalCard.test.tsx` | 列出 4 项说明，只有删除信息源标为不可恢复；被拦下的项单独列出原因；待确认有两个按钮。全部被拦下 → 没有状态与按钮 | ✅ 2026-12-06 |
| C20 | 同上 | 确认：确认前不发请求；第一项未完成时显示"正在执行…（0/4）"、后面的未开始、按钮消失、焦点在状态文字；完成后"3 项成功，1 项失败"，失败项显示"已有同名的启用领域"，左栏少了体育、多了游戏。取消：不发请求、"已取消，没有做任何修改"、状态存进会话 | ✅ 2026-12-06 |

演示数据 e2e 与集成 e2e 不改：两者都走演示回复，没有确认卡。

### 阶段 4a 测试清单（2026-12-07）

| 编号 | 位置 | 场景 → 期望 | 状态 |
|---|---|---|---|
| HA5 | `src/services/httpApi.test.ts` | 后端一直不回应 → 信息流 20 秒超时，聊天与深度分析 75 秒超时 | ✅ 2026-12-07 |

## 7. 常用命令

```bash
pnpm dev                                # 开发服务器 http://127.0.0.1:5173（连真实后端 :8001，需先启动后端）
VITE_SIG_API=mock pnpm dev              # 只用演示数据，不需要后端
pnpm test                               # 单元 + 组件测试
pnpm exec playwright install chromium   # 首次运行 e2e 前安装浏览器
pnpm test:e2e                           # 端到端·演示数据（自动启动 5175，不需要后端）
pnpm test:integration                   # 集成·真实后端（需 docker compose up -d db；自动重建 sig_e2e，启动 8002 + 5174）
pnpm build                              # 类型检查 + 打包
pnpm lint                               # oxlint 检查
```

## 8. 总结

前端以"分层 + 数据层可替换"为骨架：`lib` 纯函数承载规则（时间、新鲜度、标记、头版），`services` 隔离数据来源，`state` 管界面状态，`features` 组合成页面。阶段 1 用标注清楚的演示数据还原已认可的设计与交互；阶段 2d-2 起 `services` 增加 `httpApi` 接入真实后端，由 `VITE_SIG_API` 选择实现，页面代码不变；演示数据 e2e 与真实后端集成 e2e 分开运行。
