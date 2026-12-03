/**
 * 概览 / Overview
 * 信息源管理测试 M5–M8（2e-2）：用完整应用渲染 /manage/sources，验证表格内容与排序、新建表单的校验与 409、
 * 编辑只提交改过的字段、启用开关、两步删除，以及归档领域后信息源变成"无标签"并出现提示。
 * Tests M5–M8: render /manage/sources in the full app and check the table and its order, create-form
 * validation and a 409, edits sending only changes, the enabled switch, two-step delete, and the
 * untagged flag after a domain is archived.
 *
 * 包含 / Contents
 * - 辅助 / Helpers: sourceTable()、sourceRow(name)、tableNames()。
 */
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { createTestApi, renderApp } from '../../test/testUtils'

const SORTED_DEMO_SOURCE_NAMES = [
  'Anthropic Engineering',
  'BFI',
  'Federal Register',
  'iFixit News',
  'Investor.gov',
  'NBA Stats',
  'Open Source Guides',
  'Stanford HAI',
]

/** 信息源表格 / The sources table. */
async function sourceTable(): Promise<HTMLElement> {
  return screen.findByRole('table', { name: '信息源' })
}

/** 表格里的信息源名称（按行顺序，第一格的名称部分）/ Source names in table order. */
async function tableNames(): Promise<string[]> {
  const rows = within(await sourceTable()).getAllByRole('row').slice(1) // 去掉表头 / skip the header
  return rows.map((row) => within(row).getAllByRole('cell')[0].firstElementChild?.textContent ?? '')
}

/** 名称为 name 的那一行 / The row whose name cell starts with name. */
function sourceRow(name: string): HTMLElement {
  const row = screen
    .getAllByRole('row')
    .find((candidate) => within(candidate).queryAllByRole('cell')[0]?.firstElementChild?.textContent === name)
  if (row === undefined) throw new Error(`找不到信息源行：${name}`)
  return row
}

