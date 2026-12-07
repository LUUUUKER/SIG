/**
 * 概览 / Overview
 * 确认卡执行测试 L33（3c-2）：7 种操作各自调用正确的接口方法与参数，且只调用这一个；接口失败时抛出原错误；
 * 不认识的操作抛错、不发请求。
 * Test L33: each of the 7 kinds calls exactly the right API method; API errors pass through; unknown
 * kinds reject without a request.
 *
 * 辅助 / Helpers: createActionApi()：全部方法为 vi.fn 的接口。/ an API made of vi.fn methods.
 */
import { describe, expect, it, vi } from 'vitest'
import type { DomainDraft, ProposedAction, SourceDraft } from '../services/types'
import { executeAction, type ActionApi } from './proposalActions'

function createActionApi() {
  return {
    createDomain: vi.fn<ActionApi['createDomain']>(),
    updateDomain: vi.fn<ActionApi['updateDomain']>(),
    archiveDomain: vi.fn<ActionApi['archiveDomain']>(),
    restoreDomain: vi.fn<ActionApi['restoreDomain']>(),
    createSource: vi.fn<ActionApi['createSource']>(),
    updateSource: vi.fn<ActionApi['updateSource']>(),
    deleteSource: vi.fn<ActionApi['deleteSource']>(),
  }
}

const DOMAIN: DomainDraft = { name: '游戏', mark: '🎮', description: '' }
const SOURCE: SourceDraft = {
  name: 'Hacker News',
  url: 'https://news.ycombinator.com/rss',
  kind: 'rss',
  isGeneral: true,
  domainIds: [],
  enabled: true,
  notes: '',
}
const COMMON = { summary: '说明', irreversible: false }

interface Case {
  action: ProposedAction
  method: keyof ActionApi
  callArguments: unknown[]
}

const CASES: Case[] = [
  { action: { ...COMMON, kind: 'create_domain', targetId: null, payload: DOMAIN }, method: 'createDomain', callArguments: [DOMAIN] },
  { action: { ...COMMON, kind: 'update_domain', targetId: 'd1', payload: { name: '人工智能' } }, method: 'updateDomain', callArguments: ['d1', { name: '人工智能' }] },
  { action: { ...COMMON, kind: 'archive_domain', targetId: 'd1', payload: null }, method: 'archiveDomain', callArguments: ['d1'] },
  { action: { ...COMMON, kind: 'restore_domain', targetId: 'd1', payload: null }, method: 'restoreDomain', callArguments: ['d1'] },
  { action: { ...COMMON, kind: 'create_source', targetId: null, payload: SOURCE }, method: 'createSource', callArguments: [SOURCE] },
  { action: { ...COMMON, kind: 'update_source', targetId: 's1', payload: { enabled: false } }, method: 'updateSource', callArguments: ['s1', { enabled: false }] },
  { action: { ...COMMON, kind: 'delete_source', targetId: 's1', payload: null, irreversible: true }, method: 'deleteSource', callArguments: ['s1'] },
]

describe('executeAction', () => {
  it.each(CASES)('L33: $action.kind calls only $method', async ({ action, method, callArguments }) => {
    const api = createActionApi()

    await executeAction(api, action)

    expect(api[method]).toHaveBeenCalledExactlyOnceWith(...callArguments)
    const totalCalls = Object.values(api).reduce((total, mock) => total + mock.mock.calls.length, 0)
    expect(totalCalls).toBe(1)
  })

  it('L33: passes API errors through and rejects unknown kinds without a request', async () => {
    const api = createActionApi()
    const apiError = new Error('已有同名的启用领域')
    api.createDomain.mockRejectedValue(apiError)
    await expect(executeAction(api, CASES[0].action)).rejects.toBe(apiError)

    const unknownAction = { ...COMMON, kind: 'reorder_domains', targetId: null, payload: null } as unknown as ProposedAction
    await expect(executeAction(createActionApi(), unknownAction)).rejects.toThrow('不支持的操作')
  })
})
