from django.db import migrations, models


def mark_initial_snapshots(apps, schema_editor):
    BookRevision = apps.get_model("core", "BookRevision")
    ChapterRevision = apps.get_model("core", "ChapterRevision")
    for book_id in BookRevision.objects.values_list("book_id", flat=True).distinct():
        first = BookRevision.objects.filter(book_id=book_id).order_by("number").first()
        if first:
            BookRevision.objects.filter(pk=first.pk).update(is_snapshot=True)
    for chapter_id in ChapterRevision.objects.values_list("chapter_id", flat=True).distinct():
        first = ChapterRevision.objects.filter(chapter_id=chapter_id).order_by("number").first()
        if first:
            ChapterRevision.objects.filter(pk=first.pk).update(is_snapshot=True)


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
        migrations.RunPython(mark_initial_snapshots, migrations.RunPython.noop),
    ]
