/**
 * 概览 / Overview
 * 信息源管理（2e-2，/manage/sources）：信息源表格（名称与网址、类型、标签、启用开关、上次抓取、编辑 / 删除）、
 * 新建表单、行下展开的编辑表单。既不 general 也没有标签的信息源（通常因领域被归档）在标签列标出"无标签"，
 * 表格上方提示数量。启用开关点一下即保存；删除需要再确认一次。不做乐观更新，以服务器结果为准。
 * Source management: the table (name + URL, kind, tags, enabled switch, last fetch, edit / delete), a
 * create form and an inline edit form. Untagged sources are flagged in the tags column and counted above
 * the table. The switch saves on click; deleting needs a second click. No optimistic updates.
 *
 * 包含 / Contents
 * - SourcesPanel()。
 * - 内部 / Internal: EditorState、toDraft(source)、isUntagged(source)、showError(error)。
 */
import { useState } from 'react'
import { StatusView } from '../../components/StatusView'
import {
  describeFetchStatus,
  emptySourceDraft,
  SOURCE_KIND_LABELS,
  toSourceChanges,
  type SourceDraft,
} from '../../lib/sourceForms'
import { useDomains, useSourceMutations, useSources } from '../../services/queries'
import type { SourceInfo } from '../../services/types'
import { toastStore } from '../../state/toastStore'
import styles from './Manage.module.css'
import { SourceForm } from './SourceForm'

/** 当前打开的表单 / The open form. */
type EditorState = { mode: 'create' } | { mode: 'edit'; sourceId: string } | null

const TABLE_COLUMN_COUNT = 6

/** 信息源 → 表单值 / Source → form values. */
function toDraft(source: SourceInfo): SourceDraft {
  return {
    name: source.name,
    url: source.url,
    kind: source.kind,
    isGeneral: source.isGeneral,
    domainIds: source.domains.map((tag) => tag.id),
    enabled: source.enabled,
    notes: source.notes,
  }
}

/** 既不 general 也没有领域标签 / Neither general nor tagged. */
function isUntagged(source: SourceInfo): boolean {
  return !source.isGeneral && source.domains.length === 0
}

/** 显示错误提示 / Show an error toast. */
function showError(error: unknown): void {
  toastStore.getState().showToast(error instanceof Error ? error.message : '操作没有成功，请重试')
}

/**
 * 信息源管理面板 / Source management panel.
 * 步骤 / Steps
 * 1. 读取信息源与启用领域（勾选框用）：加载中 / 失败可重试。/ Load sources and active domains.
 * 2. 新建：表单提交 → create → 收起 + 提示。/ Create → close + toast.
 * 3. 编辑：只提交改过的字段（标签变了给完整列表）；没改直接收起。/ Edit sends only changes.
 * 4. 启用开关：update { enabled }，该行保存期间禁用；成功提示已启用 / 已停用。/ Toggle enabled.
 * 5. 删除：第一次点进入确认；确认后 remove，成功提示并收起它的编辑表单。/ Two-step delete.
 */
