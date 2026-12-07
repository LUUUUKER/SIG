/**
 * 概览 / Overview
 * 数据类型：前端与数据层之间约定的对象结构，与后端接口（backend/app/schemas）逐字段一致。时间一律用 ISO 字符串。
 * Data types shared between the UI and the data layer, field-for-field identical to the backend API
 * (backend/app/schemas). Timestamps are ISO strings.
 *
 * 包含 / Contents
 * - DomainInfo、DomainRef：领域（列表项）与文章所属领域。/ a domain and an article's domain.
 * - Source、Article、ArticleAnalysis：内容与原文链接。/ content and original links.
 * - Collection、CollectionItem：收藏文件夹与其中的文章。/ folders and saved articles.
 * - Feed：一次取回的信息流（上次更新时间、文章、头版）。/ the feed snapshot.
 * - RefreshRun：一次后台更新的状态。/ one background refresh.
 * - EventSearchResult：活动搜索结果（阶段 1 恒为"尚未接入"）。/ event search result.
 * - ContextRef、ChatMessage、ChatRequest、ChatReply：对话相关；ChatHistoryMessage、ChatCitation（3b）：
 *   随请求发送的历史消息、回复中的引用。/ chat objects; history and citations (3b).
 * - ProposedAction、RejectedAction、ChatProposal、ActionResult、ProposalState（3c-2）：sig 提出的修改（确认卡）、
 *   每一项的执行结果、确认卡的状态。/ proposed changes, per-item results and the card's state (3c-2).
 * - SourceInfo、SourceDomainTag（2e-2）：信息源总表的一行及其领域标签（Source 已用于文章的原文链接）。
 *   A row of the source registry and its domain tags (`Source` already names an article's link).
 * - 重新导出 ContentTypeCode、EventQuery、DomainDraft、DomainChanges（2e-1）、SourceKind、SourceDraft、
 *   SourceChanges（2e-2）、CollectionDraft、CollectionChanges（2f）。/ re-exports.
 */

import type { CollectionChanges, CollectionDraft } from '../lib/collectionForms'
import type { ContentTypeCode } from '../lib/contentTypes'
import type { EventQuery } from '../lib/eventFilters'
import type { DomainChanges, DomainDraft } from '../lib/manageForms'
import type { SourceChanges, SourceDraft, SourceKind } from '../lib/sourceForms'

export type {
  CollectionChanges,
  CollectionDraft,
  ContentTypeCode,
  DomainChanges,
  DomainDraft,
  EventQuery,
  SourceChanges,
  SourceDraft,
  SourceKind,
}

export interface DomainInfo {
  id: string
  /** 网址使用的稳定标识，创建后不变。/ stable URL identifier, never changes. */
  slug: string
  name: string
  mark: string
  description: string
  sortOrder: number
  archivedAt: string | null
}

export interface DomainRef {
  slug: string
  name: string
  mark: string
}

/** 信息源上的领域标签 / A domain tag on a source. */
export interface SourceDomainTag {
  id: string
  slug: string
  name: string
}

/** 信息源总表的一行（与后端 SourceOut 一致）/ A registry source, matching the backend SourceOut. */
export interface SourceInfo {
  id: string
  name: string
  /** 后端统一过格式的网址，例如 https://example.com/。/ normalized by the backend. */
  url: string
  kind: SourceKind
  enabled: boolean
  isGeneral: boolean
  notes: string
  domains: SourceDomainTag[]
  lastFetchedAt: string | null
  lastFetchStatus: 'ok' | 'failed' | null
  lastFetchError: string | null
  createdAt: string
}

export interface Source {
  url: string
  publisher: string
  title: string
  publishedAt: string | null
}

export interface Article {
  id: string
  domain: DomainRef
  contentType: ContentTypeCode
  title: string
  summary: string
  keyPoints: string[]
  publishedAt: string
  /** 本系统首次收录的时间，用于「新」标记。/ When SIG first ingested it; drives the "new" badge. */
  firstSeenAt: string
  /** 同一事件的多篇报道共享一个 ID。/ Shared by all reports of the same event. */
  eventClusterId: string
  /** 该事件最近一次重大进展的时间，用于「更新」标记。/ Latest major development; drives "update". */
  latestDevelopmentAt: string
  /** 头版排序用的重要度，越大越重要。/ Importance for headline ranking; higher is more important. */
  importanceScore: number
  readingMinutes: number
  sources: Source[]
  /** 演示内容标记；真实数据为 false。/ Demo marker; false for real data. */
  isDemo: boolean
}

export interface ArticleAnalysis {
  articleId: string
  analysis: string
  openQuestions: string
  /** 生成方式，例如 demo；阶段 3 起为模型名。/ how it was generated, e.g. demo. */
  generator: string
  isDemo: boolean
}

