/**
 * 概览 / Overview
 * Playwright 端到端测试配置（演示数据模式，不需要后端或 Docker）。自动在专用端口 5175 启动强制 mock 的 Vite，
 * 且不复用已开的服务器——你自己的 pnpm dev（5173）连的是真实后端，复用它会让结果取决于数据库内容（2d-2）。
 * 真实后端的集成测试见 playwright.integration.config.ts。
 * Playwright e2e config in mock mode (no backend or Docker). Starts a mock-only Vite on the dedicated
 * port 5175 and never reuses a running server, since your own `pnpm dev` on 5173 talks to the real
 * backend. Integration tests against the backend live in playwright.integration.config.ts.
 *
 * 项目 / Projects
 * - desktop-chromium：冒烟与首屏主题（smoke、themeBoot），只在一个尺寸上跑。/ smoke and theme boot, one size.
 * - 1440、1920、1024、768、390：视觉与布局验收（visual.spec.ts，V1–V12），五种尺寸各跑一遍；
 *   只适用于桌面或窄屏的用例在用例内按宽度跳过。
 *   Visual/layout acceptance (V1–V12) at five sizes; desktop- or narrow-only cases skip by width.
 */
import { defineConfig, devices } from '@playwright/test'

const MOCK_DEV_SERVER_PORT = 5175
const DEV_SERVER_URL = `http://127.0.0.1:${MOCK_DEV_SERVER_PORT}`

const VIEWPORTS = [
  { name: 'desktop-1440', width: 1440, height: 900 },
  { name: 'desktop-1920', width: 1920, height: 1080 },
  { name: 'desktop-1024', width: 1024, height: 768 },
  { name: 'tablet-768', width: 768, height: 1024 },
  { name: 'mobile-390', width: 390, height: 844 },
]

export default defineConfig({
  testDir: './e2e',
  testIgnore: /integration\//,
  fullyParallel: true,
  reporter: 'list',
  use: {
    baseURL: DEV_SERVER_URL,
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'desktop-chromium',
      testMatch: /(smoke|themeBoot)\.spec\.ts/,
      use: { ...devices['Desktop Chrome'] },
    },
    ...VIEWPORTS.map(({ name, width, height }) => ({
      name,
      testMatch: /visual\.spec\.ts/,
      use: { ...devices['Desktop Chrome'], viewport: { width, height } },
    })),
  ],
  webServer: {
    command: `pnpm dev --host 127.0.0.1 --port ${MOCK_DEV_SERVER_PORT} --strictPort`,
    url: DEV_SERVER_URL,
    reuseExistingServer: false,
    env: { VITE_SIG_API: 'mock' },
  },
})
