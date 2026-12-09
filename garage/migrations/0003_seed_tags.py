from django.db import migrations

SEED_TAGS = ["Engine", "Drivetrain", "Suspension", "Electrical", "Brakes", "Interior"]


def seed_tags(apps, schema_editor):
    Tag = apps.get_model("garage", "Tag")
    for name in SEED_TAGS:
        Tag.objects.get_or_create(name=name)


def unseed_tags(apps, schema_editor):
    Tag = apps.get_model("garage", "Tag")
    Tag.objects.filter(name__in=SEED_TAGS, parts__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("garage", "0002_tag_part"),
    ]

    operations = [
        migrations.RunPython(seed_tags, unseed_tags),
    ]
