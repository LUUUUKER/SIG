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
 * - ContextRef、ChatMessage、ChatRequest、ChatReply：对话相关。/ chat objects.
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

export interface ChatMessage {
  id: string
  role: ChatRole
  content: string
  contextRef: ContextRef
  createdAt: string
  isDemo: boolean
}

export interface ChatRequest {
  text: string
  contextRef: ContextRef
}

export interface ChatReply {
  content: string
  isDemo: boolean
}
