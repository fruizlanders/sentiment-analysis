from fastapi import FastAPI
from prisma import Prisma
import asyncio
from scrapers.twitter import scrape_twitter
from scrapers.news import scrape_news
from scrapers.web import scrape_web
from scrapers.reddit import scrape_reddit  # Reddit remains
from sentiment import analyze_sentiment
from contextlib import asynccontextmanager
import os
from dotenv import load_dotenv
import logging
import socketio
from fastapi.middleware.cors import CORSMiddleware
import json

load_dotenv()
MENTION_LIMIT = int(os.getenv("MENTION_LIMIT", 10))
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="http://localhost:3000")
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

sio_app = socketio.ASGIApp(sio, app)
prisma = Prisma(auto_register=True)

active_tasks = set()

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await prisma.connect(retries=3)
        logging.info("✅ Database connected")
    except Exception as e:
        logging.critical(f"Failed to connect to database: {e}")
        raise
    yield
    for task in active_tasks:
        task.cancel()
    await asyncio.gather(*active_tasks, return_exceptions=True)
    await prisma.disconnect()
    logging.info("🔻 Shutting down...")

app.lifespan = lifespan

async def scrape_and_store(search_term, sid):
    if not isinstance(search_term, str) or not search_term.strip():
        await sio.emit("message", {"status": "error", "error": "Invalid search term"}, room=sid)
        return [], {}

    if not prisma.is_connected():
        try:
            await prisma.connect()
            logging.info("🔄 Reconnected Prisma")
        except Exception as e:
            logging.error(f"Prisma reconnection failed: {e}")
            await sio.emit("message", {"status": "error", "error": "Database unavailable"}, room=sid)
            return [], {}

    try:
        tasks = [
            scrape_twitter(search_term),
            asyncio.to_thread(scrape_news, search_term),
            asyncio.to_thread(scrape_web, search_term),
            asyncio.to_thread(scrape_reddit, search_term)
        ]
        task_objects = [asyncio.create_task(t) for t in tasks]
        active_tasks.update(task_objects)

        results = await asyncio.gather(*task_objects, return_exceptions=True)
        twitter_mentions, news_mentions, web_mentions, reddit_mentions = results

        for task in task_objects:
            active_tasks.discard(task)

        for result, platform in zip(results, ["twitter", "news", "web", "reddit"]):
            if isinstance(result, Exception):
                logging.error(f"{platform} scraping failed: {result}")
                await sio.emit("message", {"status": "error", "error": f"{platform} scraping failed: {result}"}, room=sid)

        twitter_mentions = twitter_mentions if not isinstance(twitter_mentions, Exception) else []
        news_mentions = news_mentions if not isinstance(news_mentions, Exception) else []
        web_mentions = web_mentions if not isinstance(web_mentions, Exception) else []
        reddit_mentions = reddit_mentions if not isinstance(reddit_mentions, Exception) else []

        logging.info(f"Scraped counts - Twitter: {len(twitter_mentions)}, News: {len(news_mentions)}, Web: {len(web_mentions)}, Reddit: {len(reddit_mentions)}")
        await sio.emit("message", {"status": "scraping", "counts": {
            "twitter": len(twitter_mentions),
            "news": len(news_mentions),
            "web": len(web_mentions),
            "reddit": len(reddit_mentions)
        }}, room=sid)

        all_mentions = twitter_mentions + news_mentions + web_mentions + reddit_mentions
        mentions_with_sentiment = []

        if not all_mentions:
            logging.warning("No mentions found across all platforms")
            await sio.emit("message", {"status": "completed", "summary": {"total_mentions": 0, "positive": 0, "negative": 0, "neutral": 0, "total_likes": 0, "total_retweets": 0, "total_comments": 0}}, room=sid)
            return [], {"total_mentions": 0}

        for i, mention in enumerate(all_mentions[:MENTION_LIMIT]):
            try:
                sentiment_result = analyze_sentiment(mention["content"])
                metrics = mention.get("metrics", {"likes": 0, "retweets": 0, "comments": 0})
                mention_data = {
                    "platform": mention["platform"],
                    "content": mention["content"],
                    "url": mention.get("url", f"{mention['platform']}-{i}"),
                    "official": mention.get("official", search_term),
                    "source_method": mention.get("source_method", ""),
                    "sentiment": sentiment_result["sentiment"],
                    "emotion": sentiment_result["emotion"],
                    "metrics": json.dumps(metrics)  # Ensure JSON format for Prisma
                }

                await prisma.mention.upsert(
                    where={"url": mention_data["url"]},
                    data={
                        "create": mention_data,
                        "update": {
                            "sentiment": sentiment_result["sentiment"],
                            "emotion": sentiment_result["emotion"],
                            "metrics": json.dumps(metrics)
                        }
                    }
                )
                mention_data["metrics"] = metrics  # Revert to dict for frontend
                mentions_with_sentiment.append(mention_data)
                await sio.emit("message", {"status": "processing", "mention": mention_data, "progress": (i + 1) / MENTION_LIMIT}, room=sid)
            except Exception as e:
                logging.error(f"Failed to process mention {mention.get('url', 'no-url')}: {e}")

        summary = {
            "total_mentions": len(mentions_with_sentiment),
            "positive": sum(1 for m in mentions_with_sentiment if m["sentiment"] == "positive"),
            "negative": sum(1 for m in mentions_with_sentiment if m["sentiment"] == "negative"),
            "neutral": sum(1 for m in mentions_with_sentiment if m["sentiment"] == "neutral"),
            "total_likes": sum(m["metrics"].get("likes", 0) for m in mentions_with_sentiment),
            "total_retweets": sum(m["metrics"].get("retweets", 0) for m in mentions_with_sentiment),
            "total_comments": sum(m["metrics"].get("comments", 0) for m in mentions_with_sentiment)
        }

        logging.info(f"Completed with summary: {summary}")
        await sio.emit("message", {"status": "completed", "summary": summary}, room=sid)
        return mentions_with_sentiment, summary

    except Exception as e:
        logging.error(f"Scraping process failed: {e}")
        await sio.emit("message", {"status": "error", "error": str(e)}, room=sid)
        return [], {}

@sio.event
async def connect(sid, environ):
    logging.info(f"✅ Client connected: {sid}")

@sio.event
async def message(sid, data):
    logging.info(f"📨 Received search term: {data}")
    await scrape_and_store(data, sid)

@sio.event
async def disconnect(sid):
    logging.info(f"🔴 Client disconnected: {sid}")

@app.get("/mentions")
async def get_mentions(skip: int = 0, take: int = 100):
    if not prisma.is_connected():
        await prisma.connect()
    mentions = await prisma.mention.find_many(order_by={"createdAt": "desc"}, skip=skip, take=take)
    for mention in mentions:
        if mention["metrics"]:
            mention["metrics"] = json.loads(mention["metrics"])
    return mentions

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(sio_app, host="0.0.0.0", port=5000)