/**
 * 概览 / Overview
 * 信息源表单规则测试 L27–L29（2e-2）：表单校验、"只取改过的字段"（标签按集合比较）、"上次抓取"的显示文字。
 * Tests L27–L29: draft validation, change diffing (tags compared as sets) and the last-fetch text.
 */
import { describe, expect, it } from 'vitest'
import {
  describeFetchStatus,
  emptySourceDraft,
  toSourceChanges,
  validateSourceDraft,
  type SourceDraft,
} from './sourceForms'

const VALID_DRAFT: SourceDraft = {
  name: 'Example Feed',
  url: 'https://example.com/feed.xml',
  kind: 'rss',
  isGeneral: false,
  domainIds: ['d-ai'],
  enabled: true,
  notes: '',
}

describe('validateSourceDraft', () => {
  it('L27: reports each invalid field and accepts general-only or tagged drafts', () => {
    expect(validateSourceDraft(VALID_DRAFT)).toEqual({})
    expect(validateSourceDraft({ ...VALID_DRAFT, isGeneral: true, domainIds: [] })).toEqual({})
    expect(emptySourceDraft()).toMatchObject({ kind: 'web', enabled: true, isGeneral: false, domainIds: [] })

    expect(validateSourceDraft({ ...VALID_DRAFT, name: '  ' })).toEqual({ name: '请填写名称' })
    expect(validateSourceDraft({ ...VALID_DRAFT, name: '名'.repeat(65) })).toEqual({ name: '名称最多 64 个字' })
    expect(validateSourceDraft({ ...VALID_DRAFT, url: '' })).toEqual({ url: '请填写网址' })
    for (const badUrl of ['ftp://example.com/feed', 'example.com/feed', 'https://']) {
      expect(validateSourceDraft({ ...VALID_DRAFT, url: badUrl })).toEqual({
        url: '请填写以 http:// 或 https:// 开头的完整网址',
      })
    }
    expect(validateSourceDraft({ ...VALID_DRAFT, url: ' http://example.com ' })).toEqual({})
    expect(validateSourceDraft({ ...VALID_DRAFT, domainIds: [] })).toEqual({ tags: '请勾选 general，或至少选择一个领域' })
    expect(validateSourceDraft({ ...VALID_DRAFT, notes: '备'.repeat(2001) })).toEqual({ notes: '备注最多 2000 个字' })
  })
})

describe('toSourceChanges', () => {
  it('L28: returns only changed fields; tag order alone is not a change; changed tags send the full list', () => {
    const original: SourceDraft = { ...VALID_DRAFT, domainIds: ['d-ai', 'd-tech'] }

    expect(toSourceChanges(original, { ...original })).toEqual({})
    expect(toSourceChanges(original, { ...original, domainIds: ['d-tech', 'd-ai'] })).toEqual({})
    expect(toSourceChanges(original, { ...original, name: ' Example Feed ' })).toEqual({})
    expect(toSourceChanges(original, { ...original, domainIds: ['d-tech'] })).toEqual({ domainIds: ['d-tech'] })
    expect(toSourceChanges(original, { ...original, enabled: false, notes: ' 备注 ' })).toEqual({
      enabled: false,
      notes: '备注',
    })
  })
})

describe('describeFetchStatus', () => {
  it('L29: describes never fetched, success and failure with or without a reason', () => {
    const now = new Date('2026-12-03T12:00:00Z')
    const threeHoursAgo = '2026-12-03T09:00:00Z'

    expect(describeFetchStatus({ lastFetchedAt: null, lastFetchStatus: null, lastFetchError: null }, now)).toBe(
      '尚未抓取',
    )
    expect(describeFetchStatus({ lastFetchedAt: threeHoursAgo, lastFetchStatus: 'ok', lastFetchError: null }, now)).toBe(
      '3 小时前 · 成功',
    )
    expect(
      describeFetchStatus({ lastFetchedAt: threeHoursAgo, lastFetchStatus: 'failed', lastFetchError: '超时' }, now),
    ).toBe('3 小时前 · 失败：超时')
    expect(
      describeFetchStatus({ lastFetchedAt: threeHoursAgo, lastFetchStatus: 'failed', lastFetchError: null }, now),
    ).toBe('3 小时前 · 失败')
  })
})
