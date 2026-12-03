/**
 * 概览 / Overview
 * 演示 API 测试 S1–S6、S20–S21：信息流过滤、系统文件夹收藏、模拟更新、活动搜索、演示对话、找不到的对象；
 * 领域管理（新建、修改、重排、归档、恢复，2e-1）。
 * Tests S1–S6 for the mock API: feed filtering, saving to the system folder, simulated refresh, events,
 * chat, not-found.
 */
import { afterEach, describe, expect, it, vi } from 'vitest'
import { isWithin24h } from '../lib/freshness'
import { pickHeadlines } from '../lib/headlines'
import { ApiError, NotFoundError } from './errors'
import { createMockApi, MOCK_SYSTEM_COLLECTION_ID } from './mockApi'
import { MOCK_DOMAINS } from './mockData'
import type { ContextRef } from './types'

const NOW = new Date('2026-09-29T19:00:00Z')
const REFRESH_DURATION_MS = 2_000

/** 固定时钟、无延迟的实例 / Instance with a fixed clock and no latency. */
function makeApi() {
  return createMockApi({ now: () => NOW, latencyMs: 0, refreshDurationMs: REFRESH_DURATION_MS })
}

const ARTICLE_CONTEXT: ContextRef = {
  kind: 'article',
  id: 'news-ai-agents',
  label: '当 AI 开始替你行动，谁来决定它的边界？',
}

afterEach(() => {
  vi.useRealTimers()
})

describe('mockApi.getFeed', () => {
  it('S1: keeps news and people updates inside 24h, marks everything demo, derives headlines', async () => {
    const feed = await makeApi().getFeed()

    const timeBound = feed.articles.filter((item) => item.contentType !== 'curated')
    expect(timeBound.length).toBeGreaterThan(0)
    expect(timeBound.every((item) => isWithin24h(new Date(item.publishedAt), NOW))).toBe(true)
    expect(feed.articles.some((item) => item.id === 'news-github-stale')).toBe(false)
    expect(feed.articles.some((item) => item.contentType === 'curated')).toBe(true)
    expect(feed.articles.every((item) => item.isDemo)).toBe(true)
    expect(feed.headlines.map((item) => item.id)).toEqual(
      pickHeadlines(
        feed.articles,
        NOW,
        MOCK_DOMAINS.map((domain) => domain.slug),
      ).map((item) => item.id),
    )
  })
})

describe('mockApi collections', () => {
  it('S2: saves into the system folder idempotently, counts items, fails on request, and unsaves', async () => {
    const api = makeApi()
    const folderId = MOCK_SYSTEM_COLLECTION_ID
    const itemIds = async () => (await api.listCollectionItems(folderId)).map((item) => item.article.id)

    const [systemFolder] = await api.listCollections()
    expect(systemFolder).toMatchObject({ id: folderId, name: '稍后阅读', isSystem: true, itemCount: 0 })

    const first = await api.saveToCollection(folderId, 'news-ai-agents')
    const again = await api.saveToCollection(folderId, 'news-ai-agents') // 幂等 / idempotent
    expect(again.addedAt).toBe(first.addedAt)
    expect(await itemIds()).toEqual(['news-ai-agents'])
    expect((await api.listCollections())[0].itemCount).toBe(1)

    api.configureMock({ failNext: 'saveToCollection' })
    await expect(api.saveToCollection(folderId, 'news-sports-nba')).rejects.toBeInstanceOf(ApiError)
    expect(await itemIds()).toEqual(['news-ai-agents'])

    await api.removeFromCollection(folderId, 'news-ai-agents')
    await api.removeFromCollection(folderId, 'news-ai-agents') // 幂等 / idempotent
    expect(await itemIds()).toEqual([])
    await expect(api.listCollectionItems('missing-folder')).rejects.toBeInstanceOf(NotFoundError)
  })
})

describe('mockApi refresh', () => {
  it('S3a: runs, then succeeds with new items and an updated lastRunAt', async () => {
    vi.useFakeTimers()
    const api = makeApi()
    const before = await api.getFeed()

    const run = await api.startRefresh('manual')
    expect(run.status).toBe('running')
    expect(run.triggeredBy).toBe('manual')
    expect((await api.startRefresh('auto')).id).toBe(run.id) // 进行中不重复发起 / no duplicate while running

    vi.advanceTimersByTime(REFRESH_DURATION_MS)
    const finished = await api.getRefreshStatus(run.id)
    expect(finished.status).toBe('succeeded')
    expect(finished.newArticleCount).toBe(3)

    const after = await api.getFeed()
    expect(after.lastRunAt).toBe(NOW.toISOString())
    expect(after.lastRunAt).not.toBe(before.lastRunAt)
    expect(after.articles).toHaveLength(before.articles.length + 3)
  })

  it('S3b: a simulated failure ends the run as failed with a reason and keeps lastRunAt', async () => {
    vi.useFakeTimers()
    const api = makeApi()
    const before = await api.getFeed()

    api.configureMock({ failNext: 'startRefresh' })
    const run = await api.startRefresh('auto')
    vi.advanceTimersByTime(REFRESH_DURATION_MS)

    const finished = await api.getRefreshStatus(run.id)
    expect(finished.status).toBe('failed')
    expect(finished.errorMessage).toBeTruthy()
    expect((await api.getFeed()).lastRunAt).toBe(before.lastRunAt)
  })
})

