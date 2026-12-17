import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0007_export_artifacts"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="Publication",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("slug", models.SlugField(max_length=180, unique=True)),
                ("title", models.CharField(max_length=240)),
                ("description", models.TextField(blank=True)),
                ("access_type", models.CharField(choices=[("free", "Free"), ("paid", "Paid"), ("subscription", "Subscription")], default="free", max_length=16)),
                ("price_minor", models.PositiveIntegerField(default=0)),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("is_listed", models.BooleanField(default=True)),
                ("published_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("book", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="publication", to="core.book")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="storyloom_publications", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-published_at"]},
        ),
        migrations.CreateModel(
            name="Entitlement",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("source", models.CharField(choices=[("grant", "Manual grant"), ("purchase", "Purchase"), ("subscription", "Subscription")], default="grant", max_length=16)),
                ("starts_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("expires_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("publication", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="entitlements", to="core.publication")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="storyloom_entitlements", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddConstraint(
            model_name="entitlement",
            constraint=models.UniqueConstraint(fields=("publication", "user", "source"), name="unique_publication_entitlement_source"),
        ),
    ]
