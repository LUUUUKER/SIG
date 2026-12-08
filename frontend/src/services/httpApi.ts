/**
 * 概览 / Overview
 * 真实后端的 SigApi 实现（2d-2）：把每个数据操作翻译成对 FastAPI 的 HTTP 请求，并把后端的统一错误体
 * {"error": {code, message}} 翻译成 NotFoundError / ApiError。网址用相对路径 /api/...，开发时由 Vite 代理转给后端。
 * SigApi backed by the real API: each operation becomes an HTTP request to FastAPI, and the unified error
 * body {"error": {code, message}} becomes NotFoundError / ApiError. Relative /api/... URLs go through the
 * Vite proxy during development.
 *
 * 包含 / Contents
 * - HttpApiOptions：baseUrl（默认 ''）、fetchImpl（默认全局 fetch，测试可替换）、timeoutMs（默认 20 秒）、
 *   modelTimeoutMs（4a：等待模型的请求——聊天与深度分析，默认 75 秒）。/ model-backed requests wait longer (4a).
 * - createHttpApi(options)：返回 SigApi。/ returns a SigApi.
 *   2e-1 新增领域管理：GET /api/domains?includeArchived=true、POST /api/domains、PATCH / DELETE /api/domains/:id、
 *   POST /api/domains/:id/restore、PUT /api/domains/order {ids}。
 *   2e-2 新增信息源：GET / POST /api/sources、PATCH / DELETE /api/sources/:id。
 *   2f 新增收藏夹：POST /api/collections、PATCH / DELETE /api/collections/:id、
 *   PATCH /api/collections/:id/items/:articleId {note}、GET / PUT /api/articles/:id/collections {collectionIds}；
 *   PUT .../items/:articleId 在给了备注时带 {note}。
 * - 内部 / Internal
 *   - segment(id)：路径片段编码。/ encode a path segment.
 *   - toApiError(response)：失败响应 → NotFoundError / ApiError。/ failed response → error.
 *   - request(method, path, body?, maxWaitMs?)：发请求、超时、错误翻译、解析 JSON（204 返回 undefined）。
 */
import type { SigApi } from './api'
import { ApiError, NotFoundError } from './errors'
import type {
  Article,
  ArticleAnalysis,
  ChatReply,
  Collection,
  CollectionItem,
  DomainInfo,
  EventSearchResult,
  Feed,
  RefreshRun,
  SourceInfo,
} from './types'

export const DEFAULT_TIMEOUT_MS = 20_000
/** 长于后端等模型的最坏情况（30 秒 × 2 次）。/ Longer than the backend's worst case (2 × 30 s). */
export const MODEL_TIMEOUT_MS = 75_000
export const NETWORK_ERROR_MESSAGE = '无法连接服务器，请确认后端已启动'
export const TIMEOUT_ERROR_MESSAGE = '请求超时，请重试'
export const INVALID_RESPONSE_MESSAGE = '服务器返回了无法识别的数据'

/** 后端 /api/articles/:id/collections 的返回体 / Response body of the article-collections endpoint. */
interface ArticleCollections {
  collectionIds: string[]
}

export interface HttpApiOptions {
  /** 网址前缀，默认 ''（同源，走 Vite 代理）。/ URL prefix, '' by default (same origin via the proxy). */
  baseUrl?: string
  /** fetch 实现，测试注入假的 fetch。/ fetch implementation; tests inject a fake. */
  fetchImpl?: typeof fetch
  /** 单次请求最长等待毫秒数。/ Max milliseconds per request. */
  timeoutMs?: number
  /** 等待模型的请求（聊天、深度分析）最长等待毫秒数。/ Max milliseconds for model-backed requests. */
  modelTimeoutMs?: number
}

type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'

/** 路径片段编码，防止 id 中的 / ? # 等改变网址结构 / Encode a path segment. */
function segment(id: string): string {
  return encodeURIComponent(id)
}

/**
 * 失败响应转错误 / Turn a failed response into an error.
 * 输入 / Input: response —— 状态码不是 2xx 的响应。/ a non-2xx response.
 * 输出 / Output: 404 → NotFoundError，其余 → ApiError；都带 status 与后端 code。
 * 步骤 / Steps
 * 1. 尝试按统一错误体解析出 code 与 message；不是 JSON 或结构不对就用"请求失败（状态码）"。
 *    Read code / message from the unified body; fall back to a generic message.
 * 2. 按状态码选择错误类型。/ Pick the error class by status.
 */
async function toApiError(response: Response): Promise<ApiError> {
  let message = `请求失败（${response.status}）`
  let code: string | undefined
  try {
    const body: unknown = await response.json() // 步骤 1 / Step 1
    const error = (body as { error?: { code?: unknown; message?: unknown } } | null)?.error
    if (typeof error?.message === 'string' && error.message !== '') message = error.message
    if (typeof error?.code === 'string') code = error.code
  } catch {
    // 错误体不是 JSON：保留通用说明 / Not JSON: keep the generic message.
  }
  const details = { status: response.status, code }
  return response.status === 404 ? new NotFoundError(message, details) : new ApiError(message, details) // 步骤 2
}

/**
 * 创建 HTTP 实现 / Create the HTTP implementation.
 * 输入 / Input: options（见 HttpApiOptions）。
 * 输出 / Output: SigApi，每个方法对应一个后端接口（见下方对照）。/ one backend endpoint per method.
 */
