/**
 * 概览 / Overview
 * 确认卡的「确认执行」与「取消」（阶段 3c-2）。按顺序逐项执行，一项失败不影响后面的；每完成一项就把结果写进会话，
 * 卡片随之更新。执行期间切换会话或关闭面板不会中断。
 * Confirm and cancel for a confirmation card (3c-2). Actions run in order and one failure does not stop
 * the rest; each result is saved to the session as it arrives. Switching sessions or hiding the panel
 * does not interrupt the run.
 *
 * 包含 / Contents
 * - useProposalExecution(sessionId, messageId)：返回 { confirm, cancel }。
 */
import { useProposedActions } from '../../services/queries'
import type { ActionResult } from '../../services/types'
import { chatSessionStore, selectMessage } from '../../state/chatSessionStore'

/**
 * 确认卡操作 / Card actions.
 * 输入 / Input: sessionId、messageId —— 确认卡所在的消息。/ the message holding the card.
 * 输出 / Output
 * - confirm()：执行整张卡。/ run the whole card.
 * - cancel()：标为已取消，不发任何请求。/ mark as cancelled without any request.
 * 两者都只对"待确认"的卡生效，重复点击无效。/ Both only act on a pending card, so repeated clicks do nothing.
 */
export function useProposalExecution(sessionId: string, messageId: string) {
  const { run, refresh } = useProposedActions()
  const { updateProposalState } = chatSessionStore.getState()

  /** 待确认的卡片内容；不是待确认则为 null。/ The pending card's proposal, or null. */
  function pendingProposal() {
    const message = selectMessage(chatSessionStore.getState(), sessionId, messageId)
    if (message?.proposal === undefined || message.proposalState?.status !== 'pending') return null
    return message.proposal
  }

  /**
   * 确认执行 / Confirm.
   * 步骤 / Steps
   * 1. 不是待确认 → 不做事；否则立刻改为执行中（同步，防止重复点击）。/ Guard, then mark as executing.
   * 2. 逐项执行，记录成功或失败原因。/ Run each action and record its result.
   * 3. 改为已结束，刷新领域、信息源、信息流等数据。/ Mark as done and refresh affected data.
   */
  async function confirm(): Promise<void> {
    const proposal = pendingProposal() // 步骤 1 / Step 1
    if (proposal === null) return
    updateProposalState(sessionId, messageId, () => ({ status: 'executing', results: [] }))

    for (const action of proposal.actions) {
      let result: ActionResult // 步骤 2 / Step 2
      try {
        await run(action)
        result = { ok: true, message: null }
      } catch (error) {
        result = { ok: false, message: error instanceof Error ? error.message : '执行失败' }
      }
      updateProposalState(sessionId, messageId, (current) => ({ ...current, results: [...current.results, result] }))
    }

    updateProposalState(sessionId, messageId, (current) => ({ ...current, status: 'done' })) // 步骤 3 / Step 3
    refresh()
  }

  function cancel(): void {
    if (pendingProposal() === null) return
    updateProposalState(sessionId, messageId, () => ({ status: 'cancelled', results: [] }))
  }

  return { confirm, cancel }
}
