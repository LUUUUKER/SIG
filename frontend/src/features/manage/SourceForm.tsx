/**
 * 概览 / Overview
 * 信息源表单（2e-2）：新建与编辑共用的受控表单——名称、网址、类型、标签（general + 启用领域勾选框）、启用、备注。
 * 先用 lib/sourceForms 在前端校验（错误显示在字段或标签组下方）；提交失败（如网址重复 409）时后端说明显示在表单
 * 顶部，表单保持打开、内容不丢。
 * Source form shared by create and edit: name, URL, kind, tags (general + active-domain checkboxes),
 * enabled and notes. Validates locally with lib/sourceForms; a failed submit (e.g. a 409 duplicate URL)
 * shows the backend message at the top and keeps the form open.
 *
 * 包含 / Contents
 * - SourceForm({ formId, label, initialDraft, activeDomains, submitLabel, onSubmit, onCancel })。
 * - 内部 / Internal: TextField（单个文本输入 / 多行输入及其提示与错误）。
 */
import { useEffect, useRef, useState, type FormEvent, type RefObject } from 'react'
import {
  normalizeSourceDraft,
  SOURCE_KIND_LABELS,
  SOURCE_KINDS,
  validateSourceDraft,
  type SourceDraft,
  type SourceFieldErrors,
  type SourceKind,
} from '../../lib/sourceForms'
import type { DomainInfo } from '../../services/types'
import styles from './Manage.module.css'

interface SourceFormProps {
  /** 元素 id 前缀。/ id prefix for the form's elements. */
  formId: string
  /** 表单的可访问名称，例如"新建信息源"。/ accessible name. */
  label: string
  initialDraft: SourceDraft
  /** 可勾选的启用领域（按顺序）。/ Active domains offered as tags, in order. */
  activeDomains: DomainInfo[]
  submitLabel: string
  /** 提交整理后的内容；抛错表示失败。/ Throws on failure. */
  onSubmit: (draft: SourceDraft) => Promise<void>
  onCancel: () => void
}

interface TextFieldProps {
  inputId: string
  label: string
  hint: string
  value: string
  error: string | undefined
  multiline?: boolean
  wide?: boolean
  inputRef?: RefObject<HTMLInputElement | null>
  onChange: (value: string) => void
}

/**
 * 文本字段 / Text field.
 * 输出 / Output: label + 输入框（或多行）+ 错误 + 提示；错误与提示在 <label> 之外，只通过 aria-describedby 关联。
 */
