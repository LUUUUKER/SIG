/**
 * 概览 / Overview
 * 信息源管理（/manage/sources）：2e-1 只放说明，表格与增删改查在阶段 2e-2 加入。
 * Source management: a placeholder note in 2e-1; the table and CRUD arrive in phase 2e-2.
 *
 * 包含 / Contents
 * - SourcesPanel()。
 */
import { StatusView } from '../../components/StatusView'

/** 信息源管理（占位）/ Source management placeholder. */
export function SourcesPanel() {
  return <StatusView state="empty" message="信息源管理将在下一步（阶段 2e-2）加入。" />
}
