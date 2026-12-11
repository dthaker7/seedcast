"""Apply Plaid Sandbox delta updates transactionally; tokens are not exposed to templates."""
from datetime import date
from decimal import Decimal, InvalidOperation

from cryptography.fernet import Fernet
from django.db import transaction

from .models import SyncedTransaction, Transaction
from .services import detect_category


def token_cipher():
    import os
    key = os.environ.get("PLAID_TOKEN_ENCRYPTION_KEY", "")
    if not key:
        raise ValueError("Plaid token encryption key is not configured.")
    return Fernet(key.encode("ascii"))


def encrypt_access_token(token):
    return token_cipher().encrypt(token.encode("utf-8")).decode("ascii")


def decrypt_access_token(token):
    return token_cipher().decrypt(token.encode("ascii")).decode("utf-8")


def normalize_provider_transaction(entry):
    if entry.get("pending"):
        return None
    transaction_id = str(entry["transaction_id"])
    if not transaction_id or len(transaction_id) > 100:
        raise ValueError("Invalid provider transaction id.")
    when = date.fromisoformat(entry["date"])
    name = str(entry.get("merchant_name") or entry.get("name") or "Sandbox transaction")[:180]
    # Plaid debits are positive; Seedcast expenses are negative.
    amount_raw = Decimal(str(entry["amount"]))
    if not amount_raw.is_finite() or abs(amount_raw) > Decimal("9999999999.99"):
        raise ValueError("Invalid Sandbox transaction amount.")
    amount = -amount_raw.quantize(Decimal("0.01"))
    category = detect_category(name, amount)
    return transaction_id, when, name, amount, category


@transaction.atomic
def apply_updates(connection, added, modified, removed, cursor):
    for entry in [*added, *modified]:
        parsed = normalize_provider_transaction(entry)
        if parsed is None:
            continue
        provider_id, when, name, amount, category = parsed
        mapping = SyncedTransaction.objects.filter(connection=connection, provider_id=provider_id).first()
        if mapping:
            row = mapping.transaction
            row.date, row.description, row.amount = when, name, amount
            # Keep a user-corrected category instead of overwriting it on every sync.
            row.save(update_fields=["date", "description", "amount"])
        else:
            row = Transaction.objects.create(
                user=connection.user, date=when, description=name,
                amount=amount, category=category,
            )
            SyncedTransaction.objects.create(
                connection=connection, transaction=row, provider_id=provider_id,
            )
    for entry in removed:
        provider_id = entry.get("transaction_id")
        for mapping in SyncedTransaction.objects.filter(connection=connection, provider_id=provider_id):
            mapping.transaction.delete()
    connection.cursor = cursor
    connection.save(update_fields=["cursor"])
