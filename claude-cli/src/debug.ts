import * as fs from 'fs';
import * as path from 'path';
import { WebDriver } from 'selenium-webdriver';
import { logger } from './logger';
import { sanitizeFilename } from './utils';

const DEBUG_DIR = path.resolve(process.cwd(), 'debug');

let initialized = false;

function ensureDir(): void {
  if (initialized) return;
  if (!fs.existsSync(DEBUG_DIR)) {
    fs.mkdirSync(DEBUG_DIR, { recursive: true });
  }
  initialized = true;
}

export async function savePageHtml(driver: WebDriver, label: string): Promise<void> {
  try {
    ensureDir();
    const html = await driver.getPageSource();
    const ts = new Date().toISOString().replace(/[:.]/g, '-');
    const filename = `${ts}_${sanitizeFilename(label)}.html`;
    const filepath = path.join(DEBUG_DIR, filename);
    fs.writeFileSync(filepath, html, 'utf-8');
    logger.debug(`Saved page HTML to debug/${filename} (${(html.length / 1024).toFixed(0)}KB)`);
  } catch (err) {
    logger.warn(`Failed to save debug HTML for "${label}": ${err}`);
  }
}
