"""Import historical search RSS, not a pre-filled publication dataset."""
from calendar import monthrange
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
import re
import time

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from django.db import transaction

from catalog.management.rss import RSSCommand
from catalog.models import Publication, Source, FeedCheck


# Search terms, not stored news. Artist examples are listed by the companies:
# https://1mp.ru/артисты/ and https://zvonkodigital.com/en
GROUPS = (
    ("Zvonko Group", "Zvonko Digital", "Звонко Груп", "Первое музыкальное", "Первого музыкального издательства"),
    ("Zivert", "Зиверт", "Люся Чеботина", "Люси Чеботиной", "Леонид Агутин", "Леонида Агутина"),
    ("Владимир Пресняков", "Владимира Преснякова", "IOWA", "Руки Вверх", "Ева Польна", "Евы Польны", "Андрей Губин"),
    ("XOLIDAYBOY", "BUSHIDO ZHO", "Big Baby Tape", "kizaru", "Green Apelsin", "Мари Краймбрери"),
    ("Ислам Итляшев", "Amirchik", "Амирчик", "Султан Лагучев", "Алёна Швец", "DJ SMASH"),
)
VALIDATE = URLValidator(schemes=["https", "http"])


class Command(BaseCommand):
    help = "Архивный поиск Google News RSS по месяцам и целевым компаниям/артистам"

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, default=2026)
        parser.add_argument("--month", type=int, choices=range(1, 13))
        parser.add_argument("--publish", action="store_true", help="Включить совпадения в отчёты без ручной проверки")

    def handle(self, *args, **options):
        today = timezone.localdate()
        year = options["year"]
        if not 2000 <= year <= today.year:
            raise CommandError("Укажите прошедший или текущий год.")
        matcher = RSSCommand()
        totals = [0, 0, 0]
        failures = 0
        successes = 0
        for month in ([options["month"]] if options["month"] else range(1, 13)):
            start = date(year, month, 1)
            if start > today:
                continue
            end = min(date(year, month, monthrange(year, month)[1]), today)
            for terms in GROUPS:
                query = "(" + " OR ".join('"' + term + '"' for term in terms) + ")"
                query += f" after:{start - timedelta(days=1)} before:{end + timedelta(days=1)}"
                url = "https://news.google.com/rss/search?" + urlencode({
                    "q": query, "hl": "ru", "gl": "RU", "ceid": "RU:ru",
                })
                try:
                    request = Request(url, headers={"User-Agent": "DiplomMusicMonitor/1.0"})
                    with urlopen(request, timeout=20) as response:
                        root = ET.fromstring(response.read(8 * 1024 * 1024))
                    channel = root.find("channel")
                    if channel is None:
                        raise ValueError("RSS-канал не найден")
                    counts = self.import_items(channel, start, end, matcher, options["publish"])
                    FeedCheck.objects.create(source="Google News RSS", added=counts[0],
                                             existing=counts[1], skipped=counts[2])
                    successes += 1
                    totals = [a + b for a, b in zip(totals, counts)]
                    self.stdout.write(f"{start:%Y-%m}: новых {counts[0]}, уже есть {counts[1]}, пропущено {counts[2]}")
                except Exception as error:
                    failures += 1
                    FeedCheck.objects.create(source="Google News RSS", error=str(error))
                    self.stderr.write(f"{start:%Y-%m}: {error}")
                time.sleep(1)
        self.stdout.write(f"Итого: новых {totals[0]}, уже есть {totals[1]}, пропущено {totals[2]}; успешных запросов {successes}, ошибок {failures}.")
        if not successes:
            raise CommandError("Ни один архивный RSS-запрос не завершился успешно.")
        if failures:
            self.stderr.write("Архив неполный: повторите импорт для месяцев с ошибками.")

    @transaction.atomic
    def import_items(self, channel, start, end, matcher, publish):
        added = existing = skipped = 0
        for item in channel.findall("item"):
            source_name = (item.findtext("source") or "").strip()[:180]
            title = (item.findtext("title") or "").strip()
            if source_name and title.endswith(" - " + source_name):
                title = title[:-len(source_name) - 3].strip()
            link = (item.findtext("link") or "").strip()
            try:
                VALIDATE(link)
                pub = parsedate_to_datetime(item.findtext("pubDate") or "")
                if not source_name or not title or pub.tzinfo is None or len(link) > 2000:
                    raise ValueError
                day = timezone.localtime(pub).date()
                if not start <= day <= end:
                    raise ValueError
            except (ValueError, TypeError, ValidationError, OverflowError):
                skipped += 1
                continue
            # Only the actual headline, not related links in RSS descriptions.
            headline = ET.Element("item")
            ET.SubElement(headline, "title").text = title
            match = matcher.target(headline)
            if not match:
                skipped += 1
                continue
            subject, kind = match
            speech = kind == "artist" and re.search(r"рассказ|заявил|признал|объясни|прокоммент|интервью|поделил", title, re.I)
            section = "artist" if speech else "market"
            source, _ = Source.objects.get_or_create(name=source_name)
            # Google's RSS link redirects to the publisher. Avoid duplicate
            # headlines from the same outlet/date even across multiple searches.
            title = title[:350]
            old = Publication.objects.filter(source=source, day=day, title=title).first()
            if old is None:
                old = Publication.objects.filter(url=link).first()
            if old is not None:
                if publish and old.draft and not old.skipped:
                    old.section = old.section or section
                    old.subject = old.subject or subject
                    old.topic = old.topic or "Архивный мониторинг RSS"
                    old.excerpt = old.excerpt or ("Заголовок из RSS: " + title)
                    old.draft = False
                    old.save(update_fields=["section", "subject", "topic", "excerpt", "draft"])
                existing += 1
                continue
            Publication.objects.create(source=source, day=day, title=title, url=link,
                                       subject=subject, section=section,
                                       topic="Архивный мониторинг RSS",
                                       excerpt="Заголовок из RSS: " + title,
                                       is_quote=False, draft=not publish, skipped=False)
            added += 1
        return added, existing, skipped
