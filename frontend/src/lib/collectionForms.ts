/**
 * 概览 / Overview
 * 收藏夹表单规则（2f，纯函数）：文件夹表单（名称、说明）的整理、校验与"只取改过的字段"，以及备注校验。
 * 长度与后端 schemas/common.py 一致（名称 1–64、说明 ≤500、备注 ≤2000），按字符（Unicode 码点）计数。
 * Pure form rules for collections: normalize, validate and diff folder drafts, and validate notes.
 * Limits mirror the backend (name 1–64, description ≤500, note ≤2000), counted in code points.
 *
 * 包含 / Contents
 * - CollectionDraft、CollectionChanges、CollectionFieldErrors：表单数据、PATCH 内容、逐字段错误。
 * - COLLECTION_LIMITS：长度上限。/ length limits.
 * - emptyCollectionDraft()：新建表单的初始值。/ initial values for the create form.
 * - normalizeCollectionDraft(draft)：去掉首尾空白。/ trim every field.
 * - validateCollectionDraft(draft)：整理后校验，返回逐字段错误（空对象 = 通过）。/ per-field errors.
 * - toCollectionChanges(original, draft)：只返回与原值不同的字段。/ only the changed fields.
 * - validateNote(note)：备注超长返回错误文字，否则 null。/ error text for an over-long note, else null.
 * - 内部 / Internal: characterCount(text)。
 */

export interface CollectionDraft {
  name: string
  description: string
}

export type CollectionChanges = Partial<CollectionDraft>

export type CollectionFieldErrors = Partial<Record<keyof CollectionDraft, string>>

export const COLLECTION_LIMITS = { nameMax: 64, descriptionMax: 500, noteMax: 2000 } as const

const COLLECTION_FIELDS: (keyof CollectionDraft)[] = ['name', 'description']

/** 字符数（按码点）/ Code-point count. */
function characterCount(text: string): number {
  return [...text].length
}

/** 新建表单初始值 / Initial create-form values. */
export function emptyCollectionDraft(): CollectionDraft {
  return { name: '', description: '' }
}

/** 去掉首尾空白（后端也会这样处理）/ Trim every field, as the backend does. */
export function normalizeCollectionDraft(draft: CollectionDraft): CollectionDraft {
  return { name: draft.name.trim(), description: draft.description.trim() }
}

/**
 * 校验文件夹表单 / Validate a folder draft.
 * 输入 / Input: draft（未整理也可以）。/ may be untrimmed.
 * 输出 / Output: 逐字段错误；空对象表示通过。/ per-field errors; {} means valid.
 * 步骤 / Steps: 1. 整理。2. 名称 1–64 字。3. 说明 ≤500 字。
 */
export function validateCollectionDraft(draft: CollectionDraft): CollectionFieldErrors {
  const normalized = normalizeCollectionDraft(draft) // 步骤 1 / Step 1
  const errors: CollectionFieldErrors = {}
  if (normalized.name === '') errors.name = '请填写名称' // 步骤 2 / Step 2
  else if (characterCount(normalized.name) > COLLECTION_LIMITS.nameMax) {
    errors.name = `名称最多 ${COLLECTION_LIMITS.nameMax} 个字`
  }
  if (characterCount(normalized.description) > COLLECTION_LIMITS.descriptionMax) {
    errors.description = `说明最多 ${COLLECTION_LIMITS.descriptionMax} 个字` // 步骤 3 / Step 3
  }
  return errors
}

/**
 * 改动内容 / Changed fields.
 * 输入 / Input: original（当前值）、draft（表单值）。/ current values and the form values.
 * 输出 / Output: 整理后与原值不同的字段；没有改动返回 {}（调用方据此不发请求）。
 */
export function toCollectionChanges(original: CollectionDraft, draft: CollectionDraft): CollectionChanges {
  const normalized = normalizeCollectionDraft(draft)
  const changes: CollectionChanges = {}
  for (const field of COLLECTION_FIELDS) {
    if (normalized[field] !== original[field]) changes[field] = normalized[field]
  }
  return changes
}

/**
 * 校验备注 / Validate a note.
 * 输入 / Input: note（未整理也可以；空字符串表示清空备注，合法）。/ may be untrimmed; '' clears the note.
 * 输出 / Output: 去空白后超过 2000 字返回错误文字，否则 null。/ error text or null.
 */
export function validateNote(note: string): string | null {
  if (characterCount(note.trim()) > COLLECTION_LIMITS.noteMax) return `备注最多 ${COLLECTION_LIMITS.noteMax} 个字`
  return null
}
