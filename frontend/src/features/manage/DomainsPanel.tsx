/**
 * 概览 / Overview
 * 领域管理（2e-1，/manage/domains）：启用领域表格（顺序 ↑↓、符号、名称、slug、说明、编辑 / 归档）、新建表单、
 * 行下展开的编辑表单，以及底部折叠的"已归档（N）"（可恢复）。归档可撤销：直接执行并弹出"已归档「X」· 撤销"。
 * 不做乐观更新：表格以服务器返回为准；失败时用提示条说明原因。
 * Domain management: the active-domain table (↑↓ order, mark, name, slug, description, edit / archive),
 * a create form, an inline edit form below the row, and a collapsed "已归档（N）" list with restore.
 * Archiving runs immediately with an undo toast. No optimistic updates; failures show a toast.
 *
 * 包含 / Contents
 * - DomainsPanel()。
 * - 内部 / Internal: EditorState、toDraft(domain)、moveIds(ids, index, offset)。
 */
import { useState } from 'react'
import { StatusView } from '../../components/StatusView'
import { emptyDomainDraft, toDomainChanges, type DomainDraft } from '../../lib/manageForms'
import { useAllDomains, useDomainMutations } from '../../services/queries'
import type { DomainInfo } from '../../services/types'
import { toastStore } from '../../state/toastStore'
import { DomainForm } from './DomainForm'
import styles from './Manage.module.css'

/** 当前打开的表单：新建、编辑某个领域，或没有。/ The open form: create, edit one domain, or none. */
type EditorState = { mode: 'create' } | { mode: 'edit'; domainId: string } | null

const TABLE_COLUMN_COUNT = 6

/** 领域 → 表单值 / Domain → form values. */
function toDraft(domain: DomainInfo): DomainDraft {
  return { name: domain.name, mark: domain.mark, description: domain.description }
}

/**
 * 交换相邻位置 / Swap with a neighbour.
 * 输入 / Input: ids、index（要移动的位置）、offset（-1 上移，+1 下移）。输出 / Output: 新的 id 顺序。
 */
function moveIds(ids: string[], index: number, offset: -1 | 1): string[] {
  const reordered = [...ids]
  const target = index + offset
  ;[reordered[index], reordered[target]] = [reordered[target], reordered[index]]
  return reordered
}

/** 显示错误提示 / Show an error toast. */
function showError(error: unknown): void {
  toastStore.getState().showToast(error instanceof Error ? error.message : '操作没有成功，请重试')
}

/**
 * 领域管理面板 / Domain management panel.
 * 步骤 / Steps
 * 1. 读取全部领域：加载中 / 失败可重试；拆成启用与已归档两组（接口已按顺序返回）。
 *    Load all domains with loading / retry; split into active and archived.
 * 2. 新建：表单提交 → create → 收起表单 + 提示。/ Create → close + toast.
 * 3. 编辑：只提交改过的字段；没有改动直接收起。/ Edit sends only changed fields; no change just closes.
 * 4. 上移 / 下移：交换相邻后提交完整顺序（进行中禁用按钮）。/ Swap and submit the full order.
 * 5. 归档：成功后提示并可撤销（撤销 = 恢复）；正在编辑它则收起表单。/ Archive with an undo toast.
 * 6. 恢复：成功提示；名称被占用等失败显示原因。/ Restore, toasting the result.
 */
