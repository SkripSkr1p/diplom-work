import re
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.error import URLError
from urllib.request import urlopen
from xml.etree import ElementTree

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator
from django.db import transaction
from django.utils import timezone
from django.utils.html import strip_tags

from catalog.models import FeedCheck, Publication, Source



validate_url = URLValidator(schemes=["https", "http"])


class RSSCommand(BaseCommand):
    section = ""

    def accepts(self, item):
        fields = ("title", "description", "{https://www.rbc.ru}full-text", "{https://www.rbc.ru}tag", "{http://purl.org/rss/1.0/modules/content/}encoded")
        text = " ".join(unescape(strip_tags(" ".join(node.itertext()))) for field in fields for node in item.findall(field))
        names = ("Zvonko Group", "Звонко Груп", "Звонко Групп", "Zvonko Digital", "Первое музыкальное издательство", "Первого музыкального издательства", "Первому музыкальному издательству", "Первым музыкальным издательством", "Первом музыкальном издательстве")
        names += tuple(getattr(settings, "MONITORED_ARTISTS", ()))
        return any(re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I) for name in names if name.strip())

    def handle(self, *args, **options):
        try:
            added, existing, skipped = self.collect()
        except Exception as error:
            FeedCheck.objects.create(source=self.source_name, error=str(error) or type(error).__name__)
            raise
        self.stdout.write(f"{self.source_name}: новые {added}, уже в каталоге {existing}, пропущено {skipped}.")

    def collect(self):
        try:
            with urlopen(self.feed_url, timeout=25) as response:
                root = ElementTree.fromstring(response.read(8 * 1024 * 1024))
        except (URLError, OSError, ElementTree.ParseError) as error:
            raise CommandError(f"Ошибка загрузки RSS: {error}") from error
        channel = root.find("channel")
        if channel is None:
            raise CommandError("В ответе отсутствует RSS-канал.")

        added = existing = skipped = 0
        with transaction.atomic():
            source, _ = Source.objects.get_or_create(name=self.source_name)
            for item in channel.findall("item"):
                if not self.accepts(item):
                    skipped += 1
                    continue
                url = (item.findtext("link") or "").strip()
                title = (item.findtext("title") or "").strip()
                try:
                    validate_url(url)
                    published = parsedate_to_datetime(item.findtext("pubDate") or "")
                    if not title or published.tzinfo is None or len(url) > 2000:
                        raise ValueError
                except (ValueError, TypeError, ValidationError):
                    skipped += 1
                    continue
                excerpt = unescape(strip_tags(item.findtext("description") or "")).strip()
                _, created = Publication.objects.get_or_create(url=url, defaults={
                    "title": title[:350], "source": source, "draft": True, "section": self.section,
                    "day": timezone.localtime(published).date(), "excerpt": excerpt,
                })
                if created:
                    added += 1
                else:
                    existing += 1
            FeedCheck.objects.create(source=self.source_name, added=added, existing=existing, skipped=skipped)
        return added, existing, skipped


