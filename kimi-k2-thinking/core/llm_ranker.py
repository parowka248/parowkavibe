"""
LLM-based property ranking system
"""

import json
import logging
import requests
from typing import Dict, Any
from models.property import PropertyListing
from config import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LLMRanker:
    def __init__(self):
        self.api_key = config.openrouter_api_key
        self.model = config.openrouter_model
        self.api_url = config.openrouter_url
        self.headers = config.headers

    def build_scoring_prompt(self, property_details: Dict[str, Any]) -> str:
        """Build prompt for LLM scoring"""
        prompt = f"""
Jesteś ekspertem ds. nieruchomości w Polsce, specjalizującym się w poszukiwaniu działek i domów z potencjałem na warsztat metalurgiczny/samochodowy/mechaniczny.

Przeanalizuj poniższą ofertę i oceń, jak dobrze pasuje do następujących kryteriów:

KRYTERIA WYSOKIEJ WAŻNOŚCI (Krytyczne):
- Duża działka (minimum 1000 m²) - MUSI koniecznie mieć dużą ilość miejsca na warsztat
- Istniejące budynki (stodoła, hangar, duży garaż, warsztat) - BARDZO WAŻNE
- Działka budowlana z możliwością prowadzenia działalności

KRYTERIA ŚREDNIEJ WAŻNOŚCI:
- Odległość do centrum Warszawy (mniej niż 50km jest dobre, ale nie krytyczne)
- Cena (budżet do 3M PLN)
- Dostęp do transportu publicznego (mile widziany ale nie wymagany)

KRYTERIA NISKIEJ WAŻNOŚCI:
- Stan budynków (może wymagać remontu, to akceptowalne)
- Szybki dostęp do autostrady/drogi szybkiego ruchu

OFERTA DO ANALIZY:
Tytuł: {property_details.get("title", "N/A")}
Cena: {property_details.get("price", "N/A")}
Lokalizacja: {property_details.get("location", "N/A")}
Wielkość działki: {property_details.get("land_size", "Nie podano")}
Wielkość budynku: {property_details.get("building_size", "Nie podano")}

OPIS:
{property_details.get("description", "Brak opisu")}

OCEŃ OFERTĘ W SKALI 0-100:
- 90-100: Idealna - duża działka z gotowym warsztatem/stodołą/hangarem
- 70-89: Bardzo dobra - duża działka z budynkami do adaptacji
- 50-69: Dobra - duża działka, ale bez budynków lub wymaga znaczącej inwestycji
- 30-49: Średnia - mała działka lub daleko, ale ma potencjał
- 0-29: Słaba - nie spełnia kryteriów

WAŻNE: Zwróć WYŁĄCZNIE odpowiedź w formacie JSON:
{{
  "score": <0-100>,
  "reasoning": "szczegółowe wyjaśnienie, dlaczego taka ocena, uwzględniające wielkość działki, obecność budynków warsztatowych, lokalizacje i inne czynniki",
  "key_features": ["lista", "kluczowych", "cechinalezny do", "warsztatu"],
  "concerns": ["ewentualne", "problemy", "lub", "wady"],
  "estimated_land_m2": <liczba lub null>,
  "has_existing_buildings": true/false
}}
"""
        return prompt

    def score_property(self, property_details: Dict[str, Any]) -> tuple[float, str]:
        """
        Score property using LLM

        Returns:
            tuple: (score, reasoning)
        """
        prompt = self.build_scoring_prompt(property_details)

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a Polish real estate expert specializing in properties suitable for automotive/metalworking workshops.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 1000,
        }

        try:
            response = requests.post(
                self.api_url, headers=self.headers, json=payload, timeout=30
            )
            response.raise_for_status()

            result = response.json()
            content = result["choices"][0]["message"]["content"]

            try:
                parsed = json.loads(content.strip())
                score = parsed.get("score", 0.0)
                reasoning = parsed.get("reasoning", "No reasoning provided")

                logger.info(f"Property scored: {score}/100")
                return float(score), reasoning

            except (json.JSONDecodeError, KeyError) as e:
                logger.error(f"Failed to parse LLM response: {e}")
                logger.debug(f"Raw response: {content}")
                return 0.0, "Failed to parse LLM response"

        except Exception as e:
            logger.error(f"LLM API error: {e}")
            return 0.0, f"API error: {str(e)}"
