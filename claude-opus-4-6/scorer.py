"""LLM-based multi-criteria scoring of property listings via OpenRouter."""

from __future__ import annotations

import json
import logging
from typing import Any

from openai import OpenAI

from models import ListingDetails, Score

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a real estate evaluation assistant. You will be given a property listing \
and a set of buyer criteria. Your job is to score the listing on multiple criteria \
and provide a brief justification.

You MUST respond with valid JSON only — no markdown, no commentary outside the JSON.

The JSON schema:
{
  "workshop_potential": <int 1-10>,
  "land_size": <int 1-10>,
  "transport_access": <int 1-10>,
  "price_value": <int 1-10>,
  "existing_buildings": <int 1-10>,
  "overall": <int 1-10>,
  "reasoning": "<string, 2-5 sentences in Polish explaining the scores>"
}

Scoring guidelines:
- 1 = completely unsuitable
- 5 = average / acceptable
- 10 = perfect match
- Be honest and critical. Most listings should NOT score above 7 overall.
- "overall" is NOT a simple average — it reflects holistic fit for the buyer's needs.
"""


def _build_user_prompt(details: ListingDetails, criteria: str) -> str:
    """Build the user message containing listing data and buyer criteria."""
    # Gather characteristics as readable text
    chars_text = ""
    if details.characteristics:
        lines = []
        for key, val in details.characteristics.items():
            if isinstance(val, dict):
                lines.append(f"  {val.get('label', key)}: {val.get('value', '')}")
            else:
                lines.append(f"  {key}: {val}")
        chars_text = "\n".join(lines)

    features_text = ", ".join(details.features) if details.features else "brak danych"

    # Format target/extra data selectively
    target_text = ""
    if details.raw_target:
        interesting_keys = [
            "Building_type",
            "Construction_status",
            "Build_year",
            "Heating",
            "Media_types",
            "Access_types",
            "Vicinity_types",
            "Terrain_area",
            "Area",
            "Plot_type",
            "Fence",
            "Location",
            "Infrastructure",
        ]
        target_lines = []
        for k in interesting_keys:
            v = details.raw_target.get(k)
            if v is not None:
                target_lines.append(f"  {k}: {v}")
        if target_lines:
            target_text = "\n".join(target_lines)

    prompt = f"""\
=== BUYER CRITERIA ===
{criteria.strip()}

=== PROPERTY LISTING ===
Title: {details.title}
URL: {details.url}
Price: {details.price} {details.currency}
Area (building): {details.area} m²
Area (land/terrain): {details.terrain_area} m²
Location: {details.location}
Coordinates: {details.location_coordinates}
Owner: {details.owner_type} {("(" + details.agency_name + ")") if details.agency_name else ""}
Date posted: {details.date_created}

--- Characteristics ---
{chars_text or "brak danych"}

--- Features ---
{features_text}

--- Additional data ---
{target_text or "brak danych"}

--- Description ---
{details.description[:3000] if details.description else "brak opisu"}

Number of photos: {len(details.image_urls)}

Please evaluate this property against the buyer's criteria and return the JSON scores.
"""
    return prompt


def _parse_score_response(text: str) -> Score:
    """Parse the LLM JSON response into a Score object."""
    # Try to extract JSON from the response (handle markdown code blocks)
    cleaned = text.strip()
    if cleaned.startswith("```"):
        # Remove markdown code fence
        lines = cleaned.split("\n")
        # Drop first and last lines if they're fences
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines)

    data = json.loads(cleaned)

    def clamp(val: Any, low: int = 1, high: int = 10) -> int:
        try:
            return max(low, min(high, int(val)))
        except (ValueError, TypeError):
            return 1

    return Score(
        workshop_potential=clamp(data.get("workshop_potential", 1)),
        land_size=clamp(data.get("land_size", 1)),
        transport_access=clamp(data.get("transport_access", 1)),
        price_value=clamp(data.get("price_value", 1)),
        existing_buildings=clamp(data.get("existing_buildings", 1)),
        overall=clamp(data.get("overall", 1)),
        reasoning=str(data.get("reasoning", "")),
    )


def create_client(api_key: str) -> OpenAI:
    """Create an OpenRouter-compatible OpenAI client."""
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )


def score_listing(
    details: ListingDetails,
    criteria: str,
    client: OpenAI,
    model: str = "anthropic/claude-sonnet-4",
) -> Score:
    """
    Score a listing using an LLM via OpenRouter.

    Args:
        details: Full listing details from the detail page.
        criteria: The buyer's criteria text (from config).
        client: Pre-configured OpenAI client pointing at OpenRouter.
        model: OpenRouter model identifier.

    Returns:
        Score object with multi-criteria scores and reasoning.
    """
    user_prompt = _build_user_prompt(details, criteria)

    logger.info("Scoring listing %s with model %s", details.id, model)
    logger.debug("Prompt length: %d chars", len(user_prompt))

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=1000,
        )

        content = response.choices[0].message.content or ""
        logger.debug("LLM raw response: %s", content[:500])

        score = _parse_score_response(content)
        logger.info(
            "Scored listing %s: overall=%d, workshop=%d, land=%d, transport=%d",
            details.id,
            score.overall,
            score.workshop_potential,
            score.land_size,
            score.transport_access,
        )
        return score

    except json.JSONDecodeError as e:
        logger.error("Failed to parse LLM response as JSON: %s", e)
        return Score(reasoning=f"Błąd parsowania odpowiedzi LLM: {e}")

    except Exception as e:
        logger.error("LLM scoring failed for %s: %s", details.id, e)
        return Score(reasoning=f"Błąd oceny LLM: {e}")
