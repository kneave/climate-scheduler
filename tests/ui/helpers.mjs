// Shared fixture: opens the mock-hass harness page and exposes helpers
// bound to the harness test hooks.
import { test as base, expect } from '@playwright/test';

export const test = base.extend({
  /** Open harness + wait for the scheduler UI to finish booting. */
  page: async ({ page }, use) => {
    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        test.info().annotations.push({ type: 'console-error', description: msg.text() });
      }
    });
    page.on('pageerror', (err) => {
      test.info().annotations.push({ type: 'pageerror', description: String(err) });
    });

    await page.goto('/dev/card-test.html');

    // The panel boots: card renders shadow DOM -> panel module loads -> app
    // initializes -> groups render. groups-list containing a group container
    // proves the full chain (initClimateSchedulerApp -> loadGroups ->
    // renderGroups). Playwright locators pierce open shadow roots.
    await expect(
      page.locator('climate-scheduler-card #groups-list')
    ).toBeAttached({ timeout: 20_000 });
    await expect(
      page.locator(
        'climate-scheduler-card #groups-list .group-container'
      )
    ).toBeVisible({ timeout: 20_000 });

    await use(page);
  },
});

export { expect };

/**
 * Raw fixture: navigates to the harness but does NOT wait for the panel to
 * boot. For specs that deliberately break the integration (no groups will
 * render) and assert on the error state instead.
 */
export const testRaw = base.extend({
  page: async ({ page }, use) => {
    await page.goto('/dev/card-test.html');
    await use(page);
  },
});

/**
 * Address inside the card's shadow DOM from page.evaluate context.
 * Returns the card element for manual traversal.
 */
export async function getCardRoot(page) {
  return page.evaluateHandle(() =>
    document.querySelector('climate-scheduler-card')?.shadowRoot
  );
}

/**
 * Wait until a service call matching the predicate has been recorded,
 * then return the call's data payload.
 */
export async function waitForServiceCall(page, domain, service, predicate = () => true, timeout = 10_000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const calls = await page.evaluate(() => window.__serviceCalls);
    const match = calls.find(
      (c) => c.domain === domain && c.service === service && predicate(c.data)
    );
    if (match) return match.data;
    await page.waitForTimeout(150);
  }
  // Final read for a helpful failure message
  const calls = await page.evaluate(() => window.__serviceCalls);
  throw new Error(
    `No call to ${domain}.${service} matching predicate.\nRecorded: ${JSON.stringify(calls, null, 2)}`
  );
}
