const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { mkdirSync, readFileSync } = require('node:fs');
const { createRequire } = require('node:module');
const { join, resolve } = require('node:path');
const { chromium, expect } = require(process.env.BUDGET_NODE_MODULES
  ? join(process.env.BUDGET_NODE_MODULES, 'playwright/test') : 'playwright/test');

const root = resolve(__dirname, '../..');
const ids = JSON.parse(readFileSync(process.env.BUDGET_BROWSER_FIXTURE || join(root, 'instance/browser-fixture.json'), 'utf8'));
const screenshots = resolve(process.env.BUDGET_BROWSER_PROOF || join(root, 'evidence/screenshots'));
const browserUrl = `http://127.0.0.1:${process.env.BUDGET_BROWSER_PORT || '5020'}`;
const format = value => value.toLocaleString('en-US');
mkdirSync(screenshots, {recursive: true});

async function launchBrowser() {
  if (!process.env.BUDGET_CHROMIUM_PACKAGE_DIR) return chromium.launch();
  const packageModule = createRequire(join(process.env.BUDGET_CHROMIUM_PACKAGE_DIR, 'package.json'))('@sparticuz/chromium');
  const binary = packageModule.default || packageModule;
  return chromium.launch({executablePath: await binary.executablePath(), args: binary.args});
}

async function proof(page, name) {
  await page.screenshot({path: join(screenshots, `${name}.png`), animations: 'disabled'});
}

async function newPage(browser) {
  const page = await browser.newPage({baseURL: browserUrl, viewport: {width: 1440, height: 980}});
  for (const file of ['css/bootstrap.min.css', 'js/bootstrap.bundle.min.js']) {
    const url = `https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/${file}`;
    await page.route(url, route => route.fulfill({path: require.resolve(`bootstrap/dist/${file}`)}));
  }
  return page;
}

async function login(page, email) {
  await page.goto('/login?lang=en');
  await page.locator('#email').fill(email);
  await page.locator('#password').fill('budget-browser-local-password');
  await page.locator('#submit').click();
  await page.waitForURL(url => !url.pathname.includes('/login'));
}

async function fillCustomExpense(page, name, frequency='MONTHLY') {
  await page.locator('#add-expense summary').click();
  await page.locator('[name=expense_name]').fill(name);
  await page.locator('[name=priority]').selectOption('P2');
  await page.locator('[name=allocation_frequency]').selectOption(frequency);
  await page.locator('[name=estimated_amount]').fill('200000');
}

function adjustFixtureLimit() {
  const python = process.env.BUDGET_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
  return Number(execFileSync(python, ['-c', `
import sqlite3, sys
with sqlite3.connect(sys.argv[1]) as connection:
    row = connection.execute('UPDATE assigned_expense_tasks SET current_limit = original_limit + 10000 WHERE id = ? RETURNING current_limit', (sys.argv[2],)).fetchone()
    print(row[0])
`, ids.fixture, ids.foodTask], {encoding: 'utf8'}));
}

async function confirmAndOpenOriginal(page) {
  await page.getByRole('button', {name: 'Confirm saved plan'}).click();
  await page.waitForURL(url => url.pathname === '/expenses');
  await expect(page.locator('[data-expense-root]')).toHaveAttribute('data-schedule-state', 'READY');
  await page.goto(`/budget/${ids.january}`);
  await page.getByRole('link', {name: 'View original schedule'}).click();
  const tabs = page.getByRole('navigation', {name: 'Original spending schedule'});
  for (const title of ['Day', 'Week', 'Month']) {
    const link = tabs.getByRole('link', {name: title, exact: true});
    await link.click();
    await expect(link).toHaveAttribute('aria-current', 'page');
  }
  await proof(page, 'BP-28-original-month');
}

async function checkNames(page, language, expected) {
  await page.goto('/budget-periods');
  await page.getByRole('row').filter({hasText: '12/2026'}).getByRole('link', {name: 'View budget'}).click();
  await page.getByRole('link', {name: 'View original schedule'}).click();
  if (language === 'vi') await page.locator('.ws-language-switcher').getByRole('link', {name: 'VI', exact: true}).click();
  const originalDate = page.locator('input[name=date]');
  await originalDate.fill('2026-12-01');
  await originalDate.locator('..').getByRole('button').click();
  for (const screen of ['original', 'expense']) {
    if (screen === 'expense') {
      await page.getByRole('link', {name: /Open calendar \/ check-in|Mở lịch \/ check-in/}).click();
      const day = page.locator('a[href*="date=2026-12-01"][href*="view=day"]').first();
      if (await day.isVisible()) await day.click();
    }
    await expect(page.locator('strong').getByText(expected, {exact: true}).first()).toBeVisible();
    await expect(page.locator('strong').getByText('Cinema', {exact: true}).first()).toBeVisible();
    const cinema = page.locator('strong').getByText('Cinema', {exact: true}).first();
    await cinema.scrollIntoViewIfNeeded();
    await expect(page.locator('strong').getByText(expected, {exact: true}).first()).toBeInViewport();
    await expect(cinema).toBeInViewport();
    await proof(page, `${language === 'vi' ? 'BP-59' : 'BP-60'}-${screen}-${language}`);
  }
  if (language === 'vi') await page.locator('.ws-language-switcher').getByRole('link', {name: 'EN', exact: true}).click();
}

