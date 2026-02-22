import * as crypto from 'crypto';
import { SearchConfig } from './types';
import { logger } from './logger';

const POLISH_CHARS: Record<string, string> = {
  'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n',
  'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z',
  'Ą': 'A', 'Ć': 'C', 'Ę': 'E', 'Ł': 'L', 'Ń': 'N',
  'Ó': 'O', 'Ś': 'S', 'Ź': 'Z', 'Ż': 'Z',
};

export function slugify(text: string): string {
  let result = text;
  for (const [from, to] of Object.entries(POLISH_CHARS)) {
    result = result.replaceAll(from, to);
  }
  return result
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 80);
}

export function delay(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms));
}

export async function withRetry<T>(
  fn: () => Promise<T>,
  attempts: number,
  retryDelay: number,
  label: string,
): Promise<T> {
  let lastError: Error | undefined;
  for (let i = 1; i <= attempts; i++) {
    try {
      return await fn();
    } catch (err) {
      lastError = err instanceof Error ? err : new Error(String(err));
      logger.warn(`${label} - attempt ${i}/${attempts} failed: ${lastError.message}`);
      if (i < attempts) {
        await delay(retryDelay);
      }
    }
  }
  throw lastError!;
}

export function sanitizeFilename(name: string): string {
  return name.replace(/[<>:"/\\|?*\x00-\x1f]/g, '_').slice(0, 200);
}

export function buildOfferDirName(id: string, title: string): string {
  const slug = slugify(title);
  return `${id}-${slug}`;
}

export function hashSearchConfig(search: SearchConfig): string {
  return crypto.createHash('md5').update(JSON.stringify(search)).digest('hex');
}
