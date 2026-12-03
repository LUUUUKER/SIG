/**
 * 概览 / Overview
 * 通用弹窗测试 C17（2f）：打开时聚焦第一个可操作元素；Tab / Shift+Tab 在弹窗内循环；Esc 与点击遮罩关闭，
 * 点面板内部不关闭；关闭（卸载）后焦点回到打开它的按钮。
 * Test C17: focuses the first focusable element, traps Tab, closes on Esc and backdrop clicks (not panel
 * clicks), and returns focus to the opener on unmount.
 *
 * 包含 / Contents
 * - 内部 / Internal: Harness（一个打开按钮 + 可开关的弹窗）。/ an opener button and a toggled dialog.
 */
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { Dialog } from './Dialog'

/** 测试用宿主：按钮打开弹窗，onClose 关闭并记录次数 / Opener button plus the dialog. */
function Harness({ onClose }: { onClose: () => void }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        打开
      </button>
      {open && (
        <Dialog
          title="收藏到…"
          onClose={() => {
            onClose()
            setOpen(false)
          }}
        >
          <p>说明文字</p>
          <button type="button">第一个</button>
          <button type="button">最后一个</button>
        </Dialog>
      )}
    </>
  )
}

describe('Dialog', () => {
  it('C17: focuses inside, traps Tab, closes on Esc / backdrop only, and restores focus to the opener', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<Harness onClose={onClose} />)
    const opener = screen.getByRole('button', { name: '打开' })

    await user.click(opener)
    const dialog = screen.getByRole('dialog', { name: '收藏到…' })
    expect(dialog).toHaveAttribute('aria-modal', 'true')
    expect(screen.getByRole('button', { name: '第一个' })).toHaveFocus()

    await user.tab()
    expect(screen.getByRole('button', { name: '最后一个' })).toHaveFocus()
    await user.tab()
    expect(screen.getByRole('button', { name: '第一个' })).toHaveFocus()
    await user.tab({ shift: true })
    expect(screen.getByRole('button', { name: '最后一个' })).toHaveFocus()

    await user.click(screen.getByText('说明文字'))
    expect(onClose).not.toHaveBeenCalled()

    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(opener).toHaveFocus()

    await user.click(opener)
    await user.click(screen.getByTestId('dialog-backdrop'))
    expect(onClose).toHaveBeenCalledTimes(2)
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(opener).toHaveFocus()
  })
})
