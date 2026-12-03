/**
 * 概览 / Overview
 * 信息源表单规则（2e-2，纯函数）：类型与中文名、表单的整理与校验、"只取改过的字段"，以及"上次抓取"的显示文字。
 * 规则与后端一致：名称 1–64 字、网址须为 http(s)、必须是 general 或至少一个领域标签、备注 ≤2000 字（按字符计）。
 * Pure rules for source forms: kinds and labels, normalize / validate / diff drafts, and the "last fetch"
 * text. They mirror the backend: name 1–64, http(s) URL, general or at least one tag, notes ≤2000.
 *
 * 包含 / Contents
 * - SOURCE_KINDS、SourceKind、SOURCE_KIND_LABELS：rss / github / web / other 及中文名。
 * - SourceDraft、SourceChanges、SourceFieldErrors：表单数据、PATCH 内容、逐字段错误（tags = 标签规则）。
 * - SOURCE_LIMITS、emptySourceDraft()、normalizeSourceDraft(draft)、validateSourceDraft(draft)。
 * - isHttpUrl(text)：能否解析为 http / https 网址。/ whether text parses as an http(s) URL.
 * - toSourceChanges(original, draft)：只返回改过的字段；标签按集合比较，变了就给完整列表。
 * - FetchStatusFields、describeFetchStatus(fields, now)："尚未抓取" / "X 前 · 成功" / "X 前 · 失败：原因"。
 * - 内部 / Internal: characterCount(text)、sameIdSet(a, b)。
 */
import { formatUpdatedAgo } from './freshness'

export const SOURCE_KINDS = ['rss', 'github', 'web', 'other'] as const
export type SourceKind = (typeof SOURCE_KINDS)[number]
export const SOURCE_KIND_LABELS: Record<SourceKind, string> = {
  rss: 'RSS / Atom',
  github: 'GitHub',
  web: '网页',
  other: '其他',
}

export interface SourceDraft {
  name: string
  url: string
  kind: SourceKind
  isGeneral: boolean
  domainIds: string[]
  enabled: boolean
  notes: string
}

export type SourceChanges = Partial<SourceDraft>

/** tags 对应"general 或至少一个标签"的规则。/ `tags` holds the tagging-rule error. */
export type SourceFieldErrors = Partial<Record<'name' | 'url' | 'tags' | 'notes', string>>

export const SOURCE_LIMITS = { nameMax: 64, notesMax: 2000 } as const

/** 字符数（按码点）/ Code-point count. */
function characterCount(text: string): number {
  return [...text].length
}

/** 新建表单初始值：网页、启用、无标签。/ Initial create-form values. */
export function emptySourceDraft(): SourceDraft {
  return { name: '', url: '', kind: 'web', isGeneral: false, domainIds: [], enabled: true, notes: '' }
}

/** 去掉文本字段首尾空白、标签去重（保持顺序）。/ Trim text fields and de-duplicate tags. */
export function normalizeSourceDraft(draft: SourceDraft): SourceDraft {
  return {
    ...draft,
    name: draft.name.trim(),
    url: draft.url.trim(),
    notes: draft.notes.trim(),
    domainIds: [...new Set(draft.domainIds)],
  }
}

/**
 * 是否 http(s) 网址 / Whether text is an http(s) URL.
 * 输出 / Output: 能被 URL 解析且协议为 http: 或 https:。/ parses and uses http: or https:.
 */
export function isHttpUrl(text: string): boolean {
  try {
    const protocol = new URL(text).protocol
    return protocol === 'http:' || protocol === 'https:'
  } catch {
    return false
  }
}

/**
 * 校验信息源表单 / Validate a source draft.
 * 输出 / Output: 逐字段错误；空对象表示通过。/ per-field errors; {} means valid.
 * 步骤 / Steps: 1. 整理。2. 名称 1–64 字。3. 网址必填且为 http(s)。4. general 或至少一个标签。5. 备注 ≤2000 字。
 */
export function validateSourceDraft(draft: SourceDraft): SourceFieldErrors {
  const normalized = normalizeSourceDraft(draft) // 步骤 1 / Step 1
  const errors: SourceFieldErrors = {}
  if (normalized.name === '') errors.name = '请填写名称' // 步骤 2 / Step 2
  else if (characterCount(normalized.name) > SOURCE_LIMITS.nameMax) errors.name = `名称最多 ${SOURCE_LIMITS.nameMax} 个字`
  if (normalized.url === '') errors.url = '请填写网址' // 步骤 3 / Step 3
  else if (!isHttpUrl(normalized.url)) errors.url = '请填写以 http:// 或 https:// 开头的完整网址'
  if (!normalized.isGeneral && normalized.domainIds.length === 0) {
    errors.tags = '请勾选 general，或至少选择一个领域' // 步骤 4 / Step 4
  }
  if (characterCount(normalized.notes) > SOURCE_LIMITS.notesMax) {
    errors.notes = `备注最多 ${SOURCE_LIMITS.notesMax} 个字` // 步骤 5 / Step 5
  }
  return errors
}

/** 两组 id 是否相同（不计顺序与重复）/ Same ids, ignoring order and duplicates. */
function sameIdSet(first: string[], second: string[]): boolean {
  const firstSet = new Set(first)
  const secondSet = new Set(second)
  return firstSet.size === secondSet.size && [...firstSet].every((id) => secondSet.has(id))
}

/**
 * 改动内容 / Changed fields.
 * 输入 / Input: original（当前值）、draft（表单值）。
 * 输出 / Output: 整理后与原值不同的字段；标签集合有变化时给出完整的 domainIds（后端整体替换）；没改返回 {}。
 *                Changed trimmed fields; the full domainIds when the tag set changed; {} when unchanged.
 */
export function toSourceChanges(original: SourceDraft, draft: SourceDraft): SourceChanges {
  const normalized = normalizeSourceDraft(draft)
  const changes: SourceChanges = {}
  if (normalized.name !== original.name) changes.name = normalized.name
  if (normalized.url !== original.url) changes.url = normalized.url
  if (normalized.kind !== original.kind) changes.kind = normalized.kind
  if (normalized.isGeneral !== original.isGeneral) changes.isGeneral = normalized.isGeneral
  if (!sameIdSet(normalized.domainIds, original.domainIds)) changes.domainIds = normalized.domainIds
  if (normalized.enabled !== original.enabled) changes.enabled = normalized.enabled
  if (normalized.notes !== original.notes) changes.notes = normalized.notes
  return changes
}

/** "上次抓取"所需字段（与 SourceInfo 一致）/ The fetch fields of a source. */
export interface FetchStatusFields {
  lastFetchedAt: string | null
  lastFetchStatus: 'ok' | 'failed' | null
  lastFetchError: string | null
}

/**
 * 上次抓取的显示文字 / Text for the last fetch.
 * 输入 / Input: fields、now。
 * 输出 / Output: 没有记录 → "尚未抓取"；成功 → "3 小时前 · 成功"；失败 → "3 小时前 · 失败：原因"（无原因只写"失败"）。
 *                "尚未抓取" without a record; otherwise the time plus success, or failure with its reason.
 */
export function describeFetchStatus(fields: FetchStatusFields, now: Date): string {
  if (fields.lastFetchedAt === null) return '尚未抓取'
  const ago = formatUpdatedAgo(new Date(fields.lastFetchedAt), now)
  if (fields.lastFetchStatus === 'failed') {
    return fields.lastFetchError ? `${ago} · 失败：${fields.lastFetchError}` : `${ago} · 失败`
  }
  return `${ago} · 成功`
}
