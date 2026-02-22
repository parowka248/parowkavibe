import { WebDriver } from 'selenium-webdriver';
import { logger } from './logger';
import { delay } from './utils';

const POLL_INTERVAL = 5000;

async function isCaptchaPage(driver: WebDriver): Promise<boolean> {
  try {
    const isThrottled = await isThrottledPage(driver)
    if (isThrottled) {
      await waitIfThrottled(driver)
    }
    const title = await driver.getTitle();
    if (title === 'Human Verification') return true;

    const result = await driver.executeScript<{ captcha: boolean; status: number }>(
      `var captcha = !!document.querySelector('#captcha-container') || !!document.querySelector('script[src*="awswaf.com"]');
       var status = 0;
       try {
         var entries = performance.getEntriesByType('navigation');
         if (entries.length > 0) status = entries[0].responseStatus || 0;
       } catch(e) {}
       return { captcha: captcha, status: status };`
    );

    if (result.status === 405 || result.status === 403 || result.status === 429) return true;
    return result.captcha;
  } catch {
    return false;
  }
}

const THROTTLE_BACKOFF = [5_000, 5_000, 1_000,1_000,1_000,1_000,1_000, 5_000, 10_000, 5_000, 15_000, 20_000, 30_000, 60_000, 120_000];

async function isThrottledPage(driver: WebDriver): Promise<boolean> {
  try {
    const bodyText = await driver.executeScript<string>(
      `return document.body ? document.body.innerText : '';`
    );
    return bodyText.includes("We can't connect to the server");
  } catch {
    return false;
  }
}

export async function waitIfThrottled(driver: WebDriver): Promise<void> {
  if (!(await isThrottledPage(driver))) return;

  logger.warn('Server throttle detected ("We can\'t connect to the server"). Backing off...');

  for (let i = 0; i < THROTTLE_BACKOFF.length; i++) {
    const waitMs = THROTTLE_BACKOFF[i];
    logger.warn(`Throttle backoff ${i + 1}/${THROTTLE_BACKOFF.length}: waiting ${waitMs / 1000}s before retry...`);
    await delay(waitMs);

    await driver.navigate().refresh();
    await delay(2000); // let the page settle

    if (!(await isThrottledPage(driver))) {
      logger.info('Server responding again. Resuming.');
      return;
    }
  }

  throw new Error('Server still throttling after all backoff attempts');
}

export async function waitIfCaptcha(driver: WebDriver): Promise<void> {
  if (!(await isCaptchaPage(driver))) return;

  const port = process.env.CHROME_REMOTE_DEBUGGING_PORT || '9222';

  logger.warn('========================================');
  logger.warn('  CAPTCHA DETECTED - WAITING FOR YOU');
  logger.warn('========================================');
  logger.warn(`Connect via chrome://inspect/#devices -> Configure -> <vps-ip>:${port}`);
  logger.warn('Solve the captcha, then the scraper will continue automatically.');
  logger.warn('Checking every 5 seconds...');

  let waited = 0;
  while (await isCaptchaPage(driver)) {
    await delay(POLL_INTERVAL);
    waited += POLL_INTERVAL;
    if (waited % 30000 === 0) {
      logger.warn(`Still waiting for captcha to be solved... (${waited / 1000}s elapsed)`);
    }
  }

  logger.info('Captcha solved! Resuming scraper.');
}
