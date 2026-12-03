import {defineConfig} from '@playwright/test';
import base from './playwright.staff-form.config';
export default defineConfig(base,{testMatch:'completion.spec.ts'});
