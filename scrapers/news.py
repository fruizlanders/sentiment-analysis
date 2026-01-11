# scrapers/news.py
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
import os
import logging

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
MENTION_LIMIT = int(os.getenv("MENTION_LIMIT", 10))

def scrape_news(official):
    logging.info(f"Starting news scraping for {official}...")
    mentions = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"}

    # Try El Comercio
    try:
        url = f"https://elcomercio.pe/buscar/{official.replace(' ', '+')}/"
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        articles = soup.select(".story-item")  # Updated selector—verify
        logging.info(f"El Comercio: Found {len(articles)} articles in raw HTML")

        for i, article in enumerate(articles[:MENTION_LIMIT]):
            title_elem = article.select_one("h2 a") or article.select_one(".story-item__title a")
            link_elem = article.select_one("a")
            content = title_elem.text.strip() if title_elem else f"Artículo sin título {i}"
            url = "https://elcomercio.pe" + link_elem["href"] if link_elem else f"news-elcomercio-{i}"
            if content:
                mentions.append({
                    "platform": "news",
                    "content": content,
                    "url": url,
                    "official": official,
                    "metrics": {"likes": 0, "shares": 0, "comments": 0}
                })
    except requests.RequestException as e:
        logging.error(f"El Comercio scraping failed: {e}")

    # Fallback: La República (Updated URL)
    try:
        url = f"https://larepublica.pe/?s={official.replace(' ', '+')}"
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        articles = soup.select("article.post-item")  # Updated selector—verify
        logging.info(f"La República: Found {len(articles)} articles in raw HTML")

        for i, article in enumerate(articles[:MENTION_LIMIT - len(mentions)]):
            title_elem = article.select_one("h2 a")  # Adjust based on inspection
            link_elem = article.select_one("a")
            content = title_elem.text.strip() if title_elem else f"Artículo sin título {i}"
            url = link_elem["href"] if link_elem else f"news-larepublica-{i}"
            if content:
                mentions.append({
                    "platform": "news",
                    "content": content,
                    "url": url,
                    "official": official,
                    "metrics": {"likes": 0, "shares": 0, "comments": 0}
                })
    except requests.RequestException as e:
        logging.error(f"La República scraping failed: {e}")

    logging.info(f"News scraped {len(mentions)} mentions")
    return mentions

if __name__ == "__main__":
    print(scrape_news("Eduardo Salhuana"))