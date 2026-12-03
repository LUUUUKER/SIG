/**
 * 概览 / Overview
 * 左栏测试 C5：两组导航与标签、领域来自 API（顺序与 mock 一致）、当前页 aria-current、切换领域保留内容类型代码、
 * 无"你的关注"；领域加载失败时显示重试。2f 起"稍后阅读"入口改名为"收藏"。
 * Test C5: both groups and labels, domains from the API in order, aria-current, domain links keep the
 * ?type code, no "你的关注"; a retry button when domains fail to load.
 */
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import { MOCK_DOMAINS } from '../../services/mockData'
import type { MockApi } from '../../services/mockApi'
import { createQueryClient } from '../../services/queryClient'
import { createTestApi, TestProviders } from '../../test/testUtils'
import { SidebarNav } from './SidebarNav'

/**
 * 渲染左栏 / Render the sidebar.
 * 输入 / Input: initialEntry —— 初始地址；api —— 测试用 mock API。
 */
function renderSidebar(initialEntry: string, api: MockApi = createTestApi()) {
  return render(
    <TestProviders api={api} queryClient={createQueryClient({ retry: false })}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <SidebarNav />
      </MemoryRouter>
    </TestProviders>,
  )
}

describe('SidebarNav', () => {
  it('C5: renders MY EDITION and DOMAINS, marks the current page, and keeps the content type', async () => {
    renderSidebar('/domain/ai?type=curated')

    const myEdition = screen.getByRole('navigation', { name: 'MY EDITION' })
    expect(within(myEdition).getAllByRole('link').map((link) => link.textContent)).toEqual([
      '◉为你精选',
      '◇收藏',
      '↗近期活动',
      '▦信息源与领域',
    ])

    const domains = screen.getByRole('navigation', { name: 'DOMAINS' })
    const aiLink = await within(domains).findByRole('link', { name: 'AI' })
    expect(within(domains).getAllByRole('link').map((link) => link.textContent)).toEqual(
      MOCK_DOMAINS.map((domain) => `${domain.mark}${domain.name}`),
    )
    expect(aiLink).toHaveAttribute('aria-current', 'page')
    expect(within(myEdition).getByRole('link', { name: '为你精选' })).not.toHaveAttribute('aria-current')
    expect(within(domains).getByRole('link', { name: 'GitHub' })).toHaveAttribute('href', '/domain/github?type=curated')
    expect(screen.queryByText('你的关注')).toBeNull()
  })

  it('C5b: shows a retry button when domains fail to load', async () => {
    const api = createTestApi()
    api.configureMock({ failNext: 'getDomains' })
    renderSidebar('/', api)

    const domains = screen.getByRole('navigation', { name: 'DOMAINS' })
    expect(await within(domains).findByText('领域加载失败')).toBeInTheDocument()
    expect(within(domains).getByRole('button', { name: '重试' })).toBeInTheDocument()
  })
})
