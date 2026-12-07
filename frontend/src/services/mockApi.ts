/**
 * 概览 / Overview
 * SigApi 的内存演示实现：数据来自 mockData，状态只存在本次页面会话中（刷新即重置）。
 * 支持模拟延迟、模拟一次失败、模拟后台更新，方便演示与测试各种状态；从不发起网络请求。
 * In-memory demo implementation of SigApi. Data comes from mockData and lives only for this page
 * session. Supports simulated latency, one-shot failures and a simulated background refresh;
 * it never makes network requests.
 *
 * 包含 / Contents
 * - MockApiOptions：可注入的时钟、延迟、更新耗时、初始"上次更新时间"。/ injectable clock and timings.
 * - MockApi：SigApi + configureMock()。
 * - MOCK_SYSTEM_COLLECTION_ID：演示中"稍后阅读"系统文件夹的 ID。/ id of the demo system folder.
 * - createMockApi(options)：创建实例。/ build an instance.
 *   内部函数 / Internal: simulateLatency、failIfRequested、findArticle、findCollection、completeRefresh；
 *   2e-1 领域管理：activeDomains、findDomain、activeNameTaken、uniqueSlug、assertValidDraft、syncDomainRefs；
 *   2e-2 信息源：sortedSources、findSource、normalizeUrl、resolveDomainTags、assertValidSource；
 *   2f 收藏夹：sortedCollections、collectionNameTaken、withItemCount、findItem。
 * - 领域（2e-1）：内存中可修改，模拟后端规则——启用领域不能重名（409）、slug 由名称生成且不变、新建排最后、
 *   归档后从 getDomains 与信息流中消失、恢复时名称被占用（409）、重排必须恰好是全部启用领域（422）。
 *   Domains are mutable in memory and mirror the backend rules (409 on duplicate active names, stable
 *   slugs, archive hides the domain and its articles, 409 on restore clashes, 422 on bad reorder lists).
 * - 信息源（2e-2）：8 个演示信息源；网址用 URL 统一格式后判重（409）；必须 general 或至少一个标签、标签只能是
 *   启用领域（422）；传了 domainIds 就整体替换；按名称排序；归档领域会解除信息源上的该标签；删除不存在 → 404。
 *   Sources mirror the backend: normalized-URL duplicates (409), tagging rules (422), full tag replacement,
 *   name order, archive drops tags, 404 when deleting a missing source.
 * - 收藏夹（2f）：文件夹不能重名（409）；"稍后阅读"不能改名或删除（403 forbidden）；新建排最后；删除文件夹只删收藏关系；
 *   收藏时给了备注才改备注；改备注时文章不在该文件夹 → 404；一次性设定所在文件夹时文件夹不存在 → 422、文章不存在 → 404，
 *   已在的保留加入时间与备注。/ Collections mirror the backend: 409 duplicate names, 403 for the system folder,
 *   appended folders, delete removes memberships only, set-membership keeps existing items.
 */

import { pickHeadlines } from '../lib/headlines'
import { isWithin24h } from '../lib/freshness'
import { normalizeCollectionDraft, validateCollectionDraft, validateNote } from '../lib/collectionForms'
import { normalizeDomainDraft, validateDomainDraft } from '../lib/manageForms'
import { normalizeSourceDraft, validateSourceDraft } from '../lib/sourceForms'
import type { SigApi } from './api'
import { ApiError, NotFoundError } from './errors'
import { MOCK_DOMAINS, buildDemoAnalysis, buildMockArticles, buildMockSources, buildRefreshBatch } from './mockData'
import type {
  Article,
  ChatReply,
  ChatRequest,
  Collection,
  CollectionChanges,
  CollectionDraft,
  CollectionItem,
  DomainChanges,
  DomainDraft,
  DomainInfo,
  EventQuery,
  Feed,
  RefreshRun,
  RefreshTrigger,
  SourceChanges,
  SourceDomainTag,
  SourceDraft,
  SourceInfo,
} from './types'

const MILLISECONDS_PER_HOUR = 3_600_000
const DEFAULT_LATENCY_MS = 250
const DEFAULT_REFRESH_DURATION_MS = 2_000
/** 默认"上次更新"为 9 小时前，使首次打开时触发一次模拟更新。/ 9h ago so the first open triggers a refresh. */
const DEFAULT_LAST_RUN_HOURS_AGO = 9
export const MOCK_SYSTEM_COLLECTION_ID = 'mock-collection-reading-list'
const SORT_ORDER_STEP = 10
const DUPLICATE_DOMAIN_NAME_MESSAGE = '已有同名的启用领域'
const NON_SLUG_CHARACTERS = /[^a-z0-9]+/g
const DUPLICATE_SOURCE_URL_MESSAGE = '已有使用该 url 的信息源'
const UNTAGGED_SOURCE_MESSAGE = '信息源需要标为 general，或至少带一个领域标签'
const DUPLICATE_COLLECTION_NAME_MESSAGE = '已有同名的收藏文件夹'

