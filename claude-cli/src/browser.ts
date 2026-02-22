import * as path from 'path';
import { Builder, WebDriver } from 'selenium-webdriver';
import * as chrome from 'selenium-webdriver/chrome';
import { AppConfig } from './types';
import { logger } from './logger';

const CHROME_PROFILE_BASE = path.resolve(process.cwd(), '.chrome-profile');

const PORT_OFFSETS: Record<string, number> = {
  search: 0,
  details: 1,
};

export async function createBrowser(config: AppConfig, instance: string = 'search'): Promise<WebDriver> {
  const offset = PORT_OFFSETS[instance] ?? 0;
  const port = config.chromeRemoteDebuggingPort + offset;
  const profileDir = `${CHROME_PROFILE_BASE}-${instance}`;

  const options = new chrome.Options();

  options.addArguments(
    '--headless=new',
    `--user-data-dir=${profileDir}`,
    `--remote-debugging-port=${port}`,
    '--remote-debugging-address=0.0.0.0',
    '--no-sandbox',
    '--disable-dev-shm-usage',
    '--disable-gpu',
    '--window-size=1920,1080',
    '--disable-blink-features=AutomationControlled',
    '--lang=pl-PL',
    '--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
  );

  logger.info(`Launching Chrome [${instance}] browser...`);
  logger.info(`Remote debugging on port ${port}, profile: ${profileDir}`);

  const driver = await new Builder()
    .forBrowser('chrome')
    .setChromeOptions(options)
    .build();

  await driver.manage().setTimeouts({
    pageLoad: config.scraping.pageLoadTimeout,
    implicit: 5000,
  });

  logger.info(`Chrome [${instance}] launched successfully`);
  return driver;
}
