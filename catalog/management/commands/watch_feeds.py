import time
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections


class Command(BaseCommand):
    help = "Фоновый сбор RSS с интервалом 15 минут (Windows)"

    def handle(self, *args, **options):
        import msvcrt

        lock_path = Path(settings.BASE_DIR) / ".rss-worker.lock"
        with lock_path.open("a+b") as lock:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise CommandError("Сборщик уже запущен или файл блокировки недоступен.") from error
            while True:
                close_old_connections()
                try:
                    call_command("collect_feeds")
                except CommandError as error:
                    self.stderr.write(str(error))
                time.sleep(900)
