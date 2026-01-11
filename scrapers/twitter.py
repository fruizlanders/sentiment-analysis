# scrapers/twitter.py
import tweepy
import asyncio
from playwright.async_api import async_playwright
from dotenv import load_dotenv
import os
import logging

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN")
TWITTER_USERNAME = os.getenv("TWITTER_USERNAME")
TWITTER_PASSWORD = os.getenv("TWITTER_PASSWORD")
SCRAPE_TIMEOUT = int(os.getenv("SCRAPE_TIMEOUT", 30000))
MENTION_LIMIT = int(os.getenv("MENTION_LIMIT", 10))

async def scrape_twitter(search_term, retries=2):
    if not all([TWITTER_BEARER_TOKEN, TWITTER_USERNAME, TWITTER_PASSWORD]):
        logging.error("Missing Twitter credentials in .env")
        return []

    mentions = []
    source_method = "api"

    try:
        client = tweepy.Client(bearer_token=TWITTER_BEARER_TOKEN)
        tweets = client.search_recent_tweets(
            query=search_term,
            max_results=MENTION_LIMIT,
            tweet_fields=["public_metrics"],
            expansions=["author_id"]
        )
        if tweets.data:
            mentions = [
                {
                    "platform": "twitter",
                    "content": tweet.text,
                    "url": f"https://x.com/i/status/{tweet.id}",
                    "source_method": "api",
                    "official": search_term,
                    "metrics": {
                        "likes": tweet.public_metrics["like_count"],
                        "retweets": tweet.public_metrics["retweet_count"],
                        "comments": tweet.public_metrics["reply_count"]
                    }
                }
                for tweet in tweets.data
            ]
            logging.info(f"Twitter API success: {len(mentions)} tweets")
            return mentions
    except tweepy.TooManyRequests:
        logging.warning("Rate limit hit, falling back to Playwright")
    except Exception as e:
        logging.warning(f"API failed: {e}")

    try:
        logging.info("Starting Playwright scraping...")
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=False,
                args=['--disable-blink-features=AutomationControlled']
            )
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
            page = await context.new_page()
            await page.add_init_script("delete navigator.__proto__.webdriver")

            logging.info("Navigating to login page...")
            await page.goto("https://x.com/login", timeout=SCRAPE_TIMEOUT)
            logging.info("Filling username...")
            await page.fill("input[name=text]", TWITTER_USERNAME)
            await page.click("text=Next")
            logging.info("Filling password...")
            await page.fill("input[name=password]", TWITTER_PASSWORD)
            await page.click("text=Log in")
            logging.info("Waiting for home page...")
            await page.wait_for_url("https://x.com/home", timeout=SCRAPE_TIMEOUT)

            logging.info("Navigating to search page...")
            await page.goto(f"https://x.com/search?q={search_term}&f=live", timeout=SCRAPE_TIMEOUT)
            logging.info("Waiting for tweets...")
            await page.wait_for_selector("article", timeout=SCRAPE_TIMEOUT // 2)

            article_count = await page.evaluate("document.querySelectorAll('article').length")
            logging.info(f"Found {article_count} article elements")

            logging.info("Scraping tweets...")
            mentions = await page.evaluate(f'''() => {{
                return Array.from(document.querySelectorAll('article')).slice(0, {MENTION_LIMIT}).map(article => {{
                    const content = article.querySelector('[data-testid="tweetText"]')?.innerText || '';
                    const urlElem = article.querySelector('a[href*="/status/"]');
                    const url = urlElem ? (urlElem.href.startsWith('http') ? urlElem.href : 'https://x.com' + urlElem.href) : '';
                    const likes = parseInt(article.querySelector('[data-testid="like"]')?.parentElement?.innerText || '0');
                    const retweets = parseInt(article.querySelector('[data-testid="retweet"]')?.parentElement?.innerText || '0');
                    const comments = parseInt(article.querySelector('[data-testid="reply"]')?.parentElement?.innerText || '0');
                    return {{ content, url, likes, retweets, comments }};
                }});
            }}''')

            mentions = [
                {
                    "platform": "twitter",
                    "content": m["content"],
                    "url": m["url"] or f"twitter-{i}",
                    "source_method": "playwright",
                    "official": search_term,
                    "metrics": {
                        "likes": m["likes"],
                        "retweets": m["retweets"],
                        "comments": m["comments"]
                    }
                }
                for i, m in enumerate(mentions) if m["content"]
            ]

            logging.info(f"Playwright scraped {len(mentions)} mentions")
            await browser.close()
            return mentions

    except Exception as e:
        logging.error(f"Playwright failed: {e}")
        return []

if __name__ == "__main__":
    print(asyncio.run(scrape_twitter("Dina Boluarte")))