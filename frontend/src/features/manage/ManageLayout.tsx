/**
 * 概览 / Overview
 * 管理页外框（2e-1，/manage/*）：标题"信息源与领域"、领域 / 信息源两个子页的切换（NavLink，当前项
 * aria-current="page"），下方渲染当前子页；进入时把阅读上下文设为"信息源与领域"。
 * Management page frame: the "信息源与领域" heading, a switch between the domain and source sub-pages
 * (NavLinks with aria-current), and the active sub-page below. Sets the reading context on entry.
 *
 * 包含 / Contents
 * - MANAGE_TABS：子页链接。/ sub-page links.
 * - ManageLayout()。
 */
import { useEffect } from 'react'
import { NavLink, Outlet } from 'react-router'
import { PageHeading } from '../../components/PageHeading'
import { useUiStore } from '../../state/uiStore'
import styles from './Manage.module.css'

const MANAGE_TABS = [
  { to: '/manage/domains', label: '领域' },
  { to: '/manage/sources', label: '信息源' },
] as const

/** 子页链接样式 / Sub-page link class with the active variant. */
function tabClass({ isActive }: { isActive: boolean }): string {
  return isActive ? `${styles.tab} ${styles.activeTab}` : styles.tab
}

/** 管理页外框 / Management page frame. */
export function ManageLayout() {
  const setReadingContext = useUiStore((state) => state.setReadingContext)

  useEffect(() => {
    setReadingContext({ kind: 'feed', id: null, label: '信息源与领域' })
  }, [setReadingContext])

  return (
    <section>
      <PageHeading title="信息源与领域" />
      <nav className={styles.tabs} aria-label="管理分类">
        {MANAGE_TABS.map((tab) => (
          <NavLink key={tab.to} to={tab.to} className={tabClass}>
            {tab.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </section>
  )
}
