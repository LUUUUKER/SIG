/**
 * 概览 / Overview
 * 领域表单（2e-1）：新建与编辑共用的受控表单——名称、符号、说明（供 AI 分类参考）。先用 lib/manageForms 在前端
 * 校验，错误显示在字段下方；提交失败（如重名 409）时把后端说明显示在表单顶部，表单保持打开、内容不丢。
 * Domain form shared by create and edit: name, mark and description (a hint for AI classification).
 * Validates locally with lib/manageForms and shows errors under fields; on a failed submit (e.g. a 409
 * duplicate name) the backend message appears at the top and the form keeps its contents.
 *
 * 包含 / Contents
 * - DomainForm({ formId, label, initialDraft, submitLabel, onSubmit, onCancel })。
 * - 内部 / Internal: FIELDS（字段配置）。
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import {
  normalizeDomainDraft,
  validateDomainDraft,
  type DomainDraft,
  type DomainFieldErrors,
} from '../../lib/manageForms'
import styles from './Manage.module.css'

interface DomainFormProps {
  /** 元素 id 前缀，同一页面可同时存在多个表单时用来区分。/ id prefix for the form's elements. */
  formId: string
  /** 表单的可访问名称，例如"新建领域"。/ accessible name, e.g. "新建领域". */
  label: string
  initialDraft: DomainDraft
  submitLabel: string
  /** 提交整理后的内容；抛错表示失败（错误说明显示在表单顶部）。/ Throws on failure. */
  onSubmit: (draft: DomainDraft) => Promise<void>
  onCancel: () => void
}

interface FieldConfig {
  field: keyof DomainDraft
  label: string
  hint: string
  multiline?: boolean
}

const FIELDS: FieldConfig[] = [
  { field: 'name', label: '名称', hint: '左栏与页面标题显示的名字，最多 64 个字' },
  { field: 'mark', label: '符号', hint: '左栏名称前的小符号，最多 8 个字' },
  { field: 'description', label: '说明', hint: '告诉 AI 这个领域收录什么内容，用于自动分类（可留空）', multiline: true },
]

/**
 * 领域表单 / Domain form.
 * 步骤 / Steps
 * 1. 打开时把焦点放到名称输入框。/ Focus the name input on open.
 * 2. 修改字段时清除该字段的错误。/ Editing a field clears its error.
 * 3. 提交：前端校验不通过则显示字段错误并停止；通过则提交整理后的内容，期间按钮禁用；
 *    失败时显示后端说明。/ Validate, then submit the trimmed draft; show the backend message on failure.
 */
export function DomainForm({ formId, label, initialDraft, submitLabel, onSubmit, onCancel }: DomainFormProps) {
  const [draft, setDraft] = useState<DomainDraft>(initialDraft)
  const [fieldErrors, setFieldErrors] = useState<DomainFieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const nameInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    nameInputRef.current?.focus() // 步骤 1 / Step 1
  }, [])

  function changeField(field: keyof DomainDraft, value: string) {
    setDraft((current) => ({ ...current, [field]: value })) // 步骤 2 / Step 2
    setFieldErrors((current) => ({ ...current, [field]: undefined }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const errors = validateDomainDraft(draft) // 步骤 3 / Step 3
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return
    setFormError(null)
    setSubmitting(true)
    try {
      await onSubmit(normalizeDomainDraft(draft))
    } catch (error) {
      setFormError(error instanceof Error ? error.message : '保存没有成功，请重试')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form className={styles.form} aria-label={label} noValidate onSubmit={(event) => void handleSubmit(event)}>
      {formError !== null && (
        <p className={styles.formError} role="alert">
          {formError}
        </p>
      )}
      {FIELDS.map(({ field, label: fieldLabel, hint, multiline }) => {
        const inputId = `${formId}-${field}`
        const hintId = `${inputId}-hint`
        const errorId = `${inputId}-error`
        const error = fieldErrors[field]
        const describedBy = error === undefined ? hintId : `${errorId} ${hintId}`
        // 错误与提示都放在 <label> 之外，避免混进输入框的可访问名称。/ Keep them out of the accessible name.
        const commonProps = {
          id: inputId,
          name: field,
          value: draft[field],
          'aria-invalid': error !== undefined,
          'aria-describedby': describedBy,
        }
        return (
          <div key={field} className={`${styles.field} ${multiline ? styles.wideField : ''}`}>
            <label htmlFor={inputId}>{fieldLabel}</label>
            {multiline ? (
              <textarea {...commonProps} rows={3} onChange={(event) => changeField(field, event.target.value)} />
            ) : (
              <input
                {...commonProps}
                ref={field === 'name' ? nameInputRef : undefined}
                type="text"
                onChange={(event) => changeField(field, event.target.value)}
              />
            )}
            {error !== undefined && (
              <span id={errorId} className={styles.fieldError} role="alert">
                {error}
              </span>
            )}
            <span id={hintId} className={styles.hint}>
              {hint}
            </span>
          </div>
        )
      })}
      <div className={styles.formActions}>
        <button type="submit" className={styles.primaryButton} disabled={submitting}>
          {submitting ? '保存中…' : submitLabel}
        </button>
        <button type="button" className={styles.textButton} onClick={onCancel} disabled={submitting}>
          取消
        </button>
      </div>
    </form>
  )
}