describe('SourcesPanel', () => {
  it('M5: lists the demo sources sorted by name with kind, tag, fetch status and a safe external link', async () => {
    renderApp('/manage/sources')

    expect(await tableNames()).toEqual(SORTED_DEMO_SOURCE_NAMES)
    const table = await sourceTable()
    expect(within(table).getAllByRole('cell', { name: '网页' })).toHaveLength(8)
    expect(within(table).getAllByRole('cell', { name: '尚未抓取' })).toHaveLength(8)
    expect(within(table).getAllByRole('switch')).toHaveLength(8)
    expect(within(sourceRow('Stanford HAI')).getByText('AI')).toBeInTheDocument()
    expect(within(sourceRow('BFI')).getByText('影视')).toBeInTheDocument()
    expect(screen.getByRole('switch', { name: '启用「BFI」' })).toBeChecked()
    expect(screen.queryByText(/个信息源没有标签/)).toBeNull()

    const link = within(sourceRow('BFI')).getByRole('link', { name: 'https://www.bfi.org.uk/' })
    expect(link).toHaveAttribute('href', 'https://www.bfi.org.uk/')
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  })

  it('M6: validates the create form, creates a tagged source, and shows a duplicate-URL 409 in the form', async () => {
    const user = userEvent.setup()
    renderApp('/manage/sources')
    await sourceTable()

    await user.click(screen.getByRole('button', { name: '新建信息源' }))
    let form = screen.getByRole('form', { name: '新建信息源' })
    expect(within(form).getByLabelText('名称')).toHaveFocus()
    expect(within(form).getByLabelText('类型')).toHaveValue('web')

    await user.click(within(form).getByRole('button', { name: '创建' }))
    expect(within(form).getByText('请填写名称')).toBeInTheDocument()
    expect(within(form).getByText('请填写网址')).toBeInTheDocument()
    expect(within(form).getByText('请勾选 general，或至少选择一个领域')).toBeInTheDocument()

    await user.type(within(form).getByLabelText('名称'), 'Example Feed')
    await user.type(within(form).getByLabelText('网址'), 'example.com/feed.xml')
    await user.click(within(form).getByRole('checkbox', { name: 'AI' }))
    expect(within(form).queryByText('请勾选 general，或至少选择一个领域')).toBeNull()
    await user.click(within(form).getByRole('button', { name: '创建' }))
    expect(within(form).getByText('请填写以 http:// 或 https:// 开头的完整网址')).toBeInTheDocument()

    await user.clear(within(form).getByLabelText('网址'))
    await user.type(within(form).getByLabelText('网址'), 'https://example.com/feed.xml')
    await user.selectOptions(within(form).getByLabelText('类型'), 'rss')
    await user.click(within(form).getByRole('button', { name: '创建' }))

    await waitFor(() => expect(screen.queryByRole('form', { name: '新建信息源' })).toBeNull())
    await waitFor(async () => expect(await tableNames()).toContain('Example Feed'))
    expect(within(sourceRow('Example Feed')).getByText('AI')).toBeInTheDocument()
    expect(within(sourceRow('Example Feed')).getByText('RSS / Atom')).toBeInTheDocument()
    expect(screen.getByText('已新建信息源「Example Feed」')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '新建信息源' }))
    form = screen.getByRole('form', { name: '新建信息源' })
    await user.type(within(form).getByLabelText('名称'), 'Same Feed')
    await user.type(within(form).getByLabelText('网址'), 'https://EXAMPLE.com/feed.xml')
    await user.click(within(form).getByRole('checkbox', { name: 'general（任何领域都可收录）' }))
    await user.click(within(form).getByRole('button', { name: '创建' }))

    expect(await within(form).findByText('已有使用该 url 的信息源')).toBeInTheDocument()
    expect(screen.getByRole('form', { name: '新建信息源' })).toBeInTheDocument()
    expect(within(form).getByLabelText('名称')).toHaveValue('Same Feed')
  })

  it('M7: editing tags sends only the full domainIds list, and the switch saves enabled immediately', async () => {
    const user = userEvent.setup()
    const api = createTestApi()
    const updateSpy = vi.spyOn(api, 'updateSource')
    renderApp('/manage/sources', { api })
    await sourceTable()

    await user.click(screen.getByRole('button', { name: '编辑「Stanford HAI」' }))
    const form = screen.getByRole('form', { name: '编辑信息源「Stanford HAI」' })
    expect(within(form).getByLabelText('名称')).toHaveValue('Stanford HAI')
    expect(within(form).getByRole('checkbox', { name: 'AI' })).toBeChecked()
    await user.click(within(form).getByRole('checkbox', { name: 'AI' }))
    await user.click(within(form).getByRole('checkbox', { name: '科技' }))
    await user.click(within(form).getByRole('button', { name: '保存' }))

    await waitFor(() => expect(screen.queryByRole('form', { name: '编辑信息源「Stanford HAI」' })).toBeNull())
    expect(updateSpy).toHaveBeenCalledWith('mock-source-2', { domainIds: ['mock-domain-tech'] })
    await waitFor(() => expect(within(sourceRow('Stanford HAI')).getByText('科技')).toBeInTheDocument())
    expect(within(sourceRow('Stanford HAI')).queryByText('AI')).toBeNull()
    expect(screen.getByText('已保存「Stanford HAI」')).toBeInTheDocument()

    updateSpy.mockClear()
    await user.click(screen.getByRole('switch', { name: '启用「BFI」' }))

    expect(updateSpy).toHaveBeenCalledWith('mock-source-8', { enabled: false })
    await waitFor(() => expect(screen.getByRole('switch', { name: '启用「BFI」' })).not.toBeChecked())
    expect(await screen.findByText('已停用「BFI」')).toBeInTheDocument()
  })

  it('M8: delete needs confirmation (cancel keeps the row), and archiving a domain leaves its source untagged', async () => {
    const user = userEvent.setup()
    renderApp('/manage/sources')
    await sourceTable()

    await user.click(screen.getByRole('button', { name: '删除「NBA Stats」' }))
    expect(screen.getByRole('button', { name: '确认删除「NBA Stats」' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '取消删除「NBA Stats」' }))
    expect(screen.queryByRole('button', { name: '确认删除「NBA Stats」' })).toBeNull()
    expect(await tableNames()).toContain('NBA Stats')

    await user.click(screen.getByRole('button', { name: '删除「NBA Stats」' }))
    await user.click(screen.getByRole('button', { name: '确认删除「NBA Stats」' }))
    await waitFor(async () => expect(await tableNames()).not.toContain('NBA Stats'))
    expect(screen.getByText('已删除「NBA Stats」')).toBeInTheDocument()

    const tabs = screen.getByRole('navigation', { name: '管理分类' })
    await user.click(within(tabs).getByRole('link', { name: '领域' }))
    await user.click(await screen.findByRole('button', { name: '归档「影视」' }))
    await waitFor(() => expect(screen.queryByRole('button', { name: '归档「影视」' })).toBeNull())
    await user.click(within(tabs).getByRole('link', { name: '信息源' }))

    await sourceTable()
    await waitFor(() =>
      expect(within(sourceRow('BFI')).getByText('无标签：不会进入任何领域')).toBeInTheDocument(),
    )
    expect(screen.getByText('有 1 个信息源没有标签，不会进入任何领域。请编辑添加标签，或删除。')).toBeInTheDocument()
  })
})
