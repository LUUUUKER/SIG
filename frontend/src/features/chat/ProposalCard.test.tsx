/**
 * 概览 / Overview
 * 确认卡测试（3c-2），在完整应用中渲染（含左栏），会话直接写进 store：
 * - C19：显示——说明列表、不可恢复的项有标记、被拦下的项单独列出原因；只有被拦下的项时没有按钮。
 * - C20：确认执行——按顺序逐项执行，一项失败不影响后面的，逐项显示 ✓ / ✗ 与原因，执行后只读、左栏更新；
 *   取消——不发任何请求，状态保存在会话里。
 * Confirmation card tests in the full app: C19 display; C20 confirm (in order, partial failure, sidebar
 * follows) and cancel (no requests).
 *
 * 辅助 / Helpers
 * - renderCard(proposal, api)：桌面视口 + 一个带确认卡的会话。/ desktop app with one session holding the card.
 * - spyOnActions(api)：监视 7 个修改接口。/ spies on the seven mutating methods.
 * - sidebarDomainNames()：左栏领域文字。/ sidebar domain link texts.
 */
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { MockApi } from '../../services/mockApi'
import type { ChatProposal } from '../../services/types'
import { chatSessionStore, selectMessage } from '../../state/chatSessionStore'
import { createTestApi, renderApp, setViewportMatches } from '../../test/testUtils'

const CONTEXT = { kind: 'feed' as const, id: null, label: '为你精选' }

async function renderCard(proposal: ChatProposal, api: MockApi = createTestApi()): Promise<HTMLElement> {
  setViewportMatches(true)
  chatSessionStore.setState({
    activeSessionId: 'session-1',
    sessions: [
      {
        id: 'session-1',
        title: '整理领域',
        createdAt: '2026-12-06T19:00:00Z',
        lastActiveAt: '2026-12-06T19:00:00Z',
        status: 'idle',
        errorMessage: null,
        pendingRequest: null,
        messages: [
          { id: 'm1', role: 'user', content: '整理领域', contextRef: CONTEXT, createdAt: '', isDemo: false },
          {
            id: 'm2',
            role: 'assistant',
            content: '请确认：',
            contextRef: CONTEXT,
            createdAt: '',
            isDemo: false,
            proposal,
            proposalState: { status: 'pending', results: [] },
          },
        ],
      },
    ],
  })
  renderApp('/', { api })
  return screen.findByRole('group', { name: 'sig 提出的修改' })
}

function spyOnActions(api: MockApi) {
  return [
    vi.spyOn(api, 'createDomain'),
    vi.spyOn(api, 'updateDomain'),
    vi.spyOn(api, 'archiveDomain'),
    vi.spyOn(api, 'restoreDomain'),
    vi.spyOn(api, 'createSource'),
    vi.spyOn(api, 'updateSource'),
    vi.spyOn(api, 'deleteSource'),
  ]
}

function sidebarDomainNames(): string[] {
  const nav = screen.getByRole('navigation', { name: 'DOMAINS' })
  return within(nav)
    .queryAllByRole('link')
    .map((link) => link.textContent ?? '')
}

function savedProposalState() {
  return selectMessage(chatSessionStore.getState(), 'session-1', 'm2')?.proposalState
}

const PROPOSAL: ChatProposal = {
  actions: [
    { kind: 'archive_domain', summary: '归档领域「体育」（可恢复）', targetId: 'mock-domain-sports', payload: null, irreversible: false },
    { kind: 'create_domain', summary: '新建领域「⌘ 科技」', targetId: null, payload: { name: '科技', mark: '⌘', description: '' }, irreversible: false },
    { kind: 'create_domain', summary: '新建领域「◇ 游戏」', targetId: null, payload: { name: '游戏', mark: '◇', description: '' }, irreversible: false },
    { kind: 'delete_source', summary: '删除信息源「BFI」（不可恢复，已有文章保留）', targetId: 'mock-source-1', payload: null, irreversible: true },
  ],
  rejected: [{ summary: '归档领域 D9', reason: '清单里没有领域 D9' }],
}

