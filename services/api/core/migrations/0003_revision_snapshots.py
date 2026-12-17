from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0002_chapter_revisions")]
    operations = [
        migrations.AddField(
            model_name="bookrevision",
            name="is_snapshot",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="chapterrevision",
            name="is_snapshot",
            field=models.BooleanField(default=False),
        ),
    ]
