import { WebDriver } from 'selenium-webdriver';
import { loadConfig } from './config';
import { createBrowser } from './browser';
import { buildSearchUrl } from './url-builder';
import { scrapeSearchPage } from './search-scraper';
import { scrapeDetailPage } from './detail-scraper';
import { scoreListing } from './llm-scorer';
import { downloadImages } from './image-downloader';
import { OfferTracker } from './tracker';
import {
  ensureResultsDir, createOfferDir, saveOfferData, loadOfferData, findOfferDir,
  ensureTodoDir, saveTodoListing, loadTodoListing, deleteTodoListing,
  getTodoListingIds, clearTodoListings, saveLastSearch, loadLastSearch,
} from './persistence';
import { SearchResultItem, OfferOutput, ScoringResult, LastSearchState } from './types';
import { logger } from './logger';
import { delay, withRetry, hashSearchConfig } from './utils';

async function runSearch(driver: WebDriver): Promise<void> {
  const config = loadConfig();
  const tracker = new OfferTracker(config.output.processedOffersFile);
  const configHash = hashSearchConfig(config.search);

  ensureTodoDir();

  // Check if search config changed since last run
  const lastSearch = loadLastSearch();
  let lastPage: Record<string, number> = {};

  if (lastSearch && lastSearch.searchConfigHash === configHash) {
    lastPage = lastSearch.lastPage;
    logger.info('Resuming search from previous state (config unchanged)');
  } else {
    if (lastSearch) {
      logger.info('Search config changed — clearing old todo listings and starting fresh');
    }
    clearTodoListings();
    lastPage = {};
  }

  let newTodoCount = 0;
  let searchIdx = 0;

  for (const propertyType of config.search.propertyTypes) {
    const startPage = (lastPage[propertyType] ?? 0) + 1;
    // continue;
    if (propertyType == "dom") {
      continue;
    }
    config.scraping.maxPages = 10000;
    if (startPage > config.scraping.maxPages) {
      logger.info(`--- Property type: ${propertyType} — already completed (page ${lastPage[propertyType]}/${config.scraping.maxPages}) ---`);
      continue;
    }

    logger.info(`--- Property type: ${propertyType} — starting from page ${startPage} ---`);

    for (let page = startPage; page <= config.scraping.maxPages; page++) {
      searchIdx++;
      const url = buildSearchUrl(config.search, propertyType, page);
      logger.info(`[Search ${searchIdx}] ${propertyType} page ${page}/${config.scraping.maxPages}: ${url}`);

      try {
        const result = await withRetry(
          () => scrapeSearchPage(driver, url),
          config.scraping.retryAttempts,
          config.scraping.retryDelay,
          `Search page: ${url}`,
        );

        let savedOnPage = 0;
        for (const item of result.items) {
          // Skip if already in todo-listings, already in tracker, or already has results folder
          const alreadyTodo = loadTodoListing(item.id) !== null;
          if (alreadyTodo || tracker.isProcessed(item.id) || findOfferDir(config.output.resultsDir, item.id)) continue;

          saveTodoListing(item);
          savedOnPage++;
          newTodoCount++;
        }

        logger.info(`[Search ${searchIdx}] Found ${result.items.length} listings, ${savedOnPage} new todo items (total new: ${newTodoCount})`);

        // Update progress after each page
        lastPage[propertyType] = page;
        saveLastSearch({ searchConfigHash: configHash, lastPage });

        if (!result.hasNextPage) {
          logger.info(`[Search ${searchIdx}] No next page button found — last page for ${propertyType}`);
          break;
        }
      } catch (err) {
        logger.error(`[Search ${searchIdx}] Failed after retries: ${err}`);
      }

      await delay(config.scraping.delayBetweenPages);
    }
  }

  logger.info(`\n=== Search Phase Complete ===`);
  logger.info(`New todo listings created: ${newTodoCount}`);
  logger.info(`Total pending todo listings: ${getTodoListingIds().length}`);
}

