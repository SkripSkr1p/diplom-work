from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from django.shortcuts import render
from django.utils import timezone

from .models import FeedCheck, Publication


@login_required(login_url="/admin/login/")
def digest(request):
    period = request.GET.get("period", "day")
    if period not in ("day", "month"):
        return HttpResponseBadRequest("Неизвестный период отчёта.")
    published = Publication.objects.filter(draft=False, skipped=False)
    latest_day = published.order_by("-day").values_list("day", flat=True).first() or timezone.localdate()
    raw = request.GET.get("day")
    try:
        day = date.fromisoformat(raw) if raw else latest_day
        if period == "month":
            month = request.GET.get("month")
            if month:
                if len(month) != 7:
                    raise ValueError
                day = date.fromisoformat(month + "-01")
            start = day.replace(day=1)
            end = day.replace(day=monthrange(day.year, day.month)[1])
        else:
            start = end = day
    except ValueError:
        return HttpResponseBadRequest("Введите дату в формате ГГГГ-ММ-ДД или месяц в формате ГГГГ-ММ.")
    items = list(published.select_related("source").filter(day__range=(start, end)))
    sections = [(label, [p for p in items if p.section == key])
                for key, label in Publication.Section.choices]
    checks = FeedCheck.objects.filter(checked_at__date__range=(start, end))
    latest = [(name, FeedCheck.objects.filter(source=name).first()) for name in ("InterMedia", "РБК")]
    return render(request, "catalog/digest.html", {
        "day": day, "period": period, "start": start, "end": end,
        "sections": sections, "checks": checks, "latest": latest,
        "total": len(items), "source_count": len({p.source_id for p in items}),
        "subject_count": len({p.subject.strip().casefold() for p in items if p.subject.strip()}),
    })




@login_required(login_url="/admin/login/")
def analytics(request):
    today = timezone.localdate()
    try:
        start = date.fromisoformat(request.GET.get("start", (today - timedelta(days=6)).isoformat()))
        end = date.fromisoformat(request.GET.get("end", today.isoformat()))
    except ValueError:
        return HttpResponseBadRequest("Введите даты в формате ГГГГ-ММ-ДД.")
    if end < start:
        return HttpResponseBadRequest("Дата окончания должна быть не раньше даты начала.")

    section = request.GET.get("section", "")
    items = Publication.objects.select_related("source").filter(
        day__range=(start, end), draft=False, skipped=False,
    )
    if section:
        if section not in Publication.Section.values:
            return HttpResponseBadRequest("Неизвестная рубрика.")
        items = items.filter(section=section)
    dimensions = [("subject", "Артисты и организации"), ("topic", "Темы"), ("source", "Издания")]
    group_by = request.GET.get("group", "subject")
    if group_by not in dict(dimensions):
        return HttpResponseBadRequest("Неизвестная группировка.")
    items = items.prefetch_related("stories")
    stories = defaultdict(list)
    ungrouped = []
    groups = defaultdict(list)
    for item in items:
        groups[str(getattr(item, group_by))].append(item)
        assigned = list(item.stories.all())
        if not assigned:
            ungrouped.append(item)
        for story in assigned:
            stories[story].append(item)
    ranked = sorted(groups.items(), key=lambda pair: (-len(pair[1]), pair[0].casefold()))
    return render(request, "catalog/analytics.html", {
        "start": start, "end": end, "section": section, "sections": Publication.Section.choices,
        "stories": list(stories.items()), "ungrouped": ungrouped,
        "source_count": len({item.source_id for item in items}),
        "group": group_by, "dimensions": dimensions, "groups": ranked, "total": len(items),
    })

