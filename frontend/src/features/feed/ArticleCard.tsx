/**
 * 概览 / Overview
 * 文章卡片：序号、领域、类型、阅读时长、「新」「更新」标记、演示标注、标题（进入详情）、摘要、
 * 来源外链（新标签页，带安全属性）、"与 sig 深聊"、"收藏到…"（2f，打开文件夹选择）、◇ 收藏按钮（只管"稍后阅读"），
 * 以及可选的附加区 extra（2f，收藏页用来放备注）。
 * Article card: number, domain, type, reading time, new/update badge, demo marker, title (opens detail),
 * summary, external source link (new tab, safe rel), "discuss with sig", "save to…" (folder picker), the ◇
 * button (reading list only) and an optional extra area (notes on the collections page).
 *
 * 包含 / Contents
 * - ArticleCard({ article, index, badge, saved, onToggleSave, onDiscuss, onPickCollections, extra })。
 */
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { BADGE_LABELS, type Badge } from '../../lib/badges'
import { CONTENT_TYPE_LABELS } from '../../lib/contentTypes'
import type { Article } from '../../services/types'
import styles from './Feed.module.css'

interface ArticleCardProps {
  article: Article
  index: number
  badge: Badge
  saved: boolean
  onToggleSave: (article: Article) => void
  onDiscuss: (article: Article) => void
  /** 点"收藏到…"（2f）。/ "Save to…" clicked. */
  onPickCollections: (article: Article) => void
  /** 卡片正文下方的附加内容（2f，收藏页的备注区）。/ Extra content under the body. */
  extra?: ReactNode
}

/**
 * 文章卡片 / Article card.
 * 输入 / Input: article、index（从 0 开始，显示为 01）、badge、saved、三个回调、可选 extra。
 * 输出 / Output: <article>。收藏按钮用 aria-pressed 表示状态，名称随状态在"收藏文章/取消收藏"间切换。
 *                The save button exposes aria-pressed and switches its name between save/unsave.
 */
export function ArticleCard({
  article,
  index,
  badge,
  saved,
  onToggleSave,
  onDiscuss,
  onPickCollections,
  extra,
}: ArticleCardProps) {
  const source = article.sources[0]

  return (
    <article className={styles.story}>
      <span className={styles.number}>{String(index + 1).padStart(2, '0')}</span>
      <div>
        <div className={styles.meta}>
          <span className={styles.tag}>{article.domain.name}</span>
          <span>{CONTENT_TYPE_LABELS[article.contentType]}</span>
          <span>深读 {article.readingMinutes} 分钟</span>
          {badge !== null && (
            <span className={styles.badge} data-badge={badge}>
              {BADGE_LABELS[badge]}
            </span>
          )}
          {article.isDemo && <span className={styles.demo}>演示</span>}
        </div>
        <Link to={`/article/${encodeURIComponent(article.id)}`} className={styles.storyTitle}>
          {article.title}
        </Link>
        <p>{article.summary}</p>
        <div className={styles.storyFooter}>
          {source !== undefined && (
            <a href={source.url} target="_blank" rel="noopener noreferrer">
              {source.publisher} ↗
            </a>
          )}
          <button type="button" onClick={() => onDiscuss(article)}>
            与 sig 深聊 →
          </button>
          <button type="button" onClick={() => onPickCollections(article)}>
            收藏到…
          </button>
        </div>
        {extra}
      </div>
      <button
        type="button"
        className={styles.save}
        aria-pressed={saved}
        aria-label={saved ? '取消收藏' : '收藏文章'}
        title={saved ? '取消收藏' : '收藏文章'}
        onClick={() => onToggleSave(article)}
      >
        {saved ? '◆' : '◇'}
      </button>
    </article>
  )
}
