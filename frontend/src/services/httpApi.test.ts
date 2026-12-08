/**
 * 概览 / Overview
 * HTTP 实现的契约测试 HA1–HA3（2d-2）：用假的 fetch 记录请求、返回预设响应，不启动后端也能验证
 * "发出的请求格式"与"对各种响应的处理"。
 * Contract tests HA1–HA3: a fake fetch records requests and returns canned responses, checking the
 * request shapes and the response handling without a backend.
 *
 * 包含 / Contents
 * - jsonResponse(body, status)、fakeFetch(respond)：构造响应与假 fetch。/ build responses and a fake fetch.
 * - HA1：全部 28 个方法（含 2e-1 领域管理 6 个、2e-2 信息源 4 个、2f 收藏夹 6 个）的请求方法、网址、请求体（含 id 编码）；
 *   saveToCollection 不带备注时无请求体，带备注时为 {note}；文章所在文件夹的两个方法返回 collectionIds 数组；
 *   sendChat 的请求体带 history（3b）。/ sendChat sends its history (3b).
 * - HA2：成功响应——JSON 原样返回、204 → undefined、202 与 200 都算成功；文章所在文件夹取出 collectionIds（2f）。/ success handling.
 * - HA5（4a）：聊天与深度分析最多等 75 秒，其他请求 20 秒。/ model-backed requests wait 75 s, others 20 s.
 * - HA3：失败响应——404 / 409 / 500 / 非 JSON / 网络失败 / 超时 / 无法解析的成功响应。/ failure handling.
 */
import { describe, expect, it, vi } from 'vitest'
import type { SigApi } from './api'
import { ApiError, NotFoundError } from './errors'
import {
  createHttpApi,
  INVALID_RESPONSE_MESSAGE,
  NETWORK_ERROR_MESSAGE,
  TIMEOUT_ERROR_MESSAGE,
} from './httpApi'
import type { ChatRequest, EventQuery, SourceDraft } from './types'

/** JSON 响应 / A JSON response. */
function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

/** 假 fetch：每次调用都交给 respond 生成响应 / A fake fetch delegating to respond. */
function fakeFetch(respond: (url: string, init: RequestInit) => Response | Promise<Response> = () => jsonResponse({})) {
  return vi.fn<typeof fetch>(async (input, init) => respond(String(input), init ?? {}))
}

const SPECIAL_ID = 'a/b?c#d' // 含路径分隔符等字符 / contains URL-structural characters
const ENCODED_ID = 'a%2Fb%3Fc%23d'
const EVENT_QUERY: EventQuery = {
  location: '洛杉矶',
  radiusMiles: 60,
  startDate: '2026-12-02',
  endDate: '2027-01-02',
  maxBudgetPerPerson: null,
}
const SOURCE_DRAFT: SourceDraft = {
  name: 'Example',
  url: 'https://example.com/feed.xml',
  kind: 'rss',
  isGeneral: true,
  domainIds: [],
  enabled: true,
  notes: '',
}
const CHAT_REQUEST: ChatRequest = {
  text: '背景是什么？',
  contextRef: { kind: 'feed', id: null, label: '为你精选 · 新闻' },
  history: [
    { role: 'user', content: '你好' },
    { role: 'assistant', content: '你好！' },
  ],
}

interface RequestCase {
  name: string
  call: (api: SigApi) => Promise<unknown>
  method: string
  path: string
  body?: unknown
}

