import requests
import json
from src.config import OPENROUTER_API_KEY, OPENROUTER_MODEL_NAME


class LLMAnalyzer:
    def __init__(self):
        self.api_key = OPENROUTER_API_KEY
        self.model_name = OPENROUTER_MODEL_NAME
        self.api_url = "https://openrouter.ai/api/v1/chat/completions"

    def analyze_property(self, description):
        prompt = f"""
        Analyze the following property description and score it based on the following criteria:
        1. Suitability for a workshop (metallurgy/car/mechanics). Look for mentions of barns, garages, outbuildings, or large plots of land.
        2. Convenient transportation options to the city center.

        Provide a score from 1 to 10 (10 being the best match) and a brief justification for your score.
        Return the response as a JSON object with the keys "score" and "justification".

        Description:
        {description}
        """

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        data = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
        }

        response = requests.post(self.api_url, headers=headers, json=data)
        response.raise_for_status()

        llm_response = response.json()["choices"][0]["message"]["content"]
        try:
            return json.loads(llm_response.strip())
        except json.JSONDecodeError:
            # Try to extract json from the response
            try:
                json_part = llm_response.split("```json")[1].split("```")[0]
                return json.loads(json_part)
            except:
                print("Could not parse LLM response as JSON.")
                return {
                    "score": "N/A",
                    "justification": "Could not parse LLM response.",
                }
