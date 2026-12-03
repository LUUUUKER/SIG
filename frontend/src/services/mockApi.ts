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
 *   2e-1 领域管理：activeDomains、findDomain、activeNameTaken、uniqueSlug、assertValidDraft、syncArticleDomainRefs。
 * - 领域（2e-1）：内存中可修改，模拟后端规则——启用领域不能重名（409）、slug 由名称生成且不变、新建排最后、
 *   归档后从 getDomains 与信息流中消失、恢复时名称被占用（409）、重排必须恰好是全部启用领域（422）。
 *   Domains are mutable in memory and mirror the backend rules (409 on duplicate active names, stable
 *   slugs, archive hides the domain and its articles, 409 on restore clashes, 422 on bad reorder lists).
 */

import { pickHeadlines } from '../lib/headlines'
import { isWithin24h } from '../lib/freshness'
import { normalizeDomainDraft, validateDomainDraft } from '../lib/manageForms'
import type { SigApi } from './api'
import { ApiError, NotFoundError } from './errors'
import { MOCK_DOMAINS, buildDemoAnalysis, buildMockArticles, buildRefreshBatch } from './mockData'
import type {
  Article,
  ChatReply,
  ChatRequest,
  Collection,
  CollectionItem,
  DomainChanges,
  DomainDraft,
  DomainInfo,
  EventQuery,
  Feed,
  RefreshRun,
  RefreshTrigger,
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
  const collections: Omit<Collection, 'itemCount'>[] = [
    { id: MOCK_SYSTEM_COLLECTION_ID, name: '稍后阅读', description: '', isSystem: true, sortOrder: 0 },
  ]
  const collectionItems: StoredItem[] = []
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

  /** 改名 / 改符号后同步文章里的领域引用（后端是查询时关联）/ Keep article refs in sync after edits. */
  function syncArticleDomainRefs(domain: DomainInfo): void {
    for (const article of articles) {
      if (article.domain.slug === domain.slug) article.domain = { slug: domain.slug, name: domain.name, mark: domain.mark }
    }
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
      syncArticleDomainRefs(domain)
      return copy(domain)
    },

    /** 归档领域（幂等）/ Archive a domain (idempotent). */
    async archiveDomain(domainId: string) {
      await simulateLatency()
      failIfRequested('archiveDomain')
      const domain = findDomain(domainId)
      if (domain.archivedAt === null) domain.archivedAt = now().toISOString()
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
      return collections.map((collection) => ({
        ...collection,
        itemCount: collectionItems.filter((item) => item.collectionId === collection.id).length,
      }))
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
     * 步骤 / Steps: 1. 失败标记 → 抛错且不改状态。2. 文件夹与文章必须存在。3. 已收藏则保留原加入时间，否则新增。
     */
    async saveToCollection(collectionId: string, articleId: string): Promise<CollectionItem> {
      await simulateLatency()
      failIfRequested('saveToCollection') // 步骤 1 / Step 1
      findCollection(collectionId) // 步骤 2 / Step 2
      findArticle(articleId)
      let stored = collectionItems.find((item) => item.collectionId === collectionId && item.articleId === articleId)
      if (stored === undefined) {
        stored = { collectionId, articleId, addedAt: now().toISOString(), note: '' } // 步骤 3 / Step 3
        collectionItems.push(stored)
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
     * 输出 / Output: 围绕请求上下文的预设回复，明确标注为演示、未连接模型。
     *                A canned reply about the request context, clearly marked as a demo without a model.
     */
    async sendChat(request: ChatRequest): Promise<ChatReply> {
      await simulateLatency()
      failIfRequested('sendChat')
      const intro =
        request.contextRef.kind === 'article'
          ? `我们正在讨论「${request.contextRef.label}」。`
          : `当前关联：${request.contextRef.label}。`
      return {
        content: `${intro}\n\n可以从事实依据、背景和潜在影响三个角度继续展开，并回到原始来源核对。\n\n（演示回复：尚未连接模型。）`,
        isDemo: true,
      }
    },
  }
}
