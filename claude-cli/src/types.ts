export interface SearchConfig {
  transactionType: string;
  propertyTypes: string[];
  voivodeship: string;
  city: string;
  priceMin?: number;
  priceMax?: number;
  areaMin?: number;
  areaMax?: number;
  distanceFromCity?: number;
  sort?: string;
  limit?: number;
}

export interface ScrapingConfig {
  maxPages: number;
  delayBetweenPages: number;
  delayBetweenListings: number;
  delayBetweenImages: number;
  pageLoadTimeout: number;
  retryAttempts: number;
  retryDelay: number;
}

export interface ScoringConfig {
  criteria: string;
  maxTokens: number;
}

export interface OutputConfig {
  resultsDir: string;
  processedOffersFile: string;
}

export interface AppConfig {
  search: SearchConfig;
  scraping: ScrapingConfig;
  scoring: ScoringConfig;
  output: OutputConfig;
  openRouterApiKey: string;
  openRouterModel: string;
  anthropicApiKey?: string;
  anthropicModel: string;
  llmProvider: LlmProvider;
  chromeRemoteDebuggingPort: number;
}

export interface SearchResultItem {
  id: string;
  title: string;
  url: string;
  price?: number;
  area?: number;
  location?: string;
}

export interface ListingDetail {
  id: string;
  url: string;
  title: string;
  price?: number;
  pricePerMeter?: number;
  area?: number;
  plotArea?: number;
  location: string;
  description: string;
  images: ImageInfo[];
  additionalInfo: Record<string, string>;
  propertyType?: string;
  buildingType?: string;
  rooms?: number;
  floor?: string;
  buildYear?: number;
  marketType?: string;
  rawData?: Record<string, unknown>;
}

export interface ImageInfo {
  url: string;
  alt?: string;
  localFilename?: string;
}

export type LlmProvider = 'openrouter' | 'anthropic';

export interface ScoringResult {
  score: number;
  reasoning: string;
  pros: string[];
  cons: string[];
  workshopSuitability: string;
  commuteAssessment: string;
  model?: string;
}

export interface OfferOutput {
  id: string;
  url: string;
  scrapedAt: string;
  listing: ListingDetail;
  scoring: ScoringResult;
}

export interface ProcessedOffersData {
  offers: Record<string, { processedAt: string; score: number }>;
}

export interface LastSearchState {
  searchConfigHash: string;
  lastPage: Record<string, number>; // propertyType → last completed page
}

export interface TodoListing {
  id: string;
  url: string;
  title: string;
  price?: number;
  area?: number;
  location?: string;
}
