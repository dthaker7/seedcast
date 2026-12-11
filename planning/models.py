from django.conf import settings
from django.db import models

class Transaction(models.Model):
    """User-owned educational CSV records, with no banking credentials."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="imported_transactions")
    date = models.DateField()
    description = models.CharField(max_length=180)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    category = models.CharField(max_length=40, default="Other")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["user", "-date"], name="tx_user_date_idx")]
