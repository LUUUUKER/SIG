/**
 * 概览 / Overview
 * 集成测试 IN1–IN10（2d-2；IN8 领域管理为 2e-1，IN9 信息源管理为 2e-2，IN10 收藏夹为 2f）：前端 http 模式 + 真实后端 + sig_e2e 库（每次运行整库重建并写入演示数据）。
 * 证明页面的数据确实来自后端，而且写操作（收藏、更新）真的落进了数据库。用例按顺序执行；会改数据的
 * IN4 自己还原，IN5 新增的 3 条放在后面且不影响 IN6、IN7。
 * Integration tests IN1–IN7: http-mode frontend, real backend, freshly recreated sig_e2e. They prove the
 * data comes from the backend and that writes (saving, refreshing) persist. Run serially; IN4 restores
 * its own changes and IN5's three new items do not affect IN6 / IN7.
 *
 * 包含 / Contents
 * - DEFAULT_DOMAIN_NAMES：后端默认七领域的名称与顺序。/ the backend's default domains in order.
 * - articleCards(page)：列表卡片（通过收藏按钮定位）。/ article cards located via their save buttons.
 * - IN1–IN10。
 */
import { expect, test, type Locator, type Page } from '@playwright/test'

const DEFAULT_DOMAIN_NAMES = ['AI', '科技', 'GitHub', '金融', '中美政治', '体育', '影视']
const EMPTY_SAVED_MESSAGE = '还没有收藏。点击内容旁的 ◇ 即可加入。'

test.describe.configure({ mode: 'serial' })

/** 列表卡片 / Article cards, found via their save buttons. */
function articleCards(page: Page): Locator {
  return page.locator('article').filter({ has: page.getByRole('button', { name: /^(收藏文章|取消收藏)$/ }) })
}

test('IN1: home reads domains, headlines and news from the backend without console errors', async ({ page }) => {
  const errors: string[] = []
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text())
  })
  page.on('pageerror', (error) => errors.push(error.message))

  const feedResponse = page.waitForResponse((response) => response.url().endsWith('/api/feed'))
  await page.goto('/')
  expect((await feedResponse).status()).toBe(200)

  const domainsNav = page.getByRole('navigation', { name: 'DOMAINS' })
  await expect(domainsNav.getByRole('link')).toContainText(DEFAULT_DOMAIN_NAMES)
  const carousel = page.getByRole('region', { name: '七个领域头版轮播' })
  await expect(carousel.getByRole('button', { name: /^查看.+头版$/ })).toHaveCount(DEFAULT_DOMAIN_NAMES.length)
  await expect(articleCards(page).first()).toBeVisible()
  await expect(articleCards(page).first().getByText('演示', { exact: true })).toBeVisible()

  await page.waitForLoadState('networkidle')
  expect(errors).toEqual([])
})

test('IN2: a domain page filters by slug and type; an unknown slug shows 404', async ({ page }) => {
  await page.goto('/domain/ai?type=curated')
  await expect(page.getByRole('heading', { level: 1, name: 'AI' })).toBeVisible()
  await expect(articleCards(page).first()).toBeVisible()
  for (const card of await articleCards(page).all()) {
    await expect(card.getByText('精选文章', { exact: true })).toBeVisible()
    await expect(card.getByText('AI', { exact: true })).toBeVisible()
  }

  await page.goto('/domain/no-such-domain')
  await expect(page.getByRole('heading', { name: '页面不存在' })).toBeVisible()
})

test('IN3: the article page loads, and the backend generates the analysis on demand', async ({ page }) => {
  const analysisResponse = page.waitForResponse((response) =>
    response.url().endsWith('/api/articles/news-ai-agents/analysis'),
  )
  await page.goto('/article/news-ai-agents')

  await expect(page.getByRole('heading', { level: 1, name: '当 AI 开始替你行动，谁来决定它的边界？' })).toBeVisible()
  expect((await analysisResponse).status()).toBe(200)
  await expect(page.getByText(/一个有用的解读/)).toBeVisible()
})

