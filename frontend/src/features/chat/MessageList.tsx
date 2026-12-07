/**
 * 概览 / Overview
 * 消息列表：显示当前会话的消息；用户消息标注"关联：<上下文>"；回复下方列出引用（3b：「[n] 标题」链到站内文章页，
 * 有原文时附「原文 ↗」新窗口打开），基于演示数据的回复附提示；sig 提出修改时显示确认卡（3c-2）；
 * 回复中显示提示；失败显示错误与重试。
 * 新消息或状态变化时自动滚动到底部。
 * Message list for the active session: user messages show "关联：<context>"; replies list their
 * citations (3b: "[n] title" links to the article page, plus "原文 ↗" in a new tab) and a note when
 * based on demo data, or a confirmation card when sig proposes changes (3c-2); a replying indicator and
 * an error with retry. Scrolls to the bottom on changes.
 *
 * 包含 / Contents
 * - DEMO_CONTENT_NOTE：基于演示数据的提示。/ the demo-data note.
 * - CitationList({ citations })：引用列表（3b）。/ citation list (3b).
 * - MessageList({ session, onRetry })。
 */
import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import type { ChatSession } from '../../state/chatSessionStore'
import type { ChatCitation } from '../../services/types'
import { ProposalCard } from './ProposalCard'
import styles from './Chat.module.css'

export const DEMO_CONTENT_NOTE = '本回答基于演示数据，不是真实新闻'

/**
 * 引用列表 / Citation list.
 * 输入 / Input: citations（按正文中首次出现的顺序）。/ in order of first appearance.
 * 输出 / Output: <ol aria-label="引用">；每项为站内文章链接，有原文链接时再加「原文 ↗」。
 */
function CitationList({ citations }: { citations: ChatCitation[] }) {
  return (
    <ol className={styles.citations} aria-label="引用">
      {citations.map((citation) => (
        <li key={citation.index}>
          <Link to={`/article/${encodeURIComponent(citation.articleId)}`}>
            [{citation.index}] {citation.title}
          </Link>
          {citation.url !== null && (
            <a
              className={styles.citationSource}
              href={citation.url}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`原文：${citation.title}`}
            >
              原文 ↗
            </a>
          )}
        </li>
      ))}
    </ol>
  )
}

interface MessageListProps {
  session: ChatSession
  onRetry: (sessionId: string) => void
}

/**
 * 消息列表 / Message list.
 * 输入 / Input: session、onRetry。
 * 输出 / Output: 可滚动的消息区。/ the scrollable message area.
 * 步骤 / Steps
 * 1. 渲染消息（用户消息带关联上下文；回复带引用、演示数据提示与确认卡）。
 *    Render messages with context, citations, notes and confirmation cards.
 * 2. 按状态显示"正在回复"或"错误 + 重试"。/ Show replying or error + retry.
 * 3. 消息数或状态变化后滚到底部。/ Scroll to the bottom after changes.
 */
export function MessageList({ session, onRetry }: MessageListProps) {
  const scrollAreaRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const scrollArea = scrollAreaRef.current // 步骤 3 / Step 3
    if (scrollArea !== null) scrollArea.scrollTop = scrollArea.scrollHeight
  }, [session.messages.length, session.status])

  return (
    <div className={styles.messages} ref={scrollAreaRef}>
      <div className={styles.assistantLabel}>YOUR PERSONAL EDITOR</div>
      {session.messages.map((message) => (
        // 步骤 1 / Step 1
        <div key={message.id} className={`${styles.message} ${styles[message.role]}`}>
          {message.role === 'user' && (
            <span className={styles.messageContext}>关联：{message.contextRef.label}</span>
          )}
          {message.content}
          {message.citations !== undefined && message.citations.length > 0 && (
            <CitationList citations={message.citations} />
          )}
          {message.usesDemoContent === true && <p className={styles.demoContentNote}>{DEMO_CONTENT_NOTE}</p>}
          {message.proposal !== undefined && message.proposalState !== undefined && (
            <ProposalCard
              sessionId={session.id}
              messageId={message.id}
              proposal={message.proposal}
              proposalState={message.proposalState}
            />
          )}
        </div>
      ))}
      {session.status === 'replying' && (
        <p className={styles.replying} role="status">
          sig 正在回复…
        </p>
      )}
      {session.status === 'error' && (
        <div className={styles.error} role="alert">
          <span>{session.errorMessage ?? '回复失败'}</span>
          <button type="button" onClick={() => onRetry(session.id)}>
            重试
          </button>
        </div>
      )}
    </div>
  )
}
