import { test, expect } from '@playwright/test';
import saved from './fixtures/protection.json' with { type: 'json' };

test('insurance cover starts from what Quantara knows, saves the household and shows the gaps', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('quantara_user', JSON.stringify({ id: '1', email: 'analyst@quantara.com' })));
  await page.route('**/api/v1/**', route => route.fulfill({ json: {} }));
  await page.route('**/api/v1/watchlist/**', route =>
    route.fulfill({ json: route.request().url().includes('alerts') ? { alerts: [], unread_count: 0 } : { items: [] } }));
  await page.route('**/api/v1/auth/refresh', route => route.fulfill({ json: { access_token: 'tok' } }));
  const suggested = { age: 38, monthly_expenses: 110000, liquid_savings: 300000 };
  let body: Record<string, unknown> | null = null;
  await page.route('**/api/v1/protection', route => {
    if (route.request().method() === 'PUT') {
      body = route.request().postDataJSON();
      return route.fulfill({ json: { ...saved, saved_on: '2026-12-03', suggested } });
    }
    return route.fulfill({ json: { profile: null, saved_on: null, suggested, strategy: null } });
  });

  await page.goto('/insurance');
  await expect(page.getByRole('link', { name: 'Insurance cover' })).toBeVisible();
  // Age, expenses and savings come from the retirement goal and portfolios
  await expect(page.getByLabel('Age')).toHaveValue('38');
  await expect(page.getByLabel('Household expenses')).toHaveValue('110000');
  await expect(page.getByLabel('Savings and investments')).toHaveValue('300000');

  await page.getByLabel('Your income').fill('2400000');
  await page.getByLabel('Married?').selectOption('Married');
  await page.getByLabel("Partner's income").fill('1200000');
  await page.getByRole('button', { name: 'Add someone' }).click();
  await page.getByLabel('Relation').selectOption('parent');
  await page.getByLabel('Age').nth(1).fill('66');
  await expect(page.getByLabel("Your parents' health cover")).toBeVisible();  // asked only once a parent depends on you
  await page.getByLabel('Diabetes').check();
  await page.getByRole('button', { name: 'Work out my cover' }).click();

  await expect.poll(() => body).not.toBeNull();
  expect(body).toMatchObject({ age: 38, income: 2400000, marital_status: 'Married', spouse_income: 1200000,
    dependent_details: [{ relation: 'parent', age: 66 }], dependents: 1, health_conditions: ['diabetes'] });

  const score = page.getByRole('region', { name: 'Protection score' });
  await expect(score).toContainText('12/ 100 · High Risk');
  const table = page.getByRole('region', { name: 'Cover and gaps' });
  await expect(table.getByRole('row', { name: /Term life/ })).toContainText('₹1.72 Cr');
  await expect(table.getByRole('row', { name: /Parents' health/ })).toContainText('₹7.0L');
  await expect(table.getByRole('row', { name: /Critical illness/ })).toContainText('₹50.0L₹10.0L₹40.0L');
  const findings = page.getByRole('region', { name: 'What to do' });
  await expect(findings.getByRole('listitem').first()).toContainText('Life cover gap of ₹1.72 Cr');

  await score.getByRole('button', { name: 'Edit details' }).click();
  await expect(page.getByLabel('Your income')).toHaveValue('2400000');
  await page.getByRole('button', { name: 'Cancel' }).click();
  await expect(score).toBeVisible();
});
