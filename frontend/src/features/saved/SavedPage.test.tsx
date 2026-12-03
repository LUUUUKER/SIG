/**
 * 概览 / Overview
 * 收藏页测试 SV1–SV4（2f）：用完整应用渲染 /saved 与 /saved/:folderId——
 * SV1 文件夹标签与篇数、切换网址、标题与说明、阅读上下文、不存在的文件夹 404；
 * SV2 新建（校验、跳到新文件夹、重名 409）、编辑（只提交改过的字段）、两步删除后回到 /saved；
 * SV3 备注（写、超长报错、保存后显示）；"稍后阅读"里没有"移出此文件夹"；
 * SV4 自建文件夹里移出，撤销后带回备注。
 * Tests SV1–SV4 for the collections page: tabs and routing, folder create / edit / delete, notes, and
 * remove with undo restoring the note.
 *
 * 包含 / Contents
 * - 辅助 / Helpers: folderTabs()、savedCard()。
 */
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { MOCK_SYSTEM_COLLECTION_ID } from '../../services/mockApi'
import { uiStore } from '../../state/uiStore'
import { createTestApi, renderApp } from '../../test/testUtils'

const ARTICLE_ID = 'news-ai-agents'
const ARTICLE_TITLE = '当 AI 开始替你行动，谁来决定它的边界？'
const USER_EMPTY_MESSAGE = '这个文件夹还没有文章。在内容卡片上点"收藏到…"即可加入。'

/** 文件夹标签导航 / The folder tab navigation. */
function folderTabs(): HTMLElement {
  return screen.getByRole('navigation', { name: '收藏文件夹' })
}

/** 收藏页里唯一的文章卡片 / The only article card on the page. */
async function savedCard(): Promise<HTMLElement> {
  await screen.findByRole('link', { name: ARTICLE_TITLE })
  return screen.getAllByRole('article').find((element) => within(element).queryByText(ARTICLE_TITLE))!
}

