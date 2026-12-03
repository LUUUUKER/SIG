/**
 * 概览 / Overview
 * 数据层接口：列出前端需要的全部数据操作，并导出当前使用的实现。页面只依赖这个接口，
 * 阶段 2 把实现从 mock 换成真实 HTTP 调用时，页面代码不用改。
 * Data-layer contract listing every data operation the UI needs, plus the implementation in use.
 * Pages depend only on this contract, so swapping mock for HTTP in phase 2 needs no page changes.
 *
 * 包含 / Contents
 * - SigApi：接口定义。/ the contract.
 * - api：当前实现（阶段 1 为 createMockApi()）。/ current implementation (mock in phase 1).
 */

import { createMockApi } from './mockApi'
import type {
  Article,
  ArticleAnalysis,
  ChatReply,
  ChatRequest,
  Collection,
  CollectionItem,
  DomainInfo,
  EventQuery,
  EventSearchResult,
  Feed,
  RefreshRun,
  RefreshTrigger,
} from './types'

export interface SigApi {
  /** 启用中的领域，按显示顺序。/ Active domains in display order. */
  getDomains(): Promise<DomainInfo[]>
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

export const api: SigApi = createMockApi()
