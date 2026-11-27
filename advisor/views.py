"""
Views for AI Advisor & Mobile Setup — Django version.
"""
import json
import os
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_exempt
from google import genai
from google.genai import types

from .accessories import get_accessories_recommendations
from .mobile_recommendation import get_mobile_recommendations
from .models import ChatHistory, SearchHistory, UserSetup


def _get_gemini_client():
    api_key = os.environ.get("GEMINI_API_KEY") or getattr(settings, "GEMINI_API_KEY", "")
    if not api_key:
        return genai.Client()
    return genai.Client(api_key=api_key)


def _generate_chat_reply(prompt, system_instruction):
    client = _get_gemini_client()
    for model_name in ("gemini-3.5-flash-lite", "gemini-3.8-flash"):
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    tools=[types.Tool(google_search=types.GoogleSearch())],
                ),
            )
            if resp and getattr(resp, "text", "").strip():
                return resp.text.strip()
        except Exception:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                    ),
                )
                if resp and getattr(resp, "text", "").strip():
                    return resp.text.strip()
            except Exception as err:
                print(f"[CHAT AI] {model_name} failed: {err}")
    return None


def home(request):
    return render(request, "advisor/index.html")


def signup_user(request):
    if request.user.is_authenticated:
        return redirect("recommendation")

    error = None
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        if not username or not password:
            error = "Username and password are required!"
        elif password != confirm_password:
            error = "Passwords do not match!"
        elif User.objects.filter(username=username).exists():
            error = "This username is already taken! Please choose another."
        else:
            user = User.objects.create_user(username=username, email=email, password=password)
            login(request, user)
            return redirect("recommendation")

    return render(request, "advisor/signup.html", {"error": error})


def login_user(request):
    if request.user.is_authenticated:
        return redirect("recommendation")

    error = None
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("recommendation")
        else:
            error = "Invalid username or password! Please try again."

    return render(request, "advisor/login.html", {"error": error})


def logout_user(request):
    logout(request)
    return redirect("home")


def recommendation_page(request):
    has_searched = False
    budget = ""
    usage = "gaming"
    processor = "any"
    mobiles = []

    if request.method == "POST":
        budget = request.POST.get("budget", "").strip()
        usage = request.POST.get("usage", "gaming")
        processor = request.POST.get("processor", "any")
        has_searched = bool(budget)
    elif request.method == "GET" and "budget" in request.GET:
        budget = request.GET.get("budget", "").strip()
        usage = request.GET.get("usage", "gaming")
        processor = request.GET.get("processor", "any")
        has_searched = bool(budget)

    if has_searched and budget:
        try:
            budget_val = float(budget)
            if budget_val > 0:
                mobiles = get_mobile_recommendations(
                    budget=budget_val,
                    usage=usage,
                    processor_pref=processor,
                )
                try:
                    top_phone = mobiles[0]["name"] if mobiles else "None"
                    SearchHistory.objects.create(
                        budget=int(budget_val),
                        usage=usage,
                        processor=processor,
                        top_recommended_phone=top_phone,
                    )
                except Exception as db_err:
                    print(f"[DB WARN] {db_err}")

                return render(request, "advisor/recommendation.html", {
                    "has_searched": True,
                    "mobiles": mobiles,
                    "budget": int(budget_val),
                    "usage": usage,
                    "processor": processor,
                })
        except (ValueError, TypeError):
            pass

    return render(request, "advisor/recommendation.html", {
        "has_searched": False,
        "mobiles": [],
        "budget": "",
        "usage": usage,
        "processor": processor,
    })


def accessories_page(request):
    mobile_name = request.GET.get("mobile_name", "")
    mobile_price = request.GET.get("mobile_price", 0)
    total_budget = request.GET.get("total_budget", 0)

    accessories = []
    remaining = 0
    total_spent = 0
    summary = {}

    try:
        mobile_price_val = float(mobile_price)
        total_budget_val = float(total_budget)
        remaining = max(0.0, total_budget_val - mobile_price_val)

        if remaining > 0:
            accessories = get_accessories_recommendations(
                budget=remaining,
                mobile_name=mobile_name,
            )

        acc_total = sum(a.get("price", 0) for a in accessories)
        total_spent = mobile_price_val + acc_total

        summary = {
            "mobile_price": int(mobile_price_val),
            "accessories_total": int(acc_total),
            "total_spent": int(total_spent),
            "total_budget": int(total_budget_val),
            "savings": max(0, int(total_budget_val - total_spent)),
        }

        if mobile_name and total_budget_val > 0:
            try:
                acc_names = ", ".join([a.get("name", "") for a in accessories]) if accessories else "None"
                UserSetup.objects.create(
                    mobile_name=mobile_name,
                    mobile_price=int(mobile_price_val),
                    total_budget=int(total_budget_val),
                    remaining_budget=int(remaining),
                    total_spent=int(total_spent),
                    savings=max(0, int(total_budget_val - total_spent)),
                    accessories_list=acc_names,
                )
            except Exception as db_err:
                print(f"[DB WARN] {db_err}")
    except (ValueError, TypeError):
        pass

    return render(request, "advisor/accessories.html", {
        "mobile_name": mobile_name,
        "mobile_price": mobile_price,
        "total_budget": total_budget,
        "remaining_budget": int(remaining),
        "accessories": accessories,
        "summary": summary,
        "total_spent": int(total_spent),
    })


def ai_agent_page(request):
    return render(request, "advisor/ai_agent.html")


@csrf_exempt
def chat_api(request):
    if request.method != "POST":
        return JsonResponse({"reply": "Send a POST request with your message."}, status=405)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        data = {}

    raw_message = data.get("message", "").strip()
    if not raw_message:
        return JsonResponse({"reply": "Please ask me something about smartphones or accessories."})

    system_prompt = (
        "You are an AI Mobile Advisor for buyers in India. Answer only questions about "
        "smartphones, processors, cameras, batteries, and mobile accessories with clear "
        "Indian pricing in INR (₹). Politely decline unrelated topics."
    )

    reply = _generate_chat_reply(raw_message, system_prompt)
    if not reply:
        reply = (
            "The AI service is temporarily rate-limited or busy right now. "
            "Please wait 15–30 seconds and try again, or check your Gemini API quota in Google AI Studio."
        )

    try:
        ChatHistory.objects.create(
            user_message=raw_message,
            bot_reply=reply,
        )
    except Exception as db_err:
        print(f"[DB WARN] {db_err}")

    return JsonResponse({"reply": reply})