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

    def target(self, item):
        fields = ("title", "description", "{https://www.rbc.ru}full-text", "{https://www.rbc.ru}tag", "{http://purl.org/rss/1.0/modules/content/}encoded")
        text = " ".join(unescape(strip_tags(" ".join(node.itertext()))) for field in fields for node in item.findall(field))
        text = " ".join(text.casefold().replace("ё", "е").split())
        companies = ("Zvonko Group", "Звонко Груп", "Звонко Групп", "Zvonko Digital", "Звонко Диджитал", "Первое музыкальное", "Первого музыкального", "Первому музыкальному", "Первым музыкальным издательством", "Первом музыкальном издательстве")
        # Public partner lists: https://1mp.ru/артисты/ and https://zvonkodigital.com/en
        artists = (
            "Zivert", "Зиверт", "Люся Чеботина", "Люси Чеботиной", "Люсю Чеботину",
            "Леонид Агутин", "Леонида Агутина", "Леонидом Агутиным",
            "Владимир Пресняков", "Владимира Преснякова", "IOWA", "Руки Вверх",
            "группа Ленинград", "группы Ленинград", "CHEBANOV", "Ева Польна",
            "Евы Польны", "Андрей Губин", "Андрея Губина", "Вячеслав Петкун",
            "Вячеслав Бутусов", "Король и Шут", "группа Кино", "Владимир Кузьмин",
            "XOLIDAYBOY", "BUSHIDO ZHO", "May Wave$", "THE DAWLESS",
            "Ислам Итляшев", "Ислама Итляшева", "певица МакSим", "певицы МакSим",
            "DJ SMASH", "POL PUNSH", "Big Baby Tape", "kizaru", "просто Лера",
            "Папин Олимпос", "Neverlove", "Green Apelsin", "SODA LUV", "OQJAV",
            "IMANBEK", "Иманбек", "VELIAL SQUAD", "Amirchik", "Амирчик",
            "Galibri & Mavik", "Heronwater", "Султан Лагучев", "SEEMEE",
            "Jamik", "MAYOT", "VERBEE", "Алёна Швец", "polnalyubvi", "Мари Краймбрери",
        ) + tuple(getattr(settings, "MONITORED_ARTISTS", ()))
        for names, section in ((companies, "market"), (artists, "artist")):
            for name in names:
                if name.strip() and re.search(r"(?<!\w)" + re.escape(name.casefold().replace("ё", "е")) + r"(?!\w)", text):
                    return name, section
        return None

    def accepts(self, item):
        return self.target(item) is not None

    def add_arguments(self, parser):
        parser.add_argument("--publish", action="store_true", help="Включить совпадения в обзор без ручной проверки")

    def handle(self, *args, **options):
        try:
            added, existing, skipped = self.collect(publish=options["publish"])
        except Exception as error:
            FeedCheck.objects.create(source=self.source_name, error=str(error) or type(error).__name__)
            raise
        self.stdout.write(f"{self.source_name}: новые {added}, уже в каталоге {existing}, пропущено {skipped}.")

    def collect(self, publish=False):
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
                match = self.target(item)
                if not match:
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
                subject, section = match
                publication, created = Publication.objects.get_or_create(url=url, defaults={
                    "title": title[:350], "source": source, "draft": not publish, "section": section,
                    "day": timezone.localtime(published).date(), "excerpt": excerpt or title,
                    "subject": subject, "topic": "Упоминание компании" if section == "market" else "Упоминание артиста",
                })
                if not created and publish and publication.draft and not publication.skipped:
                    publication.section = publication.section or section
                    publication.subject = publication.subject or subject
                    publication.topic = publication.topic or ("Упоминание компании" if section == "market" else "Упоминание артиста")
                    publication.excerpt = publication.excerpt or excerpt or title
                    publication.draft = False
                    publication.save(update_fields=["section", "subject", "topic", "excerpt", "draft"])
                if created:
                    added += 1
                else:
                    existing += 1
            FeedCheck.objects.create(source=self.source_name, added=added, existing=existing, skipped=skipped)
        return added, existing, skipped