interface StoredItem {
  collectionId: string
  articleId: string
  addedAt: string
  note: string
}

export type MockApiMethod = keyof SigApi

export interface MockApiOptions {
  now?: () => Date
  latencyMs?: number
  refreshDurationMs?: number
  /** 初始上次更新时间；undefined 用默认（9 小时前），null 表示从未更新。/ undefined = default, null = never. */
  initialLastRunAt?: string | null
}

export interface MockApi extends SigApi {
  /** 让指定方法的下一次调用失败（startRefresh 为"本次更新以失败结束"）。/ Make the next call fail. */
  configureMock(settings: { failNext: MockApiMethod | null }): void
}

/** 深拷贝，防止调用方修改内部状态 / Deep copy so callers cannot mutate internal state. */
function copy<T>(value: T): T {
  return structuredClone(value)
}

/** 409 冲突错误（与后端 code 一致）/ A 409 conflict, matching the backend code. */
function conflictError(message: string): ApiError {
  return new ApiError(message, { status: 409, code: 'conflict' })
}

/** 422 参数错误（与后端 code 一致）/ A 422 validation error, matching the backend code. */
function validationError(message: string): ApiError {
  return new ApiError(message, { status: 422, code: 'validation_error' })
}

/** 403 不允许（与后端 code 一致）/ A 403 forbidden error, matching the backend code. */
function forbiddenError(message: string): ApiError {
  return new ApiError(message, { status: 403, code: 'forbidden' })
}

/** 按 sortOrder 升序 / Ascending sortOrder. */
function bySortOrder(a: DomainInfo, b: DomainInfo): number {
  return a.sortOrder - b.sortOrder
}

/**
 * 创建演示 API / Create the demo API.
 * 输入 / Input: options（均可选）。/ all optional.
 * 输出 / Output: MockApi 实例，每个实例有独立的内存状态。/ an instance with its own in-memory state.
 */
