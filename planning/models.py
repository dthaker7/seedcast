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


class SandboxBankConnection(models.Model):
    """Sandbox-only bank link. Access tokens are encrypted by Fernet."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="sandbox_bank_connection")
    item_id = models.CharField(max_length=160, unique=True)
    encrypted_access_token = models.TextField()
    cursor = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return "Sandbox bank connection (demo)"


class SyncedTransaction(models.Model):
    connection = models.ForeignKey(SandboxBankConnection, on_delete=models.CASCADE,
                                   related_name="synced_transactions")
    transaction = models.OneToOneField(Transaction, on_delete=models.CASCADE,
                                       related_name="sandbox_source")
    provider_id = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["connection", "provider_id"],
                                    name="unique_sandbox_provider_transaction")
        ]
