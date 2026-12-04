/**
 * 概览 / Overview
 * 消息列表测试 C8：用户消息显示"关联：…"；回复中提示；失败显示错误并可重试。
 * C18（3b）：回复下方的引用链到站内文章页，有原文时「原文 ↗」新窗口打开（noopener）；基于演示数据的回复带提示；
 * 旧会话里没有引用字段的消息照常显示、不出现引用列表。
 * Test C8: user messages show "关联：…", a replying indicator, and an error with retry.
 * Test C18 (3b): citations link to article pages and original sources; demo-data note; old messages
 * without citations still render.
 */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import type { ChatSession } from '../../state/chatSessionStore'
import { DEMO_CONTENT_NOTE, MessageList } from './MessageList'

const CONTEXT = { kind: 'article' as const, id: 'a', label: '文章 A' }

/** 构造会话 / Build a session. */
function makeSession(overrides: Partial<ChatSession> = {}): ChatSession {
  return {
    id: 'session-1',
    title: '问题',
    createdAt: '2026-09-29T19:00:00Z',
    lastActiveAt: '2026-09-29T19:00:00Z',
    status: 'idle',
    errorMessage: null,
    pendingRequest: null,
    messages: [
      { id: 'm1', role: 'user', content: '背景是什么？', contextRef: CONTEXT, createdAt: '', isDemo: false },
      { id: 'm2', role: 'assistant', content: '演示回复', contextRef: CONTEXT, createdAt: '', isDemo: true },
    ],
    ...overrides,
  }
}

/** 在路由中渲染（引用使用 Link）/ Render inside a router, since citations use Link. */
function renderWithRouter(element: ReactElement) {
  const result = render(<MemoryRouter>{element}</MemoryRouter>)
  return {
    ...result,
    rerender: (next: ReactElement) => result.rerender(<MemoryRouter>{next}</MemoryRouter>),
  }
}

describe('MessageList', () => {
  it('C8: labels user messages with their context and shows replying and error states', async () => {
    const user = userEvent.setup()
    const onRetry = vi.fn()

    const { rerender } = renderWithRouter(<MessageList session={makeSession()} onRetry={onRetry} />)
    expect(screen.getByText('关联：文章 A')).toBeInTheDocument()
    expect(screen.getByText('演示回复')).toBeInTheDocument()
    expect(screen.queryByRole('status')).toBeNull()

    rerender(<MessageList session={makeSession({ status: 'replying' })} onRetry={onRetry} />)
    expect(screen.getByRole('status')).toHaveTextContent('sig 正在回复…')

    rerender(<MessageList session={makeSession({ status: 'error', errorMessage: '网络错误' })} onRetry={onRetry} />)
    expect(screen.getByRole('alert')).toHaveTextContent('网络错误')
    await user.click(screen.getByRole('button', { name: '重试' }))
    expect(onRetry).toHaveBeenCalledWith('session-1')
  })

  it('C18: lists citations with article and source links and notes replies based on demo data', () => {
    const session = makeSession({
      messages: [
        { id: 'm1', role: 'user', content: '这篇讲了什么？', contextRef: CONTEXT, createdAt: '', isDemo: false },
        {
          id: 'm2',
          role: 'assistant',
          content: '它讨论权限边界 [1]，另见 [2]。',
          contextRef: CONTEXT,
          createdAt: '',
          isDemo: false,
          usesDemoContent: true,
          citations: [
            { index: 1, articleId: 'news ai/1', title: '文章一', url: 'https://example.com/1' },
            { index: 2, articleId: 'news-2', title: '文章二', url: null },
          ],
        },
      ],
    })

    renderWithRouter(<MessageList session={session} onRetry={vi.fn()} />)

    const citations = screen.getByRole('list', { name: '引用' })
    const links = within(citations).getAllByRole('link')
    expect(links.map((link) => link.textContent)).toEqual(['[1] 文章一', '原文 ↗', '[2] 文章二'])
    expect(links[0]).toHaveAttribute('href', '/article/news%20ai%2F1')
    expect(links[1]).toHaveAttribute('href', 'https://example.com/1')
    expect(links[1]).toHaveAttribute('target', '_blank')
    expect(links[1]).toHaveAttribute('rel', 'noopener noreferrer')
    expect(links[1]).toHaveAccessibleName('原文：文章一')
    expect(links[2]).toHaveAttribute('href', '/article/news-2')
    expect(screen.getByText(DEMO_CONTENT_NOTE)).toBeInTheDocument()

    renderWithRouter(<MessageList session={makeSession()} onRetry={vi.fn()} />)
    expect(screen.getAllByRole('list', { name: '引用' })).toHaveLength(1)
    expect(screen.getAllByText(DEMO_CONTENT_NOTE)).toHaveLength(1)
  })
})
