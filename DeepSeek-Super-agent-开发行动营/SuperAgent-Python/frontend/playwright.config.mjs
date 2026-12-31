import { defineConfig } from '@playwright/test';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
const baseURL = 'http://127.0.0.1:18741';
export default defineConfig({
  testMatch: '**/workbench.spec.mjs',
  workers: 1,
  outputDir: join(tmpdir(), 'superagent-ui-' + process.pid),
  use: {
    baseURL,
    channel: process.env.UI_BROWSER || (process.platform === 'win32' ? 'msedge' : 'chromium'),
    viewport: { width: 1200, height: 820 },
  },
  webServer: {
    command:
      process.platform === 'win32'
        ? '.venv\\Scripts\\python.exe -m tests.ui_server'
        : '.venv/bin/python -m tests.ui_server',
    cwd: '../backend',
    url: baseURL,
    reuseExistingServer: false,
    stdout: 'ignore',
    stderr: 'pipe',
  },
});
