/**
 * 概览 / Overview
 * 内容类型：后端与网址里用稳定的英文代码（news / curated / people），界面显示中文名。
 * 领域不再写死在前端，而是由接口 GET /api/domains 提供（用户可增删改）。
 * Content types: stable codes in the API and URLs, Chinese labels in the UI. Domains are no longer
 * hard-coded here; they come from GET /api/domains (user-managed).
 *
 * 包含 / Contents
 * - CONTENT_TYPE_CODES / ContentTypeCode：三种内容类型代码，顺序即页签顺序。/ codes in tab order.
 * - CONTENT_TYPE_LABELS：代码 → 中文名。/ code → Chinese label.
 * - DEFAULT_CONTENT_TYPE：默认 news。/ default type.
 * - parseContentType(value)：把 ?type= 的值转成合法代码，非法或缺失时回到默认。/ parse ?type= safely.
 */

export const CONTENT_TYPE_CODES = ['news', 'curated', 'people'] as const
export type ContentTypeCode = (typeof CONTENT_TYPE_CODES)[number]

export const CONTENT_TYPE_LABELS: Record<ContentTypeCode, string> = {
  news: '新闻',
  curated: '精选文章',
  people: '名人动态',
}

export const DEFAULT_CONTENT_TYPE: ContentTypeCode = 'news'

/**
 * 解析内容类型 / Parse a content type.
 * 输入 / Input: value —— 通常来自 URL 的 ?type=，可能为 null 或任意字符串。/ usually ?type=, possibly null.
 * 输出 / Output: 合法的代码；否则返回默认 news。/ a valid code, else the default.
 */
export function parseContentType(value: string | null): ContentTypeCode {
  return CONTENT_TYPE_CODES.find((code) => code === value) ?? DEFAULT_CONTENT_TYPE
}
