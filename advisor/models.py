from django.conf import settings
from django.db import models


class SearchHistory(models.Model):
    """Stores user search queries from the Recommendation page."""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="search_histories",
    )
    budget = models.BigIntegerField(help_text="User entered budget in INR")
    usage = models.CharField(max_length=50, default="general")
    processor = models.CharField(max_length=50, default="any")
    top_recommended_phone = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Search Query"
        verbose_name_plural = "User Search Queries"
        ordering = ["-created_at"]

    def __str__(self):
        return f"₹{self.budget} ({self.usage}) - Top: {self.top_recommended_phone or 'None'}"


class UserSetup(models.Model):
    """Stores finalized phone and accessories selection."""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mobile_setups",
    )
    mobile_name = models.CharField(max_length=150)
    mobile_price = models.BigIntegerField()
    total_budget = models.BigIntegerField()
    remaining_budget = models.BigIntegerField()
    total_spent = models.BigIntegerField(default=0)
    savings = models.BigIntegerField(default=0)
    accessories_list = models.TextField(blank=True, help_text="Comma-separated accessories")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Mobile & Accessory Setup"
        verbose_name_plural = "User Saved Setups"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.mobile_name} (Total: ₹{self.total_budget}, Saved: ₹{self.savings})"


class ChatHistory(models.Model):
    """Stores AI Chatbot queries and responses."""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="chat_histories",
    )
    user_message = models.TextField()
    bot_reply = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Chat Query"
        verbose_name_plural = "AI Chat History"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Q: {self.user_message[:40]}... [{self.created_at.strftime('%d-%m %H:%M')}]"