"""Ретроспективная подборка реальных материалов 2025 года.
Связь артистов с целевыми компаниями: https://www.kommersant.ru/doc/7562175
и https://www.kommersant.ru/doc/8272228. Заголовки и пересказы редакционные.
Не является полной выгрузкой СМИ и не имитирует работу RSS задним числом.
"""
from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import Publication, Source


ARTICLES = [
    [
        "2025-01-20",
        "Love Radio",
        "https://www.loveradio.ru/news/news/star-dj-top-20-katya-iowa-postavit-lyubimye-treki-v-efire-love-radio",
        "Катя IOWA представила любимые треки в эфире Love Radio",
        "IOWA",
        "Радиоэфир",
        "В рамках STAR DJ TOP 20 певица представила подборку любимой музыки.",
        "market"
    ],
    [
        "2025-02-27",
        "InterMedia",
        "https://www.intermedia.ru/news/393521",
        "Люся Чеботина выступила в московском метро",
        "Люся Чеботина",
        "Концерт",
        "Певица выступила на станции «Курская» в рамках продвижения фильма «Наша Russia. 8 марта».",
        "market"
    ],
    [
        "2025-03-07",
        "Коммерсантъ",
        "https://www.kommersant.ru/doc/7562175",
        "Рост выручки российских музыкальных лейблов",
        "Первое музыкальное издательство",
        "Финансовые результаты",
        "По данным издания, выручка ПМИ за предыдущий год достигла 2,6 млрд рублей.",
        "market"
    ],
    [
        "2025-03-07",
        "AdIndex",
        "https://adindex.ru/news/tendencies/2025/03/7/331468.phtml",
        "Доходы музыкальных компаний после ухода иностранных лейблов",
        "Первое музыкальное издательство",
        "Финансовые результаты",
        "В обзоре рынка отмечен рост финансовых показателей ПМИ.",
        "market"
    ],
    [
        "2025-03-07",
        "Sostav",
        "https://www.sostav.ru/publication/rossijskie-lejbly-rekordno-narastili-vyruchku-73642.html",
        "Российские лейблы увеличили выручку",
        "Первое музыкальное издательство",
        "Финансовые результаты",
        "Издание приводит данные о росте выручки ПМИ на 53%.",
        "market"
    ],
    [
        "2025-03-07",
        "NEWSmuz",
        "https://newsmuz.com/node/50288",
        "Выручка российских музыкальных лейблов выросла",
        "Первое музыкальное издательство",
        "Финансовые результаты",
        "В материале обсуждаются показатели ПМИ и развитие музыкального стриминга.",
        "market"
    ],
    [
        "2025-04-03",
        "InterMedia",
        "https://www.intermedia.ru/news/394312",
        "Музыкальные чарты за 14-ю неделю",
        "Zivert",
        "Чарты",
        "В еженедельной подборке чартов представлены композиции Zivert.",
        "market"
    ],
    [
        "2025-04-29",
        "InterMedia",
        "https://www.intermedia.ru/news/394993",
        "Фильм и концерт «Руки вверх» в эфире НТВ",
        "Руки вверх!",
        "Телевизионный показ",
        "На 1 мая был анонсирован показ фильма и концерта группы.",
        "market"
    ],
    [
        "2025-05-15",
        "Инфо24",
        "https://info24.ru/news/stalo-izvestno-o-prodazhe-doli-sestry-meladze-v-muzykalnom-lejble.html",
        "СМИ сообщили о продаже доли в ПМИ",
        "Первое музыкальное издательство",
        "Структура собственности",
        "По информации издания, Лиана Меладзе продала принадлежавшую ей долю в издательстве.",
        "market"
    ],
    [
        "2025-05-16",
        "Love Radio",
        "https://www.loveradio.ru/news/news/marshrutka-na-francuzskom-ssory-s-muzhem-i-rabota-s-ego-iowa-v-gostyah-u-krasavcev-love-radio",
        "IOWA в гостях у Love Radio",
        "IOWA",
        "Интервью",
        "В эфире обсуждались творчество певицы, отношения и работа над собой.",
        "artist"
    ],
    [
        "2025-06-27",
        "InterMedia",
        "https://www.intermedia.ru/news/396363",
        "IOWA выпустила Fashion Girl",
        "IOWA",
        "Релиз",
        "Состоялась премьера новой композиции группы.",
        "market"
    ],
    [
        "2025-07-28",
        "InterMedia",
        "https://www.intermedia.ru/news/396994",
        "Спрос на концерты исполнителей 1990-х и 2000-х",
        "Руки вверх!",
        "Концертный рынок",
        "Группа названа среди коллективов, пользующихся высокой популярностью в 2025 году.",
        "market"
    ],
    [
        "2025-08-05",
        "InterMedia",
        "https://www.intermedia.ru/news/397166",
        "«Ленинград» представил клип на песню «Ёж»",
        "Ленинград",
        "Видеорелиз",
        "Группа выпустила видеоролик на композицию из альбома «Синяя богиня».",
        "market"
    ],
    [
        "2025-09-29",
        "Институт музыкальных инициатив",
        "https://i-m-i.ru/post/razbor-2025-distribyutory",
        "Изменения рынка музыкальной дистрибуции",
        "Zvonko Digital",
        "Рынок дистрибуции",
        "В исследовании рассматривается положение Zvonko Digital; Дмитрий Коннов комментирует изменения рынка.",
        "market"
    ],
    [
        "2025-10-27",
        "InterMedia",
        "https://www.intermedia.ru/news/399252",
        "Мария Янковская выпустила кавер на песню «Руки вверх»",
        "Руки вверх!",
        "Комментарий о ремейке",
        "Сергей Жуков рассказал о предложении переосмыслить старую композицию группы и положительно оценил интерес молодых артистов.",
        "artist"
    ],
    [
        "2025-11-13",
        "InterMedia",
        "https://www.intermedia.ru/news/399673",
        "Музыкальные чарты за 46-ю неделю",
        "Zivert",
        "Чарты",
        "Zivert указана среди лидеров еженедельной подборки музыкальных чартов.",
        "market"
    ],
    [
        "2025-11-27",
        "InterMedia",
        "https://www.intermedia.ru/news/399993",
        "Музыкальные чарты за 48-ю неделю",
        "Zivert",
        "Чарты",
        "В еженедельном обзоре чартов вновь отмечена Zivert.",
        "market"
    ],
    [
        "2025-12-01",
        "InterMedia",
        "https://www.intermedia.ru/news/400077",
        "«Руки вверх» анонсировали дополнительный концерт в «Лужниках»",
        "Руки вверх!",
        "Концерт",
        "Коллектив сообщил о втором концерте на стадионе в июле 2026 года.",
        "market"
    ],
    [
        "2025-12-11",
        "Коммерсантъ",
        "https://www.kommersant.ru/doc/8272228",
        "Изменение состава совладельцев Zvonko Digital",
        "Zvonko Digital",
        "Структура собственности",
        "Издание сообщило о переходе части долей компании к новым совладельцам.",
        "market"
    ]
]


class Command(BaseCommand):
    help = "Импортировать архивную подборку публикаций за 2025 год без дубликатов"

    @transaction.atomic
    def handle(self, *args, **options):
        added = existing = 0
        for day, source_name, url, title, subject, topic, excerpt, section in ARTICLES:
            source, _ = Source.objects.get_or_create(name=source_name)
            publication, created = Publication.objects.get_or_create(
                url=url,
                defaults=dict(day=date.fromisoformat(day), source=source,
                              title=title, subject=subject, topic=topic,
                              excerpt=excerpt, section=section, draft=False,
                              skipped=False, is_quote=False),
            )
            if created:
                publication.full_clean()
                added += 1
            else:
                existing += 1
        self.stdout.write(self.style.SUCCESS(
            f"Архив 2025: добавлено {added}, уже в базе {existing}."
        ))