export function createHttpApi(options: HttpApiOptions = {}): SigApi {
  const baseUrl = options.baseUrl ?? ''
  const fetchImpl = options.fetchImpl ?? ((input, init) => fetch(input, init))
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS
  const modelTimeoutMs = options.modelTimeoutMs ?? MODEL_TIMEOUT_MS

  /**
   * 发请求 / Send a request.
   * 输入 / Input: method、path（以 /api 开头）、body（可选，按 JSON 发送）、maxWaitMs（默认 timeoutMs）。
   * 输出 / Output: 解析后的 JSON；204 时为 undefined。
   * 步骤 / Steps
   * 1. 拼网址，启动超时计时器（到时中止请求）。/ Build the URL and arm the timeout.
   * 2. 调用 fetch；被中止 → "请求超时"，其他异常 → "无法连接服务器"。/ Map abort and network failures.
   * 3. 非 2xx → toApiError。/ Non-2xx → toApiError.
   * 4. 204 → undefined；否则解析 JSON，解析失败 → "无法识别的数据"。/ Parse the body.
   * 5. 无论成败都清除计时器。/ Always clear the timer.
   */
  async function request<T>(
    method: HttpMethod,
    path: string,
    body?: unknown,
    maxWaitMs: number = timeoutMs,
  ): Promise<T> {
    const controller = new AbortController() // 步骤 1 / Step 1
    const timer = setTimeout(() => controller.abort(), maxWaitMs)
    const init: RequestInit = { method, signal: controller.signal, headers: { Accept: 'application/json' } }
    if (body !== undefined) {
      init.headers = { Accept: 'application/json', 'Content-Type': 'application/json' }
      init.body = JSON.stringify(body)
    }
    try {
      let response: Response
      try {
        response = await fetchImpl(`${baseUrl}${path}`, init) // 步骤 2 / Step 2
      } catch {
        throw new ApiError(controller.signal.aborted ? TIMEOUT_ERROR_MESSAGE : NETWORK_ERROR_MESSAGE)
      }
      if (!response.ok) throw await toApiError(response) // 步骤 3 / Step 3
      if (response.status === 204) return undefined as T // 步骤 4 / Step 4
      try {
        return (await response.json()) as T
      } catch {
        throw new ApiError(controller.signal.aborted ? TIMEOUT_ERROR_MESSAGE : INVALID_RESPONSE_MESSAGE, {
          status: response.status,
        })
      }
    } finally {
      clearTimeout(timer) // 步骤 5 / Step 5
    }
  }

  return {
    getDomains: () => request<DomainInfo[]>('GET', '/api/domains'),
    listAllDomains: () => request<DomainInfo[]>('GET', '/api/domains?includeArchived=true'),
    createDomain: (draft) => request<DomainInfo>('POST', '/api/domains', draft),
    updateDomain: (domainId, changes) => request<DomainInfo>('PATCH', `/api/domains/${segment(domainId)}`, changes),
    archiveDomain: (domainId) => request<void>('DELETE', `/api/domains/${segment(domainId)}`),
    restoreDomain: (domainId) => request<DomainInfo>('POST', `/api/domains/${segment(domainId)}/restore`),
    reorderDomains: (orderedIds) => request<DomainInfo[]>('PUT', '/api/domains/order', { ids: orderedIds }),
    listSources: () => request<SourceInfo[]>('GET', '/api/sources'),
    createSource: (draft) => request<SourceInfo>('POST', '/api/sources', draft),
    updateSource: (sourceId, changes) => request<SourceInfo>('PATCH', `/api/sources/${segment(sourceId)}`, changes),
    deleteSource: (sourceId) => request<void>('DELETE', `/api/sources/${segment(sourceId)}`),
    getFeed: () => request<Feed>('GET', '/api/feed'),
    getArticle: (articleId) => request<Article>('GET', `/api/articles/${segment(articleId)}`),
    getArticleAnalysis: (articleId) =>
      request<ArticleAnalysis>('GET', `/api/articles/${segment(articleId)}/analysis`, undefined, modelTimeoutMs),
    listCollections: () => request<Collection[]>('GET', '/api/collections'),
    listCollectionItems: (collectionId) =>
      request<CollectionItem[]>('GET', `/api/collections/${segment(collectionId)}/items`),
    saveToCollection: (collectionId, articleId, note) =>
      request<CollectionItem>(
        'PUT',
        `/api/collections/${segment(collectionId)}/items/${segment(articleId)}`,
        note === undefined ? undefined : { note },
      ),
    removeFromCollection: (collectionId, articleId) =>
      request<void>('DELETE', `/api/collections/${segment(collectionId)}/items/${segment(articleId)}`),
    createCollection: (draft) => request<Collection>('POST', '/api/collections', draft),
    updateCollection: (collectionId, changes) =>
      request<Collection>('PATCH', `/api/collections/${segment(collectionId)}`, changes),
    deleteCollection: (collectionId) => request<void>('DELETE', `/api/collections/${segment(collectionId)}`),
    updateCollectionNote: (collectionId, articleId, note) =>
      request<CollectionItem>('PATCH', `/api/collections/${segment(collectionId)}/items/${segment(articleId)}`, {
        note,
      }),
    getArticleCollections: async (articleId) =>
      (await request<ArticleCollections>('GET', `/api/articles/${segment(articleId)}/collections`)).collectionIds,
    setArticleCollections: async (articleId, collectionIds) =>
      (await request<ArticleCollections>('PUT', `/api/articles/${segment(articleId)}/collections`, { collectionIds }))
        .collectionIds,
    startRefresh: (trigger) => request<RefreshRun>('POST', '/api/refresh-runs', { trigger }),
    getRefreshStatus: (runId) => request<RefreshRun>('GET', `/api/refresh-runs/${segment(runId)}`),
    searchEvents: (query) => request<EventSearchResult>('POST', '/api/events/search', query),
    sendChat: (chatRequest) => request<ChatReply>('POST', '/api/chat', chatRequest, modelTimeoutMs),
  }
}
