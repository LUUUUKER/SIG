/**
 * 概览 / Overview
 * 实现选择测试 HA4（2d-2）：VITE_SIG_API 为 'http' 时走真实后端（调用 fetch），其他值或未设置时用演示数据
 * （不发任何网络请求）。
 * Test HA4: 'http' selects the backend (calls fetch); any other value or unset selects the mock (no requests).
 */
import { afterEach, describe, expect, it, vi } from 'vitest'
import { selectApi } from './api'
import { MOCK_DOMAINS } from './mockData'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('selectApi', () => {
  it('HA4: "http" calls the backend through fetch', async () => {
    const fetchSpy = vi.fn<typeof fetch>(async () => new Response('[]', { status: 200 }))
    vi.stubGlobal('fetch', fetchSpy)

    expect(await selectApi('http').getDomains()).toEqual([])
    expect(fetchSpy).toHaveBeenCalledTimes(1)
    expect(String(fetchSpy.mock.calls[0][0])).toBe('/api/domains')
  })

  it.each([['mock'], [undefined], ['HTTP'], ['']])('HA4: %s uses the mock without network requests', async (mode) => {
    const fetchSpy = vi.fn<typeof fetch>()
    vi.stubGlobal('fetch', fetchSpy)

    const domains = await selectApi(mode).getDomains()

    expect(domains.map((domain) => domain.slug)).toEqual(MOCK_DOMAINS.map((domain) => domain.slug))
    expect(fetchSpy).not.toHaveBeenCalled()
  })
})
