import { test, expect } from '@playwright/test';

// After a deploy, a page file from the old build is gone: the app reloads into the new build, but only once a minute
test('a missing page file from an old build reloads once, never in a loop', async ({ page }) => {
  await page.route('**/api/v1/**', route => route.fulfill({ status: 401, json: { detail: 'no' } }));
  await page.goto('/login');
  const loads: number[] = [];
  page.on('load', () => loads.push(Date.now()));
  const fire = () => page.evaluate(() => window.dispatchEvent(new Event('vite:preloadError', { cancelable: true })));

  await Promise.all([page.waitForEvent('load'), fire()]);
  expect(loads.length).toBe(1);
  expect(await page.evaluate(() => sessionStorage.getItem('quantara-reloaded-at'))).not.toBeNull();

  await fire();  // again within a minute: no second reload
  await page.waitForTimeout(800);
  expect(loads.length).toBe(1);
});
