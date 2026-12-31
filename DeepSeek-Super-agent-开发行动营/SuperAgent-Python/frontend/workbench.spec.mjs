import { test, expect } from '@playwright/test';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
test('聊天草稿、已发消息、最近需求和同轮回答均可转任务', async ({ page }) => {
  const button = (name, root = page) => root.getByRole('button', { name, exact: true });
  const text = page.getByLabel('工作目标');
  const dialog = page.getByRole('dialog');
  const goal = dialog.getByLabel('任务目标');
  const first = '帮我整理一份项目周报';
  const second = '分析今天的运行日志';
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/');
  await button('开始聊天').click();
  await text.fill(first);
  await button('转为任务', page.locator('.composer')).click();
  await expect(goal).toHaveValue(first);
  await expect(dialog.getByLabel('标题')).toHaveValue(first);
  await button('取消').click();
  await expect(text).toHaveValue(first);
  await button('发送').click();
  const users = page.locator('article.user');
  const answers = page.locator('article.assistant');
  await expect(answers.first()).toContainText('Mock: ' + first);
  await expect(text).toHaveValue('');
  await button('最近需求转任务').click();
  await expect(goal).toHaveValue(first);
  await page.keyboard.press('Escape');
  await text.fill(second);
  await button('发送').click();
  await expect(answers.nth(1)).toContainText('Mock: ' + second);
  await button('转为任务', users.first()).click();
  await expect(goal).toHaveValue(first);
  await expect(dialog.getByRole('checkbox')).toHaveCount(0);
  await button('取消').click();
  await page.screenshot({ path: join(tmpdir(), 'lesson08-chat.png') });
  await button('转为任务', answers.first()).click();
  await expect(goal).toHaveValue(first);
  const include = dialog.getByLabel('附带本轮 AI 回答');
  await expect(include).not.toBeChecked();
  await include.check();
  await expect(dialog).toContainText('Mock: ' + first);
  await page.screenshot({ path: join(tmpdir(), 'lesson08-panel.png') });
  await button('取消').click();
  await page.setViewportSize({ width: 390, height: 800 });
  await page.reload();
  await expect(button('最近需求转任务')).toBeInViewport();
  await button('最近需求转任务').click();
  await expect(goal).toHaveValue(second);
  await expect(button('确认创建')).toBeInViewport();
  await button('取消').click();
  await page.screenshot({ path: join(tmpdir(), 'lesson08-mobile.png') });
  await page.setViewportSize({ width: 1200, height: 820 });
  await button('转为任务', answers.first()).click();
  await include.check();
  await dialog.getByLabel('输入模板').selectOption('article');
  await button('确认创建').click();
  await button('查看任务').click();
  await expect(page.locator('.detail h1')).toHaveText(first);
  await expect(page.locator('.detail section').first()).toContainText('Mock: ' + first);
  await expect(page.locator('.detail section').first()).not.toContainText(second);
  await expect(page.getByRole('link', { name: /draft.md/ })).toBeVisible({ timeout: 10000 });
  const list = await (await page.request.get('/api/v1/tasks')).json();
  expect(list.data.tasks).toHaveLength(1);
  const task = (
    await (await page.request.get('/api/v1/tasks/' + list.data.tasks[0].task_id)).json()
  ).data;
  expect(task.goal).toBe(first + '\n\n参考回答\nMock: ' + first);
  expect(task.source_session_id).toBeTruthy();
  await page.screenshot({ path: join(tmpdir(), 'lesson08-task.png') });
  await button('接受结果').click();
  await expect(page.locator('.detail')).toContainText('已接受');
  await button('待审阅').click();
  await expect(page.locator('.rail')).toContainText('暂无匹配');
  expect(errors).toEqual([]);
});

test('Markdown 展示、模板加载失败重试、继续聊天与停止', async ({ page }) => {
  const button = (name) => page.getByRole('button', { name, exact: true });
  await page.goto('/');
  await button('新建聊天').click();
  const input = page.getByLabel('工作目标');
  await input.fill(
    '文档示例\n\n## 示例标题\n\n| 名称 | 值 |\n|---|---|\n| A | 1 |\n\n```js\nconst a = 1\n```\n\n<img src=x onerror=alert(1)>',
  );
  await button('发送').click();
  await expect(page.locator('.answer table')).toBeVisible();
  await expect(page.locator('.answer pre')).toContainText('const a');
  await expect(page.locator('.answer img')).toHaveCount(0);
  const draft = '准备交付清单';
  await input.fill(draft);
  await page.route('**/api/v1/input-templates', (route) => route.abort(), { times: 1 });
  await page.locator('.composer .convert').click();
  const panel = page.getByRole('dialog');
  await panel.getByText('重试', { exact: true }).click();
  await expect(panel.getByLabel('任务目标')).toHaveValue(draft);
  await button('确认创建').click();
  await button('继续聊天').click();
  await expect(input).toHaveValue(draft);
  await input.fill('/slow');
  await button('发送').click();
  await button('停止').click();
  await expect(page.locator('.assistant').last()).toContainText('已取消');
  await page.getByLabel('工作信息').click();
  await expect(panel).toContainText(draft);
});

if (process.env.CHAT_LOCAL_CHOICES === 'true') {
  test('切换模型保留草稿且首发前不创建会话', async ({ page }) => {
    const posts = [];
    page.on('request', (r) => {
      if (r.method() === 'POST' && r.url().includes('/chat/sessions')) posts.push(r.url());
    });
    await page.goto('/');
    await page.getByRole('button', { name: '开始聊天' }).click();
    await page.locator('.model').filter({ hasText: 'Mock' }).click();
    const picker = page.locator('.model-trigger');
    await expect(picker).toHaveAttribute('data-cli', 'mock');
    const draft = page.getByLabel('工作目标');
    await draft.fill('仅验证选择，不发送');

    await page.setViewportSize({ width: 390, height: 820 });
    await page.getByRole('button', { name: '收起会话列表' }).click();
    await picker.click();
    await page.keyboard.press('Escape');
    await expect(page.locator('.model-options')).toHaveCount(0);
    for (const cli of ['codex', 'deepseek', 'mock']) {
      await picker.click();
      await page.locator('.model-options [data-cli="' + cli + '"]').click();
      await expect(picker).toHaveAttribute('data-cli', cli);
      await expect(picker.locator('.model-icon')).toBeVisible();
      await expect(draft).toHaveValue('仅验证选择，不发送');
    }
    expect(posts).toEqual([]);
    await expect(page.locator('.session')).toHaveCount(0);
    await draft.fill('验证首条消息');
    await page.getByRole('button', { name: '发送', exact: true }).click();
    await expect(page.locator('article.assistant')).toContainText('Mock: 验证首条消息');
    await page.setViewportSize({ width: 1200, height: 820 });
    await page.reload();
    await expect(page.locator('.session')).toHaveCount(1);
    await expect(page.locator('.session')).toContainText('验证首条消息');
  });
}
