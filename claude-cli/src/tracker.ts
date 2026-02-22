import * as fs from 'fs';
import * as path from 'path';
import { ProcessedOffersData } from './types';
import { logger } from './logger';

export class OfferTracker {
  private data: ProcessedOffersData;
  private filePath: string;

  constructor(filePath: string) {
    this.filePath = path.resolve(filePath);
    this.data = this.load();
  }

  private load(): ProcessedOffersData {
    try {
      if (fs.existsSync(this.filePath)) {
        const raw = fs.readFileSync(this.filePath, 'utf-8');
        const parsed = JSON.parse(raw);
        logger.info(`Loaded ${Object.keys(parsed.offers || {}).length} processed offers from tracker`);
        return parsed;
      }
    } catch (err) {
      logger.warn(`Failed to load tracker file, starting fresh: ${err}`);
    }
    return { offers: {} };
  }

  private save(): void {
    fs.writeFileSync(this.filePath, JSON.stringify(this.data, null, 2), 'utf-8');
  }

  isProcessed(offerId: string): boolean {
    return offerId in this.data.offers;
  }

  markProcessed(offerId: string, score: number): void {
    this.data.offers[offerId] = {
      processedAt: new Date().toISOString(),
      score,
    };
    this.save();
    logger.debug(`Marked offer ${offerId} as processed (score: ${score})`);
  }

  getUnscoredOfferIds(): string[] {
    return Object.entries(this.data.offers)
      .filter(([_, info]) => info.score === -1)
      .map(([id]) => id);
  }

  get processedCount(): number {
    return Object.keys(this.data.offers).length;
  }
}
