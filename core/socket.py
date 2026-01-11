# sentiment-analysis/core/socket.py
import logging
from .scraper import scrape_all
from .db import process_and_store_mentions, create_search_result

async def handle_connect(sid, environ):
    logging.info(f"Client connected: {sid}")

async def handle_message(sid, data, sio):
    logging.info(f"Received message from {sid}: {data}")
    if not isinstance(data, str):
        logging.warning(f"Invalid message data from {sid}: {data}")
        await sio.emit("message", {"status": "error", "channel": "input", "error": "Invalid data format"}, room=sid)
        return

    search_term = data.strip()
    if not search_term:
        await sio.emit("message", {"status": "error", "channel": "input", "error": "Search term cannot be empty"}, room=sid)
        return

        # ... (existing code up to scrape_all)
        try:
            logging.info(f"Starting scrape for search_term: '{search_term}'")
            all_mentions = await scrape_all(search_term, sio, sid)
            logging.info(f"Scraped {len(all_mentions)} mentions: {all_mentions[:2]}...")  # Log first 2 for brevity

            mentions_with_sentiment = await process_and_store_mentions(search_term, all_mentions, sio, sid)
            logging.info(f"Processed {len(mentions_with_sentiment)} mentions with sentiment: {mentions_with_sentiment[:2]}...")

            await create_search_result(search_term, mentions_with_sentiment)

            # Log sentiment values for debugging
            sentiment_values = [(m["sentiments"]["local"]["sentiment"], m["sentiments"]["google"]["sentiment"]) for m in mentions_with_sentiment]
            logging.info(f"Sentiment values (local, google): {sentiment_values}")

            # Calculate summaries for both models
            summary = {
                "total_mentions": len(mentions_with_sentiment),
                "local": {
                    "positive": len([m for m in mentions_with_sentiment if m["sentiments"]["local"]["sentiment"] == "positive"]),
                    "negative": len([m for m in mentions_with_sentiment if m["sentiments"]["local"]["sentiment"] == "negative"]),
                    "neutral": len([m for m in mentions_with_sentiment if m["sentiments"]["local"]["sentiment"] == "neutral"])
                },
                "google": {
                    "positive": len([m for m in mentions_with_sentiment if m["sentiments"]["google"]["sentiment"] == "positive"]),
                    "negative": len([m for m in mentions_with_sentiment if m["sentiments"]["google"]["sentiment"] == "negative"]),
                    "neutral": len([m for m in mentions_with_sentiment if m["sentiments"]["google"]["sentiment"] == "neutral"])
                },
                "failsafe_used": any(m["source_method"] != "api" for m in mentions_with_sentiment)
            }
            logging.info(f"Summary calculated: {summary}")
            # ... (rest of the code)

        logging.info(f"Sentiment breakdown - Local: Positive={summary['local']['positive']}, Negative={summary['local']['negative']}, Neutral={summary['local']['neutral']}")
        logging.info(f"Sentiment breakdown - Google: Positive={summary['google']['positive']}, Negative={summary['google']['negative']}, Neutral={summary['google']['neutral']}")

        await sio.emit("message", {"status": "completed", "mentions": mentions_with_sentiment, "summary": summary}, room=sid)
        logging.info(f"Completed scrape for {search_term}: {summary}")
    except Exception as e:
        logging.error(f"Scrape and store failed for {search_term}: {e}")
        await sio.emit("message", {"status": "error", "channel": "general", "error": str(e)}, room=sid)

async def handle_disconnect(sid):
    logging.info(f"Client disconnected: {sid}")