function TextField({ inputId, label, hint, value, error, multiline, wide, inputRef, onChange }: TextFieldProps) {
  const hintId = `${inputId}-hint`
  const errorId = `${inputId}-error`
  const commonProps = {
    id: inputId,
    value,
    'aria-invalid': error !== undefined,
    'aria-describedby': error === undefined ? hintId : `${errorId} ${hintId}`,
  }
  return (
    <div className={`${styles.field} ${wide ? styles.wideField : ''}`}>
      <label htmlFor={inputId}>{label}</label>
      {multiline ? (
        <textarea {...commonProps} rows={3} onChange={(event) => onChange(event.target.value)} />
      ) : (
        <input {...commonProps} ref={inputRef} type="text" onChange={(event) => onChange(event.target.value)} />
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
}

/**
 * 信息源表单 / Source form.
 * 步骤 / Steps
 * 1. 打开时聚焦名称。/ Focus the name on open.
 * 2. 修改字段时清除对应错误（勾选标签清除 tags 错误）。/ Editing clears the related error.
 * 3. 提交：前端校验不通过则显示错误并停止；通过则提交整理后的内容，期间按钮禁用；失败显示后端说明。
 *    Validate, submit the normalized draft, and show the backend message on failure.
 */
export function SourceForm({
  formId,
  label,
  initialDraft,
  activeDomains,
  submitLabel,
  onSubmit,
  onCancel,
}: SourceFormProps) {
  const [draft, setDraft] = useState<SourceDraft>(initialDraft)
  const [fieldErrors, setFieldErrors] = useState<SourceFieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const nameInputRef = useRef<HTMLInputElement>(null)
  const tagsErrorId = `${formId}-tags-error`

  useEffect(() => {
    nameInputRef.current?.focus() // 步骤 1 / Step 1
  }, [])

  /** 更新草稿并清除相关错误 / Update the draft and clear the related error. */
  function changeDraft(changes: Partial<SourceDraft>, errorKey: keyof SourceFieldErrors | null) {
    setDraft((current) => ({ ...current, ...changes })) // 步骤 2 / Step 2
    if (errorKey !== null) setFieldErrors((current) => ({ ...current, [errorKey]: undefined }))
  }

  function toggleDomain(domainId: string, checked: boolean) {
    const domainIds = checked ? [...draft.domainIds, domainId] : draft.domainIds.filter((id) => id !== domainId)
    changeDraft({ domainIds }, 'tags')
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const errors = validateSourceDraft(draft) // 步骤 3 / Step 3
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return
    setFormError(null)
    setSubmitting(true)
    try {
      await onSubmit(normalizeSourceDraft(draft))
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
      <TextField
        inputId={`${formId}-name`}
        label="名称"
        hint="表格里显示的名字，最多 64 个字"
        value={draft.name}
        error={fieldErrors.name}
        inputRef={nameInputRef}
        onChange={(name) => changeDraft({ name }, 'name')}
      />
      <div className={styles.field}>
        <label htmlFor={`${formId}-kind`}>类型</label>
        <select
          id={`${formId}-kind`}
          value={draft.kind}
          aria-describedby={`${formId}-kind-hint`}
          onChange={(event) => changeDraft({ kind: event.target.value as SourceKind }, null)}
        >
          {SOURCE_KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {SOURCE_KIND_LABELS[kind]}
            </option>
          ))}
        </select>
        <span id={`${formId}-kind-hint`} className={styles.hint}>
          阶段 4 先支持 RSS / Atom 的自动抓取
        </span>
      </div>
      <TextField
        inputId={`${formId}-url`}
        label="网址"
        hint="完整地址，例如 https://example.com/feed.xml"
        value={draft.url}
        error={fieldErrors.url}
        wide
        onChange={(url) => changeDraft({ url }, 'url')}
      />
      <fieldset
        className={`${styles.fieldset} ${styles.wideField}`}
        aria-invalid={fieldErrors.tags !== undefined}
        aria-describedby={fieldErrors.tags !== undefined ? tagsErrorId : undefined}
      >
        <legend>标签</legend>
        <p className={styles.hint}>领域标签是优先提示，不是硬限制；general 的内容可以进入任一领域。</p>
        <div className={styles.checkboxes}>
          <label className={styles.checkbox}>
            <input
              type="checkbox"
              checked={draft.isGeneral}
              onChange={(event) => changeDraft({ isGeneral: event.target.checked }, 'tags')}
            />
            general（任何领域都可收录）
          </label>
          {activeDomains.map((domain) => (
            <label key={domain.id} className={styles.checkbox}>
              <input
                type="checkbox"
                checked={draft.domainIds.includes(domain.id)}
                onChange={(event) => toggleDomain(domain.id, event.target.checked)}
              />
              {domain.name}
            </label>
          ))}
        </div>
        {fieldErrors.tags !== undefined && (
          <span id={tagsErrorId} className={styles.fieldError} role="alert">
            {fieldErrors.tags}
          </span>
        )}
      </fieldset>
      <label className={`${styles.checkbox} ${styles.wideField}`}>
        <input
          type="checkbox"
          checked={draft.enabled}
          onChange={(event) => changeDraft({ enabled: event.target.checked }, null)}
        />
        启用（关闭后不再抓取，已有内容保留）
      </label>
      <TextField
        inputId={`${formId}-notes`}
        label="备注"
        hint="只给自己看的说明，最多 2000 个字（可留空）"
        value={draft.notes}
        error={fieldErrors.notes}
        multiline
        wide
        onChange={(notes) => changeDraft({ notes }, 'notes')}
      />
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
