import { WebDriver, By } from 'selenium-webdriver';
import { ListingDetail, ImageInfo } from './types';
import { logger } from './logger';
import { savePageHtml } from './debug';
import { waitIfCaptcha, waitIfThrottled } from './captcha-guard';

export async function scrapeDetailPage(driver: WebDriver, url: string, offerId: string): Promise<ListingDetail> {
  logger.info(`Scraping detail page: ${url}`);
  await driver.get(url);
  await waitIfThrottled(driver);
  await waitIfCaptcha(driver);
  await savePageHtml(driver, `detail_${offerId}`);

  // Primary: extract from __NEXT_DATA__
  const detail = await extractFromNextData(driver, url, offerId);
  if (detail) {
    logger.info(`Extracted detail via __NEXT_DATA__: "${detail.title}" (${detail.images.length} images)`);
    return detail;
  }

  // Fallback: DOM scraping
  logger.warn('__NEXT_DATA__ extraction failed, falling back to DOM');
  const fallback = await extractFromDOM(driver, url, offerId);
  logger.info(`Extracted detail via DOM: "${fallback.title}" (${fallback.images.length} images)`);
  return fallback;
}

async function extractFromNextData(driver: WebDriver, url: string, offerId: string): Promise<ListingDetail | null> {
  try {
    const nextData = await driver.executeScript<string>(
      `const el = document.getElementById('__NEXT_DATA__');
       return el ? el.textContent : null;`
    );

    if (!nextData) return null;

    const parsed = JSON.parse(nextData);

    // Try known paths where the ad object might live
    const adPaths = [
      parsed?.props?.pageProps?.ad,
      parsed?.props?.pageProps?.data?.ad,
      parsed?.props?.pageProps?.advert,
    ];

    let ad: any;
    for (const path of adPaths) {
      if (path && typeof path === 'object' && (path.title || path.description)) {
        ad = path;
        break;
      }
    }

    if (!ad) return null;

    const images: ImageInfo[] = extractImages(ad);

    const additionalInfo: Record<string, string> = {};
    if (ad.characteristics || ad.features) {
      const chars = ad.characteristics || ad.features || [];
      for (const c of chars) {
        if (c.key && c.value) {
          additionalInfo[c.key] = String(c.value);
        } else if (c.label && c.localizedValue) {
          additionalInfo[c.label] = String(c.localizedValue);
        }
      }
    }

    // Also extract from target (newer structure)
    if (ad.target) {
      for (const [key, value] of Object.entries(ad.target)) {
        if (typeof value === 'string' || typeof value === 'number') {
          additionalInfo[key] = String(value);
        }
      }
    }

    const location = formatAdLocation(ad.location || ad.address);

    // Price: detail pages store price in target.Price or characteristics, not in ad.price.value
    const priceFromTarget = ad.target?.Price != null ? Number(ad.target.Price) : undefined;
    const priceFromChars = parseFloat(additionalInfo['price'] || '0') || undefined;
    const price = priceFromTarget ?? priceFromChars;

    const ppmFromTarget = ad.target?.Price_per_m != null ? Number(ad.target.Price_per_m) : undefined;
    const ppmFromChars = parseFloat(additionalInfo['price_per_m'] || '0') || undefined;
    const pricePerMeter = ppmFromTarget ?? ppmFromChars;

    return {
      id: offerId,
      url,
      title: ad.title || '',
      price,
      pricePerMeter,
      area: ad.areaInM2 ?? (parseFloat(additionalInfo['m'] || additionalInfo['area'] || '0') || undefined),
      plotArea: ad.terrainAreaInM2 ?? (parseFloat(additionalInfo['terrain_area'] || '0') || undefined),
      location,
      description: ad.description || '',
      images,
      additionalInfo,
      propertyType: ad.propertyType || additionalInfo['type'] || undefined,
      buildingType: ad.buildingType || additionalInfo['building_type'] || undefined,
      rooms: ad.roomsNumber ?? (parseInt(additionalInfo['rooms_num'] || '0') || undefined),
      floor: ad.floor || additionalInfo['floor'] || undefined,
      buildYear: ad.buildYear ?? (parseInt(additionalInfo['build_year'] || '0') || undefined),
      marketType: ad.market || additionalInfo['market'] || undefined,
    };
  } catch (err) {
    logger.warn(`__NEXT_DATA__ detail parse error: ${err}`);
    return null;
  }
}

