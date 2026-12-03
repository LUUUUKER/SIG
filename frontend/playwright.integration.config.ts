/**
 * 概览 / Overview
 * 集成 e2e 配置（2d-2）：真实后端 + 一次性数据库 sig_e2e。需要 Docker 数据库在运行（端口 5433）。
 * 启动两个服务器（都不复用已开的服务器）：
 * - 后端 :8002 —— `app.scripts.e2e_backend` 先整库重建 sig_e2e、迁移、写入演示数据，再启动 API。
 *   准备库放在后端命令里而不是 globalSetup，因为 Playwright 先启动 webServer、后执行 globalSetup。
 * - Vite :5174 —— http 模式，/api 代理到 :8002。
 * 用例共用一个数据库，所以只用 1 个 worker 依次执行。
 * Integration e2e against the real backend and the disposable sig_e2e database (Docker db must be up).
 * Starts the backend on :8002 (which recreates, migrates and seeds sig_e2e before serving, since
 * Playwright starts webServers before globalSetup) and an http-mode Vite on :5174 proxying to it.
 * Cases share one database, so they run serially in a single worker.
 *
 * 命令 / Command: pnpm test:integration
 */
import { defineConfig, devices } from '@playwright/test'

const BACKEND_PORT = 8002
const FRONTEND_PORT = 5174
const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}`
const FRONTEND_URL = `http://127.0.0.1:${FRONTEND_PORT}`

export default defineConfig({
  testDir: './e2e/integration',
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: FRONTEND_URL,
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'integration-1440',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } },
    },
  ],
  webServer: [
    {
      command: `uv run python -m app.scripts.e2e_backend --port ${BACKEND_PORT}`,
      cwd: '../backend',
      url: `${BACKEND_URL}/api/health`,
      reuseExistingServer: false,
      timeout: 90_000,
      // 演示更新耗时 1 秒：足以看到"更新中…"，又不拖慢测试。/ 1s demo refresh: visible yet quick.
      env: { DEMO_REFRESH_DELAY_SECONDS: '1' },
    },
    {
      command: `pnpm dev --host 127.0.0.1 --port ${FRONTEND_PORT} --strictPort`,
      url: FRONTEND_URL,
      reuseExistingServer: false,
      env: { VITE_SIG_API: 'http', VITE_API_PROXY_TARGET: BACKEND_URL },
    },
  ],
})