async function runDetails(driver: WebDriver): Promise<void> {
  const config = loadConfig();
  const tracker = new OfferTracker(config.output.processedOffersFile);
  ensureResultsDir(config.output.resultsDir);

  const todoIds = getTodoListingIds();
  if (todoIds.length === 0) {
    logger.info('No pending todo listings to process. Done!');
    return;
  }

  logger.info(`Processing ${todoIds.length} pending listings...`);

  let processed = 0;
  let failed = 0;

  for (const id of todoIds) {
    const todo = loadTodoListing(id);
    if (!todo) {
      logger.warn(`Could not load todo listing ${id}, skipping`);
      deleteTodoListing(id);
      continue;
    }

    // Edge case: already processed in a previous partial detail run
    if (tracker.isProcessed(id)) {
      logger.debug(`Listing ${id} already processed, removing from todo queue`);
      deleteTodoListing(id);
      continue;
    }

    const progress = `[${processed + failed + 1}/${todoIds.length}]`;
    logger.info(`\n${progress} --- ${todo.title} (ID: ${id}) ---`);
    logger.info(`${progress} URL: ${todo.url}`);
    if (todo.price) logger.info(`${progress} Listed price: ${todo.price.toLocaleString('pl-PL')} PLN`);

    try {
      logger.info(`${progress} Scraping detail page...`);
      const listing = await withRetry(
        () => scrapeDetailPage(driver, todo.url, id),
        config.scraping.retryAttempts,
        config.scraping.retryDelay,
        `Detail page: ${id}`,
      );
      logger.info(`${progress} Detail scraped: ${listing.images.length} images, area=${listing.area || 'n/a'}m², plot=${listing.plotArea || 'n/a'}m², location="${listing.location}"`);

      let scoring: ScoringResult;
      try {
        // logger.info(`${progress} Sending to LLM for scoring...`);
        // scoring = await withRetry(
        //   () => scoreListing(listing, config),
        //   config.scraping.retryAttempts,
        //   config.scraping.retryDelay,
        //   `LLM scoring: ${id}`,
        // );
        throw new Error("test")
      } catch (err) {
        // logger.error(`${progress} LLM scoring failed: ${err}`);
        scoring = {
          score: -1,
          reasoning: `Scoring failed: ${err}`,
          pros: [],
          cons: [],
          workshopSuitability: 'Nie udało się ocenić',
          commuteAssessment: 'Nie udało się ocenić',
        };
      }

      logger.info(`${progress} Score: ${scoring.score}/10 - ${scoring.reasoning.slice(0, 100)}`);

      const offerDir = createOfferDir(config.output.resultsDir, id, listing.title);

      logger.info(`${progress} Downloading ${listing.images.length} images...`);
      const downloadedImages = await downloadImages(
        listing.images,
        offerDir,
        config.scraping.delayBetweenImages,
      );
      logger.info(`${progress} Downloaded ${downloadedImages.length}/${listing.images.length} images to ${offerDir}`);

      listing.images = downloadedImages;

      const output: OfferOutput = {
        id,
        url: todo.url,
        scrapedAt: new Date().toISOString(),
        listing,
        scoring,
      };

      saveOfferData(offerDir, output);
      tracker.markProcessed(id, scoring.score);
      deleteTodoListing(id);
      processed++;
      logger.info(`${progress} Done. Total processed: ${processed}, failed: ${failed}, remaining: ${todoIds.length - processed - failed}`);
    } catch (err) {
      logger.error(`${progress} FAILED: ${err}`);
      failed++;
      logger.warn(`${progress} Offer NOT marked as processed - will retry on next run`);
    }

    await delay(config.scraping.delayBetweenListings);
  }

  logger.info('\n=== Detail Phase Summary ===');
  logger.info(`Processed: ${processed}`);
  logger.info(`Failed: ${failed}`);
  logger.info(`Remaining in queue: ${getTodoListingIds().length}`);
  logger.info(`Total processed (all time): ${tracker.processedCount}`);
  logger.info('=== Done ===');
}

