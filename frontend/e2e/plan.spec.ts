import { test, expect } from '@playwright/test';

test('the monthly plan lists buys, sells and reviews, takes a new amount and remembers ticks', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('quantara_user', JSON.stringify({ id: '1', email: 'analyst@quantara.com' })));
  await page.route('**/api/v1/**', route => route.fulfill({ json: {} }));
  await page.route('**/api/v1/watchlist/**', route =>
    route.fulfill({ json: route.request().url().includes('alerts') ? { alerts: [], unread_count: 0 } : { items: [] } }));
  await page.route('**/api/v1/auth/refresh', route => route.fulfill({ json: { access_token: 'tok' } }));
  const asked: (string | null)[] = [];
  await page.route('**/api/v1/portfolio/action-plan**', route => {
    const monthly = new URL(route.request().url()).searchParams.get('monthly');
    asked.push(monthly);
    const sip = Number(monthly ?? 10000);
    return route.fulfill({ json: { monthly: sip, basis: 'your saved target mix', review_count: 7, steps: [
      { action: 'buy', kind: 'fund', code: '1', name: 'Example Bond Fund - Direct Plan - Growth', amount: sip * 0.6, where: ['Coin'], why: "debt, this month's SIP" },
      { action: 'buy', kind: 'fund', code: 'gold', name: 'a gold fund', amount: sip * 0.4, where: [], why: 'gold: nothing you hold fits yet' },
      { action: 'sell', kind: 'stock', code: 'BIG.NS', name: 'Example Big', amount: 4850, where: ['Kite'], why: 'above your one-company limit; trims it back to the limit' },
      { action: 'review', kind: 'stock', code: 'LAG.NS', name: 'Example Lagger', amount: null, where: ['Kite'], why: '14 points a year behind Banks stocks' },
    ] } });
  });

  await page.goto('/plan');
  const buy = page.getByRole('region', { name: 'Buy' });
  await expect(buy).toContainText('₹10,000.00 SIP, aimed at your saved target mix.');
  await expect(buy).toContainText('Example Bond Fund₹6,000.00');
  await expect(buy).toContainText("debt, this month's SIP · in Coin");
  await expect(buy).toContainText('gold: nothing you hold fits yet · new');
  await expect(page.getByRole('region', { name: 'Sell' })).toContainText('Example Big₹4,850.00');
  const review = page.getByRole('region', { name: 'Look again' });
  await expect(review).toContainText('The 1 most pressing of 7: rated Avoid and behind their peers first.');
  await expect(review.getByRole('link', { name: 'Example Lagger' })).toHaveAttribute('href', '/research/LAG.NS');

  await page.getByLabel('Investing this month (₹)').fill('20000');
  await page.getByRole('button', { name: 'Update plan' }).click();
  await expect(buy).toContainText('Example Bond Fund₹12,000.00');
  expect(asked).toContain('20000');

  await page.getByRole('checkbox', { name: /Example Big/ }).check();
  await page.reload();
  await expect(page.getByRole('checkbox', { name: /Example Big/ })).toBeChecked();  // ticks last the month on this device
  await expect(page.getByRole('checkbox', { name: /Example Lagger/ })).not.toBeChecked();
});
