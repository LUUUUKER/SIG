/**
 * 概览 / Overview
 * 头版选择测试 L15–L18：每领域取最高分（按传入的领域 slug 顺序）、缺失跳过、同分规则、24h 与类型过滤。
 * Tests L15–L18: best per domain (ordered by the given slugs), skip missing, tie-break, 24h and type filtering.
 */
import { describe, expect, it } from 'vitest'
import type { ContentTypeCode } from './contentTypes'
import { pickHeadlines, type HeadlineCandidate } from './headlines'

const NOW = new Date('2026-09-29T19:00:00Z')
const DOMAIN_ORDER = ['ai', 'tech', 'github', 'finance', 'us-china', 'sports', 'film']

interface TestItem extends HeadlineCandidate {
  id: string
}

/** 构造候选 / Build a candidate. */
function makeItem(
  id: string,
  domainSlug: string,
  importanceScore: number,
  options: { contentType?: ContentTypeCode; publishedAt?: string } = {},
): TestItem {
  return {
    id,
    domain: { slug: domainSlug },
    importanceScore,
    contentType: options.contentType ?? 'news',
    publishedAt: options.publishedAt ?? '2026-09-29T12:00:00Z',
  }
}

/** 取 id 列表 / Map to ids. */
function ids(items: TestItem[]): string[] {
  return items.map((item) => item.id)
}

describe('pickHeadlines', () => {
  it('L15: picks the highest score per domain and orders by the domain list', () => {
    const items = [
      makeItem('sports-low', 'sports', 3),
      makeItem('ai-low', 'ai', 5),
      makeItem('sports-high', 'sports', 9),
      makeItem('ai-high', 'ai', 8),
    ]
    expect(ids(pickHeadlines(items, NOW, DOMAIN_ORDER))).toEqual(['ai-high', 'sports-high'])
  })

  it('L16: skips domains with no content instead of filling them', () => {
    const headlines = pickHeadlines([makeItem('finance', 'finance', 4)], NOW, DOMAIN_ORDER)
    expect(ids(headlines)).toEqual(['finance'])
    expect(headlines).toHaveLength(1)
  })

  it('L17: breaks score ties in favour of the newer item', () => {
    const items = [
      makeItem('older', 'github', 7, { publishedAt: '2026-09-29T09:00:00Z' }),
      makeItem('newer', 'github', 7, { publishedAt: '2026-09-29T15:00:00Z' }),
    ]
    expect(ids(pickHeadlines(items, NOW, DOMAIN_ORDER))).toEqual(['newer'])
  })

  it('L18: only considers news inside the 24h window, and returns [] for empty input', () => {
    const items = [
      makeItem('stale-news', 'ai', 10, { publishedAt: '2026-09-28T12:00:00Z' }),
      makeItem('curated', 'ai', 10, { contentType: 'curated' }),
      makeItem('person', 'ai', 10, { contentType: 'people' }),
      makeItem('fresh-news', 'ai', 1),
    ]
    expect(ids(pickHeadlines(items, NOW, DOMAIN_ORDER))).toEqual(['fresh-news'])
    expect(pickHeadlines([], NOW, DOMAIN_ORDER)).toEqual([])
  })
})
