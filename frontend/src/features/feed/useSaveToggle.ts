/**
 * 概览 / Overview
 * 收藏切换（界面层）："◇ 一键收藏"存进系统文件夹"稍后阅读"。包装 useToggleCollectionItem，并负责提示条与
 * "是否已收藏"的判断。多文件夹的"收藏到…"在阶段 2f 加入。
 * Save toggle for the UI: the ◇ button saves into the system folder "稍后阅读". Wraps
 * useToggleCollectionItem and adds toasts and an "is saved" lookup. Multi-folder saving arrives in 2f.
 *
 * 包含 / Contents
 * - useSaveToggle()：返回 { isSaved(articleId), toggleSaved(article) }。
 */
import { useCallback, useMemo } from 'react'
import { useCollectionItems, useSystemCollection, useToggleCollectionItem } from '../../services/queries'
import type { Article } from '../../services/types'
import { toastStore } from '../../state/toastStore'

/**
 * 收藏切换 / Save toggle.
 * 输出 / Output
 * - isSaved(articleId)：根据系统文件夹里的文章（含乐观更新）判断。/ based on the system folder's items.
 * - toggleSaved(article)：切换状态；成功提示结果，失败提示已恢复；系统文件夹尚未加载时提示稍后再试。
 *   Toggle with success / failure toasts; asks to retry while the system folder is still loading.
 */
export function useSaveToggle() {
  const { systemCollection } = useSystemCollection()
  const systemCollectionId = systemCollection?.id ?? null
  const itemsQuery = useCollectionItems(systemCollectionId)
  const { mutate } = useToggleCollectionItem()

  const savedIds = useMemo(() => new Set((itemsQuery.data ?? []).map((item) => item.article.id)), [itemsQuery.data])

  const isSaved = useCallback((articleId: string) => savedIds.has(articleId), [savedIds])

  const toggleSaved = useCallback(
    (article: Article) => {
      if (systemCollectionId === null) {
        toastStore.getState().showToast('收藏夹还在加载，请稍后再试')
        return
      }
      const saved = !savedIds.has(article.id)
      mutate(
        { collectionId: systemCollectionId, article, saved },
        {
          onSuccess: () => toastStore.getState().showToast(saved ? '已加入稍后阅读' : '已取消收藏'),
          onError: () => toastStore.getState().showToast('收藏没有成功，已恢复原状态，请重试'),
        },
      )
    },
    [mutate, savedIds, systemCollectionId],
  )

  return { isSaved, toggleSaved }
}
