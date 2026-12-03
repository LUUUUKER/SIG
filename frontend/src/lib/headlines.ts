/**
 * 概览 / Overview
 * 头版选择：从最近 24 小时的新闻里，每个领域选最重要的一条；没有合格内容的领域直接跳过。
 * 领域顺序由调用方传入（来自接口的领域列表），不再写死。前端只在演示数据模式（mockApi）中使用；
 * 真实后端在服务端用相同规则计算（backend/app/services/headlines.py）。
 * Headline selection: from news in the last 24h, pick the most important item per domain; domains
 * without a qualifying item are skipped. The domain order is passed in (from the domains API). Only the
 * mock API uses it; the backend applies the same rules server-side.
 *
 * 包含 / Contents
 * - HeadlineCandidate：参与选择所需的最少字段。/ Minimum fields needed for selection.
 * - pickHeadlines(items, now, domainOrder)：返回按领域顺序排列的头版列表。/ Headlines in domain order.
 */

import type { ContentTypeCode } from './contentTypes'
import { isWithin24h } from './freshness'

export interface HeadlineCandidate {
  domain: { slug: string }
  contentType: ContentTypeCode
  publishedAt: string
  importanceScore: number
}

/**
 * 判断 a 是否比 b 更适合当头版 / Whether candidate a beats b.
 * 规则 / Rule: 分数高者胜；同分时发布更晚者胜。/ Higher score wins; ties go to the newer item.
 */
function isBetterHeadline(a: HeadlineCandidate, b: HeadlineCandidate): boolean {
  if (a.importanceScore !== b.importanceScore) return a.importanceScore > b.importanceScore
  return new Date(a.publishedAt) > new Date(b.publishedAt)
}

/**
 * 选择头版 / Pick headlines.
 * 输入 / Input
 * - items：候选内容。/ candidates.
 * - now：当前时间，用于 24 小时窗口。/ current time for the 24h window.
 * - domainOrder：启用领域的 slug，按显示顺序。/ active domain slugs in display order.
 * 输出 / Output: 每个有内容的领域一条，按 domainOrder 顺序；可能少于领域数，可能为空。
 *                One item per domain that has content, in domain order; may be shorter or empty.
 * 算法 / Algorithm: 先过滤，再对每个领域做一次线性扫描取最大值，O(领域数 × 条数)。
 *                   Filter, then a linear max-scan per domain: O(domains × items).
 * 步骤 / Steps
 * 1. 只保留类型为"新闻"且在最近 24 小时内的内容。/ Keep only news inside the 24h window.
 * 2. 按领域顺序，每个领域扫描出最佳一条。/ For each domain in order, scan for the best item.
 * 3. 没有候选的领域跳过。/ Skip domains without candidates.
 */
export function pickHeadlines<T extends HeadlineCandidate>(
  items: readonly T[],
  now: Date,
  domainOrder: readonly string[],
): T[] {
  const eligibleNews = items.filter(
    (item) => item.contentType === 'news' && isWithin24h(new Date(item.publishedAt), now),
  ) // 步骤 1 / Step 1

  const headlines: T[] = []
  for (const domainSlug of domainOrder) {
    let bestItem: T | undefined
    for (const item of eligibleNews) {
      if (item.domain.slug !== domainSlug) continue
      if (bestItem === undefined || isBetterHeadline(item, bestItem)) bestItem = item // 步骤 2 / Step 2
    }
    if (bestItem !== undefined) headlines.push(bestItem) // 步骤 3 / Step 3
  }
  return headlines
}
