import re

from django.utils.html import strip_tags

from catalog.management.rss import RSSCommand


# Стартовые отраслевые термины. Слово «Союз» самостоятельно не определяет лейбл.
MARKET = re.compile(
    r"\b(?:лейбл\w*|звукозапис\w*|музиндустри\w*|zvonko|звонко\s+групп\w*|"
    r"яндекс[\s.]+музык\w*|vk\s+музык\w*|первое\s+музыкальное\s+издательство|"
    r"музыкальн\w*\s+(?:рын\w*|индустри\w*|стриминг\w*|издательств\w*))\b", re.I
)


class Command(RSSCommand):
    help = "Отобрать из RSS РБК черновики о музыкальном рынке"
    source_name = "РБК"
    feed_url = "https://rssexport.rbc.ru/rbcnews/news/30/full.rss"
    section = "market"

    def accepts(self, item):
        fields = ("title", "description", "{https://www.rbc.ru}full-text", "{https://www.rbc.ru}tag")
        return any(MARKET.search(strip_tags(" ".join(node.itertext())))
                   for field in fields for node in item.findall(field))