describe('SavedPage', () => {
  it('SV1: shows folder tabs with counts, switches folders by URL, and 404s an unknown folder', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    const research = await api.createCollection({ name: '研究', description: '论文与报告' })
    await api.saveToCollection(research.id, ARTICLE_ID)
    const { router, unmount } = renderApp('/saved', { api })

    expect(screen.getByRole('heading', { level: 1, name: '收藏' })).toBeInTheDocument()
    expect(await screen.findByRole('heading', { level: 2, name: '稍后阅读' })).toBeInTheDocument()
    expect(within(folderTabs()).getByRole('link', { name: '稍后阅读（0 篇）' })).toHaveAttribute('aria-current', 'page')
    expect(within(folderTabs()).getByRole('link', { name: '研究（1 篇）' })).not.toHaveAttribute('aria-current')
    expect(screen.queryByRole('button', { name: '编辑文件夹' })).toBeNull()
    expect(await screen.findByText('还没有收藏。点击内容旁的 ◇ 即可加入。')).toBeInTheDocument() // 文章列表晚于标题加载 / items load after the heading
    expect(screen.getByRole('link', { name: '收藏' })).toHaveAttribute('aria-current', 'page')

    await user.click(within(folderTabs()).getByRole('link', { name: '研究（1 篇）' }))

    expect(router.state.location.pathname).toBe(`/saved/${research.id}`)
    expect(await screen.findByRole('heading', { level: 2, name: '研究' })).toBeInTheDocument()
    expect(screen.getByText('论文与报告')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: ARTICLE_TITLE })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '收藏' })).toHaveAttribute('aria-current', 'page')
    expect(uiStore.getState().readingContext.label).toBe('收藏 · 研究')
    unmount()

    renderApp('/saved/no-such-folder', { api })
    expect(await screen.findByRole('heading', { level: 1, name: '页面不存在' })).toBeInTheDocument()
  })

  it('SV2: creates (validation, navigate, 409), edits only changed fields, and deletes in two steps', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    const updateSpy = vi.spyOn(api, 'updateCollection')
    const { router } = renderApp('/saved', { api })
    await screen.findByRole('heading', { level: 2, name: '稍后阅读' })

    await user.click(screen.getByRole('button', { name: '新建文件夹' }))
    let form = screen.getByRole('form', { name: '新建文件夹' })
    expect(within(form).getByLabelText('名称')).toHaveFocus()
    await user.click(within(form).getByRole('button', { name: '创建' }))
    expect(within(form).getByText('请填写名称')).toBeInTheDocument()
    await user.type(within(form).getByLabelText('名称'), '旅行')
    await user.click(within(form).getByRole('button', { name: '创建' }))

    await waitFor(() => expect(router.state.location.pathname).toMatch(/^\/saved\/.+/))
    expect(await screen.findByRole('heading', { level: 2, name: '旅行' })).toBeInTheDocument()
    expect(screen.queryByRole('form', { name: '新建文件夹' })).toBeNull()
    expect(screen.getByText('已新建文件夹「旅行」')).toBeInTheDocument()
    expect(await screen.findByText(USER_EMPTY_MESSAGE)).toBeInTheDocument()
    const travelPath = router.state.location.pathname

    await user.click(screen.getByRole('button', { name: '新建文件夹' }))
    form = screen.getByRole('form', { name: '新建文件夹' })
    await user.type(within(form).getByLabelText('名称'), '旅行')
    await user.click(within(form).getByRole('button', { name: '创建' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('已有同名的收藏文件夹')
    await user.click(within(form).getByRole('button', { name: '取消' }))

    await user.click(screen.getByRole('button', { name: '编辑文件夹' }))
    const editForm = screen.getByRole('form', { name: '编辑文件夹「旅行」' })
    await user.type(within(editForm).getByLabelText('名称'), '计划')
    await user.click(within(editForm).getByRole('button', { name: '保存' }))
    expect(await screen.findByRole('heading', { level: 2, name: '旅行计划' })).toBeInTheDocument()
    expect(updateSpy).toHaveBeenCalledWith(travelPath.split('/').at(-1), { name: '旅行计划' })
    expect(screen.getByText('已保存「旅行计划」')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '删除文件夹' }))
    const confirm = screen.getByRole('group', { name: '确认删除文件夹' })
    expect(confirm).toHaveTextContent('删除「旅行计划」？只解除其中 0 篇文章的收藏关系，文章本身不会被删除。')
    await user.click(within(confirm).getByRole('button', { name: '取消' }))
    expect(screen.queryByRole('group', { name: '确认删除文件夹' })).toBeNull()

    await user.click(screen.getByRole('button', { name: '删除文件夹' }))
    await user.click(screen.getByRole('button', { name: '确认删除' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/saved'))
    expect(await screen.findByRole('heading', { level: 2, name: '稍后阅读' })).toBeInTheDocument()
    expect(screen.getByText('已删除文件夹「旅行计划」')).toBeInTheDocument()
    await waitFor(() => expect(within(folderTabs()).getAllByRole('link')).toHaveLength(1))
  })

  it('SV3: writes a note (too long → error), shows it after saving; the reading list has no "remove" button', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    await api.saveToCollection(MOCK_SYSTEM_COLLECTION_ID, ARTICLE_ID)
    const noteSpy = vi.spyOn(api, 'updateCollectionNote')
    renderApp('/saved', { api })
    const card = await savedCard()

    expect(within(card).queryByRole('button', { name: '移出此文件夹' })).toBeNull()
    await user.click(within(card).getByRole('button', { name: '写备注' }))
    const textarea = within(card).getByLabelText('备注')
    expect(textarea).toHaveFocus()
    await user.paste('备'.repeat(2001))
    await user.click(within(card).getByRole('button', { name: '保存备注' }))
    expect(within(card).getByText('备注最多 2000 个字')).toBeInTheDocument()
    expect(noteSpy).not.toHaveBeenCalled()

    await user.clear(textarea)
    await user.type(textarea, ' 第二节最有用 ')
    await user.click(within(card).getByRole('button', { name: '保存备注' }))

    expect(await within(card).findByText('第二节最有用')).toBeInTheDocument()
    expect(noteSpy).toHaveBeenCalledWith(MOCK_SYSTEM_COLLECTION_ID, ARTICLE_ID, '第二节最有用')
    expect(within(card).getByRole('button', { name: '编辑备注' })).toBeInTheDocument()
    expect(screen.getByText('已保存备注')).toBeInTheDocument()
  })

  it('SV4: removes from a user folder, and undo brings the article back with its note', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    const research = await api.createCollection({ name: '研究', description: '' })
    await api.saveToCollection(research.id, ARTICLE_ID, '重要')
    renderApp(`/saved/${research.id}`, { api })
    const card = await savedCard()
    expect(within(card).getByText('重要')).toBeInTheDocument()

    await user.click(within(card).getByRole('button', { name: '移出此文件夹' }))

    expect(await screen.findByText(USER_EMPTY_MESSAGE)).toBeInTheDocument()
    expect(screen.getByText('已移出「研究」')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '撤销' }))

    const restoredCard = await savedCard()
    expect(await within(restoredCard).findByText('重要')).toBeInTheDocument()
    expect((await api.listCollectionItems(research.id))[0].note).toBe('重要')
  })
})
