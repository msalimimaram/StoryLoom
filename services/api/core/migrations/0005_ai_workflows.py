import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0004_assets"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AddField(
            model_name="book",
            name="ai_processing_policy",
            field=models.CharField(
                choices=[("device_only", "Device only"), ("trusted_server", "Trusted server"), ("hybrid", "Hybrid")],
                default="device_only",
                max_length=20,
            ),
        ),
        migrations.CreateModel(
            name="AIProposal",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("source_revision", models.PositiveIntegerField()),
                ("result", models.JSONField()),
                ("model_name", models.CharField(max_length=120)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("accepted", "Accepted"), ("rejected", "Rejected")], default="pending", max_length=16)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("author", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ai_proposals", to=settings.AUTH_USER_MODEL)),
                ("book", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ai_proposals", to="core.book")),
                ("chapter", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="ai_proposals", to="core.chapter")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="AIReport",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("scope", models.CharField(max_length=16)),
                ("source_revision", models.PositiveIntegerField()),
                ("source_manifest", models.JSONField(default=dict)),
                ("report", models.JSONField()),
                ("model_name", models.CharField(max_length=120)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("author", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ai_reports", to=settings.AUTH_USER_MODEL)),
                ("book", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ai_reports", to="core.book")),
                ("chapter", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="ai_reports", to="core.chapter")),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
