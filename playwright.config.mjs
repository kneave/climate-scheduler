// Playwright configuration for climate-scheduler UI tests.
// Serves the repo root statically so the harness loads the real built
// frontend artifacts without any bundler in the test loop.
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests/ui',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 2 : undefined,
  reporter: process.env.CI ? [['github'], ['html', { open: 'never' }]] : 'list',
  timeout: 45_000,
  use: {
    baseURL: 'http://127.0.0.1:8123',
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  // Static server with /climate_scheduler/static alias onto the repo's
  // frontend dir (the built card hard-codes that URL prefix).
  webServer: {
    command: 'node tests/ui/server.mjs',
    port: 8123,
    reuseExistingServer: !process.env.CI,
    env: { PORT: '8123' },
  },
});
