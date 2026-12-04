/**
 * 概览 / Overview
 * 对话历史（阶段 3b）：从会话消息中挑出随请求发给后端的历史。后端不保存对话，模型靠这份历史理解多轮上下文。
 * 规则：跳过预设的演示回复（模板文字会干扰模型），保留用户消息与真实回复；只取最后 10 条；每条最多 4000 字
 * （与后端校验一致，超长的截断，避免整条请求被拒）。
 * Chat history (3b): picks the messages sent with each request, since the backend keeps no
 * conversation state. Demo replies are skipped; only the last 10 are kept; each is cut to 4000
 * characters to match the backend limit.
 *
 * 包含 / Contents
 * - MAX_HISTORY_MESSAGES、HISTORY_MESSAGE_MAX_CHARS：条数与单条字数上限。/ limits.
 * - buildChatHistory(messages, limit)：生成历史。/ build the history.
 */
import type { ChatHistoryMessage, ChatMessage } from '../services/types'

export const MAX_HISTORY_MESSAGES = 10
export const HISTORY_MESSAGE_MAX_CHARS = 4000

/**
 * 生成历史 / Build the history.
 * 输入 / Input: messages（会话中已有的消息，按时间顺序，不含正要发送的这条）、limit（默认 10）。
 * 输出 / Output: ChatHistoryMessage[]，保持原顺序。/ in the original order.
 * 步骤 / Steps
 * 1. 去掉演示回复。/ Drop demo replies.
 * 2. 取最后 limit 条。/ Keep the last `limit`.
 * 3. 只留角色与内容，内容按字符截到 4000。/ Keep role and content, cut to 4000 characters.
 */
export function buildChatHistory(messages: ChatMessage[], limit: number = MAX_HISTORY_MESSAGES): ChatHistoryMessage[] {
  const usableMessages = messages.filter((message) => !(message.role === 'assistant' && message.isDemo)) // 步骤 1
  const recentMessages = limit > 0 ? usableMessages.slice(-limit) : [] // 步骤 2 / Step 2
  return recentMessages.map((message) => ({
    role: message.role,
    content: Array.from(message.content).slice(0, HISTORY_MESSAGE_MAX_CHARS).join(''), // 步骤 3 / Step 3
  }))
}
