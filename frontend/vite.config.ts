/**
 * 概览 / Overview
 * Vite 构建与 Vitest 测试的统一配置。
 * Shared configuration for the Vite dev/build pipeline and Vitest.
 *
 * - plugins：启用 React；themeBootPlugin 把 bootTheme 内联进 <head>，首屏前设置主题，避免闪烁。
 *   React, plus themeBootPlugin which inlines bootTheme into <head> to set the theme before first paint.
 * - server.proxy：开发时把 /api 转发给后端，前端代码只写相对路径。目标默认 http://127.0.0.1:8001（8000 常被本机
 *   其他项目占用），可用 VITE_API_PROXY_TARGET 覆盖（集成 e2e 指向 8002）。
 *   Forward /api to the backend so the app uses relative URLs. Defaults to :8001; VITE_API_PROXY_TARGET
 *   overrides it (integration e2e uses :8002).
 * - test：Vitest 使用 jsdom 模拟浏览器；只收集 src 下的 *.test.ts(x)，e2e 交给 Playwright。
 *   Vitest runs in jsdom and only collects src/**\/*.test.ts(x); e2e belongs to Playwright.
 *
 * 包含 / Contents
 * - themeBootPlugin()：transformIndexHtml 钩子，在 </head> 前插入内联脚本。/ injects the inline script.
 * - DEFAULT_API_PROXY_TARGET：默认代理目标。/ default proxy target.
 */
import react from '@vitejs/plugin-react'
import { loadEnv } from 'vite'
import { defineConfig, type Plugin } from 'vitest/config'
import { bootTheme } from './src/lib/themeBoot.ts'

/**
 * 首屏主题插件 / First-paint theme plugin.
 * 输出 / Output: Vite 插件；开发与构建时都会把脚本放进 HTML。访问 localStorage 本身可能抛错，
 * 因此在外层 try 中取得后再传入。
 * A Vite plugin used in dev and build. Accessing localStorage may throw, so it is fetched in a try first.
 */
function themeBootPlugin(): Plugin {
  const inlineScript =
    `(function(){var storage=null;try{storage=window.localStorage}catch(e){}` +
    `(${bootTheme.toString()})(storage,new Date(),document.documentElement)})()`
  return {
    name: 'sig-theme-boot',
    transformIndexHtml: (html) => html.replace('</head>', `  <script>${inlineScript}</script>\n  </head>`),
  }
}

export const DEFAULT_API_PROXY_TARGET = 'http://127.0.0.1:8001'

// loadEnv 会合并 .env 文件与进程环境变量（后者优先）。/ loadEnv merges .env files with process env (process wins).
export default defineConfig(({ mode }) => ({
  plugins: [react(), themeBootPlugin()],
  server: {
    port: 5173,
    proxy: {
      '/api': loadEnv(mode, process.cwd(), 'VITE_').VITE_API_PROXY_TARGET || DEFAULT_API_PROXY_TARGET,
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
  },
}))