describe('ProposalCard', () => {
  it('C19: lists the changes, flags irreversible ones and shows refused ones with reasons', async () => {
    const card = await renderCard(PROPOSAL)

    const items = within(within(card).getByRole('list', { name: '要执行的修改' })).getAllByRole('listitem')
    expect(items.map((item) => item.textContent)).toEqual(PROPOSAL.actions.map((action) => action.summary))
    expect(items.map((item) => item.dataset.irreversible)).toEqual(['false', 'false', 'false', 'true'])
    expect(within(card).getByRole('list', { name: '无法执行的修改' })).toHaveTextContent('归档领域 D9清单里没有领域 D9')
    expect(within(card).getByRole('status')).toHaveTextContent('确认后才会执行')
    expect(within(card).getByRole('button', { name: '确认执行' })).toBeInTheDocument()
    expect(within(card).getByRole('button', { name: '取消' })).toBeInTheDocument()
  })

  it('C19: shows no buttons when every change was refused', async () => {
    const card = await renderCard({ actions: [], rejected: PROPOSAL.rejected })

    expect(within(card).getByText('清单里没有领域 D9')).toBeInTheDocument()
    expect(within(card).queryByRole('list', { name: '要执行的修改' })).toBeNull()
    expect(within(card).queryByRole('button')).toBeNull()
    expect(within(card).queryByRole('status')).toBeNull()
  })

  it('C20: runs the changes in order after confirming, reports each result and refreshes the sidebar', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    const originalArchive = api.archiveDomain
    let finishArchive = () => {}
    const archiveGate = new Promise<void>((resolve) => {
      finishArchive = resolve
    })
    const spies = spyOnActions(api)
    vi.mocked(api.archiveDomain).mockImplementation(async (domainId) => {
      await archiveGate
      return originalArchive(domainId)
    })
    const card = await renderCard(PROPOSAL, api)
    await waitFor(() => expect(sidebarDomainNames()).toContain('◌体育'))
    for (const spy of spies) expect(spy).not.toHaveBeenCalled()

    await user.click(within(card).getByRole('button', { name: '确认执行' }))

    // 第一项未完成：后面的还没开始，按钮已消失，焦点在状态文字上 / first action still running
    expect(within(card).getByRole('status')).toHaveTextContent('正在执行…（0/4）')
    expect(within(card).getByRole('status')).toHaveFocus()
    expect(within(card).queryByRole('button')).toBeNull()
    expect(api.createDomain).not.toHaveBeenCalled()

    finishArchive()
    await waitFor(() => expect(within(card).getByRole('status')).toHaveTextContent('3 项成功，1 项失败'))
    const items = within(within(card).getByRole('list', { name: '要执行的修改' })).getAllByRole('listitem')
    expect(items.map((item) => within(item).getByRole('img').getAttribute('aria-label'))).toEqual(['成功', '失败', '成功', '成功'])
    expect(items[1]).toHaveTextContent('已有同名的启用领域')
    expect(api.archiveDomain).toHaveBeenCalledExactlyOnceWith('mock-domain-sports')
    expect(vi.mocked(api.createDomain).mock.calls.map(([draft]) => draft.name)).toEqual(['科技', '游戏'])
    expect(api.deleteSource).toHaveBeenCalledExactlyOnceWith('mock-source-1')
    expect(within(card).queryByRole('button')).toBeNull()
    expect(savedProposalState()?.status).toBe('done')

    await waitFor(() => {
      expect(sidebarDomainNames()).not.toContain('◌体育')
      expect(sidebarDomainNames()).toContain('◇游戏')
    })
  })

  it('C20: cancelling sends no requests and leaves the card read-only', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    const spies = spyOnActions(api)
    const card = await renderCard(PROPOSAL, api)

    await user.click(within(card).getByRole('button', { name: '取消' }))

    expect(within(card).getByRole('status')).toHaveTextContent('已取消，没有做任何修改')
    expect(within(card).getByRole('status')).toHaveFocus()
    expect(within(card).queryByRole('button')).toBeNull()
    expect(within(card).queryByRole('img')).toBeNull()
    expect(savedProposalState()).toEqual({ status: 'cancelled', results: [] })
    for (const spy of spies) expect(spy).not.toHaveBeenCalled()
  })
})
