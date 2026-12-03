/**
 * 概览 / Overview
 * 收藏页（2f，/saved 与 /saved/:folderId）：标题"收藏"、文件夹标签（带篇数，/saved 为系统文件夹"稍后阅读"）、
 * "新建文件夹"表单（建好后跳到新文件夹），以及当前文件夹的内容（FolderView，按文件夹 id 重置状态）。
 * 网址里的文件夹不存在时显示 404。收藏的文章不受 24 小时窗口限制。
 * Collections page: heading, folder tabs with counts (/saved is the system folder "稍后阅读"), a create
 * form that navigates to the new folder, and the current folder (FolderView, keyed by id). Unknown folder
 * ids show the 404 page. Saved articles ignore the 24h window.
 *
 * 包含 / Contents
 * - SavedPage()。
 * - 内部 / Internal: folderPath(folder)。
 */
import { useEffect, useState } from 'react'
import { NavLink, useNavigate, useParams } from 'react-router'
import { PageHeading } from '../../components/PageHeading'
import { StatusView } from '../../components/StatusView'
import { emptyCollectionDraft, type CollectionDraft } from '../../lib/collectionForms'
import { useCollectionMutations, useCollections } from '../../services/queries'
import type { Collection } from '../../services/types'
import { toastStore } from '../../state/toastStore'
import { useUiStore } from '../../state/uiStore'
import { NotFoundPage } from '../notFound/NotFoundPage'
import { CollectionForm } from './CollectionForm'
import { FolderView } from './FolderView'
import styles from './Saved.module.css'

/** 文件夹网址：系统文件夹为 /saved，其余为 /saved/:id / Folder URL. */
function folderPath(folder: Collection): string {
  return folder.isSystem ? '/saved' : `/saved/${encodeURIComponent(folder.id)}`
}

/**
 * 收藏页 / Collections page.
 * 步骤 / Steps
 * 1. 读取文件夹列表；按网址找到当前文件夹（没有 folderId → 系统文件夹）；找不到 → 404。
 *    Load folders and resolve the current one; unknown id → 404.
 * 2. 设置阅读上下文"收藏 · 文件夹名"。/ Set the reading context.
 * 3. 新建文件夹：表单提交 → create → 跳到新文件夹 + 提示。/ Create, then navigate to it.
 * 4. 渲染文件夹标签与当前文件夹内容。/ Render the tabs and the folder view.
 */
export function SavedPage() {
  const { folderId } = useParams()
  const collectionsQuery = useCollections()
  const { create } = useCollectionMutations()
  const navigate = useNavigate()
  const setReadingContext = useUiStore((state) => state.setReadingContext)
  const [creating, setCreating] = useState(false)

  const folders = collectionsQuery.data
  const currentFolder =
    folders === undefined
      ? undefined
      : folders.find((folder) => (folderId === undefined ? folder.isSystem : folder.id === folderId)) // 步骤 1
  const contextLabel = currentFolder === undefined ? '收藏' : `收藏 · ${currentFolder.name}`

  useEffect(() => {
    setReadingContext({ kind: 'feed', id: null, label: contextLabel }) // 步骤 2 / Step 2
  }, [contextLabel, setReadingContext])

  async function handleCreate(draft: CollectionDraft) {
    const created = await create.mutateAsync(draft) // 步骤 3 / Step 3
    setCreating(false)
    navigate(folderPath(created))
    toastStore.getState().showToast(`已新建文件夹「${created.name}」`)
  }

  if (collectionsQuery.isError) {
    return (
      <section>
        <PageHeading title="收藏" />
        <StatusView state="error" message="收藏加载失败。" onRetry={() => void collectionsQuery.refetch()} />
      </section>
    )
  }
  if (folders === undefined) {
    return (
      <section>
        <PageHeading title="收藏" />
        <StatusView state="loading" message="正在加载收藏…" />
      </section>
    )
  }
  if (currentFolder === undefined) return <NotFoundPage />

  return (
    <section>
      <PageHeading title="收藏" />
      <nav className={styles.folderBar} aria-label="收藏文件夹">
        {folders.map((folder) => (
          <NavLink
            key={folder.id}
            to={folderPath(folder)}
            end
            className={({ isActive }) => `${styles.folderTab} ${isActive ? styles.activeFolderTab : ''}`}
            aria-label={`${folder.name}（${folder.itemCount} 篇）`}
          >
            {folder.name}
            <span className={styles.count}>{folder.itemCount}</span>
          </NavLink>
        ))}
        <button
          type="button"
          className={styles.newFolderButton}
          aria-expanded={creating}
          onClick={() => setCreating((current) => !current)}
        >
          <span aria-hidden="true">＋ </span>新建文件夹
        </button>
      </nav>

      {creating && (
        <CollectionForm
          formId="collection-new"
          label="新建文件夹"
          initialDraft={emptyCollectionDraft()}
          submitLabel="创建"
          onSubmit={handleCreate}
          onCancel={() => setCreating(false)}
        />
      )}

      <FolderView key={currentFolder.id} folder={currentFolder} />
    </section>
  )
}
