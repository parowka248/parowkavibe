import { SearchConfig } from './types';
import { logger } from './logger';

const BASE_URL = 'https://www.otodom.pl';

export function buildSearchUrl(search: SearchConfig, propertyType: string, page: number): string {
  // Path: /pl/wyniki/{transactionType}/{propertyType}/{voivodeship}/{city}
  const pathSegments = [
    'pl', 'wyniki',
    search.transactionType,
    propertyType,
    search.voivodeship,
    search.city,
  ];

  const urlPath = '/' + pathSegments.join('/');

  const params = new URLSearchParams();

  if (search.limit) {
    params.set('limit', String(search.limit));
  }
  if (search.priceMin !== undefined) {
    params.set('priceMin', String(search.priceMin));
  }
  if (search.priceMax !== undefined) {
    params.set('priceMax', String(search.priceMax));
  }
  if (search.areaMin !== undefined) {
    params.set('areaMin', String(search.areaMin));
  }
  if (search.areaMax !== undefined) {
    params.set('areaMax', String(search.areaMax));
  }
  if (search.distanceFromCity !== undefined) {
    params.set('distanceRadius', String(search.distanceFromCity));
  }
  if (search.sort) {
    params.set('by', 'DEFAULT');
    params.set('direction', 'DESC');
  }
  if (page > 1) {
    params.set('page', String(page));
  }

  const queryString = params.toString();
  const fullUrl = `${BASE_URL}${urlPath}${queryString ? '?' + queryString : ''}`;

  logger.debug(`Built URL: ${fullUrl}`);
  return fullUrl;
}
