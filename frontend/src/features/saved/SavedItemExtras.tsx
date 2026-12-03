/**
 * 概览 / Overview
 * 收藏页每篇文章下方的附加区（2f）：备注（有则显示，可"编辑备注"；没有则"写备注"），展开文本框保存；
 * 自建文件夹里另有"移出此文件夹"（移出与撤销由 FolderView 负责，因为移出后这一行会消失）。
 * Extras under each saved article: the note (show / edit / write) with an inline textarea, and in user
 * folders a "remove from this folder" button (FolderView owns removal and undo, since this row disappears).
 *
 * 包含 / Contents
 * - SavedItemExtras({ collection, item, onRemove })。
 */
import { useState, type FormEvent } from 'react'
import { validateNote } from '../../lib/collectionForms'
import { useCollectionItemMutations } from '../../services/queries'
import type { Collection, CollectionItem } from '../../services/types'
import { toastStore } from '../../state/toastStore'
import styles from './Saved.module.css'

interface SavedItemExtrasProps {
  /** 当前文件夹。/ the folder being viewed. */
  collection: Collection
  item: CollectionItem
  /** 点"移出此文件夹"时调用（只在自建文件夹显示）。/ Called by "remove from this folder" (user folders only). */
  onRemove: (item: CollectionItem) => void
}

/**
 * 收藏附加区 / Saved-item extras.
 * 步骤 / Steps
 * 1. 平时：显示备注与"编辑备注" / "写备注"；自建文件夹显示"移出此文件夹"。/ Show the note and actions.
 * 2. 编辑：文本框（初始为当前备注），打开时聚焦。/ Edit in a focused textarea.
 * 3. 保存：校验长度（超长显示错误）；没改直接收起；否则 updateNote → 收起 + 提示；失败显示说明，保持展开。
 *    Validate, skip unchanged, save, toast; keep the editor open on failure.
 */
export function SavedItemExtras({ collection, item, onRemove }: SavedItemExtrasProps) {
  const { updateNote } = useCollectionItemMutations()
  const [editing, setEditing] = useState(false)
  const [noteDraft, setNoteDraft] = useState(item.note)
  const [noteError, setNoteError] = useState<string | null>(null)
  const noteInputId = `note-${collection.id}-${item.article.id}`

  function startEditing() {
    setNoteDraft(item.note) // 步骤 2 / Step 2
    setNoteError(null)
    setEditing(true)
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const lengthError = validateNote(noteDraft) // 步骤 3 / Step 3
    if (lengthError !== null) {
      setNoteError(lengthError)
      return
    }
    const note = noteDraft.trim()
    if (note === item.note) {
      setEditing(false)
      return
    }
    try {
      await updateNote.mutateAsync({ collectionId: collection.id, articleId: item.article.id, note })
      setEditing(false)
      toastStore.getState().showToast(note === '' ? '已清空备注' : '已保存备注')
    } catch (error) {
      setNoteError(error instanceof Error ? error.message : '备注没有保存成功，请重试')
    }
  }

  if (editing) {
    return (
      <form className={styles.noteEditor} aria-label="编辑备注" noValidate onSubmit={(event) => void handleSave(event)}>
        <label htmlFor={noteInputId}>备注</label>
        <textarea
          id={noteInputId}
          rows={3}
          value={noteDraft}
          // 打开编辑时直接把光标放进文本框 / Put the caret in the textarea when editing starts
          autoFocus
          aria-invalid={noteError !== null}
          aria-describedby={noteError === null ? undefined : `${noteInputId}-error`}
          onChange={(event) => {
            setNoteDraft(event.target.value)
            setNoteError(null)
          }}
        />
        {noteError !== null && (
          <span id={`${noteInputId}-error`} className={styles.fieldError} role="alert">
            {noteError}
          </span>
        )}
        <div className={styles.formActions}>
          <button type="submit" className={styles.smallPrimaryButton} disabled={updateNote.isPending}>
            {updateNote.isPending ? '保存中…' : '保存备注'}
          </button>
          <button type="button" className={styles.textButton} onClick={() => setEditing(false)}>
            取消
          </button>
        </div>
      </form>
    )
  }

  return (
    <div className={styles.extras}>
      {item.note !== '' && (
        <p className={styles.note}>
          <span className={styles.noteLabel}>备注</span>
          {item.note}
        </p>
      )}
      <div className={styles.extraActions}>
        <button type="button" className={styles.textButton} onClick={startEditing}>
          {item.note === '' ? '写备注' : '编辑备注'}
        </button>
        {!collection.isSystem && (
          <button type="button" className={styles.textButton} onClick={() => onRemove(item)}>
            移出此文件夹
          </button>
        )}
      </div>
    </div>
  )
}
