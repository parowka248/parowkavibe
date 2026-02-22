import { ListingDetail, ScoringResult, AppConfig } from './types';
import { logger } from './logger';

const OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions';
const ANTHROPIC_URL = 'https://api.anthropic.com/v1/messages';

export async function scoreListing(listing: ListingDetail, config: AppConfig): Promise<ScoringResult> {
  const prompt = buildPrompt(listing, config.scoring.criteria);

  logger.info(`Scoring listing: "${listing.title}" (ID: ${listing.id}) via ${config.llmProvider}`);

  if (config.llmProvider === 'anthropic') {
    return scoreViaAnthropic(prompt, config);
  }
  return scoreViaOpenRouter(prompt, config);
}

async function scoreViaOpenRouter(prompt: string, config: AppConfig): Promise<ScoringResult> {
  if (!config.openRouterApiKey) {
    throw new Error('OPENROUTER_API_KEY is not set');
  }

  const model = config.openRouterModel;

  const body = {
    model,
    messages: [
      {
        role: 'system' as const,
        content: 'Jesteś ekspertem od nieruchomości w Polsce. Odpowiadaj TYLKO w formacie JSON, bez dodatkowego tekstu.',
      },
      {
        role: 'user' as const,
        content: prompt,
      },
    ],
    max_tokens: config.scoring.maxTokens,
    temperature: 0.3,
    response_format: { type: 'json_object' },
  };

  const response = await fetch(OPENROUTER_URL, {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${config.openRouterApiKey}`,
      'Content-Type': 'application/json',
      'HTTP-Referer': 'https://github.com/westcoastchoppers',
      'X-Title': 'WestCoastChoppers Property Scorer',
    },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`OpenRouter API error ${response.status}: ${errorText}`);
  }

  const data = await response.json() as any;

  const content = data.choices?.[0]?.message?.content;
  if (!content) {
    throw new Error('Empty response from OpenRouter API');
  }

  const result = parseScoreResponse(content);
  result.model = model;
  return result;
}

async function scoreViaAnthropic(prompt: string, config: AppConfig): Promise<ScoringResult> {
  if (!config.anthropicApiKey) {
    throw new Error('ANTHROPIC_API_KEY is not set');
  }

  const model = config.anthropicModel;

  const body = {
    model,
    max_tokens: config.scoring.maxTokens,
    messages: [
      {
        role: 'user' as const,
        content: prompt,
      },
    ],
    system: 'Jesteś ekspertem od nieruchomości w Polsce. Odpowiadaj TYLKO w formacie JSON, bez dodatkowego tekstu.',
    temperature: 0.3,
  };

  const response = await fetch(ANTHROPIC_URL, {
    method: 'POST',
    headers: {
      'x-api-key': config.anthropicApiKey,
      'content-type': 'application/json',
      'anthropic-version': '2023-06-01',
    },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Anthropic API error ${response.status}: ${errorText}`);
  }

  const data = await response.json() as any;

  const content = data.content?.[0]?.text;
  if (!content) {
    throw new Error('Empty response from Anthropic API');
  }

  const result = parseScoreResponse(content);
  result.model = model;
  return result;
}

function buildPrompt(listing: ListingDetail, criteria: string): string {
  const details = [
    `Tytuł: ${listing.title}`,
    listing.price ? `Cena: ${listing.price.toLocaleString('pl-PL')} PLN` : null,
    listing.area ? `Powierzchnia: ${listing.area} m²` : null,
    listing.plotArea ? `Działka: ${listing.plotArea} m²` : null,
    listing.location ? `Lokalizacja: ${listing.location}` : null,
    listing.rooms ? `Pokoje: ${listing.rooms}` : null,
    listing.buildYear ? `Rok budowy: ${listing.buildYear}` : null,
    listing.marketType ? `Rynek: ${listing.marketType}` : null,
    listing.propertyType ? `Typ: ${listing.propertyType}` : null,
    listing.buildingType ? `Budynek: ${listing.buildingType}` : null,
  ].filter(Boolean).join('\n');

  const additionalInfoStr = Object.entries(listing.additionalInfo)
    .map(([k, v]) => `${k}: ${v}`)
    .join('\n');

  return `Oceń poniższą nieruchomość pod kątem następujących kryteriów:

${criteria}

=== DANE OFERTY ===
${details}

${additionalInfoStr ? `=== DODATKOWE INFORMACJE ===\n${additionalInfoStr}\n` : ''}
=== OPIS ===
${listing.description.slice(0, 3000)}

=== INSTRUKCJA ===
Odpowiedz ZWIĘŹLE w JSON (max 2-3 zdania na pole, max 3 pozycje w pros/cons):
{
  "score": <liczba 1-10, gdzie 10 = idealna nieruchomość pod warsztat>,
  "reasoning": "<1-2 zdania>",
  "pros": ["<max 3>"],
  "cons": ["<max 3>"],
  "workshopSuitability": "<1 zdanie>",
  "commuteAssessment": "<1 zdanie>"
}`;
}

function parseScoreResponse(content: string): ScoringResult {
  // Strip markdown code fences if present
  const cleaned = content.trim().replace(/^```json\s*\n?/, '').replace(/\n?```\s*$/, '').trim();

  try {
    const parsed = JSON.parse(cleaned);
    return {
      score: clampScore(parsed.score),
      reasoning: String(parsed.reasoning || ''),
      pros: Array.isArray(parsed.pros) ? parsed.pros.map(String) : [],
      cons: Array.isArray(parsed.cons) ? parsed.cons.map(String) : [],
      workshopSuitability: String(parsed.workshopSuitability || ''),
      commuteAssessment: String(parsed.commuteAssessment || ''),
    };
  } catch (err) {
    logger.warn(`Failed to parse LLM response as JSON: ${err}`);
    throw new Error('LLM returned invalid JSON');
  }
}

function clampScore(score: unknown): number {
  const num = Number(score);
  if (isNaN(num)) return -1;
  return Math.max(1, Math.min(10, Math.round(num)));
}
