import * as fs from 'fs';
import * as path from 'path';
import { OfferOutput, SearchResultItem, TodoListing, LastSearchState } from './types';
import { logger } from './logger';
import { buildOfferDirName } from './utils';

export function ensureResultsDir(resultsDir: string): void {
  const resolved = path.resolve(resultsDir);
  if (!fs.existsSync(resolved)) {
    fs.mkdirSync(resolved, { recursive: true });
    logger.info(`Created results directory: ${resolved}`);
  }
}

export function createOfferDir(resultsDir: string, offerId: string, title: string): string {
  const dirName = buildOfferDirName(offerId, title);
  const dirPath = path.resolve(resultsDir, dirName);

  if (!fs.existsSync(dirPath)) {
    fs.mkdirSync(dirPath, { recursive: true });
  }

  return dirPath;
}

export function saveOfferData(offerDir: string, data: OfferOutput): void {
  const filePath = path.join(offerDir, 'opis-metadane-i-ocena.json');
  fs.writeFileSync(filePath, JSON.stringify(data, null, 2), 'utf-8');
  logger.info(`Saved offer data to ${filePath}`);
}

export function loadOfferData(offerDir: string): OfferOutput | null {
  const filePath = path.join(offerDir, 'opis-metadane-i-ocena.json');
  if (!fs.existsSync(filePath)) return null;
  try {
    return JSON.parse(fs.readFileSync(filePath, 'utf-8'));
  } catch {
    return null;
  }
}

export function findOfferDir(resultsDir: string, offerId: string): string | null {
  const resolved = path.resolve(resultsDir);
  if (!fs.existsSync(resolved)) return null;
  const match = fs.readdirSync(resolved).find(name => name.startsWith(offerId + '-'));
  return match ? path.join(resolved, match) : null;
}

// --- Todo-listings helpers ---

const TODO_DIR = path.resolve('todo-listings');
const LAST_SEARCH_FILE = path.resolve('last-search.json');

export function ensureTodoDir(): void {
  if (!fs.existsSync(TODO_DIR)) {
    fs.mkdirSync(TODO_DIR, { recursive: true });
    logger.info(`Created todo-listings directory: ${TODO_DIR}`);
  }
}

export function saveTodoListing(item: SearchResultItem): void {
  ensureTodoDir();
  const todo: TodoListing = {
    id: item.id,
    url: item.url,
    title: item.title,
    price: item.price,
    area: item.area,
    location: item.location,
  };
  const filePath = path.join(TODO_DIR, `${item.id}.json`);
  fs.writeFileSync(filePath, JSON.stringify(todo, null, 2), 'utf-8');
}

export function loadTodoListing(id: string): TodoListing | null {
  const filePath = path.join(TODO_DIR, `${id}.json`);
  if (!fs.existsSync(filePath)) return null;
  try {
    return JSON.parse(fs.readFileSync(filePath, 'utf-8'));
  } catch {
    return null;
  }
}

export function deleteTodoListing(id: string): void {
  const filePath = path.join(TODO_DIR, `${id}.json`);
  if (fs.existsSync(filePath)) {
    fs.unlinkSync(filePath);
  }
}

export function getTodoListingIds(): string[] {
  if (!fs.existsSync(TODO_DIR)) return [];
  return fs.readdirSync(TODO_DIR)
    .filter(f => f.endsWith('.json'))
    .map(f => path.basename(f, '.json'));
}

export function clearTodoListings(): void {
  if (!fs.existsSync(TODO_DIR)) return;
  for (const file of fs.readdirSync(TODO_DIR)) {
    fs.unlinkSync(path.join(TODO_DIR, file));
  }
}

export function saveLastSearch(state: LastSearchState): void {
  fs.writeFileSync(LAST_SEARCH_FILE, JSON.stringify(state, null, 2), 'utf-8');
}

export function loadLastSearch(): LastSearchState | null {
  if (!fs.existsSync(LAST_SEARCH_FILE)) return null;
  try {
    return JSON.parse(fs.readFileSync(LAST_SEARCH_FILE, 'utf-8'));
  } catch {
    return null;
  }
}
