/**
 * 概览 / Overview
 * 收藏切换测试 H9：存入系统文件夹"稍后阅读"；点击后立即显示已收藏（数据层尚未返回）；失败时恢复原状态并提示；
 * 系统文件夹尚未加载时提示稍后再试。
 * Test H9: saves into the system folder; saved state shows immediately before the data layer answers;
 * failures roll back with a toast; asks to retry while the system folder is still loading.
 */
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { describe, expect, it } from 'vitest'
import { queryKeys } from '../../services/queries'
import { createQueryClient } from '../../services/queryClient'
import { toastStore } from '../../state/toastStore'
import { createTestApi, TestProviders } from '../../test/testUtils'
import { useSaveToggle } from './useSaveToggle'

/** 带较长延迟的 API，便于观察乐观状态 / A slow API so the optimistic state is observable. */
function renderSaveToggle() {
  const api = createTestApi({ latencyMs: 200 })
  const queryClient = createQueryClient({ retry: false })
  const wrapper = ({ children }: { children: ReactNode }) => (
    <TestProviders api={api} queryClient={queryClient}>
      {children}
    </TestProviders>
  )
  return { ...renderHook(() => useSaveToggle(), { wrapper }), api, queryClient }
}

/** 等系统文件夹加载完 / Wait until the folder list has loaded. */
async function waitForFolders(queryClient: ReturnType<typeof createQueryClient>) {
  await waitFor(() => expect(queryClient.getQueryData(queryKeys.collections)).toBeDefined())
}

describe('useSaveToggle', () => {
  it('H9: shows saved immediately, then confirms', async () => {
    const { result, api, queryClient } = renderSaveToggle()
    const article = await api.getArticle('news-ai-agents')
    await waitForFolders(queryClient)

    act(() => result.current.toggleSaved(article))
    await waitFor(() => expect(result.current.isSaved(article.id)).toBe(true), { timeout: 150 })

    await waitFor(() => expect(toastStore.getState().toast?.message).toContain('已加入稍后阅读'))
    expect(result.current.isSaved(article.id)).toBe(true)
  })

  it('H9: rolls back and shows a toast when saving fails', async () => {
    const { result, api, queryClient } = renderSaveToggle()
    const article = await api.getArticle('news-sports-nba')
    await waitForFolders(queryClient)
    api.configureMock({ failNext: 'saveToCollection' })

    act(() => result.current.toggleSaved(article))
    await waitFor(() => expect(result.current.isSaved(article.id)).toBe(true), { timeout: 150 })

    await waitFor(() => expect(result.current.isSaved(article.id)).toBe(false))
    expect(toastStore.getState().toast?.message).toBe('收藏没有成功，已恢复原状态，请重试')
  })

  it('H9: asks to try again while the system folder is still loading', async () => {
    const { result } = renderSaveToggle()
    const article = (await createTestApi().getFeed()).articles[0]

    act(() => result.current.toggleSaved(article)) // 文件夹列表还在 200ms 延迟中 / folders still loading

    expect(toastStore.getState().toast?.message).toBe('收藏夹还在加载，请稍后再试')
    expect(result.current.isSaved(article.id)).toBe(false)
  })
})
