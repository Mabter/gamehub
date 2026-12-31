import json
from pathlib import Path
from django.db import migrations

def seed(apps, schema_editor):
    Game=apps.get_model("myapp","Game")
    Genre=apps.get_model("myapp","Genre")
    if Game.objects.exists():return
    for item in json.loads((Path(__file__).resolve().parents[2]/"catalog.json").read_text(encoding="utf8")):
        genre,_=Genre.objects.get_or_create(name=item["genre"])
        Game.objects.create(title=item["title"],genre=genre,release_date=item["date"],description=item["description"],price=item["price"],cover=item["cover"].lstrip("/"))

class Migration(migrations.Migration):
    dependencies=[("myapp","0009_mail_code")]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
