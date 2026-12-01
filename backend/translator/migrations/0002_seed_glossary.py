import json
from pathlib import Path

from django.db import migrations

SEED = Path(__file__).resolve().parent.parent / "seed_glossary.json"


def load(apps, schema_editor):
    GlossaryTerm = apps.get_model("translator", "GlossaryTerm")
    for row in json.loads(SEED.read_text(encoding="utf-8")):
        GlossaryTerm.objects.get_or_create(xhosa=row["xhosa"], english=row["english"], defaults=row)


def unload(apps, schema_editor):
    GlossaryTerm = apps.get_model("translator", "GlossaryTerm")
    for row in json.loads(SEED.read_text(encoding="utf-8")):
        GlossaryTerm.objects.filter(xhosa=row["xhosa"], english=row["english"]).delete()


class Migration(migrations.Migration):
    dependencies = [("translator", "0001_initial")]
    operations = [migrations.RunPython(load, unload)]