export function DomainsPanel() {
  const domainsQuery = useAllDomains()
  const { create, update, archive, restore, reorder } = useDomainMutations()
  const [editor, setEditor] = useState<EditorState>(null)

  if (domainsQuery.isPending) return <StatusView state="loading" message="正在加载领域…" /> // 步骤 1 / Step 1
  if (domainsQuery.isError) {
    return <StatusView state="error" message="领域加载失败。" onRetry={() => void domainsQuery.refetch()} />
  }
  const activeDomains = domainsQuery.data.filter((domain) => domain.archivedAt === null)
  const archivedDomains = domainsQuery.data.filter((domain) => domain.archivedAt !== null)

  async function handleCreate(draft: DomainDraft) {
    const created = await create.mutateAsync(draft) // 步骤 2 / Step 2
    setEditor(null)
    toastStore.getState().showToast(`已新建领域「${created.name}」`)
  }

  async function handleUpdate(domain: DomainInfo, draft: DomainDraft) {
    const changes = toDomainChanges(toDraft(domain), draft) // 步骤 3 / Step 3
    if (Object.keys(changes).length > 0) {
      const saved = await update.mutateAsync({ domainId: domain.id, changes })
      toastStore.getState().showToast(`已保存「${saved.name}」`)
    }
    setEditor(null)
  }

  function handleMove(index: number, offset: -1 | 1) {
    const orderedIds = moveIds(
      activeDomains.map((domain) => domain.id),
      index,
      offset,
    ) // 步骤 4 / Step 4
    reorder.mutate(orderedIds, { onError: showError })
  }

  function handleRestore(domain: DomainInfo) {
    restore.mutate(domain.id, {
      onSuccess: () => toastStore.getState().showToast(`已恢复「${domain.name}」`), // 步骤 6 / Step 6
      onError: showError,
    })
  }

  function handleArchive(domain: DomainInfo) {
    archive.mutate(domain.id, {
      onSuccess: () => {
        // 步骤 5 / Step 5
        setEditor((current) => (current?.mode === 'edit' && current.domainId === domain.id ? null : current))
        toastStore.getState().showToast(`已归档「${domain.name}」`, () => handleRestore(domain))
      },
      onError: showError,
    })
  }

  return (
    <div>
      <div className={styles.toolbar}>
        <p className={styles.intro}>
          领域决定信息流的板块。SIG 会参考每个领域的"说明"把内容归类；归档后，该领域及其文章会被隐藏，可随时恢复。
        </p>
        <button
          type="button"
          className={styles.primaryButton}
          onClick={() => setEditor({ mode: 'create' })}
          disabled={editor?.mode === 'create'}
        >
          新建领域
        </button>
      </div>

      {editor?.mode === 'create' && (
        <DomainForm
          formId="domain-new"
          label="新建领域"
          initialDraft={emptyDomainDraft()}
          submitLabel="创建"
          onSubmit={handleCreate}
          onCancel={() => setEditor(null)}
        />
      )}

      <table className={styles.table} aria-label="启用的领域">
        <thead>
          <tr>
            <th scope="col">顺序</th>
            <th scope="col">符号</th>
            <th scope="col">名称</th>
            <th scope="col">标识</th>
            <th scope="col">说明</th>
            <th scope="col">操作</th>
          </tr>
        </thead>
        <tbody>
          {activeDomains.map((domain, index) => {
            const editing = editor?.mode === 'edit' && editor.domainId === domain.id
            return [
              <tr key={domain.id}>
                <td data-label="顺序">
                  <div className={styles.orderButtons}>
                    <button
                      type="button"
                      aria-label={`上移「${domain.name}」`}
                      disabled={index === 0 || reorder.isPending}
                      onClick={() => handleMove(index, -1)}
                    >
                      ↑
                    </button>
                    <button
                      type="button"
                      aria-label={`下移「${domain.name}」`}
                      disabled={index === activeDomains.length - 1 || reorder.isPending}
                      onClick={() => handleMove(index, 1)}
                    >
                      ↓
                    </button>
                  </div>
                </td>
                <td data-label="符号" className={styles.markCell}>
                  {domain.mark}
                </td>
                <td data-label="名称" className={styles.nameCell}>
                  {domain.name}
                </td>
                <td data-label="标识" className={styles.slugCell}>
                  {domain.slug}
                </td>
                <td data-label="说明" className={styles.descriptionCell}>
                  {domain.description === '' ? <span className={styles.muted}>—</span> : domain.description}
                </td>
                <td data-label="操作">
                  <div className={styles.rowActions}>
                    <button
                      type="button"
                      className={styles.textButton}
                      aria-label={`编辑「${domain.name}」`}
                      aria-expanded={editing}
                      onClick={() => setEditor(editing ? null : { mode: 'edit', domainId: domain.id })}
                    >
                      编辑
                    </button>
                    <button
                      type="button"
                      className={styles.textButton}
                      aria-label={`归档「${domain.name}」`}
                      disabled={archive.isPending}
                      onClick={() => handleArchive(domain)}
                    >
                      归档
                    </button>
                  </div>
                </td>
              </tr>,
              editing && (
                <tr key={`${domain.id}-editor`} className={styles.editorRow}>
                  <td colSpan={TABLE_COLUMN_COUNT}>
                    <DomainForm
                      formId={`domain-${domain.id}`}
                      label={`编辑领域「${domain.name}」`}
                      initialDraft={toDraft(domain)}
                      submitLabel="保存"
                      onSubmit={(draft) => handleUpdate(domain, draft)}
                      onCancel={() => setEditor(null)}
                    />
                  </td>
                </tr>
              ),
            ]
          })}
        </tbody>
      </table>
      {activeDomains.length === 0 && <StatusView state="empty" message="还没有启用的领域。点击「新建领域」开始。" />}

      {archivedDomains.length > 0 && (
        <details className={styles.archived}>
          <summary>已归档（{archivedDomains.length}）</summary>
          <ul aria-label="已归档的领域">
            {archivedDomains.map((domain) => (
              <li key={domain.id}>
                <span className={styles.markCell}>{domain.mark}</span>
                <span className={styles.nameCell}>{domain.name}</span>
                <span className={styles.slugCell}>{domain.slug}</span>
                <button
                  type="button"
                  className={styles.textButton}
                  aria-label={`恢复「${domain.name}」`}
                  disabled={restore.isPending}
                  onClick={() => handleRestore(domain)}
                >
                  恢复
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}
