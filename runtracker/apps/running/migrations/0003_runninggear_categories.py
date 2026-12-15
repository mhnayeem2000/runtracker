import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("running", "0002_runningshoe_runningactivity_shoe"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RenameModel(
            old_name="RunningShoe",
            new_name="RunningGear",
        ),
        migrations.RenameField(
            model_name="runningactivity",
            old_name="shoe",
            new_name="gear",
        ),
        migrations.AddField(
            model_name="runninggear",
            name="gear_type",
            field=models.CharField(
                choices=[
                    ("shoes", "Running shoes"),
                    ("shirt", "T-shirt / top"),
                    ("pants", "Pants"),
                    ("shorts", "Shorts"),
                    ("socks", "Socks"),
                    ("jacket", "Jacket"),
                    ("watch", "Watch"),
                    ("accessories", "Accessories"),
                    ("other", "Other"),
                ],
                default="shoes",
                max_length=16,
            ),
        ),
        migrations.AlterField(
            model_name="runninggear",
            name="target_distance_km",
            field=models.PositiveSmallIntegerField(
                blank=True,
                default=None,
                null=True,
                validators=[
                    django.core.validators.MinValueValidator(200),
                    django.core.validators.MaxValueValidator(2000),
                ],
            ),
        ),
        migrations.AlterField(
            model_name="runninggear",
            name="user",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="running_gear",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