export interface Collection {
  id: string
  name: string
  description: string
  /** 系统文件夹即"稍后阅读"，不能改名或删除。/ the system folder is "稍后阅读". */
  isSystem: boolean
  sortOrder: number
  itemCount: number
}

export interface CollectionItem {
  article: Article
  addedAt: string
  note: string
}

export interface Feed {
  lastRunAt: string | null
  articles: Article[]
  headlines: Article[]
}

export type RefreshRunStatus = 'running' | 'succeeded' | 'failed'
export type RefreshTrigger = 'auto' | 'manual'

export interface RefreshRun {
  id: string
  status: RefreshRunStatus
  triggeredBy: RefreshTrigger
  startedAt: string
  finishedAt: string | null
  newArticleCount: number
  errorMessage: string | null
}

export interface EventSearchResult {
  status: 'not_connected'
  query: EventQuery
}

export type ContextKind = 'feed' | 'article' | 'events'

export interface ContextRef {
  kind: ContextKind
  /** 文章 ID；非文章上下文为 null。/ Article id; null for non-article contexts. */
  id: string | null
  label: string
}

export type ChatRole = 'user' | 'assistant'

/** 回复中的一条引用（3b）/ One citation in a reply (3b). */
export interface ChatCitation {
  /** 材料编号，对应正文中的 [n]。/ Material number, matching [n] in the text. */
  index: number
  articleId: string
  title: string
  /** 第一条原文链接；没有时为 null。/ First original link, or null. */
  url: string | null
}

/** 一项操作的公共字段（3c-2）/ Fields shared by every proposed action (3c-2). */
interface ActionBase<Kind extends string, TargetId, Payload> {
  kind: Kind
  /** 给用户看的中文说明，由后端生成。/ Chinese description built by the backend. */
  summary: string
  /** 要操作的领域或信息源 ID；新建时为 null。/ Target id; null when creating. */
  targetId: TargetId
  payload: Payload
  /** 不可恢复（删除信息源），界面标红。/ Cannot be undone; shown in red. */
  irreversible: boolean
}

/** sig 提出的一项修改，kind 决定 payload 的结构（3c-2）/ One proposed change; kind decides the payload (3c-2). */
export type ProposedAction =
  | ActionBase<'create_domain', null, DomainDraft>
  | ActionBase<'update_domain', string, DomainChanges>
  | ActionBase<'archive_domain', string, null>
  | ActionBase<'restore_domain', string, null>
  | ActionBase<'create_source', null, SourceDraft>
  | ActionBase<'update_source', string, SourceChanges>
  | ActionBase<'delete_source', string, null>

/** 被后端拦下、不会执行的一项（3c-2）/ A change the backend refused, never executed (3c-2). */
export interface RejectedAction {
  summary: string
  reason: string
}

/** 确认卡的内容（3c-2）/ What a confirmation card contains (3c-2). */
export interface ChatProposal {
  actions: ProposedAction[]
  rejected: RejectedAction[]
}

/** 一项操作的执行结果；失败时 message 为原因（3c-2）/ One action's outcome; message is the failure reason. */
export interface ActionResult {
  ok: boolean
  message: string | null
}

/** 确认卡的状态，随会话保存在浏览器（3c-2）/ A card's state, saved with the session (3c-2). */
export interface ProposalState {
  status: 'pending' | 'executing' | 'done' | 'cancelled'
  /** 与 actions 按位置对应；执行中只有已完成的前几项。/ Matches actions by position; partial while executing. */
  results: ActionResult[]
}

export interface ChatMessage {
  id: string
  role: ChatRole
  content: string
  contextRef: ContextRef
  createdAt: string
  isDemo: boolean
  /** 3b 起的回复才有；旧会话里的消息没有此字段。/ Present on replies since 3b; missing on older saved ones. */
  citations?: ChatCitation[]
  /** 回复所依据的材料里有演示文章（3b）。/ The reply drew on demo articles (3b). */
  usesDemoContent?: boolean
  /** 带确认卡的回复才有，两个字段同时出现（3c-2）。/ Present together, only on replies with a card (3c-2). */
  proposal?: ChatProposal
  proposalState?: ProposalState
}

/** 随请求发送的一条历史消息（3b）/ One history message sent with a request (3b). */
export interface ChatHistoryMessage {
  role: ChatRole
  content: string
}

export interface ChatRequest {
  text: string
  contextRef: ContextRef
  /** 本会话最近的消息（不含本条，最多 10 条）；省略视为空。/ Recent messages, excluding this one (≤ 10). */
  history?: ChatHistoryMessage[]
}

export interface ChatReply {
  content: string
  /** 预设的演示回复（未连接模型）。/ A preset demo reply (no model connected). */
  isDemo: boolean
  usesDemoContent: boolean
  citations: ChatCitation[]
  /** sig 提出的修改；没有时为 null（3c-2）。/ Proposed changes, or null (3c-2). */
  proposal: ChatProposal | null
}