async function rescore(): Promise<void> {
  logger.info('=== WestCoastChoppers - Rescore Unscored Offers ===');

  const config = loadConfig();
  const tracker = new OfferTracker(config.output.processedOffersFile);

  const unscoredIds = tracker.getUnscoredOfferIds();
  if (unscoredIds.length === 0) {
    logger.info('No unscored offers found. Done!');
    return;
  }

  logger.info(`Found ${unscoredIds.length} unscored offers to rescore`);

  let rescored = 0;
  let failed = 0;

  for (const offerId of unscoredIds) {
    const offerDir = findOfferDir(config.output.resultsDir, offerId);
    if (!offerDir) {
      logger.warn(`No results directory found for offer ${offerId}, skipping`);
      failed++;
      continue;
    }

    const offerData = loadOfferData(offerDir);
    if (!offerData) {
      logger.warn(`Could not load offer data for ${offerId}, skipping`);
      failed++;
      continue;
    }

    logger.info(`\n--- Rescoring ${rescored + failed + 1}/${unscoredIds.length}: ${offerData.listing.title} (ID: ${offerId}) ---`);

    try {
      const scoring = await withRetry(
        () => scoreListing(offerData.listing, config),
        config.scraping.retryAttempts,
        config.scraping.retryDelay,
        `LLM rescore: ${offerId}`,
      );

      logger.info(`Score: ${scoring.score}/10 - ${scoring.reasoning.slice(0, 100)}`);

      offerData.scoring = scoring;
      saveOfferData(offerDir, offerData);
      tracker.markProcessed(offerId, scoring.score);
      rescored++;
    } catch (err) {
      logger.error(`Rescoring failed for ${offerId}: ${err}`);
      failed++;
    }

    await delay(1000);
  }

  logger.info('\n=== Rescore Summary ===');
  logger.info(`Rescored: ${rescored}`);
  logger.info(`Failed: ${failed}`);
  logger.info('=== Done ===');
}

async function withBrowser(instance: string, fn: (driver: WebDriver) => Promise<void>): Promise<void> {
  const config = loadConfig();
  let driver: WebDriver | null = null;

  try {
    driver = await createBrowser(config, instance);
    await fn(driver);
  } finally {
    if (driver) {
      logger.info(`Closing browser [${instance}]...`);
      try {
        await driver.quit();
      } catch (err) {
        logger.warn(`Error closing browser: ${err}`);
      }
    }
  }
}

async function main(): Promise<void> {
  const args = process.argv.slice(2);
  const modeArg = args.find(a => a.startsWith('mode='));
  const mode = modeArg ? modeArg.split('=')[1] : 'scrape_search+scrape_details';
  const llmArg = args.find(a => a.startsWith('llm='));
  if (llmArg) {
    process.env.LLM_PROVIDER = llmArg.split('=')[1];
    logger.info(`LLM provider: ${process.env.LLM_PROVIDER}`);
  }

  switch (mode) {
    case 'scrape_search':
      logger.info('=== WestCoastChoppers - Search Only ===');
      await withBrowser('search', runSearch);
      break;
    case 'scrape_details':
      logger.info('=== WestCoastChoppers - Detail Processing Only ===');
      await withBrowser('details', runDetails);
      break;
    case 'rescore':
      await rescore();
      break;
    default:
      logger.info('=== WestCoastChoppers - Otodom Property Scraper ===');
      await withBrowser('search', async (driver) => {
        logger.info('\n--- Phase 1: Search ---');
        await runSearch(driver);
        logger.info('\n--- Phase 2: Detail Processing ---');
        await runDetails(driver);
      });
      break;
  }
}

main().catch(err => {
  logger.error(`Fatal error: ${err}`);
  process.exit(1);
});
