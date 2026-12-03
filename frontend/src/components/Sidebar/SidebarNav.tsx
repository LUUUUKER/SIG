/**
 * 概览 / Overview
 * 左侧导航：MY EDITION（为你精选、稍后阅读、近期活动、信息源与领域）与 DOMAINS（启用中的领域，来自 useDomains）两组，
 * DOMAINS 上方细分割线。领域链接用 slug，切换领域时保留当前内容类型（?type=代码）。领域加载中显示提示，
 * 失败显示"重试"。窄屏（≤600px）改为横排，个人入口在前，竖线后接领域。
 * Sidebar: MY EDITION and DOMAINS (active domains from useDomains) with a hairline above DOMAINS.
 * Domain links use slugs and keep the current content type code. Shows a hint while domains load
 * and a retry button on failure. At ≤600px it becomes a horizontal strip, personal entries first.
 *
 * 包含 / Contents
 * - useCurrentContentType()：读取 ?type=，非法值回到默认。/ read ?type= with a safe fallback.
 * - DomainLinks()：领域链接或加载 / 失败提示。/ domain links, or a loading / error hint.
 * - SidebarNav()。链接定义见 navLinks.ts。/ Link definitions live in navLinks.ts.
 */
import { NavLink, useSearchParams } from 'react-router'
import { parseContentType, type ContentTypeCode } from '../../lib/contentTypes'
import { useDomains } from '../../services/queries'
import { PERSONAL_LINKS, domainPath } from './navLinks'
import styles from './SidebarNav.module.css'

/** 读取当前内容类型，非法值回到默认 / Current content type; invalid values fall back to the default. */
function useCurrentContentType(): ContentTypeCode {
  const [searchParams] = useSearchParams()
  return parseContentType(searchParams.get('type'))
}

/** 导航项样式 / Nav item class, with the active variant. */
function navItemClass({ isActive }: { isActive: boolean }): string {
  return isActive ? `${styles.navItem} ${styles.active}` : styles.navItem
}

/**
 * 领域链接 / Domain links.
 * 输入 / Input: contentType（切换领域时保留的类型代码）。
 * 输出 / Output: 加载中 → 提示；失败 → 提示 + 重试按钮；成功 → 按 sortOrder 排好的 NavLink（后端已排序）。
 *                Loading hint; error hint with retry; or NavLinks in the API's sort order.
 */
function DomainLinks({ contentType }: { contentType: ContentTypeCode }) {
  const domains = useDomains()

  if (domains.isPending) return <p className={styles.hint}>领域加载中…</p>
  if (domains.isError) {
    return (
      <p className={styles.hint}>
        领域加载失败
        <button type="button" className={styles.retry} onClick={() => void domains.refetch()}>
          重试
        </button>
      </p>
    )
  }
  return domains.data.map((domain) => (
    <NavLink key={domain.id} to={domainPath(domain.slug, contentType)} className={navItemClass}>
      <span className={styles.mark} aria-hidden="true">
        {domain.mark}
      </span>
      {domain.name}
    </NavLink>
  ))
}

/**
 * 左侧导航 / Sidebar navigation.
 * 输出 / Output: 两组 NavLink；当前页由 NavLink 自动加 aria-current="page"。
 *                Two NavLink groups; NavLink sets aria-current="page" on the current page.
 */
export function SidebarNav() {
  const contentType = useCurrentContentType()

  return (
    <aside className={styles.sidebar} aria-label="导航">
      <nav className={styles.group} aria-labelledby="nav-my-edition">
        <p className={styles.label} id="nav-my-edition">
          MY EDITION
        </p>
        <div className={styles.items}>
          {PERSONAL_LINKS.map((link) => (
            <NavLink key={link.to} to={link.to} end={link.to === '/'} className={navItemClass}>
              <span className={styles.mark} aria-hidden="true">
                {link.mark}
              </span>
              {link.label}
            </NavLink>
          ))}
        </div>
      </nav>

      <nav className={`${styles.group} ${styles.domains}`} aria-labelledby="nav-domains">
        <p className={styles.label} id="nav-domains">
          DOMAINS
        </p>
        <div className={styles.items}>
          <DomainLinks contentType={contentType} />
        </div>
      </nav>

      <div className={styles.footnote}>
        由你的好奇心驱动
        <strong>兴趣可以随时改变。</strong>
        告诉右侧助手，你想看什么。
      </div>
    </aside>
  )
}
