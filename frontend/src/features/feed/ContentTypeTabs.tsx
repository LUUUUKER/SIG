/**
 * 概览 / Overview
 * 内容类型切换：新闻 / 精选文章 / 名人动态，当前项 aria-pressed="true"。
 * Content type switch (news / long reads / people); the current one has aria-pressed="true".
 *
 * 包含 / Contents
 * - ContentTypeTabs({ value, onChange })。
 */
import { CONTENT_TYPE_CODES, CONTENT_TYPE_LABELS, type ContentTypeCode } from '../../lib/contentTypes'
import styles from './Feed.module.css'

interface ContentTypeTabsProps {
  value: ContentTypeCode
  onChange: (contentType: ContentTypeCode) => void
}

/** 内容类型切换 / Content type tabs. */
export function ContentTypeTabs({ value, onChange }: ContentTypeTabsProps) {
  return (
    <div className={styles.tabs} role="group" aria-label="内容类型">
      {CONTENT_TYPE_CODES.map((contentType) => (
        <button
          key={contentType}
          type="button"
          aria-pressed={contentType === value}
          onClick={() => onChange(contentType)}
        >
          {CONTENT_TYPE_LABELS[contentType]}
        </button>
      ))}
    </div>
  )
}
