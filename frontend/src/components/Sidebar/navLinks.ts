/**
 * 概览 / Overview
 * 导航链接定义：个人入口列表与领域链接生成。与组件分开存放，便于复用并保持开发时热更新可用。
 * Navigation link definitions: personal entries and domain link building. Kept apart from components
 * for reuse and so fast refresh keeps working.
 *
 * 包含 / Contents
 * - PERSONAL_LINKS：为你精选、收藏（2f 由"稍后阅读"改名，"稍后阅读"成为其中的系统文件夹）、近期活动、
 *   信息源与领域（2e-1）。/ personal entries.
 *   只有"为你精选"（/）要求完全匹配才高亮；其余在子路径下也高亮（如 /manage/domains、/saved/:folderId）。
 * - domainPath(domainSlug, contentType)：生成领域链接（slug + 类型代码）。/ build a domain link.
 */
import { DEFAULT_CONTENT_TYPE, type ContentTypeCode } from '../../lib/contentTypes'

export const PERSONAL_LINKS = [
  { to: '/', label: '为你精选', mark: '◉' },
  { to: '/saved', label: '收藏', mark: '◇' },
  { to: '/events', label: '近期活动', mark: '↗' },
  { to: '/manage', label: '信息源与领域', mark: '▦' },
] as const

/**
 * 领域链接 / Domain link.
 * 输入 / Input: domainSlug（领域的稳定标识）、contentType（类型代码）。
 * 输出 / Output: "/domain/<slug>"；非默认类型时附加 "?type=<代码>"，例如 /domain/ai?type=curated。
 *                "/domain/<slug>", plus "?type=<code>" when not the default type.
 */
export function domainPath(domainSlug: string, contentType: ContentTypeCode): string {
  const path = `/domain/${encodeURIComponent(domainSlug)}`
  return contentType === DEFAULT_CONTENT_TYPE ? path : `${path}?type=${encodeURIComponent(contentType)}`
}
