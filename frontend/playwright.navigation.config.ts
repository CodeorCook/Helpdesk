import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  testMatch: ['return-navigation.spec.ts','passwords.spec.ts'],
  outputDir: './test-results/return-navigation',
  workers: 2,
  retries: 0,
  use: { baseURL: 'http://localhost:5181', channel: 'chrome', trace: 'off' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', use: { ...devices['iPhone 13'], defaultBrowserType: 'chromium' } },
  ],
  // Separate server from the user's running app; API traffic is intercepted in the tests.
  webServer: { command: 'npm run dev -- --port 5181', url: 'http://localhost:5181', reuseExistingServer: false, timeout: 30000 },
});
