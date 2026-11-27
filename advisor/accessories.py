"""
Live AI Accessories Recommendation Engine using Google GenAI SDK.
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
    """Safely parse integers even if Gemini returns '₹399' or '1,299'."""
    if isinstance(val, (int, float)):
        return int(val)
    if not val:
        return default
    digits = re.sub(r"[^\d.]", "", str(val))
    try:
        return int(float(digits)) if digits else default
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
        print("[ACCESSORIES JSON ERROR]", e, "RAW:", text[:400])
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
                print(f"[ACCESSORIES AI] {model_name} failed: {second_err or first_err}")
    return None


def get_accessories_recommendations(budget=0, mobile_name=""):
    """
    Select real accessories that fit within the REMAINING budget using live AI search
    and greedy budget allocation.
    """
    remaining = _clean_int(budget, 0)
    if remaining < 150:
        return []

    phone_desc = f'for "{mobile_name}"' if mobile_name else "for a modern smartphone"
    prompt = f"""
    List 6 to 8 real mobile accessories {phone_desc} available in India with current
    Indian retail prices in INR under {remaining}. Prioritize essential protection and
    charging first (tempered glass, back cover, charger, cable), followed by audio or power accessories.

    Return ONLY a valid JSON array of objects with these exact keys (use plain integers for price without symbols or commas):
    [
      {{
        "name": "Tempered Glass Screen Protector",
        "category": "Protection",
        "price": 299
      }}
    ]
    """

    response = _call_gemini(prompt)
    if response is None:
        return []

    raw_text = getattr(response, "text", "") or ""
    items = _extract_json_array(raw_text)
    selected = []
    spent = 0

    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        category = str(item.get("category", "Accessory")).strip() or "Accessory"
        price = _clean_int(item.get("price"), 0)

        if name and price > 0 and (spent + price) <= remaining:
            selected.append({
                "name": name,
                "category": category,
                "price": price,
            })
            spent += price

    if not selected:
        print("[ACCESSORIES EMPTY RESULT] Raw response was:", raw_text[:500])

    return selected


def recommend_accessories(total_budget, mobile_price, mobile_name=""):
    """
    Helper returning (selected_accessories, remaining_budget, summary_dict)
    for views.py compatibility.
    """
    total = max(0, _clean_int(total_budget, 0))
    phone_cost = max(0, _clean_int(mobile_price, 0))

    remaining = max(0, total - phone_cost)
    selected = get_accessories_recommendations(remaining, mobile_name=mobile_name)
    acc_total = sum(item["price"] for item in selected)
    total_spent = phone_cost + acc_total
    savings = max(0, total - total_spent)

    return selected, remaining, {
        "total_budget": total,
        "mobile_price": phone_cost,
        "accessories_total": acc_total,
        "total_spent": total_spent,
        "savings": savings,
    }