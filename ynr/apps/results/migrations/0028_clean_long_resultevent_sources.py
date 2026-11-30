from django.db import migrations
from django.db.models.functions import Length
from utils.url import clean_modgov_url


def clean_long_sources(apps, schema_editor):
    ResultEvent = apps.get_model("results", "ResultEvent")
    db_alias = schema_editor.connection.alias
    long_sources = (
        ResultEvent.objects.using(db_alias)
        .annotate(source_length=Length("source"))
        .filter(source_length__gt=800)
    )
    for event in long_sources:
        cleaned = clean_modgov_url(event.source)
        if cleaned != event.source:
            ResultEvent.objects.using(db_alias).filter(pk=event.pk).update(
                source=cleaned
            )


class Migration(migrations.Migration):
    dependencies = [("results", "0027_alter_resultevent_source")]

    operations = [
        migrations.RunPython(clean_long_sources, migrations.RunPython.noop)
    ]
