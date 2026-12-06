from catalog.management.rss import RSSCommand


class Command(RSSCommand):
    help = "Загрузить новые публикации InterMedia как черновики"
    source_name = "InterMedia"
    feed_url = "https://www.intermedia.ru/rss"