test('IN4: saving persists in the database across reloads, and unsaving removes it', async ({ page }) => {
  await page.goto('/')
  const firstCard = articleCards(page).first()
  await expect(firstCard).toBeVisible()
  const title = (await firstCard.getByRole('link').first().textContent()) ?? ''
  expect(title).not.toBe('')

  await firstCard.getByRole('button', { name: '收藏文章' }).click()
  await expect(firstCard.getByRole('button', { name: '取消收藏' })).toBeVisible()
  await page.getByRole('link', { name: '收藏', exact: true }).click() // 2f 起左栏入口叫"收藏" / renamed in 2f
  // 先确认已进入稍后阅读页，再只在卡片里找标题：首页的头版与列表可能同时出现同一标题。
  // Confirm the saved page first, then look only inside cards: home can show the same title twice.
  const savedHeading = page.getByRole('heading', { level: 2, name: '稍后阅读' }) // 2f 起 h1 为"收藏" / h1 is 收藏
  await expect(savedHeading).toBeVisible()
  await expect(articleCards(page).getByRole('link', { name: title })).toBeVisible()

  await page.reload() // 收藏在服务器上，而不是浏览器里 / saved on the server, not in the browser
  await expect(savedHeading).toBeVisible()
  await expect(articleCards(page).getByRole('link', { name: title })).toBeVisible()

  await page.getByRole('button', { name: '取消收藏' }).click()
  await expect(page.getByText(EMPTY_SAVED_MESSAGE)).toBeVisible()
  await page.reload()
  await expect(page.getByText(EMPTY_SAVED_MESSAGE)).toBeVisible()
})

test('IN5: a manual refresh runs on the backend, then the banner adds the 3 new items', async ({ page }) => {
  await page.goto('/')
  await expect(articleCards(page).first()).toBeVisible()
  const countBefore = await articleCards(page).count()

  await page.getByRole('button', { name: '立即更新' }).click()
  await expect(page.getByText('更新中…')).toBeVisible()
  const banner = page.getByRole('button', { name: '有 3 条新内容 · 点击查看' })
  await expect(banner).toBeVisible({ timeout: 15_000 })
  await expect(articleCards(page)).toHaveCount(countBefore) // 点击前列表不变 / unchanged until clicked

  await banner.click()
  await expect(articleCards(page)).toHaveCount(countBefore + 3)
})

test('IN6: chat sends to the backend and shows its demo reply about the current context', async ({ page }) => {
  await page.goto('/')
  await expect(articleCards(page).first()).toBeVisible()
  const chatResponse = page.waitForResponse((response) => response.url().endsWith('/api/chat'))

  await page.locator('#chat-input').fill('今天有什么值得读？')
  await page.locator('#chat-input').press('Enter')

  expect((await chatResponse).status()).toBe(200)
  const chatPanel = page.locator('#chat')
  await expect(chatPanel.getByText(/当前关联：为你精选/)).toBeVisible()
  await expect(chatPanel.getByText('（演示回复：尚未连接模型。）', { exact: false })).toBeVisible()
})

test('IN7: event search goes to the backend and reports that it is not connected', async ({ page }) => {
  await page.goto('/events')
  const searchResponse = page.waitForResponse((response) => response.url().endsWith('/api/events/search'))

  await page.getByRole('button', { name: '搜索活动' }).click()

  expect((await searchResponse).status()).toBe(200)
  await expect(page.getByText(/活动搜索尚未接入真实数据源/)).toBeVisible()
})

test('IN8: domain management persists on the backend and drives the sidebar', async ({ page }) => {
  const domainsNav = page.getByRole('navigation', { name: 'DOMAINS' })
  await page.goto('/manage/domains')
  await expect(page.getByRole('table', { name: '启用的领域' })).toBeVisible()

  await page.getByRole('button', { name: '新建领域' }).click()
  const form = page.getByRole('form', { name: '新建领域' })
  await form.getByLabel('名称').fill('Board Games')
  await form.getByLabel('说明').fill('桌游与策略游戏')
  await form.getByRole('button', { name: '创建' }).click()
  await expect(page.getByRole('cell', { name: 'board-games' })).toBeVisible()
  await expect(domainsNav.getByRole('link', { name: 'Board Games' })).toBeVisible()

  await page.reload() // 存在后端数据库 / persisted on the backend
  await expect(page.getByRole('cell', { name: 'board-games' })).toBeVisible()

  await page.getByRole('button', { name: '归档「Board Games」' }).click()
  await expect(domainsNav.getByRole('link', { name: 'Board Games' })).toHaveCount(0)
  await page.reload()
  await expect(page.getByText('已归档（1）')).toBeVisible()
  await expect(domainsNav.getByRole('link', { name: 'Board Games' })).toHaveCount(0)

  await page.getByText('已归档（1）').click()
  await page.getByRole('button', { name: '恢复「Board Games」' }).click()
  await expect(domainsNav.getByRole('link', { name: 'Board Games' })).toBeVisible()
  await expect(page.getByText(/^已归档（/)).toHaveCount(0)
})

