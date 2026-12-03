/**
 * 概览 / Overview
 * 通用弹窗（2f）：遮罩 + 居中面板，渲染到 document.body。打开即聚焦面板里第一个可操作元素；Tab / Shift+Tab 只在
 * 面板内循环；Esc 或点击遮罩关闭；关闭（卸载）后焦点回到打开前的元素。由父组件决定是否渲染（渲染 = 打开）。
 * 不用原生 <dialog>：测试环境 jsdom 对 showModal 支持不完整。
 * Generic modal: a backdrop and a centred panel portalled to document.body. Focuses the first focusable
 * element, traps Tab inside, closes on Esc or a backdrop click, and returns focus to the previously
 * focused element on unmount. The parent opens it by rendering it. Not the native <dialog>, because
 * jsdom's showModal support is incomplete.
 *
 * 包含 / Contents
 * - Dialog({ title, onClose, children })。
 * - 内部 / Internal: FOCUSABLE_SELECTOR、focusableElements(container)。
 */
import { useEffect, useId, useRef, type KeyboardEvent, type MouseEvent, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import styles from './Dialog.module.css'

interface DialogProps {
  /** 弹窗标题，也是它的可访问名称。/ Heading and accessible name. */
  title: string
  /** Esc、点击遮罩时调用。/ Called on Esc or a backdrop click. */
  onClose: () => void
  children: ReactNode
}

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',')

/** 面板内可聚焦的元素（按文档顺序）/ Focusable elements inside the panel, in document order. */
function focusableElements(container: HTMLElement): HTMLElement[] {
  return Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR))
}

/**
 * 弹窗 / Modal dialog.
 * 输入 / Input: title、onClose、children。
 * 输出 / Output: 通过 portal 渲染到 body 的 role="dialog"（aria-modal）。/ a portalled modal dialog.
 * 步骤 / Steps
 * 1. 挂载时记下当前焦点，聚焦面板内第一个可操作元素（没有则聚焦面板本身）；卸载时把焦点还回去。
 *    Remember the focused element, focus the first focusable one, and restore focus on unmount.
 * 2. Esc → onClose；Tab 到最后一个再往后回到第一个，Shift+Tab 反之。/ Esc closes; Tab wraps around.
 * 3. 只有直接点在遮罩上（不是面板内）才关闭；先阻止 mousedown 的默认聚焦，保证焦点能回到打开按钮。
 *    Close only on the backdrop itself, preventing the default focus change so focus returns to the opener.
 */
export function Dialog({ title, onClose, children }: DialogProps) {
  const titleId = useId()
  const panelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const previouslyFocused = document.activeElement instanceof HTMLElement ? document.activeElement : null // 步骤 1
    const panel = panelRef.current
    if (panel !== null) (focusableElements(panel)[0] ?? panel).focus()
    return () => previouslyFocused?.focus()
  }, [])

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.stopPropagation() // 步骤 2 / Step 2
      onClose()
      return
    }
    if (event.key !== 'Tab' || panelRef.current === null) return
    const focusables = focusableElements(panelRef.current)
    if (focusables.length === 0) {
      event.preventDefault()
      return
    }
    const first = focusables[0]
    const last = focusables[focusables.length - 1]
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first.focus()
    }
  }

  function handleBackdropMouseDown(event: MouseEvent<HTMLDivElement>) {
    if (event.target !== event.currentTarget) return // 步骤 3 / Step 3
    // 阻止 mousedown 的默认聚焦，否则它会在关闭后把刚还给打开按钮的焦点移到 body。
    // Stop the default mousedown focus, which would otherwise move the restored focus to <body>.
    event.preventDefault()
    onClose()
  }

  return createPortal(
    <div className={styles.backdrop} data-testid="dialog-backdrop" onMouseDown={handleBackdropMouseDown}>
      <div
        ref={panelRef}
        className={styles.panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onKeyDown={handleKeyDown}
      >
        <h2 id={titleId} className={styles.title}>
          {title}
        </h2>
        {children}
      </div>
    </div>,
    document.body,
  )
}
