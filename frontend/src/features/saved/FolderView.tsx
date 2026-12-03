/**
 * 概览 / Overview
 * 单个收藏文件夹的内容（2f）：标题区（名称、说明；自建文件夹可编辑、两步删除）、文章列表（每篇下方挂 SavedItemExtras），
 * 以及"移出此文件夹"与撤销。SavedPage 用 key={folder.id} 渲染它，切换文件夹时编辑 / 确认状态自动重置。
 * One folder's view: the header (name, description; edit and two-step delete for user folders), the
 * article list with SavedItemExtras under each card, and remove-with-undo. SavedPage keys it by folder id,
 * so switching folders resets the editor and confirmation state.
 *
 * 包含 / Contents
 * - FolderView({ folder })。
 * - 内部 / Internal: showError(error)。
 */
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { StatusView } from '../../components/StatusView'
import { toCollectionChanges, type CollectionDraft } from '../../lib/collectionForms'
import { useCollectionItemMutations, useCollectionItems, useCollectionMutations } from '../../services/queries'
import type { Collection, CollectionItem } from '../../services/types'
import { toastStore } from '../../state/toastStore'
import { ArticleList } from '../feed/ArticleList'
import { CollectionForm } from './CollectionForm'
import styles from './Saved.module.css'
import { SavedItemExtras } from './SavedItemExtras'

interface FolderViewProps {
  folder: Collection
}

const SYSTEM_EMPTY_MESSAGE = '还没有收藏。点击内容旁的 ◇ 即可加入。'
const USER_EMPTY_MESSAGE = '这个文件夹还没有文章。在内容卡片上点"收藏到…"即可加入。'

/** 显示错误提示 / Show an error toast. */
function showError(error: unknown): void {
  toastStore.getState().showToast(error instanceof Error ? error.message : '操作没有成功，请重试')
}

/**
 * 文件夹内容 / Folder view.
 * 步骤 / Steps
 * 1. 读取该文件夹的文章；加载中 / 失败可重试 / 列表或空状态。/ Load the folder's items.
 * 2. 编辑（自建文件夹）：只提交改过的字段，没改直接收起；成功提示"已保存"。/ Edit sends only changes.
 * 3. 删除（自建文件夹）：删除文件夹 → 确认删除 → remove → 回到 /saved + 提示。/ Two-step delete, back to /saved.
 * 4. 移出：removeFromCollection → 提示"已移出「文件夹」"带撤销 → 撤销时重新加入并带回原备注。
 *    Remove with an undo that re-adds the article with its note.
 */
export function FolderView({ folder }: FolderViewProps) {
  const itemsQuery = useCollectionItems(folder.id)
  const { update, remove } = useCollectionMutations()
  const itemMutations = useCollectionItemMutations()
  const navigate = useNavigate()
  const [editing, setEditing] = useState(false)
  const [confirmingDelete, setConfirmingDelete] = useState(false)

  const itemsByArticleId = useMemo(
    () => new Map((itemsQuery.data ?? []).map((item) => [item.article.id, item])),
    [itemsQuery.data],
  )

  async function handleUpdate(draft: CollectionDraft) {
    const changes = toCollectionChanges({ name: folder.name, description: folder.description }, draft) // 步骤 2
    if (Object.keys(changes).length > 0) {
      const saved = await update.mutateAsync({ collectionId: folder.id, changes })
      toastStore.getState().showToast(`已保存「${saved.name}」`)
    }
    setEditing(false)
  }

  function handleDelete() {
    remove.mutate(folder.id, {
      onSuccess: () => {
        navigate('/saved', { replace: true }) // 步骤 3 / Step 3
        toastStore.getState().showToast(`已删除文件夹「${folder.name}」`)
      },
      onError: showError,
    })
  }

  function handleRemove(item: CollectionItem) {
    const variables = { collectionId: folder.id, articleId: item.article.id } // 步骤 4 / Step 4
    itemMutations.remove.mutate(variables, {
      onSuccess: () =>
        toastStore.getState().showToast(`已移出「${folder.name}」`, () =>
          itemMutations.restore.mutate({ ...variables, note: item.note }, { onError: showError }),
        ),
      onError: showError,
    })
  }

  function renderItems() {
    if (itemsQuery.isError) {
      // 步骤 1 / Step 1
      return <StatusView state="error" message="收藏加载失败。" onRetry={() => void itemsQuery.refetch()} />
    }
    if (itemsQuery.isPending) return <StatusView state="loading" message="正在加载收藏…" />
    return (
      <ArticleList
        articles={itemsQuery.data.map((item) => item.article)}
        emptyMessage={folder.isSystem ? SYSTEM_EMPTY_MESSAGE : USER_EMPTY_MESSAGE}
        renderExtra={(article) => {
          const item = itemsByArticleId.get(article.id)
          return item === undefined ? null : <SavedItemExtras collection={folder} item={item} onRemove={handleRemove} />
        }}
      />
    )
  }

  return (
    <div>
      <div className={styles.folderHeader}>
        <div className={styles.folderTitle}>
          <h2>{folder.name}</h2>
          <p className={styles.folderDescription}>
            {folder.isSystem ? '◇ 一键收藏的文章都在这里，永久保留。' : folder.description}
          </p>
        </div>
        {!folder.isSystem && (
          <div className={styles.folderActions}>
            <button
              type="button"
              className={styles.textButton}
              aria-expanded={editing}
              onClick={() => setEditing((current) => !current)}
            >
              编辑文件夹
            </button>
            {!confirmingDelete && (
              <button type="button" className={styles.textButton} onClick={() => setConfirmingDelete(true)}>
                删除文件夹
              </button>
            )}
          </div>
        )}
      </div>

      {confirmingDelete && (
        <div className={styles.confirm} role="group" aria-label="确认删除文件夹">
          <p>
            删除「{folder.name}」？只解除其中 {folder.itemCount} 篇文章的收藏关系，文章本身不会被删除。
          </p>
          <button
            type="button"
            className={`${styles.textButton} ${styles.dangerButton}`}
            disabled={remove.isPending}
            onClick={handleDelete}
          >
            确认删除
          </button>
          <button type="button" className={styles.textButton} onClick={() => setConfirmingDelete(false)}>
            取消
          </button>
        </div>
      )}

      {editing && (
        <CollectionForm
          formId={`collection-${folder.id}`}
          label={`编辑文件夹「${folder.name}」`}
          initialDraft={{ name: folder.name, description: folder.description }}
          submitLabel="保存"
          onSubmit={handleUpdate}
          onCancel={() => setEditing(false)}
        />
      )}

      {renderItems()}
    </div>
  )
}
