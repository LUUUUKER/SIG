/**
 * 概览 / Overview
 * "收藏到…"测试 CP1–CP2（2f）：在首页卡片上打开弹窗——初始勾选来自服务器；取消与"没改就保存"都不发请求；
 * 改动后保存只发一次请求，弹窗关闭、焦点回到按钮、◆ 随之更新；当场新建文件夹（回车或按钮）并自动勾选，
 * 空名与重名显示错误；Esc 关闭不保存。
 * Tests CP1–CP2: open the picker from a feed card; initial checks come from the server; cancel and an
 * unchanged save send nothing; a changed save sends one request, closes, restores focus and updates ◆;
 * inline folder creation auto-checks the new folder, with errors for empty and duplicate names.
 *
 * 包含 / Contents
 * - 辅助 / Helpers: articleCard(title)、openPicker(user, card)。
 */
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { MOCK_SYSTEM_COLLECTION_ID } from '../../services/mockApi'
import { toastStore } from '../../state/toastStore'
import { createTestApi, renderApp } from '../../test/testUtils'

const ARTICLE_ID = 'news-ai-agents'
const ARTICLE_TITLE = '当 AI 开始替你行动，谁来决定它的边界？'

/** 标题为 title 的列表卡片 / The list card with this title. */
async function articleCard(title: string): Promise<HTMLElement> {
  await screen.findAllByRole('button', { name: '收藏到…' })
  const card = screen
    .getAllByRole('article')
    .find((element) => within(element).queryByRole('button', { name: '收藏到…' }) && within(element).queryByText(title))
  if (card === undefined) throw new Error(`找不到卡片：${title}`)
  return card
}

/** 打开某张卡片的"收藏到…"并等勾选框出现 / Open the picker and wait for its checkboxes. */
async function openPicker(user: ReturnType<typeof userEvent.setup>, card: HTMLElement): Promise<HTMLElement> {
  await user.click(within(card).getByRole('button', { name: '收藏到…' }))
  const dialog = screen.getByRole('dialog', { name: '收藏到…' })
  await within(dialog).findByRole('checkbox', { name: '稍后阅读' })
  return dialog
}

describe('CollectionPicker', () => {
  it('CP1: starts from the server state, sends nothing on cancel or no change, and saves once', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    const research = await api.createCollection({ name: '研究', description: '' })
    await api.saveToCollection(MOCK_SYSTEM_COLLECTION_ID, ARTICLE_ID)
    const setSpy = vi.spyOn(api, 'setArticleCollections')
    renderApp('/', { api })
    const card = await articleCard(ARTICLE_TITLE)
    await waitFor(() => expect(within(card).getByRole('button', { name: '取消收藏' })).toBeInTheDocument())

    let dialog = await openPicker(user, card)
    expect(within(dialog).getByText(ARTICLE_TITLE)).toBeInTheDocument()
    expect(within(dialog).getByRole('checkbox', { name: '稍后阅读' })).toBeChecked()
    expect(within(dialog).getByRole('checkbox', { name: '研究' })).not.toBeChecked()
    await user.click(within(dialog).getByRole('checkbox', { name: '研究' }))
    await user.click(within(dialog).getByRole('button', { name: '取消' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(within(card).getByRole('button', { name: '收藏到…' })).toHaveFocus()

    dialog = await openPicker(user, card)
    expect(within(dialog).getByRole('checkbox', { name: '研究' })).not.toBeChecked() // 取消没有保存 / not saved
    await user.click(within(dialog).getByRole('button', { name: '保存' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(setSpy).not.toHaveBeenCalled()

    dialog = await openPicker(user, card)
    await user.click(within(dialog).getByRole('checkbox', { name: '稍后阅读' }))
    await user.click(within(dialog).getByRole('checkbox', { name: '研究' }))
    await user.click(within(dialog).getByRole('button', { name: '保存' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(setSpy).toHaveBeenCalledTimes(1)
    expect(setSpy).toHaveBeenCalledWith(ARTICLE_ID, [research.id])
    expect(toastStore.getState().toast?.message).toBe('已保存到 1 个文件夹')
    await waitFor(() => expect(within(card).getByRole('button', { name: '收藏文章' })).toBeInTheDocument())
  })

  it('CP2: creates a folder inline and checks it; empty and duplicate names show errors; Esc closes', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    const setSpy = vi.spyOn(api, 'setArticleCollections')
    renderApp('/', { api })
    const card = await articleCard(ARTICLE_TITLE)

    let dialog = await openPicker(user, card)
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()

    dialog = await openPicker(user, card)
    const newFolderInput = within(dialog).getByLabelText('新建文件夹')
    await user.click(within(dialog).getByRole('button', { name: '新建' }))
    expect(within(dialog).getByText('请填写名称')).toBeInTheDocument()

    await user.type(newFolderInput, '旅行{Enter}')
    expect(await within(dialog).findByRole('checkbox', { name: '旅行' })).toBeChecked()
    expect(newFolderInput).toHaveValue('')
    expect(screen.getByRole('dialog', { name: '收藏到…' })).toBeInTheDocument() // 回车没有提交弹窗 / Enter did not submit

    await user.type(newFolderInput, '旅行')
    await user.click(within(dialog).getByRole('button', { name: '新建' }))
    expect(await within(dialog).findByText('已有同名的收藏文件夹')).toBeInTheDocument()

    await user.click(within(dialog).getByRole('button', { name: '保存' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    const travel = (await api.listCollections()).find((folder) => folder.name === '旅行')!
    expect(setSpy).toHaveBeenCalledWith(ARTICLE_ID, [travel.id])
    expect(await api.getArticleCollections(ARTICLE_ID)).toEqual([travel.id])
  })
})
