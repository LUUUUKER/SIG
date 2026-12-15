/**
 * 概览 / Overview
 * 更新状态测试 S30（4b-2）：失败原因——更新失败时记下后端的 errorMessage；发起失败时记下报错说明（不传则为 null）；
 * 重新发起或更新成功后清空。
 * Test S30: the failure reason is kept from the run or the start error, and cleared on a new run or success.
 */
import { describe, expect, it } from 'vitest'
import type { RefreshRun } from '../services/types'
import { createRefreshStore } from './refreshStore'

/** 一次已结束的更新 / A finished refresh run. */
function finishedRun(id: string, status: 'succeeded' | 'failed', errorMessage: string | null = null): RefreshRun {
  return {
    id,
    status,
    triggeredBy: 'manual',
    startedAt: '2026-12-14T10:00:00Z',
    finishedAt: '2026-12-14T10:02:00Z',
    newArticleCount: status === 'succeeded' ? 2 : 0,
    errorMessage,
  }
}

describe('refreshStore', () => {
  it('S30: keeps the failure reason until the next run or success', () => {
    const store = createRefreshStore()

    store.getState().beginRun('run-1', true)
    store.getState().completeRun(finishedRun('run-1', 'failed', '额度不足；已发布 2 篇，其余下次继续'))
    expect(store.getState().lastRunFailed).toBe(true)
    expect(store.getState().lastFailureMessage).toBe('额度不足；已发布 2 篇，其余下次继续')

    store.getState().beginRun('run-2', true)
    expect(store.getState().lastFailureMessage).toBeNull()

    store.getState().markStartFailed('真实模式需要配置模型')
    expect(store.getState().lastFailureMessage).toBe('真实模式需要配置模型')
    store.getState().markStartFailed()
    expect(store.getState().lastFailureMessage).toBeNull()

    store.getState().markStartFailed('暂时不可用')
    store.getState().completeRun(finishedRun('run-3', 'succeeded'))
    expect(store.getState().lastRunFailed).toBe(false)
    expect(store.getState().lastFailureMessage).toBeNull()
  })
})
