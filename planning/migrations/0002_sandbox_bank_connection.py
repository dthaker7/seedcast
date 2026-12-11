from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("planning", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="SandboxBankConnection",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("item_id", models.CharField(max_length=160, unique=True)),
                ("encrypted_access_token", models.TextField()),
                ("cursor", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="sandbox_bank_connection", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="SyncedTransaction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("provider_id", models.CharField(max_length=100)),
                ("connection", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="synced_transactions", to="planning.sandboxbankconnection")),
                ("transaction", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="sandbox_source", to="planning.transaction")),
            ],
        ),
        migrations.AddConstraint(
            model_name="syncedtransaction",
            constraint=models.UniqueConstraint(fields=("connection", "provider_id"), name="unique_sandbox_provider_transaction"),
        ),
    ]
