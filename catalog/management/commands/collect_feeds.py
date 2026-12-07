from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Проверить все подключённые RSS-ленты"

    def add_arguments(self, parser):
        parser.add_argument("--publish", action="store_true", help="Публиковать совпадения автоматически")

    def handle(self, *args, **options):
        failures = []
        for command in ("import_intermedia", "import_rbc"):
            try:
                call_command(command, stdout=self.stdout, publish=options["publish"])
            except Exception as error:
                failures.append(f"{command}: {error}")
        if failures:
            raise CommandError("\n".join(failures))
