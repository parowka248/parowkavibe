import json
from openai import OpenAI
import os

def init_client(api_key):
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key
    )

def evaluate_offer(client, model, criteria, title, metadata, description):
    prompt = f"""
    You are an AI real estate assistant. Please evaluate the following property based on the user's criteria.

    USER CRITERIA:
    {criteria}

    PROPERTY TITLE:
    {title}

    PROPERTY METADATA:
    {json.dumps(metadata, ensure_ascii=False, indent=2)}

    PROPERTY DESCRIPTION:
    {description}

    Provide your response as a valid JSON object with the following keys:
    "score" (integer from 0 to 10, where 10 is a perfect match for the criteria)
    "pros" (list of strings, positive aspects matching criteria)
    "cons" (list of strings, negative aspects or missing criteria)
    "justification" (string, a short explanation of the score)
    
    ONLY OUTPUT THE RAW JSON. NO MARKDOWN OR BACKTICKS.
    """

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a helpful real estate assistant that only outputs pure JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )
        content = response.choices[0].message.content.strip()
        # Remove markdown if the model hallucinates it
        if content.startswith("```json"):
            content = content[7:]
        if content.endswith("```"):
            content = content[:-3]
        return json.loads(content)
    except Exception as e:
        print(f"Error evaluating offer: {e}")
        return {
            "score": 0,
            "pros": [],
            "cons": ["Error during evaluation"],
            "justification": str(e)
        }

def extract_images_from_html(client, model, html_chunk):
    prompt = f"""
    You are a data extraction assistant. Extract all high-resolution image URLs from the following HTML chunk.
    Look for URLs ending in .jpg, .png, .jpeg, or large image URLs in srcset or data-src attributes.
    If it's an Otodom/OLX page, look for the 'images' array in the JSON hydration data or main gallery images.
    
    HTML CHUNK:
    {html_chunk[:20000]}  # limit size to avoid massive token costs

    Provide your response as a valid JSON object with a single key "images" containing a list of strings (the URLs).
    ONLY OUTPUT THE RAW JSON. NO MARKDOWN OR BACKTICKS.
    """

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a helpful assistant that only outputs pure JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        content = response.choices[0].message.content.strip()
        if content.startswith("```json"):
            content = content[7:]
        if content.endswith("```"):
            content = content[:-3]
        return json.loads(content).get("images", [])
    except Exception as e:
        print(f"Error extracting images: {e}")
        return []