const REQUEST_CASES: RequestCase[] = [
  { name: 'getDomains', call: (api) => api.getDomains(), method: 'GET', path: '/api/domains' },
  { name: 'getFeed', call: (api) => api.getFeed(), method: 'GET', path: '/api/feed' },
  {
    name: 'listAllDomains',
    call: (api) => api.listAllDomains(),
    method: 'GET',
    path: '/api/domains?includeArchived=true',
  },
  {
    name: 'createDomain',
    call: (api) => api.createDomain({ name: '游戏', mark: '◇', description: '' }),
    method: 'POST',
    path: '/api/domains',
    body: { name: '游戏', mark: '◇', description: '' },
  },
  {
    name: 'updateDomain',
    call: (api) => api.updateDomain(SPECIAL_ID, { description: '新说明' }),
    method: 'PATCH',
    path: `/api/domains/${ENCODED_ID}`,
    body: { description: '新说明' },
  },
  { name: 'archiveDomain', call: (api) => api.archiveDomain(SPECIAL_ID), method: 'DELETE', path: `/api/domains/${ENCODED_ID}` },
  {
    name: 'restoreDomain',
    call: (api) => api.restoreDomain(SPECIAL_ID),
    method: 'POST',
    path: `/api/domains/${ENCODED_ID}/restore`,
  },
  {
    name: 'reorderDomains',
    call: (api) => api.reorderDomains(['d2', 'd1']),
    method: 'PUT',
    path: '/api/domains/order',
    body: { ids: ['d2', 'd1'] },
  },
  { name: 'getArticle', call: (api) => api.getArticle(SPECIAL_ID), method: 'GET', path: `/api/articles/${ENCODED_ID}` },
  {
    name: 'getArticleAnalysis',
    call: (api) => api.getArticleAnalysis(SPECIAL_ID),
    method: 'GET',
    path: `/api/articles/${ENCODED_ID}/analysis`,
  },
  { name: 'listSources', call: (api) => api.listSources(), method: 'GET', path: '/api/sources' },
  {
    name: 'createSource',
    call: (api) => api.createSource(SOURCE_DRAFT),
    method: 'POST',
    path: '/api/sources',
    body: SOURCE_DRAFT,
  },
  {
    name: 'updateSource',
    call: (api) => api.updateSource(SPECIAL_ID, { enabled: false }),
    method: 'PATCH',
    path: `/api/sources/${ENCODED_ID}`,
    body: { enabled: false },
  },
  { name: 'deleteSource', call: (api) => api.deleteSource(SPECIAL_ID), method: 'DELETE', path: `/api/sources/${ENCODED_ID}` },
  { name: 'listCollections', call: (api) => api.listCollections(), method: 'GET', path: '/api/collections' },
  {
    name: 'listCollectionItems',
    call: (api) => api.listCollectionItems('folder-1'),
    method: 'GET',
    path: '/api/collections/folder-1/items',
  },
  {
    name: 'saveToCollection',
    call: (api) => api.saveToCollection('folder-1', SPECIAL_ID),
    method: 'PUT',
    path: `/api/collections/folder-1/items/${ENCODED_ID}`,
  },
  {
    name: 'saveToCollection with a note',
    call: (api) => api.saveToCollection('folder-1', SPECIAL_ID, '备注'),
    method: 'PUT',
    path: `/api/collections/folder-1/items/${ENCODED_ID}`,
    body: { note: '备注' },
  },
  {
    name: 'createCollection',
    call: (api) => api.createCollection({ name: '研究', description: '' }),
    method: 'POST',
    path: '/api/collections',
    body: { name: '研究', description: '' },
  },
  {
    name: 'updateCollection',
    call: (api) => api.updateCollection(SPECIAL_ID, { name: '研究资料' }),
    method: 'PATCH',
    path: `/api/collections/${ENCODED_ID}`,
    body: { name: '研究资料' },
  },
  {
    name: 'deleteCollection',
    call: (api) => api.deleteCollection(SPECIAL_ID),
    method: 'DELETE',
    path: `/api/collections/${ENCODED_ID}`,
  },
  {
    name: 'updateCollectionNote',
    call: (api) => api.updateCollectionNote('folder-1', SPECIAL_ID, '备注'),
    method: 'PATCH',
    path: `/api/collections/folder-1/items/${ENCODED_ID}`,
    body: { note: '备注' },
  },
  {
    name: 'getArticleCollections',
    call: (api) => api.getArticleCollections(SPECIAL_ID),
    method: 'GET',
    path: `/api/articles/${ENCODED_ID}/collections`,
  },
  {
    name: 'setArticleCollections',
    call: (api) => api.setArticleCollections(SPECIAL_ID, ['folder-1', 'folder-2']),
    method: 'PUT',
    path: `/api/articles/${ENCODED_ID}/collections`,
    body: { collectionIds: ['folder-1', 'folder-2'] },
  },
  {
    name: 'removeFromCollection',
    call: (api) => api.removeFromCollection('folder-1', SPECIAL_ID),
    method: 'DELETE',
    path: `/api/collections/folder-1/items/${ENCODED_ID}`,
  },
  {
    name: 'startRefresh',
    call: (api) => api.startRefresh('auto'),
    method: 'POST',
    path: '/api/refresh-runs',
    body: { trigger: 'auto' },
  },
  { name: 'getRefreshStatus', call: (api) => api.getRefreshStatus('run-1'), method: 'GET', path: '/api/refresh-runs/run-1' },
  {
    name: 'searchEvents',
    call: (api) => api.searchEvents(EVENT_QUERY),
    method: 'POST',
    path: '/api/events/search',
    body: EVENT_QUERY,
  },
  { name: 'sendChat', call: (api) => api.sendChat(CHAT_REQUEST), method: 'POST', path: '/api/chat', body: CHAT_REQUEST },
]

describe('httpApi requests', () => {
  it.each(REQUEST_CASES)('HA1: $name sends $method $path', async ({ call, method, path, body }) => {
    const fetchImpl = fakeFetch()
    await call(createHttpApi({ fetchImpl }))

    expect(fetchImpl).toHaveBeenCalledTimes(1)
    const [url, init] = fetchImpl.mock.calls[0]
    expect(url).toBe(path)
    expect(init?.method).toBe(method)
    if (body === undefined) {
      expect(init?.body).toBeUndefined()
    } else {
      expect(JSON.parse(String(init?.body))).toEqual(body)
      expect(init?.headers).toMatchObject({ 'Content-Type': 'application/json' })
    }
  })

  it('HA1: prefixes every URL with baseUrl', async () => {
    const fetchImpl = fakeFetch()
    await createHttpApi({ baseUrl: 'http://127.0.0.1:8002', fetchImpl }).getFeed()

    expect(fetchImpl.mock.calls[0][0]).toBe('http://127.0.0.1:8002/api/feed')
  })
})

