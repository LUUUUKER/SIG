/**
 * 概览 / Overview
 * 管理页表单规则测试 L25–L26（2e-1）：领域表单校验（长度按字符计、先去首尾空白）与"只取改过的字段"。
 * Tests L25–L26: domain draft validation (code-point lengths, trimmed first) and change diffing.
 */
import { describe, expect, it } from 'vitest'
import { emptyDomainDraft, toDomainChanges, validateDomainDraft, type DomainDraft } from './manageForms'

const VALID_DRAFT: DomainDraft = { name: 'AI', mark: '✳', description: '人工智能' }

describe('validateDomainDraft', () => {
  it('L25: reports each invalid field and accepts a valid, trimmed draft', () => {
    expect(validateDomainDraft(VALID_DRAFT)).toEqual({})
    expect(validateDomainDraft({ name: '  AI  ', mark: ' ✳ ', description: '' })).toEqual({})
    expect(emptyDomainDraft()).toEqual({ name: '', mark: '◇', description: '' })

    expect(validateDomainDraft({ ...VALID_DRAFT, name: '   ' })).toEqual({ name: '请填写名称' })
    expect(validateDomainDraft({ ...VALID_DRAFT, name: '名'.repeat(65) })).toEqual({ name: '名称最多 64 个字' })
    expect(validateDomainDraft({ ...VALID_DRAFT, name: '名'.repeat(64) })).toEqual({})
    expect(validateDomainDraft({ ...VALID_DRAFT, mark: '' })).toEqual({ mark: '请填写符号' })
    expect(validateDomainDraft({ ...VALID_DRAFT, mark: '😀'.repeat(8) })).toEqual({}) // 按字符计 / code points
    expect(validateDomainDraft({ ...VALID_DRAFT, mark: '◇'.repeat(9) })).toEqual({ mark: '符号最多 8 个字' })
    expect(validateDomainDraft({ ...VALID_DRAFT, description: '说'.repeat(501) })).toEqual({
      description: '说明最多 500 个字',
    })
  })
})

describe('toDomainChanges', () => {
  it('L26: returns only changed (trimmed) fields, and {} when nothing changed', () => {
    expect(toDomainChanges(VALID_DRAFT, { ...VALID_DRAFT })).toEqual({})
    expect(toDomainChanges(VALID_DRAFT, { ...VALID_DRAFT, name: ' AI ' })).toEqual({})
    expect(toDomainChanges(VALID_DRAFT, { ...VALID_DRAFT, description: ' 新说明 ' })).toEqual({ description: '新说明' })
    expect(toDomainChanges(VALID_DRAFT, { name: '人工智能', mark: '◎', description: '人工智能' })).toEqual({
      name: '人工智能',
      mark: '◎',
    })
  })
})
