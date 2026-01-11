import tweepy
import asyncio
from playwright.async_api import async_playwright
from dotenv import load_dotenv
import os
import logging

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN")

async def scrape_twitter(search_term, retries=2):
    mentions = []
    source_method = "api"

    if TWITTER_BEARER_TOKEN:
        try:
            client = tweepy.Client(bearer_token=TWITTER_BEARER_TOKEN)
            tweets = client.search_recent_tweets(query=search_term, max_results=10, tweet_fields=["public_metrics"])
            if tweets.data:
                mentions = [
                    {
                        "platform": "twitter",
                        "content": tweet.text,
                        "url": f"https://x.com/i/status/{tweet.id}",
                        "source_method": "api"
                    }
                    for tweet in tweets.data
                ]
                logging.info(f"Twitter API success for {search_term}, found {len(mentions)} tweets")
            else:
                logging.warning(f"Twitter API returned no data for {search_term}")
        except tweepy.TooManyRequests as e:
            logging.warning(f"Twitter API rate limit hit for {search_term}: {e}, falling back to Playwright")
            source_method = "playwright"
        except Exception as e:
            logging.warning(f"Twitter API failed for {search_term}: {e}, falling back to Playwright")
            source_method = "playwright"
    else:
        logging.error("Twitter Bearer Token missing, falling back to Playwright")
        source_method = "playwright"

    if not mentions and source_method == "playwright":
        browser = None
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=False)
                context = await browser.new_context()
                page = await context.new_page()
                logging.info("Navigating to login page")
                await page.goto("https://x.com/login", timeout=60000)
                username = os.getenv("TWITTER_USERNAME")
                password = os.getenv("TWITTER_PASSWORD")
                if not username or not password:
                    logging.error("Twitter username or password missing in .env")
                    await browser.close()
                    return []

                logging.info(f"Attempting login with {username}")
                await page.fill("input[name='text']", username)
                await page.click("button:has-text('Next')")
                await page.wait_for_load_state("domcontentloaded", timeout=30000)
                current_url = await page.url()
                logging.info(f"Post-username URL: {current_url}")
                if "verify" in current_url or "challenge" in current_url:
                    logging.warning("Verification or CAPTCHA detected; manual intervention needed")
                    await asyncio.sleep(30)  # Manual solve time

                await page.fill("input[name='password']", password)
                await page.click("button:has-text('Log in')")
                await page.wait_for_load_state("domcontentloaded", timeout=60000)
                current_url = await page.url()
                logging.info(f"Post-login URL: {current_url}")
                if "login" in current_url:
                    logging.error(f"Login failed for {username}, still on login page")
                    await browser.close()
                    return []
                logging.info("Login successful, navigating to search")

                search_success = False
                for attempt in range(retries + 1):
                    try:
                        await page.goto(f"https://x.com/search?q={search_term}&f=live", timeout=60000)
                        await page.wait_for_load_state("domcontentloaded", timeout=30000)
                        await page.wait_for_selector("article[data-testid='tweet']", timeout=30000)
                        search_success = True
                        break
                    except Exception as e:
                        if attempt == retries:
                            logging.warning(f"All {retries + 1} search attempts failed: {e}")
                            break
                        logging.info(f"Search attempt {attempt + 1} failed, retrying...")
                        await asyncio.sleep(5)

                if search_success:
                    logging.info("Tweets found, evaluating")
                    mentions = await page.evaluate("""
                        Array.from(document.querySelectorAll("article[data-testid='tweet']"))
                            .slice(0, 5)
                            .map(tweet => ({
                                content: tweet.querySelector("div[data-testid='tweetText']")?.innerText || "No text",
                                url: tweet.querySelector("a[href*='/status/']")?.href || ""
                            }))
                            .filter(m => m.url && m.content);
                    """)
                    logging.info(f"Scraped {len(mentions)} mentions")
                else:
                    logging.warning("Search page didn’t load fully, attempting partial scrape")
                    mentions = await page.evaluate("""
                        Array.from(document.querySelectorAll("article[data-testid='tweet']"))
                            .slice(0, 5)
                            .map(tweet => ({
                                content: tweet.querySelector("div[data-testid='tweetText']")?.innerText || "No text",
                                url: tweet.querySelector("a[href*='/status/']")?.href || ""
                            }))
                            .filter(m => m.url && m.content);
                    """)
                    logging.info(f"Partial scrape yielded {len(mentions)} mentions")

                mentions = [{"platform": "twitter", "content": m["content"], "url": m["url"], "source_method": "playwright"} for m in mentions]
                if mentions:
                    logging.info(f"Twitter Playwright success for {search_term}")
                else:
                    logging.info(f"Playwright completed but found no mentions for {search_term}")

                await browser.close()
        except Exception as e:
            logging.error(f"Playwright failed for {search_term}: {e}")
            if browser:
                await browser.close()
            return []

    return mentions

if __name__ == "__main__":
    print(asyncio.run(scrape_twitter("Pedro Castillo")))