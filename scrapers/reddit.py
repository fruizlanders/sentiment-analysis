# scrapers/reddit.py
import requests
from dotenv import load_dotenv
import os
import logging

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
MENTION_LIMIT = int(os.getenv("MENTION_LIMIT", 10))

def scrape_reddit(search_term):
    logging.info(f"Starting Reddit scraping for {search_term}...")
    try:
        url = f"https://www.reddit.com/search.json?q={search_term}&limit={MENTION_LIMIT}"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()

        mentions = []
        for i, post in enumerate(data["data"]["children"][:MENTION_LIMIT]):
            post_data = post["data"]
            content = post_data.get("title", f"Untitled post {i}")
            url = f"https://reddit.com{post_data.get('permalink', f'/r/post-{i}')}"
            metrics = {
                "likes": post_data.get("ups", 0),  # Upvotes
                "comments": post_data.get("num_comments", 0)
            }
            mentions.append({
                "platform": "reddit",
                "content": content,
                "url": url,
                "official": search_term,
                "source_method": "api",
                "metrics": metrics
            })
        logging.info(f"Reddit scraped {len(mentions)} mentions")
        return mentions
    except requests.RequestException as e:
        logging.error(f"Reddit scraping failed: {e}")
        return []

if __name__ == "__main__":
    print(scrape_reddit("Dina Boluarte"))