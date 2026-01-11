# scrapers/instagram.py
import requests
from dotenv import load_dotenv
import os
import logging

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
MENTION_LIMIT = int(os.getenv("MENTION_LIMIT", 10))
INSTAGRAM_ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN")

def scrape_instagram(search_term):
    if not INSTAGRAM_ACCESS_TOKEN:
        logging.error("Missing Instagram access token in .env")
        return []

    logging.info(f"Starting Instagram scraping for {search_term}...")
    try:
        # Search via hashtag (Instagram API doesn’t support direct text search)
        url = f"https://graph.instagram.com/v12.0/ig_hashtag_search?user_id={os.getenv('INSTAGRAM_USER_ID')}&q={search_term}&access_token={INSTAGRAM_ACCESS_TOKEN}"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        hashtag_data = response.json()
        hashtag_id = hashtag_data["data"][0]["id"] if hashtag_data["data"] else None

        if not hashtag_id:
            logging.warning(f"No hashtag found for {search_term}")
            return []

        # Get recent posts
        url = f"https://graph.instagram.com/v12.0/{hashtag_id}/recent_media?user_id={os.getenv('INSTAGRAM_USER_ID')}&fields=caption,permalink,like_count,comments_count&limit={MENTION_LIMIT}&access_token={INSTAGRAM_ACCESS_TOKEN}"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        posts = response.json()["data"]

        mentions = [
            {
                "platform": "instagram",
                "content": post.get("caption", f"Untitled post {i}"),
                "url": post.get("permalink", f"instagram-{i}"),
                "official": search_term,
                "source_method": "api",
                "metrics": {
                    "likes": post.get("like_count", 0),
                    "comments": post.get("comments_count", 0)
                }
            }
            for i, post in enumerate(posts[:MENTION_LIMIT])
        ]
        logging.info(f"Instagram scraped {len(mentions)} mentions")
        return mentions
    except requests.RequestException as e:
        logging.error(f"Instagram scraping failed: {e}")
        return []

if __name__ == "__main__":
    print(scrape_instagram("Dina Boluarte"))