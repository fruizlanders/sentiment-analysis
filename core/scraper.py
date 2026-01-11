# sentiment-analysis/core/scraper.py
import asyncio
import logging
from scrapers.twitter import scrape_twitter
from scrapers.news import scrape_news
from scrapers.web import scrape_web
from scrapers.reddit import scrape_reddit

async def scrape_all(search_term, sio, sid):
    all_mentions = []

    try:
        twitter_mentions = await scrape_twitter(search_term) or []
        await sio.emit("message", {"status": "scraping", "channel": "twitter", "count": len(twitter_mentions)}, room=sid)
        all_mentions.extend(twitter_mentions)
    except Exception as e:
        logging.error(f"Twitter scraping failed: {e}")
        await sio.emit("message", {"status": "error", "channel": "twitter", "error": str(e)}, room=sid)

    try:
        news_mentions = scrape_news(search_term) or []
        await sio.emit("message", {"status": "scraping", "channel": "news", "count": len(news_mentions)}, room=sid)
        all_mentions.extend(news_mentions)
    except Exception as e:
        logging.error(f"News scraping failed: {e}")
        await sio.emit("message", {"status": "error", "channel": "news", "error": str(e)}, room=sid)

    try:
        web_mentions = scrape_web(search_term) or []
        await sio.emit("message", {"status": "scraping", "channel": "web", "count": len(web_mentions)}, room=sid)
        all_mentions.extend(web_mentions)
    except Exception as e:
        logging.error(f"Web scraping failed: {e}")
        await sio.emit("message", {"status": "error", "channel": "web", "error": str(e)}, room=sid)

    try:
        reddit_mentions = await scrape_reddit(search_term) or []
        await sio.emit("message", {"status": "scraping", "channel": "reddit", "count": len(reddit_mentions)}, room=sid)
        all_mentions.extend(reddit_mentions)
    except Exception as e:
        logging.error(f"Reddit scraping failed: {e}")
        await sio.emit("message", {"status": "error", "channel": "reddit", "error": str(e)}, room=sid)

    logging.info(f"Collected {len(all_mentions)} total mentions for {search_term}")
    return all_mentions