function extractImages(ad: any): ImageInfo[] {
  const images: ImageInfo[] = [];

  // Try ad.images
  if (Array.isArray(ad.images)) {
    for (const img of ad.images) {
      if (typeof img === 'string') {
        images.push({ url: img });
      } else if (img?.large) {
        images.push({ url: img.large, alt: img.alt });
      } else if (img?.url) {
        images.push({ url: img.url, alt: img.alt });
      }
    }
  }

  // Try ad.photos
  if (images.length === 0 && Array.isArray(ad.photos)) {
    for (const photo of ad.photos) {
      if (typeof photo === 'string') {
        images.push({ url: photo });
      } else if (photo?.large) {
        images.push({ url: photo.large, alt: photo.alt });
      } else if (photo?.url) {
        images.push({ url: photo.url, alt: photo.alt });
      }
    }
  }

  return images;
}

async function extractFromDOM(driver: WebDriver, url: string, offerId: string): Promise<ListingDetail> {
  let title = '';
  let price: number | undefined;
  let description = '';
  const images: ImageInfo[] = [];
  const additionalInfo: Record<string, string> = {};

  try {
    // Title
    const titleEls = await driver.findElements(By.css('[data-cy="adPageAdTitle"], h1'));
    if (titleEls.length > 0) {
      title = await titleEls[0].getText();
    }

    // Price
    const priceEls = await driver.findElements(By.css('[data-cy="adPageHeaderPrice"], [aria-label="Cena"]'));
    if (priceEls.length > 0) {
      const priceText = await priceEls[0].getText();
      const priceNum = parseFloat(priceText.replace(/[^\d,]/g, '').replace(',', '.'));
      if (!isNaN(priceNum)) price = priceNum;
    }

    // Description
    const descEls = await driver.findElements(By.css('[data-cy="adPageAdDescription"] div, [data-cy="adPageAdDescription"]'));
    if (descEls.length > 0) {
      description = await descEls[0].getText();
    }

    // Images from gallery
    const imgEls = await driver.findElements(By.css('[data-cy="gallery"] img, picture img, [role="img"] img'));
    for (const imgEl of imgEls) {
      const src = await imgEl.getAttribute('src');
      if (src && src.startsWith('http') && !src.includes('data:')) {
        const alt = await imgEl.getAttribute('alt').catch(() => '');
        images.push({ url: src, alt: alt || undefined });
      }
    }

    // Additional info table
    const infoItems = await driver.findElements(By.css('[data-testid="table-value-cell"], [data-cy="table-value-cell"]'));
    const infoLabels = await driver.findElements(By.css('[data-testid="table-label-cell"], [data-cy="table-label-cell"]'));
    const count = Math.min(infoLabels.length, infoItems.length);
    for (let i = 0; i < count; i++) {
      const label = await infoLabels[i].getText();
      const value = await infoItems[i].getText();
      if (label && value) {
        additionalInfo[label] = value;
      }
    }
  } catch (err) {
    logger.warn(`DOM detail extraction error: ${err}`);
  }

  // Location from breadcrumbs or address
  let location = '';
  try {
    const locEls = await driver.findElements(By.css('[aria-label="Adres"], [data-cy="adPageAdLocation"]'));
    if (locEls.length > 0) {
      location = await locEls[0].getText();
    }
  } catch { /* ignore */ }

  return {
    id: offerId,
    url,
    title,
    price,
    location,
    description,
    images,
    additionalInfo,
  };
}

function formatAdLocation(loc: any): string {
  if (!loc) return '';
  if (typeof loc === 'string') return loc;

  const parts: string[] = [];
  const addr = loc.address || loc;

  if (addr.street?.name) parts.push(addr.street.name);
  if (addr.district?.name) parts.push(addr.district.name);
  if (addr.city?.name) parts.push(addr.city.name);
  if (addr.municipality?.name) parts.push(addr.municipality.name);
  if (addr.county?.name) parts.push(addr.county.name);
  if (addr.province?.name) parts.push(addr.province.name);

  // Also check coordinates
  const coordinates = loc.coordinates || loc.geo;
  if (coordinates) {
    const lat = coordinates.latitude || coordinates.lat;
    const lng = coordinates.longitude || coordinates.lng || coordinates.lon;
    if (lat && lng) {
      parts.push(`(${lat}, ${lng})`);
    }
  }

  return parts.join(', ');
}
