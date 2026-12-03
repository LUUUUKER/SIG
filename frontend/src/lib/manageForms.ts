/**
 * 概览 / Overview
 * 管理页表单规则（2e-1，纯函数）：领域表单的整理、校验与"只取改过的字段"。长度限制与后端 schemas/common.py
 * 一致，按字符（Unicode 码点）计数，与 Python 的 len 相同。
 * Pure form rules for the management page: normalize, validate and diff domain drafts. Limits mirror
 * the backend (schemas/common.py) and count Unicode code points, like Python's len.
 *
 * 包含 / Contents
 * - DomainDraft、DomainChanges、DomainFieldErrors：表单数据、PATCH 内容、逐字段错误。
 * - DOMAIN_LIMITS、DEFAULT_DOMAIN_MARK：长度上限与默认符号（◇，与后端一致）。
 * - emptyDomainDraft()：新建表单的初始值。/ initial values for the create form.
 * - normalizeDomainDraft(draft)：去掉首尾空白。/ trim every field.
 * - validateDomainDraft(draft)：整理后校验，返回逐字段错误（空对象 = 通过）。/ per-field errors.
 * - toDomainChanges(original, draft)：只返回与原值不同的字段。/ only the changed fields.
 * - 内部 / Internal: characterCount(text)。
 */

export interface DomainDraft {
  name: string
  mark: string
  description: string
}

export type DomainChanges = Partial<DomainDraft>

export type DomainFieldErrors = Partial<Record<keyof DomainDraft, string>>

export const DOMAIN_LIMITS = { nameMax: 64, markMax: 8, descriptionMax: 500 } as const
export const DEFAULT_DOMAIN_MARK = '◇'

const DOMAIN_FIELDS: (keyof DomainDraft)[] = ['name', 'mark', 'description']

/** 字符数（按码点，表情等不会算成 2）/ Code-point count, so emoji count once. */
function characterCount(text: string): number {
  return [...text].length
}

/** 新建表单初始值 / Initial create-form values. */
export function emptyDomainDraft(): DomainDraft {
  return { name: '', mark: DEFAULT_DOMAIN_MARK, description: '' }
}

/** 去掉首尾空白（后端也会这样处理）/ Trim every field, as the backend does. */
export function normalizeDomainDraft(draft: DomainDraft): DomainDraft {
  return { name: draft.name.trim(), mark: draft.mark.trim(), description: draft.description.trim() }
}

/**
 * 校验领域表单 / Validate a domain draft.
 * 输入 / Input: draft（未整理也可以）。/ may be untrimmed.
 * 输出 / Output: 逐字段错误；空对象表示通过。/ per-field errors; {} means valid.
 * 步骤 / Steps: 1. 整理。2. 名称 1–64 字。3. 符号 1–8 字。4. 说明 ≤500 字。
 */
export function validateDomainDraft(draft: DomainDraft): DomainFieldErrors {
  const normalized = normalizeDomainDraft(draft) // 步骤 1 / Step 1
  const errors: DomainFieldErrors = {}
  if (normalized.name === '') errors.name = '请填写名称' // 步骤 2 / Step 2
  else if (characterCount(normalized.name) > DOMAIN_LIMITS.nameMax) errors.name = `名称最多 ${DOMAIN_LIMITS.nameMax} 个字`
  if (normalized.mark === '') errors.mark = '请填写符号' // 步骤 3 / Step 3
  else if (characterCount(normalized.mark) > DOMAIN_LIMITS.markMax) errors.mark = `符号最多 ${DOMAIN_LIMITS.markMax} 个字`
  if (characterCount(normalized.description) > DOMAIN_LIMITS.descriptionMax) {
    errors.description = `说明最多 ${DOMAIN_LIMITS.descriptionMax} 个字` // 步骤 4 / Step 4
  }
  return errors
}

/**
 * 改动内容 / Changed fields.
 * 输入 / Input: original（当前值）、draft（表单值）。/ current values and the form values.
 * 输出 / Output: 整理后与原值不同的字段；没有改动返回 {}（调用方据此不发请求）。
 *                Trimmed fields that differ; {} when nothing changed, so no request is needed.
 */
export function toDomainChanges(original: DomainDraft, draft: DomainDraft): DomainChanges {
  const normalized = normalizeDomainDraft(draft)
  const changes: DomainChanges = {}
  for (const field of DOMAIN_FIELDS) {
    if (normalized[field] !== original[field]) changes[field] = normalized[field]
  }
  return changes
}
