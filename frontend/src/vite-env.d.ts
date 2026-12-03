/**
 * 概览 / Overview
 * Vite 环境变量的类型声明（2d-2）。只有 VITE_ 开头的变量会进入前端代码。
 * Type declarations for Vite env variables. Only VITE_-prefixed variables reach the browser code.
 *
 * 包含 / Contents
 * - VITE_SIG_API：'http' 用真实后端，'mock' 或未设置用演示数据。/ http = backend, mock / unset = demo data.
 * - VITE_API_PROXY_TARGET：开发服务器把 /api 转发到的地址（只在 vite.config.ts 中使用）。
 *   Where the dev server forwards /api (used only by vite.config.ts).
 */
/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_SIG_API?: 'http' | 'mock'
  readonly VITE_API_PROXY_TARGET?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
