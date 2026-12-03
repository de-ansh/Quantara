import { test, expect } from '@playwright/test';

// The shared components on the development-only design page: keyboard use and what screen readers are told.
test('custom controls work from the keyboard and announce their state', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('quantara_user', JSON.stringify({ id: '1', email: 'demo@example.com' })));
  await page.route('**/api/v1/**', route => route.fulfill({ json: {} }));
  await page.route('**/api/v1/watchlist/**', route => route.fulfill({ json: route.request().url().includes('alerts') ? { alerts: [], unread_count: 0 } : { items: [] } }));
  await page.route('**/api/v1/auth/refresh', route => route.fulfill({ json: { access_token: 'tok' } }));
  await page.goto('/design');

  // Field ties label, help and error to the control
  const sip = page.getByLabel('Monthly SIP');
  await expect(sip).toHaveAttribute('aria-describedby', /desc/);
  const city = page.getByRole('combobox', { name: 'City' });
  await expect(city).toHaveAttribute('aria-invalid', 'true');
  await expect(page.getByRole('alert').filter({ hasText: 'Choose your city' })).toBeVisible();

  // Select: open with the keyboard, move with arrows, choose with Enter
  await city.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('option', { name: /Tier 1/ })).toBeFocused();  // the list has taken focus
  await page.keyboard.press('ArrowDown');
  await expect(page.getByRole('option', { name: /Tier 2/ })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(city).toContainText('Tier 2 (Emerging Metro)');
  await expect(city).not.toHaveAttribute('aria-invalid', 'true');

  // Checkbox and switch toggle from the label and the keyboard
  const funds = page.getByRole('checkbox', { name: /Include funds/ });
  await expect(funds).toBeChecked();
  await page.getByText('Include funds').click();
  await expect(funds).not.toBeChecked();
  const alerts = page.getByRole('switch', { name: /Price alerts/ });
  await alerts.focus(); await page.keyboard.press('Space');
  await expect(alerts).toBeChecked();

  // Tabs move with arrow keys; segmented buttons report which is pressed
  await page.getByRole('tab', { name: 'Overview' }).focus();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('tab', { name: /Holdings/ })).toHaveAttribute('aria-selected', 'true');
  await expect(page.getByRole('tabpanel')).toContainText("Second tab's content");
  const period = page.getByRole('group', { name: 'Chart period' });
  await period.getByRole('button', { name: '6M' }).click();
  await expect(period.getByRole('button', { name: '6M' })).toHaveAttribute('aria-pressed', 'true');
  await expect(period.getByRole('button', { name: '1Y' })).toHaveAttribute('aria-pressed', 'false');

  // Sortable table: headers announce their order; clicking re-sorts
  const table = page.getByRole('region', { name: 'Example holdings' });
  const value = table.getByRole('columnheader', { name: 'Value' });
  await expect(value).toHaveAttribute('aria-sort', 'descending');
  await expect(table.getByRole('row').nth(1)).toContainText('EXAMPLE1');
  await table.getByRole('button', { name: 'Price' }).click();
  await expect(table.getByRole('columnheader', { name: 'Price' })).toHaveAttribute('aria-sort', 'descending');
  await expect(value).toHaveAttribute('aria-sort', 'none');
  await expect(table.getByRole('row').nth(1)).toContainText('EXAMPLE1');  // ₹1,335.70 is the highest price
  await table.getByRole('button', { name: 'Price' }).click();
  await expect(table.getByRole('row').nth(1)).toContainText('EXAMPLE3');  // ascending: ₹299 first

  // Notices: errors are alerts; a dismissible one goes away
  await expect(page.getByRole('alert').filter({ hasText: "Couldn't save" })).toBeVisible();
  await page.getByRole('button', { name: 'Dismiss' }).click();
  await expect(page.getByText('Verdicts assume a moderate risk profile.')).toHaveCount(0);

  // Loading button is busy and can't be pressed again
  await expect(page.getByRole('button', { name: 'Saving' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Saving' })).toHaveAttribute('aria-busy', 'true');
});
