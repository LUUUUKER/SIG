/**
 * 概览 / Overview
 * 路由表：所有页面都挂在 AppShell 下。/manage（2e-1）为管理页：默认跳到 /manage/domains，另有 /manage/sources。
 * /saved 为收藏页（系统文件夹"稍后阅读"），/saved/:folderId 为其他收藏文件夹（2f）。
 * Route table: every page renders inside AppShell. /manage redirects to /manage/domains; /manage/sources too.
 * /saved shows the system folder and /saved/:folderId any other folder.
 *
 * 包含 / Contents
 * - appRoutes：路由配置（测试用 createMemoryRouter 复用）。/ route config, reused by tests.
 * - createAppRouter()：浏览器路由实例。/ the browser router.
 */
import { createBrowserRouter, Navigate, type RouteObject } from 'react-router'
import { ArticlePage } from '../features/articles/ArticlePage'
import { EventPage } from '../features/events/EventPage'
import { FeedPage } from '../features/feed/FeedPage'
import { DomainsPanel } from '../features/manage/DomainsPanel'
import { ManageLayout } from '../features/manage/ManageLayout'
import { SourcesPanel } from '../features/manage/SourcesPanel'
import { NotFoundPage } from '../features/notFound/NotFoundPage'
import { SavedPage } from '../features/saved/SavedPage'
import { AppShell } from './AppShell'

export const appRoutes: RouteObject[] = [
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <FeedPage /> },
      { path: 'domain/:domain', element: <FeedPage /> },
      { path: 'article/:articleId', element: <ArticlePage /> },
      { path: 'saved', element: <SavedPage /> },
      { path: 'saved/:folderId', element: <SavedPage /> },
      { path: 'events', element: <EventPage /> },
      {
        path: 'manage',
        element: <ManageLayout />,
        children: [
          { index: true, element: <Navigate to="domains" replace /> },
          { path: 'domains', element: <DomainsPanel /> },
          { path: 'sources', element: <SourcesPanel /> },
        ],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

/**
 * 浏览器路由 / Browser router.
 * 输出 / Output: 基于 appRoutes 的 createBrowserRouter 实例。/ a browser router over appRoutes.
 */
export function createAppRouter() {
  return createBrowserRouter(appRoutes)
}
