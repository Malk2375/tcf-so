"""Épreuve seule permise aussi pour le test en conditions réelles (SPEC 8.1 ter, 8 décembre 2026)."""

from django.db import migrations


def allow(apps, schema_editor):
    ExamFormat = apps.get_model("bank", "ExamFormat")
    ExamFormat.objects.filter(mode="reel").update(allow_part_attempts=True)


def disallow(apps, schema_editor):
    ExamFormat = apps.get_model("bank", "ExamFormat")
    ExamFormat.objects.filter(mode="reel").update(allow_part_attempts=False)


class Migration(migrations.Migration):
    dependencies = [
        ("bank", "0009_sound_reading_parts"),
    ]

    operations = [migrations.RunPython(allow, disallow)]
