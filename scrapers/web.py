# scrapers/web.py
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
import os
import logging

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
MENTION_LIMIT = int(os.getenv("MENTION_LIMIT", 10))

def scrape_web(official):
    logging.info(f"Starting web scraping for {official}...")
    try:
        url = f"https://news.google.com/search?q={official}+site:*.pe+-inurl:(login)"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        articles = soup.select("article")
        logging.info(f"Found {len(articles)} web articles in raw HTML")

        mentions = []
        for i, article in enumerate(articles[:MENTION_LIMIT]):
            title_elem = article.select_one("h3")
            link_elem = article.select_one("a")
            content = title_elem.text.strip() if title_elem else f"Untitled article {i}"
            url = link_elem["href"].replace("./articles/", "https://news.google.com/articles/") if link_elem else f"web-{i}"
            if content:
                mentions.append({
                    "platform": "web",
                    "content": content,
                    "url": url,
                    "official": official
                })
        logging.info(f"Web scraped {len(mentions)} mentions")
        return mentions
    except requests.RequestException as e:
        logging.error(f"Web scraping failed: {e}")
        return []

if __name__ == "__main__":
    print(scrape_web("Guido Bellido"))