describe('httpApi success handling', () => {
  it('HA2: returns JSON as-is, 204 as undefined, 202 or 200 for refresh runs, and unwraps collectionIds', async () => {
    const domains = [{ id: 'd1', slug: 'ai', name: 'AI', mark: '✳', description: '', sortOrder: 10, archivedAt: null }]
    expect(await createHttpApi({ fetchImpl: fakeFetch(() => jsonResponse(domains)) }).getDomains()).toEqual(domains)

    const noContent = fakeFetch(() => new Response(null, { status: 204 }))
    expect(await createHttpApi({ fetchImpl: noContent }).removeFromCollection('f', 'a')).toBeUndefined()

    const run = { id: 'run-1', status: 'running', triggeredBy: 'manual' }
    for (const status of [202, 200]) {
      const api = createHttpApi({ fetchImpl: fakeFetch(() => jsonResponse(run, status)) })
      expect(await api.startRefresh('manual')).toEqual(run)
    }

    const membership = fakeFetch(() => jsonResponse({ collectionIds: ['folder-1'] }))
    expect(await createHttpApi({ fetchImpl: membership }).getArticleCollections('a')).toEqual(['folder-1'])
    expect(await createHttpApi({ fetchImpl: membership }).setArticleCollections('a', ['folder-1'])).toEqual(['folder-1'])
  })
})

describe('httpApi failure handling', () => {
  it('HA3: 404 becomes NotFoundError with the backend message, status and code', async () => {
    const fetchImpl = fakeFetch(() => jsonResponse({ error: { code: 'not_found', message: '文章不存在' } }, 404))
    const error = await createHttpApi({ fetchImpl }).getArticle('missing').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(NotFoundError)
    expect(error).toMatchObject({ message: '文章不存在', status: 404, code: 'not_found' })
  })

  it('HA3: other statuses become ApiError (not NotFoundError) with status and code', async () => {
    const fetchImpl = fakeFetch(() => jsonResponse({ error: { code: 'conflict', message: '名称已存在' } }, 409))
    const error = await createHttpApi({ fetchImpl }).listCollections().catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).not.toBeInstanceOf(NotFoundError)
    expect(error).toMatchObject({ message: '名称已存在', status: 409, code: 'conflict' })
  })

  it('HA3: a non-JSON error body falls back to a generic message', async () => {
    const fetchImpl = fakeFetch(() => new Response('Internal Server Error', { status: 500 }))
    const error = await createHttpApi({ fetchImpl }).getFeed().catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ message: '请求失败（500）', status: 500, code: undefined })
  })

  it('HA3: a network failure becomes "cannot reach the server"', async () => {
    const fetchImpl = vi.fn<typeof fetch>(async () => {
      throw new TypeError('Failed to fetch')
    })
    await expect(createHttpApi({ fetchImpl }).getFeed()).rejects.toThrow(NETWORK_ERROR_MESSAGE)
  })

  it('HA3: a request that outlasts timeoutMs is aborted and reported as a timeout', async () => {
    const fetchImpl = vi.fn<typeof fetch>(
      (_input, init) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
        }),
    )
    const error = await createHttpApi({ fetchImpl, timeoutMs: 20 }).getFeed().catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).message).toBe(TIMEOUT_ERROR_MESSAGE)
  })

  it('HA5: chat and analysis wait 75 seconds for the model, other requests 20', async () => {
    vi.useFakeTimers()
    try {
      const fetchImpl = vi.fn<typeof fetch>(
        (_input, init) =>
          new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
          }),
      )
      const api = createHttpApi({ fetchImpl })
      const timedOut: string[] = []
      const track = (name: string, pending: Promise<unknown>) =>
        pending.catch((error: Error) => {
          if (error.message === TIMEOUT_ERROR_MESSAGE) timedOut.push(name)
        })
      void track('feed', api.getFeed())
      void track('chat', api.sendChat(CHAT_REQUEST))
      void track('analysis', api.getArticleAnalysis('article-1'))

      await vi.advanceTimersByTimeAsync(19_999)
      expect(timedOut).toEqual([])
      await vi.advanceTimersByTimeAsync(1)
      expect(timedOut).toEqual(['feed'])
      await vi.advanceTimersByTimeAsync(54_999)
      expect(timedOut).toEqual(['feed'])
      await vi.advanceTimersByTimeAsync(1)
      expect(timedOut).toEqual(['feed', 'chat', 'analysis'])
    } finally {
      vi.useRealTimers()
    }
  })

  it('HA3: a 2xx response that is not JSON is reported as unrecognised data', async () => {
    const fetchImpl = fakeFetch(() => new Response('<html>', { status: 200 }))
    await expect(createHttpApi({ fetchImpl }).getFeed()).rejects.toThrow(INVALID_RESPONSE_MESSAGE)
  })
})
