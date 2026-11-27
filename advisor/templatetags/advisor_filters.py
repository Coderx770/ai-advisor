"""
Custom template filters for the advisor app.
Provides formatting helpers like Indian number format and score bar widths.
"""
import re
from django import template

register = template.Library()


@register.filter
def format_inr(value):
    """Format a number with commas (Indian style display)."""
    if value is None or value == "":
        return "0"
    try:
        cleaned = re.sub(r"[^\d.]", "", str(value))
        return "{:,}".format(int(float(cleaned)))
    except (ValueError, TypeError):
        return "0"


@register.filter
def score_percent(value):
    """Convert a 0-100 match score to percentage for progress bar width."""
    try:
        pct = int(float(value))
        return max(10, min(pct, 100))
    except (ValueError, TypeError):
        return 10