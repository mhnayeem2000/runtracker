from django.core.management.base import BaseCommand

from apps.achievements.models import Achievement

SEED = [
    ("First Steps", "Complete your first run", "bi-flag", "run_count", 1),
    ("Regular Runner", "Complete 10 runs", "bi-calendar-check", "run_count", 10),
    ("Centurion Runs", "Complete 100 runs", "bi-award", "run_count", 100),
    ("5K Finisher", "Run 5 km in a single run", "bi-lightning", "single_run_km", 5),
    ("10K Finisher", "Run 10 km in a single run", "bi-lightning-charge", "single_run_km", 10),
    ("Half Marathon", "Run 21.1 km in a single run", "bi-stars", "single_run_km", 21.1),
    ("50 km Club", "Run 50 km in total", "bi-signpost", "total_distance_km", 50),
    ("100 km Club", "Run 100 km in total", "bi-trophy", "total_distance_km", 100),
    ("500 km Club", "Run 500 km in total", "bi-gem", "total_distance_km", 500),
]


class Command(BaseCommand):
    help = "Create default achievements (idempotent)."

    def handle(self, *args, **opts):
        for name, desc, icon, typ, target in SEED:
            Achievement.objects.update_or_create(
                name=name, defaults=dict(description=desc, icon=icon, achievement_type=typ, target_value=target))
        self.stdout.write(self.style.SUCCESS(f"{len(SEED)} achievements ready."))