export function SourcesPanel() {
  const sourcesQuery = useSources()
  const domainsQuery = useDomains()
  const { create, update, remove } = useSourceMutations()
  const [editor, setEditor] = useState<EditorState>(null)
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)
  // "上次抓取"以打开页面的时刻为准（渲染中不直接调用 new Date()）。/ Fetch times relative to when the page opened.
  const [openedAt] = useState(() => new Date())

  if (sourcesQuery.isError || domainsQuery.isError) {
    // 步骤 1 / Step 1
    const retry = () => {
      if (sourcesQuery.isError) void sourcesQuery.refetch()
      if (domainsQuery.isError) void domainsQuery.refetch()
    }
    return <StatusView state="error" message="信息源加载失败。" onRetry={retry} />
  }
  if (sourcesQuery.isPending || domainsQuery.isPending) {
    return <StatusView state="loading" message="正在加载信息源…" />
  }
  const sources = sourcesQuery.data
  const activeDomains = domainsQuery.data
  const untaggedCount = sources.filter(isUntagged).length
  const togglingSourceId = update.isPending ? (update.variables?.sourceId ?? null) : null

  async function handleCreate(draft: SourceDraft) {
    const created = await create.mutateAsync(draft) // 步骤 2 / Step 2
    setEditor(null)
    toastStore.getState().showToast(`已新建信息源「${created.name}」`)
  }

  async function handleUpdate(source: SourceInfo, draft: SourceDraft) {
    const changes = toSourceChanges(toDraft(source), draft) // 步骤 3 / Step 3
    if (Object.keys(changes).length > 0) {
      const saved = await update.mutateAsync({ sourceId: source.id, changes })
      toastStore.getState().showToast(`已保存「${saved.name}」`)
    }
    setEditor(null)
  }

  function handleToggleEnabled(source: SourceInfo, enabled: boolean) {
    update.mutate(
      { sourceId: source.id, changes: { enabled } }, // 步骤 4 / Step 4
      {
        onSuccess: () => toastStore.getState().showToast(`${enabled ? '已启用' : '已停用'}「${source.name}」`),
        onError: showError,
      },
    )
  }

  function handleDelete(source: SourceInfo) {
    remove.mutate(source.id, {
      onSuccess: () => {
        // 步骤 5 / Step 5
        setConfirmDeleteId(null)
        setEditor((current) => (current?.mode === 'edit' && current.sourceId === source.id ? null : current))
        toastStore.getState().showToast(`已删除「${source.name}」`)
      },
      onError: showError,
    })
  }

  return (
    <div>
      <div className={styles.toolbar}>
        <p className={styles.intro}>
          信息源是 SIG 抓取内容的地方。每个信息源标为 general，或带上领域标签作为分类提示；关闭"启用"后不再抓取。
        </p>
        <button
          type="button"
          className={styles.primaryButton}
          onClick={() => setEditor({ mode: 'create' })}
          disabled={editor?.mode === 'create'}
        >
          新建信息源
        </button>
      </div>

      {untaggedCount > 0 && (
        <p className={styles.warning} role="status">
          有 {untaggedCount} 个信息源没有标签，不会进入任何领域。请编辑添加标签，或删除。
        </p>
      )}

      {editor?.mode === 'create' && (
        <SourceForm
          formId="source-new"
          label="新建信息源"
          initialDraft={emptySourceDraft()}
          activeDomains={activeDomains}
          submitLabel="创建"
          onSubmit={handleCreate}
          onCancel={() => setEditor(null)}
        />
      )}

      <table className={styles.table} aria-label="信息源">
        <thead>
          <tr>
            <th scope="col">名称</th>
            <th scope="col">类型</th>
            <th scope="col">标签</th>
            <th scope="col">启用</th>
            <th scope="col">上次抓取</th>
            <th scope="col">操作</th>
          </tr>
        </thead>
        <tbody>
          {sources.map((source) => {
            const editing = editor?.mode === 'edit' && editor.sourceId === source.id
            const confirming = confirmDeleteId === source.id
            return [
              <tr key={source.id}>
                <td data-label="名称">
                  <span className={styles.nameCell}>{source.name}</span>
                  <a className={styles.sourceUrl} href={source.url} target="_blank" rel="noopener noreferrer">
                    {source.url}
                  </a>
                </td>
                <td data-label="类型">{SOURCE_KIND_LABELS[source.kind]}</td>
                <td data-label="标签">
                  <div className={styles.chips}>
                    {source.isGeneral && <span className={`${styles.chip} ${styles.generalChip}`}>general</span>}
                    {source.domains.map((tag) => (
                      <span key={tag.id} className={styles.chip}>
                        {tag.name}
                      </span>
                    ))}
                    {isUntagged(source) && (
                      <span className={`${styles.chip} ${styles.warningChip}`}>无标签：不会进入任何领域</span>
                    )}
                  </div>
                </td>
                <td data-label="启用">
                  <input
                    type="checkbox"
                    role="switch"
                    className={styles.switch}
                    aria-label={`启用「${source.name}」`}
                    checked={source.enabled}
                    disabled={togglingSourceId === source.id}
                    onChange={(event) => handleToggleEnabled(source, event.target.checked)}
                  />
                </td>
                <td data-label="上次抓取" className={styles.muted}>
                  {describeFetchStatus(source, openedAt)}
                </td>
                <td data-label="操作">
                  <div className={styles.rowActions}>
                    <button
                      type="button"
                      className={styles.textButton}
                      aria-label={`编辑「${source.name}」`}
                      aria-expanded={editing}
                      onClick={() => setEditor(editing ? null : { mode: 'edit', sourceId: source.id })}
                    >
                      编辑
                    </button>
                    {confirming ? (
                      <>
                        <button
                          type="button"
                          className={`${styles.textButton} ${styles.dangerButton}`}
                          aria-label={`确认删除「${source.name}」`}
                          disabled={remove.isPending}
                          onClick={() => handleDelete(source)}
                        >
                          确认删除
                        </button>
                        <button
                          type="button"
                          className={styles.textButton}
                          aria-label={`取消删除「${source.name}」`}
                          onClick={() => setConfirmDeleteId(null)}
                        >
                          取消
                        </button>
                      </>
                    ) : (
                      <button
                        type="button"
                        className={styles.textButton}
                        aria-label={`删除「${source.name}」`}
                        onClick={() => setConfirmDeleteId(source.id)}
                      >
                        删除
                      </button>
                    )}
                  </div>
                </td>
              </tr>,
              editing && (
                <tr key={`${source.id}-editor`} className={styles.editorRow}>
                  <td colSpan={TABLE_COLUMN_COUNT}>
                    <SourceForm
                      formId={`source-${source.id}`}
                      label={`编辑信息源「${source.name}」`}
                      initialDraft={toDraft(source)}
                      activeDomains={activeDomains}
                      submitLabel="保存"
                      onSubmit={(draft) => handleUpdate(source, draft)}
                      onCancel={() => setEditor(null)}
                    />
                  </td>
                </tr>
              ),
            ]
          })}
        </tbody>
      </table>
      {sources.length === 0 && <StatusView state="empty" message="还没有信息源。点击「新建信息源」开始。" />}
    </div>
  )
}
