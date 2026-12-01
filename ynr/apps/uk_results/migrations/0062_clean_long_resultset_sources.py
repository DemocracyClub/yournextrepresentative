from django.db import migrations
from django.db.models.functions import Length
from utils.url import clean_modgov_url


def clean_long_sources(apps, schema_editor):
    ResultSet = apps.get_model("uk_results", "ResultSet")
    db_alias = schema_editor.connection.alias
    long_sources = (
        ResultSet.objects.using(db_alias)
        .annotate(source_length=Length("source"))
        .filter(source_length__gt=800)
    )
    for result_set in long_sources:
        cleaned = clean_modgov_url(result_set.source)
        if cleaned != result_set.source:
            ResultSet.objects.using(db_alias).filter(pk=result_set.pk).update(
                source=cleaned
            )


class Migration(migrations.Migration):
    dependencies = [("uk_results", "0061_alter_resultset_turnout_percentage")]

    operations = [
        migrations.RunPython(clean_long_sources, migrations.RunPython.noop)
    ]
