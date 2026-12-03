/**
 * 概览 / Overview
 * 收藏文件夹表单（2f）：新建与编辑共用的受控表单——名称、说明。先用 lib/collectionForms 在前端校验，错误显示在字段下方；
 * 提交失败（如重名 409）时把后端说明显示在表单顶部，表单保持打开、内容不丢。
 * Folder form shared by create and edit: name and description. Validates locally with lib/collectionForms;
 * a failed submit (e.g. a 409 duplicate name) shows the backend message at the top and keeps the form.
 *
 * 包含 / Contents
 * - CollectionForm({ formId, label, initialDraft, submitLabel, onSubmit, onCancel })。
 * - 内部 / Internal: FIELDS（字段配置）。
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import {
  normalizeCollectionDraft,
  validateCollectionDraft,
  type CollectionDraft,
  type CollectionFieldErrors,
} from '../../lib/collectionForms'
import styles from './Saved.module.css'

interface CollectionFormProps {
  /** 元素 id 前缀。/ id prefix for the form's elements. */
  formId: string
  /** 表单的可访问名称，例如"新建文件夹"。/ accessible name. */
  label: string
  initialDraft: CollectionDraft
  submitLabel: string
  /** 提交整理后的内容；抛错表示失败。/ Throws on failure. */
  onSubmit: (draft: CollectionDraft) => Promise<void>
  onCancel: () => void
}

interface FieldConfig {
  field: keyof CollectionDraft
  label: string
  hint: string
  multiline?: boolean
}

const FIELDS: FieldConfig[] = [
  { field: 'name', label: '名称', hint: '文件夹名称，最多 64 个字，不能与其他文件夹重名' },
  { field: 'description', label: '说明', hint: '这个文件夹收什么，最多 500 个字（可留空）', multiline: true },
]

/**
 * 文件夹表单 / Folder form.
 * 步骤 / Steps
 * 1. 打开时聚焦名称。/ Focus the name on open.
 * 2. 修改字段时清除该字段的错误。/ Editing clears that field's error.
 * 3. 提交：前端校验不通过则显示错误并停止；通过则提交整理后的内容，期间按钮禁用；失败显示后端说明。
 *    Validate, submit the trimmed draft, and show the backend message on failure.
 */
export function CollectionForm({ formId, label, initialDraft, submitLabel, onSubmit, onCancel }: CollectionFormProps) {
  const [draft, setDraft] = useState<CollectionDraft>(initialDraft)
  const [fieldErrors, setFieldErrors] = useState<CollectionFieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const nameInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    nameInputRef.current?.focus() // 步骤 1 / Step 1
  }, [])

  function changeField(field: keyof CollectionDraft, value: string) {
    setDraft((current) => ({ ...current, [field]: value })) // 步骤 2 / Step 2
    setFieldErrors((current) => ({ ...current, [field]: undefined }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const errors = validateCollectionDraft(draft) // 步骤 3 / Step 3
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return
    setFormError(null)
    setSubmitting(true)
    try {
      await onSubmit(normalizeCollectionDraft(draft))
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
        // 错误与提示放在 <label> 之外，避免混进输入框的可访问名称。/ Keep them out of the accessible name.
        const commonProps = {
          id: inputId,
          name: field,
          value: draft[field],
          'aria-invalid': error !== undefined,
          'aria-describedby': error === undefined ? hintId : `${errorId} ${hintId}`,
        }
        return (
          <div key={field} className={styles.field}>
            <label htmlFor={inputId}>{fieldLabel}</label>
            {multiline ? (
              <textarea {...commonProps} rows={2} onChange={(event) => changeField(field, event.target.value)} />
            ) : (
              <input
                {...commonProps}
                ref={nameInputRef}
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
