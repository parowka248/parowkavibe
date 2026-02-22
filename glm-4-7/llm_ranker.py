import json
import time
from typing import Dict, Any, Optional
import logging
from openai import OpenAI


class LLMRanker:
    def __init__(self, config: dict, logger: logging.Logger):
        self.config = config
        self.logger = logger

        openrouter_config = config.get("openrouter", {})
        self.api_key = openrouter_config.get("api_key", "")
        self.model = openrouter_config.get("model", "openai/gpt-4-turbo")
        self.base_url = openrouter_config.get(
            "base_url", "https://openrouter.ai/api/v1"
        )
        self.max_retries = openrouter_config.get("max_retries", 3)
        self.timeout = openrouter_config.get("timeout", 30)

        self.scoring_prompt = config.get("llm_ranking", {}).get("scoring_prompt", "")

        self.client = OpenAI(
            api_key=self.api_key, base_url=self.base_url, timeout=self.timeout
        )

        self.logger.info(f"LLM Ranker initialized with model: {self.model}")

    def rank_offer(self, offer_data: Dict[str, Any]) -> Dict[str, Any]:
        if not self.api_key or self.api_key == "your-openrouter-api-key-here":
            self.logger.warning(
                "No valid OpenRouter API key configured, returning default score"
            )
            return self._get_default_score(offer_data)

        offer_id = offer_data.get("id", "unknown")
        self.logger.info(f"Ranking offer {offer_id} with LLM")

        try:
            prompt = self.scoring_prompt.format(
                offer_data=json.dumps(offer_data, indent=2, ensure_ascii=False)
            )

            response = self._call_llm_with_retry(prompt)

            ranking_data = self._parse_llm_response(response)

            self.logger.info(
                f"Offer {offer_id} ranked with score: {ranking_data.get('score', 'N/A')}"
            )
            return ranking_data

        except Exception as e:
            self.logger.error(f"Failed to rank offer {offer_id}: {e}")
            return self._get_default_score(offer_data)

    def _call_llm_with_retry(self, prompt: str) -> str:
        for attempt in range(self.max_retries):
            try:
                self.logger.debug(f"LLM call attempt {attempt + 1}/{self.max_retries}")

                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a helpful real estate assistant. Always respond with valid JSON.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.7,
                    max_tokens=1000,
                )

                content = response.choices[0].message.content
                return content.strip()

            except Exception as e:
                self.logger.warning(f"LLM call attempt {attempt + 1} failed: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2**attempt)
                else:
                    raise

    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1

            if json_start == -1 or json_end == 0:
                raise ValueError("No JSON found in response")

            json_str = response[json_start:json_end]
            ranking_data = json.loads(json_str)

            required_fields = ["score", "reasoning", "key_points"]
            for field in required_fields:
                if field not in ranking_data:
                    ranking_data[field] = self._get_field_default(field)

            ranking_data["score"] = float(ranking_data["score"])
            ranking_data["score"] = max(0, min(10, ranking_data["score"]))

            return ranking_data

        except Exception as e:
            self.logger.error(f"Failed to parse LLM response: {e}")
            return self._get_default_score({})

    def _get_field_default(self, field: str) -> Any:
        defaults = {
            "score": 5.0,
            "reasoning": "Could not parse LLM response",
            "key_points": [],
            "land_suitable": None,
            "buildings_present": None,
            "transportation_good": None,
        }
        return defaults.get(field)

    def _get_default_score(self, offer_data: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "score": 5.0,
            "reasoning": "LLM ranking not available - check API configuration",
            "key_points": ["No LLM assessment"],
            "land_suitable": None,
            "buildings_present": None,
            "transportation_good": None,
            "error": "LLM service unavailable",
        }

    def batch_rank(self, offers: list) -> list:
        ranked_offers = []
        for offer in offers:
            ranking = self.rank_offer(offer)
            offer["ranking"] = ranking
            ranked_offers.append(offer)

            time.sleep(0.5)

        ranked_offers.sort(
            key=lambda x: x.get("ranking", {}).get("score", 0), reverse=True
        )

        self.logger.info(f"Batch ranked {len(ranked_offers)} offers")
        return ranked_offers

    def update_config(self, new_config: dict):
        self.config = new_config
        openrouter_config = new_config.get("openrouter", {})
        self.api_key = openrouter_config.get("api_key", self.api_key)
        self.model = openrouter_config.get("model", self.model)
        self.scoring_prompt = new_config.get("llm_ranking", {}).get(
            "scoring_prompt", self.scoring_prompt
        )

        self.client = OpenAI(
            api_key=self.api_key, base_url=self.base_url, timeout=self.timeout
        )

        self.logger.info("LLM Ranker configuration updated")
