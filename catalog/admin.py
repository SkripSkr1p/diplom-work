from django.contrib import admin
from django.db.models import Q
from .models import Publication, Source

admin.site.register(Source)


class ArchiveFilter(admin.SimpleListFilter):
    title = "Пропущенные материалы"
    parameter_name = "archive"

    def lookups(self, request, model_admin):
        return [("yes", "Показать пропущенные")]

    def queryset(self, request, queryset):
        return queryset.filter(skipped=self.value() == "yes")


class SpeechFilter(admin.SimpleListFilter):
    title = "Подсказка для разбора"
    parameter_name = "speech"

    def lookups(self, request, model_admin):
        return [("possible", "Есть признаки высказывания")]

    def queryset(self, request, queryset):
        if self.value() != "possible":
            return queryset
        matches = Q()
        for word in ("рассказ", "прокоммент", "объясни", "по словам", "говорит", "ответил"):
            matches |= Q(title__icontains=word) | Q(excerpt__icontains=word)
            matches |= Q(title__contains=word.capitalize()) | Q(excerpt__contains=word.capitalize())
        return queryset.filter(matches)


@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    list_display = ("title", "draft", "source", "day", "section", "subject")
    actions = ["skip", "restore"]

    @admin.action(description="Пропустить выбранные черновики", permissions=["change"])
    def skip(self, request, queryset):
        count = queryset.filter(draft=True, skipped=False).update(skipped=True)
        self.message_user(request, f"Пропущено материалов: {count}")

    @admin.action(description="Вернуть в очередь", permissions=["change"])
    def restore(self, request, queryset):
        count = queryset.filter(skipped=True).update(skipped=False)
        self.message_user(request, f"Возвращено материалов: {count}")

    list_filter = (ArchiveFilter, SpeechFilter, "draft", "section", "source", "day")
    search_fields = ("title", "subject", "topic")