describe('mockApi domain management', () => {
  it('S20: creates domains with generated slugs at the end, and rejects duplicate or invalid names', async () => {
    const api = makeApi()

    const games = await api.createDomain({ name: 'Board Games!', mark: '♟', description: '桌游' })
    expect(games).toMatchObject({ slug: 'board-games', name: 'Board Games!', archivedAt: null })
    const chinese = await api.createDomain({ name: ' 游戏 ', mark: '◇', description: '' })
    expect(chinese.name).toBe('游戏')
    expect(chinese.slug).toMatch(/^d-[0-9a-f]{6}$/)
    expect((await api.getDomains()).map((domain) => domain.slug).slice(-2)).toEqual(['board-games', chinese.slug])

    await expect(api.createDomain({ name: 'AI', mark: '◇', description: '' })).rejects.toMatchObject({
      status: 409,
      code: 'conflict',
    })
    await expect(api.createDomain({ name: '  ', mark: '◇', description: '' })).rejects.toMatchObject({ status: 422 })
  })

  it('S21: updates, reorders, archives (hiding articles) and restores domains with backend-like rules', async () => {
    const api = makeApi()
    const [ai, tech] = await api.getDomains()

    const renamed = await api.updateDomain(ai.id, { name: '人工智能' })
    expect(renamed).toMatchObject({ slug: 'ai', name: '人工智能', mark: ai.mark })
    expect((await api.getArticle('news-ai-agents')).domain.name).toBe('人工智能')
    await expect(api.updateDomain(ai.id, { name: tech.name })).rejects.toMatchObject({ status: 409 })
    await expect(api.updateDomain('missing', { name: 'x' })).rejects.toBeInstanceOf(NotFoundError)

    const ids = (await api.getDomains()).map((domain) => domain.id)
    const reversed = [...ids].reverse()
    expect((await api.reorderDomains(reversed)).map((domain) => domain.id)).toEqual(reversed)
    await expect(api.reorderDomains(ids.slice(1))).rejects.toMatchObject({ status: 422 })
    await expect(api.reorderDomains([...ids, ids[0]])).rejects.toMatchObject({ status: 422 })

    await api.archiveDomain(ai.id)
    await api.archiveDomain(ai.id) // 幂等 / idempotent
    expect((await api.getDomains()).some((domain) => domain.id === ai.id)).toBe(false)
    const all = await api.listAllDomains()
    expect(all[all.length - 1]).toMatchObject({ id: ai.id })
    expect(all[all.length - 1].archivedAt).not.toBeNull()
    const feed = await api.getFeed()
    expect(feed.articles.some((article) => article.domain.slug === 'ai')).toBe(false)
    expect(feed.headlines.some((article) => article.domain.slug === 'ai')).toBe(false)

    await api.createDomain({ name: '人工智能', mark: '◇', description: '' })
    await expect(api.restoreDomain(ai.id)).rejects.toMatchObject({ status: 409 })
  })

  it('S21: restoring brings the domain and its articles back', async () => {
    const api = makeApi()
    const sports = (await api.getDomains()).find((domain) => domain.slug === 'sports')!

    await api.archiveDomain(sports.id)
    const restored = await api.restoreDomain(sports.id)

    expect(restored.archivedAt).toBeNull()
    expect((await api.getDomains()).map((domain) => domain.slug)).toContain('sports')
    expect((await api.getFeed()).articles.some((article) => article.domain.slug === 'sports')).toBe(true)
  })
})

describe('mockApi.searchEvents', () => {
  it('S4: reports not_connected and never returns events', async () => {
    const query = {
      location: '洛杉矶',
      radiusMiles: 60,
      startDate: '2026-09-29',
      endDate: '2026-10-29',
      maxBudgetPerPerson: null,
    }
    const result = await makeApi().searchEvents(query)

    expect(result).toEqual({ status: 'not_connected', query })
    expect(result).not.toHaveProperty('events')
  })
})

describe('mockApi.sendChat', () => {
  it('S5: replies about the given context, marked as demo, and can fail on request', async () => {
    const api = makeApi()

    const reply = await api.sendChat({ text: '背景是什么？', contextRef: ARTICLE_CONTEXT })
    expect(reply.content).toContain(ARTICLE_CONTEXT.label)
    expect(reply.content).toContain('演示')
    expect(reply.isDemo).toBe(true)

    api.configureMock({ failNext: 'sendChat' })
    await expect(api.sendChat({ text: '再说说', contextRef: ARTICLE_CONTEXT })).rejects.toBeInstanceOf(ApiError)
  })
})

describe('mockApi not found', () => {
  it('S6: rejects unknown article ids with NotFoundError', async () => {
    const api = makeApi()

    await expect(api.getArticle('missing')).rejects.toBeInstanceOf(NotFoundError)
    await expect(api.getArticleAnalysis('missing')).rejects.toBeInstanceOf(NotFoundError)
  })
})
