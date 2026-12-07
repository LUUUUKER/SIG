/**
 * 概览 / Overview
 * 确认卡的执行（阶段 3c-2）：把 sig 提出的一项修改对应到现有的数据接口方法。后端只负责校验与生成确认卡，
 * 真正的修改由前端在用户点「确认执行」后发起，与管理页走同样的接口。
 * Confirmation-card execution (3c-2): maps one proposed change to the existing API method. The backend
 * only validates and builds the card; the change itself is made here after the user confirms, through
 * the same endpoints as the management page.
 *
 * 包含 / Contents
 * - ActionApi：执行时用到的接口方法。/ the API methods used.
 * - executeAction(api, action)：执行一项。/ run one action.
 */
import type { SigApi } from '../services/api'
import type { ProposedAction } from '../services/types'

export type ActionApi = Pick<
  SigApi,
  | 'createDomain'
  | 'updateDomain'
  | 'archiveDomain'
  | 'restoreDomain'
  | 'createSource'
  | 'updateSource'
  | 'deleteSource'
>

/**
 * 执行一项操作 / Run one action.
 * 输入 / Input: api、action（来自确认卡）。/ the API and an action from the card.
 * 输出 / Output: 完成即 resolve；接口失败时抛出接口的错误；不认识的 kind 抛错，不发请求。
 *                Resolves when done; rejects with the API error; unknown kinds reject without a request.
 */
export async function executeAction(api: ActionApi, action: ProposedAction): Promise<void> {
  switch (action.kind) {
    case 'create_domain':
      await api.createDomain(action.payload)
      return
    case 'update_domain':
      await api.updateDomain(action.targetId, action.payload)
      return
    case 'archive_domain':
      await api.archiveDomain(action.targetId)
      return
    case 'restore_domain':
      await api.restoreDomain(action.targetId)
      return
    case 'create_source':
      await api.createSource(action.payload)
      return
    case 'update_source':
      await api.updateSource(action.targetId, action.payload)
      return
    case 'delete_source':
      await api.deleteSource(action.targetId)
      return
    default:
      throw new Error('不支持的操作')
  }
}