(async () => {
  const browser = await launchBrowser();
  try {
    console.log(`Chromium ${browser.version()}, 1440 × 980, local Flask, migrated SQLite`);
    const page = await newPage(browser);
    page.setDefaultTimeout(5000);
    await login(page, 'budget-browser@example.com');
    await page.goto('/budget-periods');
    const December = page.getByRole('row').filter({hasText: '12/2026'});
    const January = page.getByRole('row').filter({hasText: '01/2027'});
    if (await December.getByRole('button', {name: 'Select', exact: true}).count()) {
      await December.getByRole('button', {name: 'Select', exact: true}).click();
      await page.goto('/budget-periods');
    }
    await expect(December.locator('.bc-status-badge')).toHaveText('Selected');
    await expect(December).toContainText('4,000,000 VND');
    await January.getByRole('button', {name: 'Select', exact: true}).click();
    await page.goto('/budget-periods');
    await expect(January.locator('.bc-status-badge')).toHaveText('Selected');
    await expect(December.locator('.bc-status-badge')).toHaveCount(0);
    await expect(December).toContainText('4,000,000 VND');
    await expect(January).toContainText('7,000,000 VND');
    await proof(page, 'BP-04-selected-month');
    await January.getByRole('link', {name: 'View budget'}).click();
    await expect(page.locator('.ws-summary-available')).toContainText('7,000,000');
    console.log('BP-04 PASS — Selected moved from December to January. December retained 4,000,000 VND and January retained 7,000,000 VND.');

    for (const [name, value] of Object.entries({rent_estimated_amount: '2000000', electricity_estimated_amount: '200000',
      water_estimated_amount: '100000', food_minimum_amount: '1200000', transportation_minimum_amount: '200000'})) {
      await page.locator(`[name=${name}]`).fill(value);
    }
    await fillCustomExpense(page, 'Entertainment');
    await page.getByRole('button', {name: 'Generate three plans'}).click();
    const balanced = page.locator('#compare article').filter({has: page.getByRole('heading', {name: 'Balanced'})});
    await expect(balanced).toBeVisible();
    await page.getByText('Saved expenses (6)', {exact: true}).click();
    const entertainmentRow = page.getByRole('row').filter({hasText: 'Entertainment'});
    await expect(entertainmentRow.getByRole('cell', {name: 'Entertainment', exact: true})).toHaveCount(2);
    await expect(entertainmentRow).toContainText('200,000');
    await entertainmentRow.scrollIntoViewIfNeeded();
    await proof(page, 'BP-05-custom-expense');
    await page.goto(`/budget/${ids.february}`);
    await fillCustomExpense(page, 'Entertainment');
    await page.getByRole('button', {name: 'Save expense and add another'}).click();
    await page.getByText('Saved expenses (1)', {exact: true}).click();
    await expect(entertainmentRow.getByRole('cell', {name: 'Entertainment', exact: true})).toHaveCount(2);
    console.log('BP-05 PASS — Both custom-expense form actions saved Entertainment at 200,000 VND and derived its category from its name.');

    await page.goto(`/budget/${ids.january}`);
    await balanced.getByRole('link', {name: 'Customize'}).click();
    const fixed = await page.locator('#bp-customize [data-fixed]').evaluateAll(elements => elements.map(element => Number(element.dataset.fixed)));
    assert.equal(fixed.reduce((total, amount) => total + amount, 0), 2300000);
    const entries = {'Food': '2000000', 'Transportation': '675000', 'Entertainment': '575000'};
    for (const [label, value] of Object.entries(entries)) {
      await page.locator('#bp-customize .bp-block').filter({hasText: label}).getByRole('textbox').fill(value);
    }
    await expect(page.locator('#bp-savings')).toHaveText('1,450,000 VND');
    await page.getByRole('button', {name: 'Save custom draft'}).click();
    await expect(page.getByRole('heading', {name: 'Custom · 01/2027'})).toBeVisible();
    const allocations = await page.locator('.bp-block .bp-line span').allTextContents();
    assert.equal(allocations.map(value => Number(value.replace(/[^0-9]/g, ''))).reduce((a, b) => a + b, 0), 5550000);
    await proof(page, 'BP-14-custom-plan');
    console.log('BP-14 PASS — Saved a separate Custom plan with 5,550,000 VND in allocations and 1,450,000 VND in savings. P0 stayed fixed at 2,300,000 VND.');

    await confirmAndOpenOriginal(page);
    await page.goto('/budget-periods');
    await page.getByRole('row').filter({hasText: '11/2026'}).getByRole('link', {name: 'View budget'}).click();
    await page.getByRole('link', {name: 'View original schedule'}).click();
    const foodOriginal = page.locator('.bp-block').filter({has: page.getByText('Food', {exact: true})});
    await expect(foodOriginal.locator('.bp-line span')).toHaveText(`${format(ids.initialFood)} VND`);
    const adjusted = adjustFixtureLimit();
    await page.reload();
    await expect(foodOriginal.locator('.bp-line span')).toHaveText(`${format(ids.initialFood)} VND`);
    await foodOriginal.scrollIntoViewIfNeeded();
    await proof(page, 'BP-28-original-limit');
    await page.getByRole('link', {name: 'Open calendar / check-in'}).click();
    const foodLive = page.locator('article.schedule-row').filter({has: page.getByText('Food', {exact: true})});
    const displayedLive = await foodLive.locator('.schedule-value strong').textContent();
    assert.equal(Number(displayedLive.replace(/[^0-9]/g, '')), adjusted);
    await foodLive.scrollIntoViewIfNeeded();
    await proof(page, 'BP-28-adjusted-limit');
    console.log(`BP-28 PASS — Opened Day, Week and Month. Food stayed ${format(ids.initialFood)} VND in the original schedule after the live limit moved to ${format(adjusted)} VND.`);

    const languagePage = await newPage(browser);
    await login(languagePage, 'budget-language@example.com');
    await checkNames(languagePage, 'vi', 'Tiền trọ');
    console.log('BP-59 PASS — Tiền trọ and Cinema displayed on both Vietnamese schedules.');
    await checkNames(languagePage, 'en', 'Rent');
    console.log('BP-60 PASS — Rent and Cinema displayed on both English schedules.');

    await languagePage.goto(`/budget/${ids.reuseMonth}`);
    await languagePage.getByRole('button', {name: 'Use recurring expenses only'}).click();
    const recurringRows = languagePage.locator('#saved-expenses tbody tr');
    await expect(recurringRows).toHaveCount(2);
    assert.deepEqual(await recurringRows.locator('td:first-child').allTextContents(), ['Food', 'Rent']);
    await recurringRows.first().scrollIntoViewIfNeeded();
    await proof(languagePage, 'BP-49-recurring-copy');
    console.log('BP-49 PASS — Recurring-only copy displayed Food and Rent as the two saved expenses in January.');

    const goalPage = await newPage(browser);
    await login(goalPage, 'budget-target@example.com');
    await goalPage.goto(`/budget/${ids.targetMonth}`);
    for (const [name, value] of Object.entries({rent_estimated_amount: '2000000', electricity_estimated_amount: '300000',
      water_estimated_amount: '200000', food_minimum_amount: '1200000'})) {
      await goalPage.locator(`[name=${name}]`).fill(value);
    }
    await goalPage.locator('[name=suggestion][value=transportation]').uncheck();
    await fillCustomExpense(goalPage, 'Cinema', 'WEEKLY');
    await goalPage.getByText('Monthly savings target', {exact: true}).click();
    const target = goalPage.locator('[name=savings_target]');
    const generate = goalPage.getByRole('button', {name: 'Generate three plans'});
    await target.fill('3300000');
    const rejected = goalPage.waitForResponse(response => response.url().endsWith('/plans/generate'));
    await generate.click();
    assert.equal((await rejected).status(), 400);
    const maxMessage = goalPage.getByRole('alert').filter({hasText: '3,299,000 VND'});
    await expect(maxMessage).toBeVisible();
    await maxMessage.scrollIntoViewIfNeeded();
    await proof(goalPage, 'BP-57-above-savings-max');
    console.log('BP-57 PASS — A 3,300,000 VND request showed the 3,299,000 VND maximum and returned HTTP 400.');
    await target.fill('3299000');
    const accepted = goalPage.waitForResponse(response => response.url().endsWith('/plans/generate'));
    await generate.click();
    assert.equal((await accepted).status(), 302);
    const offers = goalPage.locator('#compare article');
    await expect(offers).toHaveCount(3);
    for (const offer of await offers.all()) await expect(offer).toContainText('3,299,000 VND');
    await offers.first().scrollIntoViewIfNeeded();
    await proof(goalPage, 'BP-56-maximum-savings');
    console.log('BP-56 PASS — All three proposals showed 3,299,000 VND in savings.');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
