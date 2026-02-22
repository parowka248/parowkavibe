import { WebDriver, By } from 'selenium-webdriver';
import { SearchResultItem } from './types';
import { logger } from './logger';
import { savePageHtml } from './debug';
import { waitIfCaptcha, waitIfThrottled } from './captcha-guard';

const BASE_URL = 'https://www.otodom.pl';

export interface SearchPageResult {
  items: SearchResultItem[];
  hasNextPage: boolean;
}

export async function scrapeSearchPage(driver: WebDriver, url: string): Promise<SearchPageResult> {
  logger.info(`Scraping search page: ${url}`);
  await driver.get(url);
  await waitIfThrottled(driver);
  await waitIfCaptcha(driver);
  await savePageHtml(driver, `search_${url.split('?')[0].split('/').pop()}_p${url.match(/page=(\d+)/)?.[1] || '1'}`);

  // Primary: extract from __NEXT_DATA__
  let items = await extractFromNextData(driver);
  if (items.length > 0) {
    logger.info(`Found ${items.length} listings via __NEXT_DATA__`);
    logListings(items);
    const hasNextPage = await checkNextPage(driver);
    return { items, hasNextPage };
  }

  // Fallback: DOM scraping
  logger.warn('__NEXT_DATA__ extraction failed, falling back to DOM scraping');
  items = await extractFromDOM(driver);
  logger.info(`Found ${items.length} listings via DOM fallback`);
  logListings(items);
  const hasNextPage = await checkNextPage(driver);
  return { items, hasNextPage };
}

async function checkNextPage(driver: WebDriver): Promise<boolean> {
  try {
    const nextBtns = await driver.findElements(By.css('[data-nx-name="Pagination"] [title="Go to next Page"]'));
    return nextBtns.length > 0;
  } catch {
    return false;
  }
}

async function extractFromNextData(driver: WebDriver): Promise<SearchResultItem[]> {
  try {
    const nextData = await driver.executeScript<string>(
      `const el = document.getElementById('__NEXT_DATA__');
       return el ? el.textContent : null;`
    );

    if (!nextData) return [];

    const parsed = JSON.parse(nextData);
    const items: SearchResultItem[] = [];

    // Try known paths where listings might be in the __NEXT_DATA__ structure
    const searchPaths = [
      parsed?.props?.pageProps?.data?.searchAds?.items,
      parsed?.props?.pageProps?.data?.searchAds?.listing,
      parsed?.props?.pageProps?.searchAds?.items,
      parsed?.props?.pageProps?.ads,
    ];

    let listings: any[] | undefined;
    for (const path of searchPaths) {
      if (Array.isArray(path) && path.length > 0) {
        listings = path;
        break;
      }
    }

    if (!listings) return [];

    for (const ad of listings) {
      const id = String(ad.id || ad.adId || '');
      if (!id) continue;

      const slug = ad.slug || ad.friendlyUrl || '';
      const url = slug ? `${BASE_URL}/pl/oferta/${slug}` : (ad.url || '');

      items.push({
        id,
        title: ad.title || ad.name || '',
        url,
        price: ad.totalPrice?.value ?? ad.price?.value ?? undefined,
        area: ad.areaInSquareMeters ?? ad.areaInM2 ?? ad.area ?? undefined,
        location: formatLocation(ad.location || ad.address),
      });
    }

    return items;
  } catch (err) {
    logger.warn(`__NEXT_DATA__ parse error: ${err}`);
    return [];
  }
}

async function extractFromDOM(driver: WebDriver): Promise<SearchResultItem[]> {
  const items: SearchResultItem[] = [];

  try {
    const links = await driver.findElements(By.css('a[href*="/pl/oferta/"]'));

    const seen = new Set<string>();
    for (const link of links) {
      const href = await link.getAttribute('href');
      if (!href || seen.has(href)) continue;
      seen.add(href);

      // Extract offer ID from URL
      const slugMatch = href.match(/\/pl\/oferta\/([^?#]+)/);
      if (!slugMatch) continue;

      const slug = slugMatch[1];
      // Otodom URLs end with ID-slug format, ID is usually at the end after last dash
      const idMatch = slug.match(/(\d+)$/);
      // Generate a stable ID from the slug if no numeric ID found
      const id = idMatch ? idMatch[1] : slug;

      let title = '';
      try {
        title = await link.getText();
      } catch { /* ignore */ }

      items.push({
        id,
        title: title.split('\n')[0] || slug,
        url: href.startsWith('http') ? href : `${BASE_URL}${href}`,
      });
    }
  } catch (err) {
    logger.error(`DOM scraping error: ${err}`);
  }

  return items;
}

function logListings(items: SearchResultItem[]): void {
  for (let i = 0; i < items.length; i++) {
    const item = items[i];
    const price = item.price ? `${item.price.toLocaleString('pl-PL')} PLN` : 'n/a';
    const area = item.area ? `${item.area}m²` : 'n/a';
    const loc = item.location || 'n/a';
    logger.info(`  ${i + 1}. [ID:${item.id}] ${item.title} | ${price} | ${area} | ${loc}`);
    logger.info(`     ${item.url}`);
  }
}

function formatLocation(loc: any): string | undefined {
  if (!loc) return undefined;
  if (typeof loc === 'string') return loc;

  const parts: string[] = [];
  if (loc.address?.street?.name) parts.push(loc.address.street.name);
  if (loc.address?.city?.name) parts.push(loc.address.city.name);
  if (loc.address?.district?.name) parts.push(loc.address.district.name);
  if (loc.address?.province?.name) parts.push(loc.address.province.name);

  return parts.length > 0 ? parts.join(', ') : undefined;
}
