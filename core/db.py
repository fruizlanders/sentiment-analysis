# sentiment-analysis/core/db.py
from prisma import Prisma
from sentiments.sentiment_local import analyze_sentiment as analyze_local
from sentiments.sentiment_google import analyze_sentiment as analyze_google
from contextlib import asynccontextmanager
import logging

prisma = Prisma(auto_register=True)

@asynccontextmanager
async def prisma_lifespan():
    await prisma.connect()
    logging.info("Database connected")
    yield
    await prisma.disconnect()
    logging.info("Shutting down...")

async def ensure_db_connection():
    if not prisma.is_connected():
        await prisma.connect()
        logging.info("Reconnected Prisma for database operation")

async def process_and_store_mentions(search_term, mentions, sio, sid):
    await ensure_db_connection()
    mentions_with_sentiment = []

    logging.info(f"Processing {len(mentions)} scraped mentions for {search_term}")
    for i, mention in enumerate(mentions):
        try:
            local_result = analyze_local(mention["content"])
            google_result = analyze_google(mention["content"])
            mention_data = {
                "platform": mention["platform"],
                "official": search_term,
                "content": mention["content"],
                "url": mention["url"],
                "source_method": mention["source_method"]
            }
            saved_mention = await prisma.mention.upsert(
                where={"url": mention["url"]},
                data={
                    "create": mention_data,
                    "update": {"content": mention["content"]}
                }
            )
            mention_with_sentiment = {
                **mention_data,
                "id": saved_mention.id,
                "sentiments": {
                    "local": {"sentiment": local_result["sentiment"], "score": local_result["score"]},
                    "google": {"sentiment": google_result["sentiment"], "score": google_result["score"]}
                },
                "createdAt": saved_mention.createdAt.isoformat(),
                "updatedAt": saved_mention.updatedAt.isoformat()
            }
            mentions_with_sentiment.append(mention_with_sentiment)
            await sio.emit("message", {
                "status": "processing",
                "mention": mention_with_sentiment,
                "progress": (i + 1) / len(mentions)
            }, room=sid)
        except Exception as e:
            logging.error(f"Processing failed for mention {mention['url']}: {e}")
            await sio.emit("message", {
                "status": "error",
                "channel": "processing",
                "error": str(e)
            }, room=sid)

    logging.info(f"Processed {len(mentions_with_sentiment)} mentions for {search_term}")
    return mentions_with_sentiment

async def create_search_result(search_term, mentions_with_sentiment):
    await ensure_db_connection()
    if not search_term.strip():
        raise ValueError("Search term cannot be empty")

    if mentions_with_sentiment:
        search_result_data = {
            "searchTerm": search_term,  # Matches Prisma model's camelCase field
            "mentions": {
                "connect": [{"id": m["id"]} for m in mentions_with_sentiment]
            }
        }
        logging.info(f"Creating SearchResult: {search_result_data}")
        await prisma.searchresult.create(data=search_result_data)
        logging.info(f"Created SearchResult for {search_term}")
    else:
        logging.warning(f"No mentions to link for {search_term}")

async def get_mentions():
    await ensure_db_connection()
    try:
        mentions = await prisma.mention.find_many(
            order_by={"createdAt": "desc"},
            take=100
        )
        return mentions
    except Exception as e:
        logging.error(f"Failed to fetch mentions: {e}")
        return {"error": str(e)}