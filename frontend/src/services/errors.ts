/**
 * 概览 / Overview
 * 数据层错误类型：让界面区分"找不到"和其他失败，分别显示不同状态。
 * Data-layer error types, so the UI can tell "not found" apart from other failures.
 *
 * 包含 / Contents
 * - ApiError：数据请求失败（网络、超时、服务端、模拟失败）；可带 HTTP 状态码 status 与后端错误代码 code（2d-2）。
 *   A data request failed; optionally carries the HTTP status and the backend error code.
 * - NotFoundError：请求的对象不存在。/ The requested object does not exist.
 */

/** 可选的错误细节 / Optional error details. */
export interface ApiErrorDetails {
  /** HTTP 状态码；网络失败、超时、模拟失败时没有。/ HTTP status; absent for network / timeout / mock. */
  status?: number
  /** 后端统一错误体里的 code，例如 not_found、conflict。/ backend error code. */
  code?: string
}

export class ApiError extends Error {
  readonly status?: number
  readonly code?: string

  constructor(message: string, details: ApiErrorDetails = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = details.status
    this.code = details.code
  }
}

export class NotFoundError extends ApiError {
  constructor(message: string, details: ApiErrorDetails = {}) {
    super(message, details)
    this.name = 'NotFoundError'
  }
}
