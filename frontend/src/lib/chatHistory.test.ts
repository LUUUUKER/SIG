/**
 * 概览 / Overview
 * 对话历史测试 L32（3b）：跳过演示回复、保留用户消息与真实回复、只取最后 10 条且顺序不变、超长截到 4000 字、
 * 只输出角色与内容。
 * Test L32: demo replies skipped, last 10 kept in order, long content cut to 4000, only role and content.
 */
import { describe, expect, it } from 'vitest'
import type { ChatMessage } from '../services/types'
import { HISTORY_MESSAGE_MAX_CHARS, MAX_HISTORY_MESSAGES, buildChatHistory } from './chatHistory'

const CONTEXT = { kind: 'feed' as const, id: null, label: '为你精选' }

/** 一条消息 / One message. */
function message(index: number, role: ChatMessage['role'], content: string, isDemo = false): ChatMessage {
  return { id: `m${index}`, role, content, contextRef: CONTEXT, createdAt: '2026-12-03T00:00:00Z', isDemo }
}

describe('buildChatHistory', () => {
  it('L32: skips demo replies, keeps the last 10 in order, cuts long content, keeps only role and content', () => {
    const messages: ChatMessage[] = [message(0, 'user', '问 0'), message(1, 'assistant', '演示回复', true)]
    for (let index = 1; index <= 6; index += 1) {
      messages.push(message(index * 2, 'user', `问 ${index}`), message(index * 2 + 1, 'assistant', `答 ${index}`))
    }

    const history = buildChatHistory(messages)

    expect(MAX_HISTORY_MESSAGES).toBe(10)
    expect(history).toHaveLength(10)
    expect(history[0]).toEqual({ role: 'user', content: '问 2' })
    expect(history.at(-1)).toEqual({ role: 'assistant', content: '答 6' })
    expect(history.some((item) => item.content === '演示回复')).toBe(false)

    expect(buildChatHistory([])).toEqual([])
    expect(buildChatHistory([message(0, 'user', '问'), message(1, 'assistant', '答')], 1)).toEqual([
      { role: 'assistant', content: '答' },
    ])

    const longContent = '长'.repeat(HISTORY_MESSAGE_MAX_CHARS + 5)
    expect(buildChatHistory([message(0, 'assistant', longContent)])[0].content).toBe('长'.repeat(4000))
  })
})
