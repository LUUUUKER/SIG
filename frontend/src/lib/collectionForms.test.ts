/**
 * 概览 / Overview
 * 收藏夹表单规则测试 L30–L31（2f）：文件夹表单校验与"只取改过的字段"、备注长度校验。
 * Tests L30–L31: folder draft validation and diffing, and note length validation.
 */
import { describe, expect, it } from 'vitest'
import { emptyCollectionDraft, toCollectionChanges, validateCollectionDraft, validateNote } from './collectionForms'

describe('validateCollectionDraft', () => {
  it('L30: reports an empty or 65-character name and a 501-character description; accepts valid drafts', () => {
    expect(emptyCollectionDraft()).toEqual({ name: '', description: '' })
    expect(validateCollectionDraft({ name: '  ', description: '' })).toEqual({ name: '请填写名称' })
    expect(validateCollectionDraft({ name: '名'.repeat(65), description: '' })).toEqual({ name: '名称最多 64 个字' })
    expect(validateCollectionDraft({ name: '研究', description: '说'.repeat(501) })).toEqual({
      description: '说明最多 500 个字',
    })
    expect(validateCollectionDraft({ name: ` ${'名'.repeat(64)} `, description: '说'.repeat(500) })).toEqual({})
    expect(validateCollectionDraft({ name: '📚'.repeat(64), description: '' })).toEqual({})
  })
})

describe('toCollectionChanges and validateNote', () => {
  it('L31: returns only changed (trimmed) fields, and limits notes to 2000 characters', () => {
    const original = { name: '研究', description: '论文' }

    expect(toCollectionChanges(original, { name: ' 研究 ', description: '论文' })).toEqual({})
    expect(toCollectionChanges(original, { name: '研究资料', description: '论文' })).toEqual({ name: '研究资料' })
    expect(toCollectionChanges(original, { name: '研究', description: '' })).toEqual({ description: '' })

    expect(validateNote('')).toBeNull()
    expect(validateNote(` ${'备'.repeat(2000)} `)).toBeNull()
    expect(validateNote('备'.repeat(2001))).toBe('备注最多 2000 个字')
  })
})
