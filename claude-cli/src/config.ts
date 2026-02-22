import * as fs from 'fs';
import * as path from 'path';
import { config as loadDotenv } from 'dotenv';
import { AppConfig } from './types';
import { logger } from './logger';

loadDotenv();

export function loadConfig(): AppConfig {
  const configPath = path.resolve(process.cwd(), 'config.json');

  if (!fs.existsSync(configPath)) {
    throw new Error(`config.json not found at ${configPath}`);
  }

  const raw = JSON.parse(fs.readFileSync(configPath, 'utf-8'));

  const openRouterApiKey = process.env.OPENROUTER_API_KEY || '';
  const openRouterModel = process.env.OPENROUTER_MODEL || 'google/gemini-2.0-flash-001';
  const anthropicApiKey = process.env.ANTHROPIC_API_KEY || '';
  const anthropicModel = process.env.ANTHROPIC_MODEL || 'claude-sonnet-4-5-20250929';
  const chromeRemoteDebuggingPort = parseInt(process.env.CHROME_REMOTE_DEBUGGING_PORT || '9222', 10);

  const config: AppConfig = {
    search: {
      transactionType: raw.search.transactionType,
      propertyTypes: raw.search.propertyTypes,
      voivodeship: raw.search.voivodeship,
      city: raw.search.city,
      priceMin: raw.search.priceMin,
      priceMax: raw.search.priceMax,
      areaMin: raw.search.areaMin,
      areaMax: raw.search.areaMax,
      distanceFromCity: raw.search.distanceFromCity,
      sort: raw.search.sort,
      limit: raw.search.limit,
    },
    scraping: {
      maxPages: raw.scraping.maxPages ?? 2,
      delayBetweenPages: raw.scraping.delayBetweenPages ?? 3000,
      delayBetweenListings: raw.scraping.delayBetweenListings ?? 2000,
      delayBetweenImages: raw.scraping.delayBetweenImages ?? 200,
      pageLoadTimeout: raw.scraping.pageLoadTimeout ?? 30000,
      retryAttempts: raw.scraping.retryAttempts ?? 3,
      retryDelay: raw.scraping.retryDelay ?? 5000,
    },
    scoring: {
      criteria: raw.scoring.criteria,
      maxTokens: raw.scoring.maxTokens ?? 1024,
    },
    output: {
      resultsDir: raw.output.resultsDir ?? 'results',
      processedOffersFile: raw.output.processedOffersFile ?? 'processed-offers.json',
    },
    openRouterApiKey,
    openRouterModel,
    anthropicApiKey,
    anthropicModel,
    llmProvider: (process.env.LLM_PROVIDER === 'anthropic' ? 'anthropic' : 'openrouter') as AppConfig['llmProvider'],
    chromeRemoteDebuggingPort,
  };

  logger.info(`Config loaded: ${config.search.propertyTypes.length} property types, ` +
    `max ${config.scraping.maxPages} pages each`);
  const activeModel = config.llmProvider === 'anthropic' ? config.anthropicModel : config.openRouterModel;
  logger.info(`Scoring: ${config.llmProvider} / ${activeModel}`);
  logger.info(`Chrome remote debugging port: ${config.chromeRemoteDebuggingPort}`);

  return Object.freeze(config);
}