export function createMockApi(options: MockApiOptions = {}): MockApi {
  const now = options.now ?? (() => new Date())
  const latencyMs = options.latencyMs ?? DEFAULT_LATENCY_MS
  const refreshDurationMs = options.refreshDurationMs ?? DEFAULT_REFRESH_DURATION_MS

  const articles: Article[] = buildMockArticles(now())
  const domains: DomainInfo[] = copy(MOCK_DOMAINS)
  const sources: SourceInfo[] = buildMockSources(now().toISOString())
  let sourceCounter = sources.length
  const collections: Omit<Collection, 'itemCount'>[] = [
    { id: MOCK_SYSTEM_COLLECTION_ID, name: '稍后阅读', description: '', isSystem: true, sortOrder: 0 },
  ]
  const collectionItems: StoredItem[] = []
  let collectionCounter = 0
  const refreshRuns = new Map<string, RefreshRun>()
  let activeRefreshRunId: string | null = null
  let refreshRunCounter = 0
  let failNextMethod: MockApiMethod | null = null
  let lastRunAt: string | null =
    options.initialLastRunAt === undefined
      ? new Date(now().getTime() - DEFAULT_LAST_RUN_HOURS_AGO * MILLISECONDS_PER_HOUR).toISOString()
      : options.initialLastRunAt

  /** 模拟网络延迟；0 时不经过计时器。/ Simulated latency; 0 skips timers entirely. */
  function simulateLatency(): Promise<void> {
    if (latencyMs <= 0) return Promise.resolve()
    return new Promise((resolve) => setTimeout(resolve, latencyMs))
  }

  /** 若该方法被标记为下次失败，则清除标记并返回 true。/ Consume a pending failure flag. */
  function consumeFailure(method: MockApiMethod): boolean {
    if (failNextMethod !== method) return false
    failNextMethod = null
    return true
  }

  /** 被标记失败时抛出 ApiError。/ Throw ApiError when a failure was requested. */
  function failIfRequested(method: MockApiMethod): void {
    if (consumeFailure(method)) throw new ApiError('模拟失败：请重试')
  }

  /** 按 ID 查文章，找不到抛 NotFoundError。/ Find an article or throw NotFoundError. */
  function findArticle(articleId: string): Article {
    const article = articles.find((item) => item.id === articleId)
    if (article === undefined) throw new NotFoundError(`找不到文章：${articleId}`)
    return article
  }

  /** 按 ID 查文件夹，找不到抛 NotFoundError。/ Find a folder or throw NotFoundError. */
  function findCollection(collectionId: string): Omit<Collection, 'itemCount'> {
    const collection = collections.find((item) => item.id === collectionId)
    if (collection === undefined) throw new NotFoundError(`找不到收藏文件夹：${collectionId}`)
    return collection
  }

  /** 启用领域，按顺序 / Active domains in order. */
  function activeDomains(): DomainInfo[] {
    return domains.filter((domain) => domain.archivedAt === null).sort(bySortOrder)
  }

  /** 按 ID 查领域，找不到抛 NotFoundError。/ Find a domain or throw NotFoundError. */
  function findDomain(domainId: string): DomainInfo {
    const domain = domains.find((item) => item.id === domainId)
    if (domain === undefined) throw new NotFoundError(`找不到领域：${domainId}`, { status: 404, code: 'not_found' })
    return domain
  }

  /** 名称是否已被其他启用领域使用 / Whether another active domain uses the name. */
  function activeNameTaken(name: string, excludeId: string | null): boolean {
    return activeDomains().some((domain) => domain.name === name && domain.id !== excludeId)
  }

  /**
   * 生成唯一 slug（与后端规则一致）/ Unused slug, following the backend rule.
   * 步骤 / Steps: 1. 小写、非字母数字换成连字符、去首尾连字符。2. 为空（如纯中文）→ "d-" + 6 位十六进制。
   * 3. 已被占用（含已归档）依次加 -2、-3……
   */
  function uniqueSlug(name: string): string {
    const taken = new Set(domains.map((domain) => domain.slug))
    const baseSlug = name.toLowerCase().replace(NON_SLUG_CHARACTERS, '-').replace(/^-+|-+$/g, '') // 步骤 1
    if (baseSlug === '') {
      let randomSlug: string // 步骤 2 / Step 2
      do {
        randomSlug = `d-${Math.floor(Math.random() * 0x1000000).toString(16).padStart(6, '0')}`
      } while (taken.has(randomSlug))
      return randomSlug
    }
    let candidate = baseSlug // 步骤 3 / Step 3
    for (let suffix = 2; taken.has(candidate); suffix += 1) candidate = `${baseSlug}-${suffix}`
    return candidate
  }

  /** 不合法的表单 → 422（后端由 pydantic 校验）/ Invalid drafts → 422, as pydantic would. */
  function assertValidDraft(draft: DomainDraft): void {
    if (Object.keys(validateDomainDraft(draft)).length > 0) throw validationError('请求参数不合法')
  }

  /** 改名 / 改符号后同步文章与信息源标签里的领域信息（后端是查询时关联）/ Keep refs in sync after edits. */
  function syncDomainRefs(domain: DomainInfo): void {
    for (const article of articles) {
      if (article.domain.slug === domain.slug) article.domain = { slug: domain.slug, name: domain.name, mark: domain.mark }
    }
    for (const source of sources) {
      source.domains = source.domains.map((tag) => (tag.id === domain.id ? { ...tag, name: domain.name } : tag))
    }
  }

  /** 按名称排序的信息源（与后端 ORDER BY name, url 一致）/ Sources ordered by name, then URL. */
  function sortedSources(): SourceInfo[] {
    return [...sources].sort((a, b) => a.name.localeCompare(b.name, 'en') || a.url.localeCompare(b.url, 'en'))
  }

  /** 按 ID 查信息源，找不到抛 NotFoundError。/ Find a source or throw NotFoundError. */
  function findSource(sourceId: string): SourceInfo {
    const source = sources.find((item) => item.id === sourceId)
    if (source === undefined) throw new NotFoundError(`找不到信息源：${sourceId}`, { status: 404, code: 'not_found' })
    return source
  }

  /** 统一网址格式（与后端 HttpUrl 一致：主机小写、裸域名补 /）/ Normalize like the backend's HttpUrl. */
  function normalizeUrl(url: string): string {
    return new URL(url).href
  }

  /**
   * 解析领域标签 / Resolve domain tags.
   * 输出 / Output: 去重后的标签（保持顺序）；有不存在或已归档的领域 → 422。/ 422 for missing or archived.
   */
  function resolveDomainTags(domainIds: string[]): SourceDomainTag[] {
    const uniqueIds = [...new Set(domainIds)]
    const missing = uniqueIds.filter((id) => !domains.some((domain) => domain.id === id))
    if (missing.length > 0) throw validationError(`领域不存在：${missing.join(', ')}`)
    const resolved = uniqueIds.map((id) => findDomain(id))
    const archived = resolved.filter((domain) => domain.archivedAt !== null).map((domain) => domain.name)
    if (archived.length > 0) throw validationError(`不能使用已归档的领域：${archived.join(', ')}`)
    return resolved.map((domain) => ({ id: domain.id, slug: domain.slug, name: domain.name }))
  }

  /**
   * 校验信息源 / Validate a source draft.
   * 步骤 / Steps: 1. 名称、网址、备注不合法 → 422（后端由 pydantic 校验）。2. 标签规则不满足 → 422（后端 service 的说明）。
   */
  function assertValidSource(draft: SourceDraft): void {
    const errors = validateSourceDraft(draft)
    if (errors.name || errors.url || errors.notes) throw validationError('请求参数不合法') // 步骤 1 / Step 1
    if (errors.tags) throw validationError(UNTAGGED_SOURCE_MESSAGE) // 步骤 2 / Step 2
  }

  /** 文件夹排序：系统文件夹在前，其余按 sortOrder、名称 / System folder first, then sortOrder and name. */
  function sortedCollections(): Omit<Collection, 'itemCount'>[] {
    return [...collections].sort(
      (a, b) =>
        Number(b.isSystem) - Number(a.isSystem) || a.sortOrder - b.sortOrder || a.name.localeCompare(b.name, 'en'),
    )
  }

  /** 是否已有其他文件夹叫这个名字（与后端一样精确比较）/ Whether another folder uses the exact name. */
  function collectionNameTaken(name: string, excludeId: string | null): boolean {
    return collections.some((collection) => collection.name === name && collection.id !== excludeId)
  }

  /** 附上文章数 / Attach the item count. */
  function withItemCount(collection: Omit<Collection, 'itemCount'>): Collection {
    return {
      ...collection,
      itemCount: collectionItems.filter((item) => item.collectionId === collection.id).length,
    }
  }

  /** 某文件夹里的某篇收藏 / The stored item for (folder, article), if any. */
  function findItem(collectionId: string, articleId: string): StoredItem | undefined {
    return collectionItems.find((item) => item.collectionId === collectionId && item.articleId === articleId)
  }

  /** 存储记录 → 接口对象（附文章）/ Stored item → API item with its article. */
  function toCollectionItem(item: StoredItem): CollectionItem {
    return { article: copy(findArticle(item.articleId)), addedAt: item.addedAt, note: item.note }
  }

  /**
   * 完成一次模拟更新 / Finish a simulated refresh.
   * 步骤 / Steps
   * 1. 标记为失败时：状态 failed，写入原因，不改上次更新时间。/ On failure: failed + reason, lastRunAt unchanged.
   * 2. 否则加入尚不存在的新内容（重复更新不会重复加入）。/ Otherwise add items not yet present.
   * 3. 状态 succeeded，记录新增条数，更新上次更新时间。/ Mark succeeded, record count, update lastRunAt.
   */
  function completeRefresh(runId: string, shouldFail: boolean): void {
    const run = refreshRuns.get(runId)
    if (run === undefined) return
    const completedAt = now()
    activeRefreshRunId = null
    if (shouldFail) {
      // 步骤 1 / Step 1
      refreshRuns.set(runId, {
        ...run,
        status: 'failed',
        finishedAt: completedAt.toISOString(),
        errorMessage: '模拟更新失败：内容源暂时不可用',
      })
      return
    }
    const existingIds = new Set(articles.map((item) => item.id)) // 步骤 2 / Step 2
    const newArticles = buildRefreshBatch(completedAt).filter((item) => !existingIds.has(item.id))
    articles.push(...newArticles)
    lastRunAt = completedAt.toISOString() // 步骤 3 / Step 3
    refreshRuns.set(runId, {
      ...run,
      status: 'succeeded',
      finishedAt: lastRunAt,
      newArticleCount: newArticles.length,
    })
  }

  return {
    configureMock(settings) {
      failNextMethod = settings.failNext
    },

    async getDomains() {
      await simulateLatency()
      failIfRequested('getDomains')
      return copy(activeDomains())
    },

    async listAllDomains() {
      await simulateLatency()
      failIfRequested('listAllDomains')
      const archived = domains.filter((domain) => domain.archivedAt !== null).sort(bySortOrder)
      return copy([...activeDomains(), ...archived])
    },

    /**
     * 新建领域 / Create a domain.
     * 步骤 / Steps: 1. 整理并校验（不合法 → 422）。2. 启用领域重名 → 409。3. 生成 slug，排在最后。
     */
    async createDomain(draft: DomainDraft) {
      await simulateLatency()
      failIfRequested('createDomain')
      const normalized = normalizeDomainDraft(draft) // 步骤 1 / Step 1
      assertValidDraft(normalized)
      if (activeNameTaken(normalized.name, null)) throw conflictError(DUPLICATE_DOMAIN_NAME_MESSAGE) // 步骤 2
      const slug = uniqueSlug(normalized.name) // 步骤 3 / Step 3
      const domain: DomainInfo = {
        id: `mock-domain-${slug}`,
        slug,
        ...normalized,
        sortOrder: Math.max(0, ...domains.map((item) => item.sortOrder)) + SORT_ORDER_STEP,
        archivedAt: null,
      }
      domains.push(domain)
      return copy(domain)
    },

    /**
     * 修改领域 / Update a domain.
     * 步骤 / Steps: 1. 找到领域。2. 合并改动后校验（422）。3. 启用领域改成已有名称 → 409。4. 写回并同步文章引用。
     */
    async updateDomain(domainId: string, changes: DomainChanges) {
      await simulateLatency()
      failIfRequested('updateDomain')
      const domain = findDomain(domainId) // 步骤 1 / Step 1
      const merged = normalizeDomainDraft({ name: domain.name, mark: domain.mark, description: domain.description, ...changes })
      assertValidDraft(merged) // 步骤 2 / Step 2
      if (domain.archivedAt === null && merged.name !== domain.name && activeNameTaken(merged.name, domain.id)) {
        throw conflictError(DUPLICATE_DOMAIN_NAME_MESSAGE) // 步骤 3 / Step 3
      }
      Object.assign(domain, merged) // 步骤 4 / Step 4
      syncDomainRefs(domain)
      return copy(domain)
    },

    /** 归档领域（幂等）：并解除所有信息源上的该标签。/ Archive (idempotent) and drop its source tags. */
    async archiveDomain(domainId: string) {
      await simulateLatency()
      failIfRequested('archiveDomain')
      const domain = findDomain(domainId)
      if (domain.archivedAt !== null) return
      domain.archivedAt = now().toISOString()
      for (const source of sources) source.domains = source.domains.filter((tag) => tag.id !== domain.id)
    },

    /** 恢复领域；名称已被其他启用领域使用 → 409。/ Restore; 409 when the name is now taken. */
    async restoreDomain(domainId: string) {
      await simulateLatency()
      failIfRequested('restoreDomain')
      const domain = findDomain(domainId)
      if (domain.archivedAt === null) return copy(domain)
      if (activeNameTaken(domain.name, domain.id)) {
        throw conflictError(`名称「${domain.name}」已被其他启用领域使用，请先改名`)
      }
      domain.archivedAt = null
      return copy(domain)
    },

    /**
     * 重排启用领域 / Reorder active domains.
     * 步骤 / Steps: 1. ids 有重复或与全部启用领域不一致 → 422。2. 依次写 sortOrder = (位置 + 1) × 10。
     */
    async reorderDomains(orderedIds: string[]) {
      await simulateLatency()
      failIfRequested('reorderDomains')
      const activeIds = new Set(activeDomains().map((domain) => domain.id))
      const requestedIds = new Set(orderedIds)
      const sameSet = requestedIds.size === activeIds.size && [...requestedIds].every((id) => activeIds.has(id))
      if (requestedIds.size !== orderedIds.length || !sameSet) {
        throw validationError('排序列表必须恰好包含全部对象且不重复') // 步骤 1 / Step 1
      }
      orderedIds.forEach((domainId, position) => {
        findDomain(domainId).sortOrder = (position + 1) * SORT_ORDER_STEP // 步骤 2 / Step 2
      })
      return copy(activeDomains())
    },

    /**
     * 信息流 / Feed.
     * 步骤 / Steps: 1. 去掉已归档领域的文章；新闻与名人动态只保留 24h 内，精选文章全部保留。2. 按发布时间倒序。
     * 3. 按启用领域的顺序计算头版。
     * 1. Drop archived domains; keep news/people inside 24h, all long reads. 2. Newest first.
     * 3. Headlines in active-domain order.
     */
    async listSources() {
      await simulateLatency()
      failIfRequested('listSources')
      return copy(sortedSources())
    },

    /**
     * 新建信息源 / Create a source.
     * 步骤 / Steps: 1. 整理并校验（422）。2. 统一网址后判重（409）。3. 解析标签（422）。4. 写入。
     */
    async createSource(draft: SourceDraft) {
      await simulateLatency()
      failIfRequested('createSource')
      const normalized = normalizeSourceDraft(draft) // 步骤 1 / Step 1
      assertValidSource(normalized)
      const url = normalizeUrl(normalized.url) // 步骤 2 / Step 2
      if (sources.some((source) => source.url === url)) throw conflictError(DUPLICATE_SOURCE_URL_MESSAGE)
      const tags = resolveDomainTags(normalized.domainIds) // 步骤 3 / Step 3
      sourceCounter += 1 // 步骤 4 / Step 4
      const source: SourceInfo = {
        id: `mock-source-${sourceCounter}`,
        name: normalized.name,
        url,
        kind: normalized.kind,
        enabled: normalized.enabled,
        isGeneral: normalized.isGeneral,
        notes: normalized.notes,
        domains: tags,
        lastFetchedAt: null,
        lastFetchStatus: null,
        lastFetchError: null,
        createdAt: now().toISOString(),
      }
      sources.push(source)
      return copy(source)
    },

    /**
     * 修改信息源 / Update a source.
     * 步骤 / Steps: 1. 找到信息源。2. 合并改动后校验（422）。3. 改了网址且被占用 → 409。
     * 4. 传了 domainIds 就整体替换标签，否则沿用；检查标签规则。5. 写回。
     */
    async updateSource(sourceId: string, changes: SourceChanges) {
      await simulateLatency()
      failIfRequested('updateSource')
      const source = findSource(sourceId) // 步骤 1 / Step 1
      const merged = normalizeSourceDraft({
        name: source.name,
        url: source.url,
        kind: source.kind,
        isGeneral: source.isGeneral,
        domainIds: source.domains.map((tag) => tag.id),
        enabled: source.enabled,
        notes: source.notes,
        ...changes,
      })
      assertValidSource(merged) // 步骤 2 / Step 2
      const url = normalizeUrl(merged.url) // 步骤 3 / Step 3
      if (sources.some((item) => item.url === url && item.id !== source.id)) {
        throw conflictError(DUPLICATE_SOURCE_URL_MESSAGE)
      }
      const tags = changes.domainIds === undefined ? source.domains : resolveDomainTags(merged.domainIds) // 步骤 4
      Object.assign(source, {
        name: merged.name,
        url,
        kind: merged.kind,
        isGeneral: merged.isGeneral,
        enabled: merged.enabled,
        notes: merged.notes,
        domains: tags,
      }) // 步骤 5 / Step 5
      return copy(source)
    },

    /** 删除信息源；不存在 → 404。/ Delete a source; 404 when missing. */
    async deleteSource(sourceId: string) {
      await simulateLatency()
      failIfRequested('deleteSource')
      sources.splice(sources.indexOf(findSource(sourceId)), 1)
    },

    async getFeed(): Promise<Feed> {
      await simulateLatency()
      failIfRequested('getFeed')
      const currentTime = now()
      const activeSlugs = activeDomains().map((domain) => domain.slug)
      const visibleArticles = articles
        .filter((item) => activeSlugs.includes(item.domain.slug))
        .filter((item) => item.contentType === 'curated' || isWithin24h(new Date(item.publishedAt), currentTime)) // 步骤 1
        .sort((a, b) => b.publishedAt.localeCompare(a.publishedAt)) // 步骤 2
      return copy({
        lastRunAt,
        articles: visibleArticles,
        headlines: pickHeadlines(visibleArticles, currentTime, activeSlugs), // 步骤 3
      })
    },

    async getArticle(articleId: string): Promise<Article> {
      await simulateLatency()
      failIfRequested('getArticle')
      return copy(findArticle(articleId))
    },

    async getArticleAnalysis(articleId: string) {
      await simulateLatency()
      failIfRequested('getArticleAnalysis')
      return buildDemoAnalysis(findArticle(articleId))
    },

    async listCollections(): Promise<Collection[]> {
      await simulateLatency()
      failIfRequested('listCollections')
      return sortedCollections().map(withItemCount)
    },

    async listCollectionItems(collectionId: string): Promise<CollectionItem[]> {
      await simulateLatency()
      failIfRequested('listCollectionItems')
      findCollection(collectionId)
      return collectionItems
        .filter((item) => item.collectionId === collectionId)
        .sort((a, b) => b.addedAt.localeCompare(a.addedAt))
        .map(toCollectionItem)
    },

    /**
     * 收藏（幂等）/ Save (idempotent).
     * 步骤 / Steps
     * 1. 失败标记 → 抛错且不改状态。/ Fail when requested.
     * 2. 文件夹与文章必须存在；备注超长 → 422。/ Folder and article must exist; long note → 422.
     * 3. 已收藏：保留原加入时间，给了备注才更新；否则新增（备注默认空）。/ Keep addedAt; insert otherwise.
     */
    async saveToCollection(collectionId: string, articleId: string, note?: string): Promise<CollectionItem> {
      await simulateLatency()
      failIfRequested('saveToCollection') // 步骤 1 / Step 1
      findCollection(collectionId) // 步骤 2 / Step 2
      findArticle(articleId)
      if (note !== undefined && validateNote(note) !== null) throw validationError('请求参数不合法')
      let stored = findItem(collectionId, articleId)
      if (stored === undefined) {
        // 步骤 3 / Step 3
        stored = { collectionId, articleId, addedAt: now().toISOString(), note: note?.trim() ?? '' }
        collectionItems.push(stored)
      } else if (note !== undefined) {
        stored.note = note.trim()
      }
      return toCollectionItem(stored)
    },

    /** 取消收藏（幂等；文件夹必须存在）/ Unsave (idempotent; the folder must exist). */
    async removeFromCollection(collectionId: string, articleId: string): Promise<void> {
      await simulateLatency()
      failIfRequested('removeFromCollection')
      findCollection(collectionId)
      const index = collectionItems.findIndex((item) => item.collectionId === collectionId && item.articleId === articleId)
      if (index !== -1) collectionItems.splice(index, 1)
    },

    /**
     * 新建文件夹 / Create a folder.
     * 步骤 / Steps: 1. 校验（422）。2. 重名 → 409。3. 排在最后（sortOrder = 最大值 + 10），文章数 0。
     */
    async createCollection(draft: CollectionDraft): Promise<Collection> {
      await simulateLatency()
      failIfRequested('createCollection')
      if (Object.keys(validateCollectionDraft(draft)).length > 0) throw validationError('请求参数不合法') // 步骤 1
      const normalized = normalizeCollectionDraft(draft)
      if (collectionNameTaken(normalized.name, null)) throw conflictError(DUPLICATE_COLLECTION_NAME_MESSAGE) // 步骤 2
      collectionCounter += 1
      const maxSortOrder = Math.max(0, ...collections.map((collection) => collection.sortOrder))
      const created = {
        id: `mock-collection-${collectionCounter}`, // 步骤 3 / Step 3
        name: normalized.name,
        description: normalized.description,
        isSystem: false,
        sortOrder: maxSortOrder + SORT_ORDER_STEP,
      }
      collections.push(created)
      return withItemCount(created)
    },

    /**
     * 修改文件夹 / Update a folder.
     * 步骤 / Steps
     * 1. 找到文件夹（404）；合并后校验（422）。/ Find it; validate the merged values.
     * 2. 改名时：系统文件夹 → 403；重名 → 409。/ On rename: system → 403; duplicate → 409.
     * 3. 写入整理后的值。/ Apply the trimmed values.
     */
    async updateCollection(collectionId: string, changes: CollectionChanges): Promise<Collection> {
      await simulateLatency()
      failIfRequested('updateCollection')
      const collection = findCollection(collectionId) // 步骤 1 / Step 1
      const merged = normalizeCollectionDraft({ name: collection.name, description: collection.description, ...changes })
      if (Object.keys(validateCollectionDraft(merged)).length > 0) throw validationError('请求参数不合法')
      if (merged.name !== collection.name) {
        if (collection.isSystem) throw forbiddenError('「稍后阅读」不能改名') // 步骤 2 / Step 2
        if (collectionNameTaken(merged.name, collection.id)) throw conflictError(DUPLICATE_COLLECTION_NAME_MESSAGE)
      }
      collection.name = merged.name // 步骤 3 / Step 3
      collection.description = merged.description
      return withItemCount(collection)
    },

    /** 删除文件夹：系统文件夹 → 403；只删收藏关系，文章保留。/ Delete a folder; memberships only. */
    async deleteCollection(collectionId: string): Promise<void> {
      await simulateLatency()
      failIfRequested('deleteCollection')
      const collection = findCollection(collectionId)
      if (collection.isSystem) throw forbiddenError('「稍后阅读」不能删除')
      collections.splice(collections.indexOf(collection), 1)
      for (let index = collectionItems.length - 1; index >= 0; index -= 1) {
        if (collectionItems[index].collectionId === collectionId) collectionItems.splice(index, 1)
      }
    },

    /** 修改备注：文件夹或收藏不存在 → 404；超长 → 422。/ Update a note; 404 if missing, 422 if too long. */
    async updateCollectionNote(collectionId: string, articleId: string, note: string): Promise<CollectionItem> {
      await simulateLatency()
      failIfRequested('updateCollectionNote')
      findCollection(collectionId)
      const stored = findItem(collectionId, articleId)
      if (stored === undefined) throw new NotFoundError(`该文件夹中没有这篇文章：${articleId}`)
      if (validateNote(note) !== null) throw validationError('请求参数不合法')
      stored.note = note.trim()
      return toCollectionItem(stored)
    },

    /** 文章所在的文件夹（按文件夹顺序）；文章不存在 → 404。/ Folder ids containing the article. */
    async getArticleCollections(articleId: string): Promise<string[]> {
      await simulateLatency()
      failIfRequested('getArticleCollections')
      findArticle(articleId)
      return sortedCollections()
        .filter((collection) => findItem(collection.id, articleId) !== undefined)
        .map((collection) => collection.id)
    },

    /**
     * 一次性设定文章所在文件夹 / Set all folders of an article.
     * 步骤 / Steps
     * 1. 文章必须存在（404）；去重后的文件夹都必须存在（否则 422）。/ Validate article and folders.
     * 2. 移出不在目标里的；加入新的；已在的不动（保留加入时间与备注）。/ Remove, add, keep.
     * 3. 返回当前所在文件夹。/ Return the resulting folder ids.
     */
    async setArticleCollections(articleId: string, collectionIds: string[]): Promise<string[]> {
      await simulateLatency()
      failIfRequested('setArticleCollections')
      findArticle(articleId) // 步骤 1 / Step 1
      const targetIds = [...new Set(collectionIds)]
      const missing = targetIds.filter((id) => !collections.some((collection) => collection.id === id))
      if (missing.length > 0) throw validationError(`收藏文件夹不存在：${missing.join(', ')}`)
      for (let index = collectionItems.length - 1; index >= 0; index -= 1) {
        const item = collectionItems[index] // 步骤 2 / Step 2
        if (item.articleId === articleId && !targetIds.includes(item.collectionId)) collectionItems.splice(index, 1)
      }
      for (const collectionId of targetIds) {
        if (findItem(collectionId, articleId) === undefined) {
          collectionItems.push({ collectionId, articleId, addedAt: now().toISOString(), note: '' })
        }
      }
      return sortedCollections() // 步骤 3 / Step 3
        .filter((collection) => targetIds.includes(collection.id))
        .map((collection) => collection.id)
    },

    /**
     * 发起更新 / Start a refresh.
     * 步骤 / Steps
     * 1. 已有进行中的更新 → 直接返回它，避免重复。/ Return the running one to avoid duplicates.
     * 2. 新建 running 记录；读取失败标记决定结局。/ Create a running record; the failure flag decides the outcome.
     * 3. refreshDurationMs 后完成。/ Complete after refreshDurationMs.
     */
    async startRefresh(trigger: RefreshTrigger): Promise<RefreshRun> {
      await simulateLatency()
      if (activeRefreshRunId !== null) {
        const activeRun = refreshRuns.get(activeRefreshRunId) // 步骤 1 / Step 1
        if (activeRun !== undefined) return copy(activeRun)
      }
      refreshRunCounter += 1 // 步骤 2 / Step 2
      const run: RefreshRun = {
        id: `refresh-run-${refreshRunCounter}`,
        status: 'running',
        triggeredBy: trigger,
        startedAt: now().toISOString(),
        finishedAt: null,
        newArticleCount: 0,
        errorMessage: null,
      }
      const shouldFail = consumeFailure('startRefresh')
      refreshRuns.set(run.id, run)
      activeRefreshRunId = run.id
      setTimeout(() => completeRefresh(run.id, shouldFail), refreshDurationMs) // 步骤 3 / Step 3
      return copy(run)
    },

    async getRefreshStatus(runId: string): Promise<RefreshRun> {
      await simulateLatency()
      failIfRequested('getRefreshStatus')
      const run = refreshRuns.get(runId)
      if (run === undefined) throw new NotFoundError(`找不到更新记录：${runId}`)
      return copy(run)
    },

    async searchEvents(query: EventQuery) {
      await simulateLatency()
      failIfRequested('searchEvents')
      return { status: 'not_connected' as const, query: copy(query) }
    },

    /**
     * 演示对话 / Demo chat.
     * 输出 / Output: 围绕请求上下文的预设回复，明确标注为演示、未连接模型，并说明对话管理需要连接模型（3c-1）；
     *                没有引用（与后端演示回复一致）。
     *                A canned reply about the request context, clearly marked as a demo without a model;
     *                no citations and no confirmation card (same as the backend demo reply).
     */
    async sendChat(request: ChatRequest): Promise<ChatReply> {
      await simulateLatency()
      failIfRequested('sendChat')
      const intro =
        request.contextRef.kind === 'article'
          ? `我们正在讨论「${request.contextRef.label}」。`
          : `当前关联：${request.contextRef.label}。`
      return {
        content: `${intro}\n\n可以从事实依据、背景和潜在影响三个角度继续展开，并回到原始来源核对。\n\n（演示回复：尚未连接模型。）\n对话管理信息源与领域需要连接模型，现在请在左栏「信息源与领域」管理页操作。`,
        isDemo: true,
        usesDemoContent: false,
        citations: [],
        proposal: null,
      }
    },
  }
}
