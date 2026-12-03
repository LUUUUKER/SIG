/**
 * 概览 / Overview
 * 稍后阅读：显示系统文件夹"稍后阅读"里的文章（最近收藏在前），不受 24 小时窗口限制；没有收藏时显示空状态。
 * 多文件夹浏览在阶段 2f 加入。
 * Saved articles from the system folder "稍后阅读", most recent first, not limited by the 24h window;
 * empty state when none. Browsing other folders arrives in 2f.
 *
 * 包含 / Contents
 * - SavedPage()。
 */
import { useEffect } from 'react'
import { PageHeading } from '../../components/PageHeading'
import { StatusView } from '../../components/StatusView'
import { useCollectionItems, useSystemCollection } from '../../services/queries'
import { useUiStore } from '../../state/uiStore'
import { ArticleList } from '../feed/ArticleList'

/**
 * 稍后阅读 / Saved page.
 * 步骤 / Steps
 * 1. 设置阅读上下文。/ Set the reading context.
 * 2. 先取文件夹列表找到系统文件夹，再取其中的文章；任一步加载中 / 失败可重试 / 列表或空状态。
 *    Find the system folder, then load its items, with loading, retry and empty states.
 */
export function SavedPage() {
  const { systemCollection, query: collectionsQuery } = useSystemCollection()
  const items = useCollectionItems(systemCollection?.id ?? null)
  const setReadingContext = useUiStore((state) => state.setReadingContext)

  useEffect(() => {
    setReadingContext({ kind: 'feed', id: null, label: '稍后阅读' }) // 步骤 1 / Step 1
  }, [setReadingContext])

  function renderBody() {
    if (collectionsQuery.isError) {
      // 步骤 2 / Step 2
      return <StatusView state="error" message="收藏加载失败。" onRetry={() => void collectionsQuery.refetch()} />
    }
    if (items.isError) {
      return <StatusView state="error" message="收藏加载失败。" onRetry={() => void items.refetch()} />
    }
    if (collectionsQuery.isPending || items.isPending) return <StatusView state="loading" message="正在加载收藏…" />
    return (
      <ArticleList
        articles={items.data.map((item) => item.article)}
        emptyMessage="还没有收藏。点击内容旁的 ◇ 即可加入。"
      />
    )
  }

  return (
    <section>
      <PageHeading title="稍后阅读" />
      {renderBody()}
    </section>
  )
}
