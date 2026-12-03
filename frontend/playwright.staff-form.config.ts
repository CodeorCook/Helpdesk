import { defineConfig, devices } from '@playwright/test';
export default defineConfig({testDir:'./tests',testMatch:'staff-form.spec.ts',workers:1,retries:0,
  use:{baseURL:'http://localhost:5181',channel:'chrome',trace:'off'},
  projects:[{name:'desktop',use:{...devices['Desktop Chrome']}}],
  webServer:{command:'npm run dev -- --port 5181',url:'http://localhost:5181',reuseExistingServer:false,timeout:30000},
});
