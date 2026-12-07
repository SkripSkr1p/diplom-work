from catalog.management.rss import RSSCommand


class Command(RSSCommand):
    help = "Загрузить целевые публикации РБК как черновики"
    source_name = "РБК"
    feed_url = "https://rssexport.rbc.ru/rbcnews/news/30/full.rss"
    section = "market"
