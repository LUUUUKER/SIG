/**
 * 概览 / Overview
 * 演示 API 测试 S1–S6、S20–S21：信息流过滤、系统文件夹收藏、模拟更新、活动搜索、演示对话、找不到的对象；
 * 领域管理（新建、修改、重排、归档、恢复，2e-1）；信息源管理 S22–S23（2e-2）；收藏夹管理 S24–S26（2f）。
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

describe('mockApi collection management', () => {
  it('S24: creates, renames and deletes folders; protects the system folder; deleting keeps the articles', async () => {
    const api = makeApi()

    const research = await api.createCollection({ name: ' 研究 ', description: '论文' })
    expect(research).toMatchObject({ name: '研究', description: '论文', isSystem: false, itemCount: 0 })
    await expect(api.createCollection({ name: '研究', description: '' })).rejects.toMatchObject({
      status: 409,
      code: 'conflict',
      message: '已有同名的收藏文件夹',
    })
    await expect(api.createCollection({ name: '', description: '' })).rejects.toMatchObject({ status: 422 })
    const travel = await api.createCollection({ name: '旅行', description: '' })
    expect((await api.listCollections()).map((folder) => folder.name)).toEqual(['稍后阅读', '研究', '旅行'])

    expect(await api.updateCollection(research.id, { name: '研究资料' })).toMatchObject({ name: '研究资料' })
    await expect(api.updateCollection(travel.id, { name: '研究资料' })).rejects.toMatchObject({ status: 409 })
    await expect(api.updateCollection(MOCK_SYSTEM_COLLECTION_ID, { name: '待读' })).rejects.toMatchObject({
      status: 403,
      code: 'forbidden',
    })
    expect(await api.updateCollection(MOCK_SYSTEM_COLLECTION_ID, { description: '随手存' })).toMatchObject({
      description: '随手存',
    })
    await expect(api.deleteCollection(MOCK_SYSTEM_COLLECTION_ID)).rejects.toMatchObject({ status: 403 })

    await api.saveToCollection(research.id, 'news-ai-agents')
    await api.deleteCollection(research.id)
    expect((await api.listCollections()).map((folder) => folder.name)).toEqual(['稍后阅读', '旅行'])
    await expect(api.listCollectionItems(research.id)).rejects.toBeInstanceOf(NotFoundError)
    expect(await api.getArticleCollections('news-ai-agents')).toEqual([])
    expect((await api.getArticle('news-ai-agents')).id).toBe('news-ai-agents')
  })

  it('S25: sets an article\'s folders at once, keeping existing items and their notes', async () => {
    const api = makeApi()
    const keep = await api.createCollection({ name: '保留', description: '' })
    const drop = await api.createCollection({ name: '移除', description: '' })
    await api.saveToCollection(keep.id, 'news-ai-agents', '留着的备注')
    await api.saveToCollection(drop.id, 'news-ai-agents')
    expect(await api.getArticleCollections('news-ai-agents')).toEqual([keep.id, drop.id])

    const result = await api.setArticleCollections('news-ai-agents', [MOCK_SYSTEM_COLLECTION_ID, keep.id, keep.id])
    expect(result).toEqual([MOCK_SYSTEM_COLLECTION_ID, keep.id])
    expect(await api.getArticleCollections('news-ai-agents')).toEqual([MOCK_SYSTEM_COLLECTION_ID, keep.id])
    expect((await api.listCollectionItems(keep.id))[0].note).toBe('留着的备注')
    expect(await api.listCollectionItems(drop.id)).toEqual([])

    await expect(api.setArticleCollections('news-ai-agents', ['missing-folder'])).rejects.toMatchObject({ status: 422 })
    await expect(api.setArticleCollections('missing-article', [keep.id])).rejects.toBeInstanceOf(NotFoundError)
    await expect(api.getArticleCollections('missing-article')).rejects.toBeInstanceOf(NotFoundError)
    expect(await api.setArticleCollections('news-ai-agents', [])).toEqual([])
    expect(await api.getArticleCollections('news-ai-agents')).toEqual([])
  })

  it('S26: edits notes (404 when not in the folder) and re-saving with a note brings it back', async () => {
    const api = makeApi()
    const folder = await api.createCollection({ name: '研究', description: '' })
    await api.saveToCollection(folder.id, 'news-ai-agents')

    expect(await api.updateCollectionNote(folder.id, 'news-ai-agents', ' 第二节最有用 ')).toMatchObject({
      note: '第二节最有用',
    })
    await expect(api.updateCollectionNote(folder.id, 'news-sports-nba', '备注')).rejects.toBeInstanceOf(NotFoundError)
    await expect(api.updateCollectionNote(folder.id, 'news-ai-agents', '备'.repeat(2001))).rejects.toMatchObject({
      status: 422,
    })
    expect((await api.saveToCollection(folder.id, 'news-ai-agents')).note).toBe('第二节最有用') // 不传备注不改 / unchanged

    await api.removeFromCollection(folder.id, 'news-ai-agents')
    const restored = await api.saveToCollection(folder.id, 'news-ai-agents', '第二节最有用')
    expect(restored.note).toBe('第二节最有用')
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

describe('mockApi source management', () => {
  it('S22: creates and updates sources with normalized-URL duplicates, tagging rules and tag replacement', async () => {
    const api = makeApi()
    const [ai, tech] = await api.getDomains()
    const draft = {
      name: 'Example',
      url: 'https://Example.com',
      kind: 'rss' as const,
      isGeneral: false,
      domainIds: [ai.id],
      enabled: true,
      notes: '',
    }

    const created = await api.createSource(draft)
    expect(created).toMatchObject({ url: 'https://example.com/', domains: [{ id: ai.id, slug: 'ai' }] })
    expect(created.lastFetchedAt).toBeNull()
    await expect(api.createSource({ ...draft, name: 'Again', url: 'https://example.com/' })).rejects.toMatchObject({
      status: 409,
      code: 'conflict',
    })
    await expect(api.createSource({ ...draft, url: 'https://b.example', domainIds: [] })).rejects.toMatchObject({
      status: 422,
      message: '信息源需要标为 general，或至少带一个领域标签',
    })
    expect((await api.createSource({ ...draft, url: 'https://c.example', domainIds: [], isGeneral: true })).isGeneral).toBe(
      true,
    )
    await api.archiveDomain(tech.id)
    await expect(api.createSource({ ...draft, url: 'https://d.example', domainIds: [tech.id] })).rejects.toMatchObject({
      status: 422,
    })

    const notesOnly = await api.updateSource(created.id, { notes: '只改备注' })
    expect(notesOnly.domains.map((tag) => tag.id)).toEqual([ai.id])
    await expect(api.updateSource(created.id, { domainIds: [] })).rejects.toMatchObject({ status: 422 })
    const generalOnly = await api.updateSource(created.id, { isGeneral: true, domainIds: [] })
    expect(generalOnly).toMatchObject({ isGeneral: true, domains: [] })
    const bfi = (await api.listSources()).find((source) => source.name === 'BFI')!
    await expect(api.updateSource(bfi.id, { url: 'https://EXAMPLE.com' })).rejects.toMatchObject({ status: 409 })

    const names = (await api.listSources()).map((source) => source.name)
    expect(names).toEqual([...names].sort((a, b) => a.localeCompare(b, 'en')))
  })

  it('S23: deletes sources (404 afterwards), and archiving a domain drops it from source tags', async () => {
    const api = makeApi()
    const sources = await api.listSources()
    expect(sources).toHaveLength(8)
    const bfi = sources.find((source) => source.name === 'BFI')!

    const film = (await api.getDomains()).find((domain) => domain.slug === 'film')!
    await api.archiveDomain(film.id)
    expect((await api.listSources()).find((source) => source.id === bfi.id)!.domains).toEqual([])

    await api.deleteSource(bfi.id)
    expect((await api.listSources()).some((source) => source.id === bfi.id)).toBe(false)
    await expect(api.deleteSource(bfi.id)).rejects.toBeInstanceOf(NotFoundError)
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
    expect(reply.citations).toEqual([])
    expect(reply.usesDemoContent).toBe(false)
    expect(reply.proposal).toBeNull()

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
