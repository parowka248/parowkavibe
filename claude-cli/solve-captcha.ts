import { Builder } from 'selenium-webdriver';
import * as chrome from 'selenium-webdriver/chrome';
import { config as loadDotenv } from 'dotenv';
import { logger } from './src/logger';

loadDotenv();

const port = parseInt(process.env.CHROME_REMOTE_DEBUGGING_PORT || '9222', 10);

async function main() {
  const options = new chrome.Options();
  options.addArguments(
    '--headless=new',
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

  // Headless with remote debugging - connect from your machine to see and interact with the page
  logger.info(`Launching headless Chrome with remote debugging on port ${port}...`);
  logger.info(`Steps to solve captcha:`);
  logger.info(`  1. Open chrome://inspect/#devices in your local Chrome`);
  logger.info(`  2. Click "Configure..." and add <vps-ip>:${port}`);
  logger.info(`  3. The otodom.pl page should appear under "Remote Target"`);
  logger.info(`  4. Click "inspect" to open DevTools with a live page preview`);
  logger.info(`  5. Solve the captcha in the preview, then press Ctrl+C here`);

  const driver = await new Builder()
    .forBrowser('chrome')
    .setChromeOptions(options)
    .build();

  await driver.get('https://www.otodom.pl');
  logger.info('Navigated to otodom.pl - solve the captcha via remote debugging');
  logger.info('Press Ctrl+C when done to close the browser');

  // Keep alive
  await new Promise(() => {});
}

main().catch(console.error);
