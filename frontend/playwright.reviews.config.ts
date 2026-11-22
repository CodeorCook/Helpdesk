import { defineConfig } from '@playwright/test';
import base from './playwright.staff-ui.config';

// Use installed Chrome; no browser download or database-backed server required.
export default defineConfig({
  ...base,
  testMatch: 'customer-reviews.spec.ts',
  projects: base.projects?.map(project => ({...project,use:{...project.use,channel:'chrome'}})),
});
