from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Publication, Source


class DigestTest(TestCase):
    def test_editor_adds_article_to_selected_day(self):
        editor = get_user_model().objects.create_superuser("editor")
        self.client.force_login(editor)
        source = Source.objects.create(name="Тестовое издание")
        response = self.client.post(reverse("admin:catalog_publication_add"), {
            "source": source.pk, "title": "Изменение доли лейбла",
            "day": "2026-12-05", "section": "market", "subject": "Лейбл",
            "topic": "Доля рынка", "excerpt": "Редакция сравнила два периода.",
            "url": "https://example.org/article", "_save": "1",
        })
        self.assertEqual(response.status_code, 302)
        entry = Publication.objects.get()
        self.assertEqual(entry.day, date(2026, 12, 5))
        response = self.client.get("/", {"day": "2026-12-05"})
        self.assertContains(response, entry.title)
        self.assertContains(response, entry.url)
        self.assertNotContains(self.client.get("/", {"day": "2026-12-06"}), entry.title)

    def test_overview_requires_login(self):
        self.assertEqual(self.client.get("/").status_code, 302)

class RBCFilterTest(TestCase):
    def test_market_terms_in_body_and_ambiguous_names(self):
        from xml.etree.ElementTree import fromstring
        from catalog.management.commands.import_rbc import Command

        command = Command()
        article = fromstring('<item xmlns:r="https://www.rbc.ru"><r:full-text>Zvonko Group объявила о релизе</r:full-text></item>')
        self.assertTrue(command.accepts(article))
        self.assertFalse(command.accepts(fromstring("<item><title>Союз участников рынка</title></item>")))

class AnalyticsTest(TestCase):
    def test_group_only_contains_reviewed_publications_in_range_and_section(self):
        self.client.force_login(get_user_model().objects.create_user("reader"))
        source = Source.objects.create(name="Издание")
        for i, (day, section, draft) in enumerate([
            ("2026-12-05", "market", False), ("2026-12-05", "market", False),
            ("2026-12-06", "market", False), ("2026-12-05", "artist", False),
            ("2026-12-05", "market", True),
        ]):
            Publication.objects.create(title=f"Материал {i}", url=f"https://example.org/{i}",
                                       day=day, section=section, draft=draft, source=source)
        response = self.client.get(reverse("analytics"), {
            "start": "2026-12-05", "end": "2026-12-05", "section": "market", "group": "source",
        })
        self.assertEqual(response.context["total"], 2)
        self.assertEqual([(k, len(v)) for k, v in response.context["groups"]], [("Издание", 2)])
        self.assertContains(response, "https://example.org/1")
        self.assertNotContains(response, "https://example.org/4")

class StoryTest(TestCase):
    def test_group_reprints_and_distinguish_second_statement(self):
        from .models import Story
        editor = get_user_model().objects.create_superuser("story-editor")
        self.client.force_login(editor)
        articles = [
            Publication.objects.create(source=Source.objects.create(name=f"Издание {i}"),
                                       title=f"Материал {i}", url=f"https://example.org/{i}",
                                       day=date(2026, 12, 5), section="artist",
                                       subject="Артист", topic="Релиз", excerpt="Пересказ")
            for i in range(3)
        ]
        ids = [p.pk for p in articles]
        selected = self.client.post(reverse("admin:catalog_publication_changelist"), {
            "action": "group_story", "_selected_action": ids,
        })
        form = self.client.get(selected.url).context["adminform"].form
        self.assertEqual(set(map(int, form.initial["publications"])), set(ids))
        add = self.client.post(reverse("admin:catalog_story_add"), {
            "speaker": "Артист", "statement": "О записи альбома", "original_url": articles[0].url,
            "publications": ids, "_save": "1",
        })
        self.assertEqual(add.status_code, 302)
        params = {"start": "2026-12-05", "end": "2026-12-05"}
        data = self.client.get(reverse("analytics"), params).context
        self.assertEqual((len(data["stories"]), data["total"], data["source_count"]), (1, 3, 3))
        other = Story.objects.create(speaker="Артист", statement="О записи второго трека")
        other.publications.add(articles[0])
        data = self.client.get(reverse("analytics"), params).context
        self.assertEqual((len(data["stories"]), data["total"], data["source_count"]), (2, 3, 3))


class MonthlyDigestTest(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("monthly-reader"))
        source = Source.objects.create(name="Тестовый источник")
        for i, (day, draft, skipped) in enumerate([
            ("2026-02-01", False, False),
            ("2026-02-28", False, False),
            ("2026-01-31", False, False),
            ("2026-03-01", False, False),
            ("2026-02-15", True, False),
            ("2026-02-16", True, True),
        ]):
            Publication.objects.create(title=f"Monthly entry {i}", url=f"https://example.org/month/{i}",
                                       day=day, section="market", draft=draft, skipped=skipped,
                                       source=source, subject="Zvonko Group")

    def test_calendar_month_includes_only_published_entries(self):
        response = self.client.get(reverse("digest"), {"period": "month", "month": "2026-02"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total"], 2)
        self.assertEqual(response.context["start"], date(2026, 2, 1))
        self.assertEqual(response.context["end"], date(2026, 2, 28))
        self.assertContains(response, "Monthly entry 0")
        self.assertContains(response, "Monthly entry 1")
        for i in range(2, 6):
            self.assertNotContains(response, f"Monthly entry {i}")

    def test_invalid_month(self):
        response = self.client.get(reverse("digest"), {"period": "month", "month": "2026-13"})
        self.assertEqual(response.status_code, 400)
