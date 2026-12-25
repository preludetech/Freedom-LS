"""Load the bundled city list into the database. Safe to run again; a deployment
runs it after `migrate`."""

from django.core.management.base import BaseCommand

from freedom_ls.public_profiles import cities


class Command(BaseCommand):
    help = "Add or update the cities a public profile may show."

    def handle(self, *args: object, **options: object) -> None:
        loaded = cities.load_cities(cities.CITIES_FILE)
        self.stdout.write(f"Loaded {loaded} cities.")
