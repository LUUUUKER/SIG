/**
 * 概览 / Overview
 * 领域管理测试 M1–M4（2e-1）：用完整应用（含左栏与提示条）渲染 /manage/domains，验证排序、新建、编辑、
 * 归档与撤销，以及左栏随之更新。
 * Tests M1–M4: render /manage/domains in the full app (sidebar and toasts included) and check ordering,
 * creating, editing, archiving with undo, and that the sidebar follows.
 */
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { MOCK_DOMAINS } from '../../services/mockData'
import { createTestApi, renderApp } from '../../test/testUtils'

/** 启用领域表格 / The active-domain table. */
async function domainTable(): Promise<HTMLElement> {
  return screen.findByRole('table', { name: '启用的领域' })
}

/** 表格里的领域名称（按行顺序）/ Domain names in table order. */
async function tableNames(): Promise<string[]> {
  const rows = within(await domainTable()).getAllByRole('row').slice(1) // 去掉表头 / skip the header
  return rows.map((row) => within(row).getAllByRole('cell')[2].textContent ?? '')
}

/** 左栏领域链接文字 / Sidebar domain link texts. */
function sidebarDomainNames(): string[] {
  const nav = screen.getByRole('navigation', { name: 'DOMAINS' })
  return within(nav)
    .queryAllByRole('link')
    .map((link) => link.textContent ?? '')
}

describe('DomainsPanel', () => {
  it('M1: lists domains in order, disables edge buttons, and moving down reorders the table and sidebar', async () => {
    const user = userEvent.setup()
    renderApp('/manage/domains')

    expect(await tableNames()).toEqual(MOCK_DOMAINS.map((domain) => domain.name))
    expect(screen.getByRole('button', { name: '上移「AI」' })).toBeDisabled()
    expect(screen.getByRole('button', { name: '下移「影视」' })).toBeDisabled()
    expect(screen.getByRole('cell', { name: 'us-china' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '下移「AI」' }))

    await waitFor(async () => expect((await tableNames()).slice(0, 2)).toEqual(['科技', 'AI']))
    await waitFor(() => expect(sidebarDomainNames().slice(0, 2)).toEqual(['⌘科技', '✳AI']))
  })

  it('M2: validates the create form, then adds the domain to the table and sidebar', async () => {
    const user = userEvent.setup()
    renderApp('/manage/domains')
    await domainTable()

    await user.click(screen.getByRole('button', { name: '新建领域' }))
    const form = screen.getByRole('form', { name: '新建领域' })
    expect(within(form).getByLabelText('名称')).toHaveFocus()
    expect(within(form).getByLabelText('符号')).toHaveValue('◇')

    await user.click(within(form).getByRole('button', { name: '创建' }))
    expect(within(form).getByText('请填写名称')).toBeInTheDocument()

    await user.type(within(form).getByLabelText('名称'), 'Board Games')
    expect(within(form).queryByText('请填写名称')).toBeNull()
    await user.click(within(form).getByRole('button', { name: '创建' }))

    await waitFor(() => expect(screen.queryByRole('form', { name: '新建领域' })).toBeNull())
    await waitFor(async () => expect((await tableNames()).at(-1)).toBe('Board Games'))
    expect(screen.getByRole('cell', { name: 'board-games' })).toBeInTheDocument()
    await waitFor(() => expect(sidebarDomainNames().at(-1)).toBe('◇Board Games'))
    expect(screen.getByText('已新建领域「Board Games」')).toBeInTheDocument()
  })

  it('M3: edit sends only changed fields, closes without a request when unchanged, and shows a 409 in the form', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    const updateSpy = vi.spyOn(api, 'updateDomain')
    renderApp('/manage/domains', { api })
    await domainTable()

    await user.click(screen.getByRole('button', { name: '编辑「AI」' }))
    const aiForm = screen.getByRole('form', { name: '编辑领域「AI」' })
    expect(within(aiForm).getByLabelText('名称')).toHaveValue('AI')
    await user.type(within(aiForm).getByLabelText('说明'), '人工智能与模型')
    await user.click(within(aiForm).getByRole('button', { name: '保存' }))
    await waitFor(() => expect(screen.queryByRole('form', { name: '编辑领域「AI」' })).toBeNull())
    expect(updateSpy).toHaveBeenCalledWith('mock-domain-ai', { description: '演示领域人工智能与模型' })
    expect(await screen.findByRole('cell', { name: '演示领域人工智能与模型' })).toBeInTheDocument()

    updateSpy.mockClear()
    await user.click(screen.getByRole('button', { name: '编辑「金融」' }))
    await user.click(within(screen.getByRole('form', { name: '编辑领域「金融」' })).getByRole('button', { name: '保存' }))
    expect(screen.queryByRole('form', { name: '编辑领域「金融」' })).toBeNull()
    expect(updateSpy).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: '编辑「科技」' }))
    const techForm = screen.getByRole('form', { name: '编辑领域「科技」' })
    await user.clear(within(techForm).getByLabelText('名称'))
    await user.type(within(techForm).getByLabelText('名称'), 'AI')
    await user.click(within(techForm).getByRole('button', { name: '保存' }))
    expect(await within(techForm).findByRole('alert')).toHaveTextContent('已有同名的启用领域')
    expect(screen.getByRole('form', { name: '编辑领域「科技」' })).toBeInTheDocument()
  })

  it('M4: archiving hides the domain from the table and sidebar, and undo restores it', async () => {
    const user = userEvent.setup()
    renderApp('/manage/domains')
    await domainTable()
    await waitFor(() => expect(sidebarDomainNames()).toContain('◌体育'))

    await user.click(screen.getByRole('button', { name: '归档「体育」' }))

    await waitFor(async () => expect(await tableNames()).not.toContain('体育'))
    await waitFor(() => expect(sidebarDomainNames()).not.toContain('◌体育'))
    expect(screen.getByText('已归档（1）')).toBeInTheDocument()
    expect(within(screen.getByRole('list', { name: '已归档的领域' })).getByText('体育')).toBeInTheDocument()
    expect(screen.getByText('已归档「体育」')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '撤销' }))

    await waitFor(async () => expect(await tableNames()).toContain('体育'))
    await waitFor(() => expect(sidebarDomainNames()).toContain('◌体育'))
    expect(screen.queryByText(/^已归档（/)).toBeNull()
  })
})
