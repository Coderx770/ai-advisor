"""
Live AI Mobile Recommendation Engine using Google GenAI SDK.
"""
import json
import os
import re
from django.conf import settings
from google import genai
from google.genai import types


def _get_client():
    api_key = os.environ.get("GEMINI_API_KEY") or getattr(settings, "GEMINI_API_KEY", "")
    if not api_key:
        return genai.Client()
    return genai.Client(api_key=api_key)


def _clean_int(val, default=0):
    """Safely parse integers even if Gemini returns '₹19,999', '8GB', or '5000 mAh'."""
    if isinstance(val, (int, float)):
        return int(val)
    if not val:
        return default
    digits = re.sub(r"[^\d.]", "", str(val))
    try:
        return int(float(digits)) if digits else default
    except ValueError:
        return default


def _clean_float(val, default=85.0):
    if isinstance(val, (int, float)):
        return float(val)
    if not val:
        return default
    digits = re.sub(r"[^\d.]", "", str(val))
    try:
        return float(digits) if digits else default
    except ValueError:
        return default


def _extract_json_array(raw_text):
    text = (raw_text or "").strip()
    if not text:
        return []
    if "```" in text:
        for part in text.split("```"):
            cleaned = part.strip()
            if cleaned.startswith("json"):
                cleaned = cleaned[4:].strip()
            if cleaned.startswith("["):
                text = cleaned
                break
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1 and end >= start:
        text = text[start : end + 1]
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError as e:
        print("[MOBILE JSON ERROR]", e, "RAW:", text[:400])
        return []


def _call_gemini(prompt):
    client = _get_client()
    for model_name in ("gemini-3.5-flash-lite", "gemini-3.8-flash"):
        try:
            return client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_search=types.GoogleSearch())],
                ),
            )
        except Exception as first_err:
            try:
                return client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
            except Exception as second_err:
                print(f"[MOBILE AI] {model_name} failed: {second_err or first_err}")
    return None


def get_mobile_recommendations(budget=None, usage="general", processor_pref="any", top_n=6):
    max_budget = _clean_int(budget, 0)
    if max_budget <= 0:
        return []

    proc_text = (
        f"preferring {processor_pref} processors"
        if processor_pref and processor_pref.lower() != "any"
        else "any processor"
    )

    prompt = f"""
    List up to {top_n} real smartphones available in India at or under {max_budget} INR
    for "{usage}" usage ({proc_text}).

    Return ONLY a valid JSON array of objects with these exact keys (use plain numbers without symbols or commas):
    [
      {{
        "name": "OnePlus Nord CE 4",
        "brand": "OnePlus",
        "price": 22999,
        "processor": "Snapdragon 7 Gen 3",
        "ram": 8,
        "storage": 128,
        "battery": 5500,
        "camera": 50,
        "display": "6.7\\" FHD+ 120Hz AMOLED",
        "score": 91.5
      }}
    ]
    """

    response = _call_gemini(prompt)
    if response is None:
        return []

    raw_text = getattr(response, "text", "") or ""
    raw_items = _extract_json_array(raw_text)
    pref_lower = (processor_pref or "any").strip().lower()
    results = []

    for item in raw_items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        if not name:
            continue
        brand = str(item.get("brand", "")).strip() or name.split()[0]
        price = _clean_int(item.get("price"), 0)

        if price <= 0 or price > max_budget:
            continue

        processor = str(item.get("processor", "5G Chipset")).strip() or "5G Chipset"
        display = str(item.get("display", '6.6" FHD+ Display')).strip() or '6.6" FHD+ Display'
        score = round(_clean_float(item.get("score"), 85.0), 1)

        if pref_lower != "any" and pref_lower in processor.lower():
            score = round(min(99.0, score + 3.0), 1)

        results.append({
            "name": name,
            "brand": brand,
            "price": price,
            "processor": processor,
            "ram": _clean_int(item.get("ram"), 8),
            "storage": _clean_int(item.get("storage"), 128),
            "battery": _clean_int(item.get("battery"), 5000),
            "camera": _clean_int(item.get("camera"), 50),
            "display": display,
            "score": score,
        })

    if not results:
        print("[MOBILE EMPTY RESULT] Raw response was:", raw_text[:500])

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_n]


def get_recommendations(budget, usage="general", processor="any", top_n=6):
    return get_mobile_recommendations(
        budget=budget,
        usage=usage,
        processor_pref=processor,
        top_n=top_n,
    )