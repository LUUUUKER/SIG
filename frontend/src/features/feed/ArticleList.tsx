/**
 * 概览 / Overview
 * 文章列表：信息流与收藏页共用。为每张卡片计算「新」「更新」标记、收藏状态，并处理收藏、"与 sig 深聊"，
 * 以及"收藏到…"弹窗（2f：Dialog + CollectionPicker，一次只开一个）；收藏页可用 renderExtra 在卡片下方挂备注区。
 * Article list shared by the feed and collections pages: badges, saved state, saving, "discuss with sig",
 * and the "save to…" dialog; the collections page adds per-card extras via renderExtra.
 *
 * 包含 / Contents
 * - ArticleList({ articles, emptyMessage, renderExtra })。
 */
import { useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { Dialog } from '../../components/Dialog/Dialog'
import { StatusView } from '../../components/StatusView'
import { badgeFor } from '../../lib/badges'
import type { Article } from '../../services/types'
import { toastStore } from '../../state/toastStore'
import { useUiStore } from '../../state/uiStore'
import { useOpenChat } from '../chat/useOpenChat'
import { CollectionPicker } from '../collections/CollectionPicker'
import { ArticleCard } from './ArticleCard'
import { useSaveToggle } from './useSaveToggle'

interface ArticleListProps {
  articles: Article[]
  emptyMessage: string
  /** 每张卡片下方的附加内容（2f）。/ Extra content per card. */
  renderExtra?: (article: Article) => ReactNode
}

/**
 * 文章列表 / Article list.
 * 输入 / Input: articles、emptyMessage（列表为空时显示）、renderExtra（可选）。/ empty text and optional extras.
 * 步骤 / Steps
 * 1. 读取上次访问时间与看过的事件，用 badgeFor 算标记。/ Compute badges from visit data.
 * 2. 收藏：交给 useSaveToggle。/ Saving via useSaveToggle.
 * 3. 深聊：进入详情、打开助手并聚焦输入框、提示已关联。/ Discuss: open detail, open chat, focus input.
 * 4. 收藏到…：记下文章并打开弹窗；保存或取消后关闭。/ Save to…: open the picker dialog for the article.
 */
export function ArticleList({ articles, emptyMessage, renderExtra }: ArticleListProps) {
  const previousVisitAt = useUiStore((state) => state.previousVisitAt) // 步骤 1 / Step 1
  const seenClusters = useUiStore((state) => state.seenClusters)
  const { isSaved, toggleSaved } = useSaveToggle() // 步骤 2 / Step 2
  const openChat = useOpenChat()
  const navigate = useNavigate()
  const [pickerArticle, setPickerArticle] = useState<Article | null>(null) // 步骤 4 / Step 4

  if (articles.length === 0) return <StatusView state="empty" message={emptyMessage} />

  const previousVisit = previousVisitAt === null ? null : new Date(previousVisitAt)

  function discuss(article: Article) {
    navigate(`/article/${encodeURIComponent(article.id)}`) // 步骤 3 / Step 3
    openChat()
    toastStore.getState().showToast('已关联这篇文章，可以在右侧继续提问')
  }

  return (
    <div>
      {articles.map((article, index) => (
        <ArticleCard
          key={article.id}
          article={article}
          index={index}
          badge={badgeFor(article, previousVisit, seenClusters)}
          saved={isSaved(article.id)}
          onToggleSave={toggleSaved}
          onDiscuss={discuss}
          onPickCollections={setPickerArticle}
          extra={renderExtra?.(article)}
        />
      ))}
      {pickerArticle !== null && (
        <Dialog title="收藏到…" onClose={() => setPickerArticle(null)}>
          <CollectionPicker article={pickerArticle} onClose={() => setPickerArticle(null)} />
        </Dialog>
      )}
    </div>
  )
}
