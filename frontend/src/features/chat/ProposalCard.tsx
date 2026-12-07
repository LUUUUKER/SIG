/**
 * 概览 / Overview
 * 确认卡（阶段 3c-2）：sig 想修改领域或信息源时，在回复下方列出要做的修改，用户点「确认执行」才会执行。
 * 不可恢复的项标红；被后端拦下的项单独列出原因；执行后逐项显示 ✓ / ✗ 与失败原因，卡片变为只读。
 * Confirmation card (3c-2): lists the changes sig wants to make; nothing runs until the user confirms.
 * Irreversible items are red, refused items are listed with reasons, and after execution each item shows
 * ✓ / ✗ and the card is read-only.
 *
 * 包含 / Contents
 * - describeProposalState(actionCount, proposalState)：状态文字。/ the status text.
 * - ProposalCard({ sessionId, messageId, proposal, proposalState })。
 */
import { useRef } from 'react'
import type { ChatProposal, ProposalState } from '../../services/types'
import { useProposalExecution } from './useProposalExecution'
import styles from './Chat.module.css'

/**
 * 状态文字 / Status text.
 * 输入 / Input: actionCount（可执行的项数）、proposalState。
 * 输出 / Output: 例如"确认后才会执行""正在执行…（1/3）""2 项成功，1 项失败"。
 */
function describeProposalState(actionCount: number, { status, results }: ProposalState): string {
  if (status === 'pending') return '确认后才会执行'
  if (status === 'cancelled') return '已取消，没有做任何修改'
  if (status === 'executing') return `正在执行…（${results.length}/${actionCount}）`
  const failedCount = results.filter((result) => !result.ok).length
  return failedCount === 0 ? '已全部执行' : `${results.length - failedCount} 项成功，${failedCount} 项失败`
}

interface ProposalCardProps {
  sessionId: string
  messageId: string
  proposal: ChatProposal
  proposalState: ProposalState
}

/**
 * 确认卡 / Confirmation card.
 * 输入 / Input: 所在会话与消息的 ID、卡片内容与状态。/ session and message ids, the proposal and its state.
 * 输出 / Output: 一张卡片。/ the card.
 * 步骤 / Steps
 * 1. 列出可执行的项（不可恢复的标红），有结果的显示 ✓ / ✗ 与原因。/ List the actions with any results.
 * 2. 列出被拦下的项与原因。/ List refused items.
 * 3. 有可执行的项时显示状态；待确认时显示两个按钮。/ Show the status, plus the buttons while pending.
 *    点击后按钮消失，先把焦点移到状态文字，键盘用户不会丢失位置。/ Focus moves to the status text on click.
 */
export function ProposalCard({ sessionId, messageId, proposal, proposalState }: ProposalCardProps) {
  const { confirm, cancel } = useProposalExecution(sessionId, messageId)
  const statusRef = useRef<HTMLParagraphElement>(null)
  const { actions, rejected } = proposal

  function handleConfirm() {
    statusRef.current?.focus()
    void confirm()
  }

  function handleCancel() {
    statusRef.current?.focus()
    cancel()
  }

  return (
    <div className={styles.proposal} role="group" aria-label="sig 提出的修改">
      {actions.length > 0 && (
        <ol aria-label="要执行的修改">
          {actions.map((action, index) => {
            const result = proposalState.results[index] // 步骤 1 / Step 1
            return (
              <li key={index} data-irreversible={action.irreversible}>
                {action.summary}
                {result !== undefined && (
                  <span
                    className={styles.proposalMark}
                    role="img"
                    aria-label={result.ok ? '成功' : '失败'}
                    data-ok={result.ok}
                  >
                    {result.ok ? '✓' : '✗'}
                  </span>
                )}
                {result?.message != null && <span className={styles.proposalFailure}>{result.message}</span>}
              </li>
            )
          })}
        </ol>
      )}

      {rejected.length > 0 && (
        <>
          {/* 步骤 2 / Step 2 */}
          <p className={styles.proposalRejectedTitle}>以下修改无法执行：</p>
          <ul aria-label="无法执行的修改">
            {rejected.map((item, index) => (
              <li key={index}>
                {item.summary}
                <span className={styles.proposalReason}>{item.reason}</span>
              </li>
            ))}
          </ul>
        </>
      )}

      {actions.length > 0 && (
        <>
          {/* 步骤 3 / Step 3 */}
          <p className={styles.proposalStatus} role="status" ref={statusRef} tabIndex={-1}>
            {describeProposalState(actions.length, proposalState)}
          </p>
          {proposalState.status === 'pending' && (
            <div className={styles.proposalActions}>
              <button type="button" className={styles.proposalConfirm} onClick={handleConfirm}>
                确认执行
              </button>
              <button type="button" onClick={handleCancel}>
                取消
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