test('IN9: source management (create with a tag, toggle enabled, delete) persists on the backend', async ({ page }) => {
  await page.goto('/manage/sources')
  const table = page.getByRole('table', { name: '信息源' })
  await expect(table.getByRole('row')).toHaveCount(9) // 表头 + 8 个演示信息源 / header + 8 demo sources

  await page.getByRole('button', { name: '新建信息源' }).click()
  const form = page.getByRole('form', { name: '新建信息源' })
  await form.getByLabel('名称').fill('Example Feed')
  await form.getByLabel('网址').fill('https://example.com/feed.xml')
  await form.getByLabel('类型').selectOption('rss')
  await form.getByRole('checkbox', { name: 'AI' }).check()
  await form.getByRole('button', { name: '创建' }).click()
  await expect(form).toHaveCount(0)

  await page.reload() // 存在后端数据库 / persisted on the backend
  const createdRow = table.getByRole('row').filter({ hasText: 'Example Feed' })
  await expect(createdRow.getByText('RSS / Atom')).toBeVisible()
  await expect(createdRow.getByText('AI', { exact: true })).toBeVisible()
  await expect(createdRow.getByText('尚未抓取')).toBeVisible()

  const enabledSwitch = page.getByRole('switch', { name: '启用「Example Feed」' })
  await expect(enabledSwitch).toBeChecked()
  await enabledSwitch.click()
  await expect(enabledSwitch).not.toBeChecked()
  await expect(enabledSwitch).toBeEnabled() // 保存完成 / save finished
  await page.reload()
  await expect(page.getByRole('switch', { name: '启用「Example Feed」' })).not.toBeChecked()

  await page.getByRole('button', { name: '删除「Example Feed」' }).click()
  await page.getByRole('button', { name: '确认删除「Example Feed」' }).click()
  await expect(createdRow).toHaveCount(0)
  await page.reload()
  await expect(table.getByRole('row')).toHaveCount(9)
  await expect(table.getByRole('row').filter({ hasText: 'Example Feed' })).toHaveCount(0)
})

test('IN10: folders, save-to and notes persist on the backend; deleting a folder keeps the article', async ({ page }) => {
  await page.goto('/saved')
  await expect(page.getByRole('heading', { level: 2, name: '稍后阅读' })).toBeVisible()
  await page.getByRole('button', { name: '新建文件夹' }).click()
  const createForm = page.getByRole('form', { name: '新建文件夹' })
  await createForm.getByLabel('名称').fill('研究')
  await createForm.getByRole('button', { name: '创建' }).click()
  await expect(page.getByRole('heading', { level: 2, name: '研究' })).toBeVisible()

  await page.goto('/')
  const firstCard = articleCards(page).first()
  const title = (await firstCard.getByRole('link').first().textContent()) ?? ''
  await firstCard.getByRole('button', { name: '收藏到…' }).click()
  const dialog = page.getByRole('dialog', { name: '收藏到…' })
  await dialog.getByRole('checkbox', { name: '稍后阅读' }).check()
  await dialog.getByRole('checkbox', { name: '研究' }).check()
  await dialog.getByRole('button', { name: '保存' }).click()
  await expect(dialog).toBeHidden()
  await expect(firstCard.getByRole('button', { name: '取消收藏' })).toBeVisible()

  await page.reload() // 存在后端数据库 / persisted on the backend
  await page.getByRole('link', { name: '收藏', exact: true }).click()
  const folderTabs = page.getByRole('navigation', { name: '收藏文件夹' })
  await expect(folderTabs.getByRole('link', { name: '稍后阅读（1 篇）' })).toBeVisible()
  await folderTabs.getByRole('link', { name: '研究（1 篇）' }).click()
  await expect(articleCards(page).getByRole('link', { name: title })).toBeVisible()

  await page.getByRole('button', { name: '写备注' }).click()
  await page.getByRole('textbox', { name: '备注' }).fill('第二节最有用') // getByLabel 会同时匹配表单"编辑备注" / getByLabel also matches the form
  await page.getByRole('button', { name: '保存备注' }).click()
  await expect(articleCards(page).getByText('第二节最有用')).toBeVisible()
  await page.reload()
  await expect(articleCards(page).getByText('第二节最有用')).toBeVisible()

  await page.getByRole('button', { name: '删除文件夹' }).click()
  await page.getByRole('button', { name: '确认删除' }).click()
  await expect(page).toHaveURL(/\/saved$/)
  await expect(folderTabs.getByRole('link', { name: /^研究/ })).toHaveCount(0)
  await expect(articleCards(page).getByRole('link', { name: title })).toBeVisible() // 文章还在稍后阅读 / still saved

  await page.getByRole('button', { name: '取消收藏' }).click() // 还原，避免影响后续运行 / clean up
  await expect(page.getByText(EMPTY_SAVED_MESSAGE)).toBeVisible()
})
