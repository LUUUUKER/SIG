/**
 * 概览 / Overview
 * "收藏到…"选择器（2f，放在通用 Dialog 里）：列出全部文件夹的勾选框（打开时读取这篇文章当前所在文件夹作为初始勾选），
 * 底部可当场新建文件夹（建好自动勾上）；点"保存"一次提交全部勾选（PUT /api/articles/:id/collections），
 * 没有改动则直接关闭；点"取消"什么都不改。失败时说明显示在弹窗顶部，弹窗保持打开。
 * "Save to…" picker shown inside Dialog: checkboxes for every folder (initially the article's current
 * folders), an inline "new folder" field that auto-checks the created folder, and one request on save
 * (none when unchanged). Cancel changes nothing; failures show at the top and keep the dialog open.
 *
 * 包含 / Contents
 * - CollectionPicker({ article, onClose })。
 * - 内部 / Internal: sameIdSet(a, b)、errorMessage(error, fallback)。
 */
import { useState, type FormEvent, type KeyboardEvent } from 'react'
import { StatusView } from '../../components/StatusView'
import { validateCollectionDraft } from '../../lib/collectionForms'
import {
  useArticleCollections,
  useCollectionMutations,
  useCollections,
  useSetArticleCollections,
} from '../../services/queries'
import type { Article } from '../../services/types'
import { toastStore } from '../../state/toastStore'
import styles from './Collections.module.css'

interface CollectionPickerProps {
  article: Article
  /** 保存成功或取消后调用（由父组件卸载弹窗）。/ Called after saving or cancelling. */
  onClose: () => void
}

/** 两组 ID 是否相同（忽略顺序）/ Same ids regardless of order. */
function sameIdSet(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((id) => b.includes(id))
}

/** 错误说明 / Error text. */
function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

/**
 * "收藏到…"选择器 / Save-to picker.
 * 步骤 / Steps
 * 1. 读取文件夹列表与这篇文章所在文件夹；加载中 / 失败可重试。/ Load folders and memberships.
 * 2. 勾选：在本地记录（未改动前沿用服务器的初始勾选）。/ Track checks locally (server state until edited).
 * 3. 新建文件夹：校验名称 → createCollection → 自动勾上、清空输入；重名等错误显示在输入框下。
 *    Create a folder, auto-check it; show errors under the input.
 * 4. 保存：与初始相同 → 直接关闭；否则 setArticleCollections → 关闭 + 提示；失败显示在顶部。
 *    Save: close if unchanged; otherwise one request, then close and toast.
 */
export function CollectionPicker({ article, onClose }: CollectionPickerProps) {
  const collectionsQuery = useCollections()
  const membershipQuery = useArticleCollections(article.id)
  const setArticleCollections = useSetArticleCollections()
  const { create } = useCollectionMutations()
  const [editedIds, setEditedIds] = useState<string[] | null>(null)
  const [newFolderName, setNewFolderName] = useState('')
  const [newFolderError, setNewFolderError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const newFolderInputId = `collection-picker-new-${article.id}`

  if (collectionsQuery.isError || membershipQuery.isError) {
    // 步骤 1 / Step 1
    const retry = () => {
      if (collectionsQuery.isError) void collectionsQuery.refetch()
      if (membershipQuery.isError) void membershipQuery.refetch()
    }
    return <StatusView state="error" message="收藏夹读取失败。" onRetry={retry} />
  }
  if (collectionsQuery.isPending || membershipQuery.isPending) {
    return <StatusView state="loading" message="正在读取收藏夹…" />
  }
  const folders = collectionsQuery.data
  const initialIds = membershipQuery.data
  const checkedIds = editedIds ?? initialIds // 步骤 2 / Step 2

  function toggleFolder(folderId: string, checked: boolean) {
    setEditedIds(checked ? [...checkedIds, folderId] : checkedIds.filter((id) => id !== folderId))
  }

  async function createFolder() {
    const errors = validateCollectionDraft({ name: newFolderName, description: '' }) // 步骤 3 / Step 3
    if (errors.name !== undefined) {
      setNewFolderError(errors.name)
      return
    }
    try {
      const created = await create.mutateAsync({ name: newFolderName.trim(), description: '' })
      setEditedIds([...checkedIds, created.id])
      setNewFolderName('')
      setNewFolderError(null)
    } catch (error) {
      setNewFolderError(errorMessage(error, '新建没有成功，请重试'))
    }
  }

  function handleNewFolderKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key !== 'Enter') return
    event.preventDefault() // 回车新建文件夹，而不是提交整个弹窗 / Enter creates the folder, not the dialog
    void createFolder()
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (sameIdSet(checkedIds, initialIds)) {
      onClose() // 步骤 4 / Step 4
      return
    }
    setFormError(null)
    try {
      const resultIds = await setArticleCollections.mutateAsync({ articleId: article.id, collectionIds: checkedIds })
      onClose()
      toastStore
        .getState()
        .showToast(resultIds.length > 0 ? `已保存到 ${resultIds.length} 个文件夹` : '已从所有文件夹移出')
    } catch (error) {
      setFormError(errorMessage(error, '保存没有成功，请重试'))
    }
  }

  return (
    <form className={styles.picker} aria-label="选择收藏文件夹" noValidate onSubmit={(event) => void handleSave(event)}>
      <p className={styles.pickerArticle}>{article.title}</p>
      {formError !== null && (
        <p className={styles.formError} role="alert">
          {formError}
        </p>
      )}
      <fieldset className={styles.folderChoices}>
        <legend className="visually-hidden">收藏文件夹</legend>
        {folders.map((folder) => (
          <div key={folder.id} className={styles.folderChoice}>
            <label>
              <input
                type="checkbox"
                checked={checkedIds.includes(folder.id)}
                onChange={(event) => toggleFolder(folder.id, event.target.checked)}
              />
              {folder.name}
            </label>
            <span className={styles.count}>{folder.itemCount} 篇</span>
          </div>
        ))}
      </fieldset>
      <div className={styles.newFolder}>
        <label htmlFor={newFolderInputId}>新建文件夹</label>
        <div className={styles.newFolderRow}>
          <input
            id={newFolderInputId}
            type="text"
            value={newFolderName}
            placeholder="文件夹名称"
            aria-invalid={newFolderError !== null}
            aria-describedby={newFolderError === null ? undefined : `${newFolderInputId}-error`}
            onChange={(event) => {
              setNewFolderName(event.target.value)
              setNewFolderError(null)
            }}
            onKeyDown={handleNewFolderKeyDown}
          />
          <button type="button" className={styles.secondaryButton} disabled={create.isPending} onClick={() => void createFolder()}>
            新建
          </button>
        </div>
        {newFolderError !== null && (
          <span id={`${newFolderInputId}-error`} className={styles.fieldError} role="alert">
            {newFolderError}
          </span>
        )}
      </div>
      <div className={styles.actions}>
        <button type="submit" className={styles.primaryButton} disabled={setArticleCollections.isPending}>
          {setArticleCollections.isPending ? '保存中…' : '保存'}
        </button>
        <button type="button" className={styles.textButton} onClick={onClose} disabled={setArticleCollections.isPending}>
          取消
        </button>
      </div>
    </form>
  )
}
