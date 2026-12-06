from django.core.exceptions import ValidationError
from django.db import models


class Source(models.Model):
    name = models.CharField("Издание или площадка", max_length=180, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "источник"
        verbose_name_plural = "Источники"


class Publication(models.Model):
    class Section(models.TextChoices):
        ARTIST = "artist", "Высказывания артистов"
        MARKET = "market", "Музыкальный рынок"

    skipped = models.BooleanField("Пропущено", default=False, db_index=True)
    draft = models.BooleanField("Черновик", default=False, db_index=True,
                                help_text="Снимите отметку после проверки, чтобы включить материал в обзор.")
    title = models.CharField("Заголовок", max_length=350)
    source = models.ForeignKey(Source, on_delete=models.PROTECT, verbose_name="Источник")
    url = models.URLField("Ссылка на публикацию", unique=True, max_length=2000)
    day = models.DateField("Дата публикации", db_index=True)
    section = models.CharField("Рубрика", choices=Section, blank=True, max_length=10)
    subject = models.CharField("Артист или организация", blank=True, max_length=180)
    topic = models.CharField("Тема", blank=True, max_length=180)
    excerpt = models.TextField("Фрагмент или пересказ", blank=True)
    is_quote = models.BooleanField("Дословная цитата", default=False)

    def clean(self):
        super().clean()
        if self.skipped and not self.draft:
            raise ValidationError({"skipped": "Чтобы опубликовать материал, снимите отметку о пропуске."})
        if not self.draft:
            missing = {field: "Заполните перед включением в обзор."
                       for field in ("section", "subject", "topic", "excerpt")
                       if not getattr(self, field).strip()}
            if missing:
                raise ValidationError(missing)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = "публикация"
        verbose_name_plural = "Публикации"
        ordering = ["-day", "-pk"]



class FeedCheck(models.Model):
    source = models.CharField(max_length=180)
    checked_at = models.DateTimeField(auto_now_add=True, db_index=True)
    added = models.PositiveIntegerField(default=0)
    existing = models.PositiveIntegerField(default=0)
    skipped = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-checked_at", "-pk"]

class Story(models.Model):
    speaker = models.CharField("Артист", max_length=180)
    statement = models.TextField("Конкретное высказывание")
    original_url = models.URLField("Первоисточник", blank=True, max_length=2000,
                                   help_text="Оставьте пустым, если первоисточник неизвестен.")
    publications = models.ManyToManyField(Publication, related_name="stories",
                                          verbose_name="Публикации", limit_choices_to={"draft": False, "skipped": False})

    def __str__(self):
        return f"{self.speaker} — {self.statement[:90]}"

    class Meta:
        verbose_name = "сюжет"
        verbose_name_plural = "Сюжеты"
