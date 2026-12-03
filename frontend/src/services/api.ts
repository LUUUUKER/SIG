/**
 * 概览 / Overview
 * 数据层接口：列出前端需要的全部数据操作，并按环境变量 VITE_SIG_API 选择实现。页面只依赖这个接口，
 * 在演示数据与真实后端之间切换时页面代码不用改。
 * Data-layer contract listing every data operation the UI needs, and the implementation chosen by
 * VITE_SIG_API. Pages depend only on this contract, so switching between mock and HTTP needs no page changes.
 *
 * 包含 / Contents
 * - SigApi：接口定义。/ the contract.
 * - ApiMode、selectApi(mode)：'http' → createHttpApi()；其他或未设置 → createMockApi()（最安全的默认）。
 *   'http' selects the real backend; anything else (or unset) selects the mock.
 * - api：当前实现 = selectApi(import.meta.env.VITE_SIG_API)。pnpm dev 由 .env.development 设为 http；
 *   Vitest 不读该文件，因此测试默认用 mock。
 *   The implementation in use; `pnpm dev` gets http from .env.development, Vitest stays on mock.
 */

import { createHttpApi } from './httpApi'
import { createMockApi } from './mockApi'
import type {
  Article,
  ArticleAnalysis,
  ChatReply,
  ChatRequest,
  Collection,
  CollectionItem,
  DomainChanges,
  DomainDraft,
  DomainInfo,
  EventQuery,
  EventSearchResult,
  Feed,
  RefreshRun,
  RefreshTrigger,
  SourceChanges,
  SourceDraft,
  SourceInfo,
} from './types'

export interface SigApi {
  /** 启用中的领域，按显示顺序。/ Active domains in display order. */
  getDomains(): Promise<DomainInfo[]>
  /** 全部领域：启用的按顺序在前，已归档的在后（管理页用）。/ All domains, archived last (management). */
  listAllDomains(): Promise<DomainInfo[]>
  /** 新建领域（slug 由服务端生成，排在最后）；启用领域重名 → 409。/ Create; duplicate active name → 409. */
  createDomain(draft: DomainDraft): Promise<DomainInfo>
  /** 修改领域（只改传入字段，slug 不变）。/ Partial update; the slug never changes. */
  updateDomain(domainId: string, changes: DomainChanges): Promise<DomainInfo>
  /** 归档（删除）领域：隐藏领域及其文章，解除信息源上的该标签（幂等）。/ Archive (idempotent). */
  archiveDomain(domainId: string): Promise<void>
  /** 恢复已归档领域（标签不自动恢复）；名称已被占用 → 409。/ Restore; name taken → 409. */
  restoreDomain(domainId: string): Promise<DomainInfo>
  /** 重排启用领域：ids 必须恰好是全部启用领域。/ Reorder; ids must be exactly the active domains. */
  reorderDomains(orderedIds: string[]): Promise<DomainInfo[]>
  /** 全部信息源，按名称排序（2e-2）。/ All sources, by name. */
  listSources(): Promise<SourceInfo[]>
  /** 新建信息源；网址重复 → 409；无标签或标签不是启用领域 → 422。/ Create; 409 duplicate URL, 422 bad tags. */
  createSource(draft: SourceDraft): Promise<SourceInfo>
  /** 修改信息源（只改传入字段；传了 domainIds 就整体替换标签）。/ Partial update; domainIds replaces tags. */
  updateSource(sourceId: string, changes: SourceChanges): Promise<SourceInfo>
  /** 删除信息源（已有文章的原文链接保留）；不存在 → 404。/ Delete; existing article links stay. */
  deleteSource(sourceId: string): Promise<void>
  /** 当前信息流：新闻与名人动态限 24h，精选文章不限；附头版。/ Current feed with headlines. */
  getFeed(): Promise<Feed>
  /** 单篇文章（含已超出 24h 的收藏）；不存在抛 NotFoundError。/ One article; NotFoundError if missing. */
  getArticle(articleId: string): Promise<Article>
  /** 深度分析，打开详情时才请求；不存在抛 NotFoundError。/ Lazy deep analysis. */
  getArticleAnalysis(articleId: string): Promise<ArticleAnalysis>
  /** 收藏文件夹（系统文件夹"稍后阅读"在前）。/ Folders, the system folder first. */
  listCollections(): Promise<Collection[]>
  /** 文件夹里的文章，最近加入在前；不存在抛 NotFoundError。/ Items in a folder, newest first. */
  listCollectionItems(collectionId: string): Promise<CollectionItem[]>
  /** 收藏到文件夹（幂等）。/ Save an article into a folder (idempotent). */
  saveToCollection(collectionId: string, articleId: string): Promise<CollectionItem>
  /** 从文件夹取消收藏（幂等）。/ Remove an article from a folder (idempotent). */
  removeFromCollection(collectionId: string, articleId: string): Promise<void>
  /** 发起后台更新；已有进行中的更新则返回它。/ Start a refresh, or return the one in progress. */
  startRefresh(trigger: RefreshTrigger): Promise<RefreshRun>
  /** 查询更新状态。/ Poll a refresh. */
  getRefreshStatus(runId: string): Promise<RefreshRun>
  /** 搜索活动（尚未接入真实来源时返回 not_connected）。/ Search events. */
  searchEvents(query: EventQuery): Promise<EventSearchResult>
  /** 发送聊天消息并取得回复。/ Send a chat message and get the reply. */
  sendChat(request: ChatRequest): Promise<ChatReply>
}

export type ApiMode = 'http' | 'mock'

/**
 * 选择实现 / Pick the implementation.
 * 输入 / Input: mode —— 通常是 import.meta.env.VITE_SIG_API。/ usually VITE_SIG_API.
 * 输出 / Output: 'http' → 真实后端；其他值或未设置 → 演示数据。/ http → backend; otherwise mock.
 */
export function selectApi(mode: string | undefined): SigApi {
  return mode === 'http' ? createHttpApi() : createMockApi()
}

export const api: SigApi = selectApi(import.meta.env.VITE_SIG_API)
