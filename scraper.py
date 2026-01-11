from playwright.async_api import async_playwright
import asyncio
import requests
from bs4 import BeautifulSoup
import os
from dotenv import load_dotenv

load_dotenv()

async def scrape_twitter(official):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        username = os.getenv("TWITTER_USERNAME")
        password = os.getenv("TWITTER_PASSWORD")

        if not username or not password:
            print("❌ Twitter credentials missing in .env file")
            return []

        # Login
        print(f"🔑 Logging in to Twitter for {official}...")
       await page.wait_for_selector("input[name='text']", timeout=10000)
       await page.fill("input[name='text']", username)
       await page.click("button:has-text('Next')")

       await page.wait_for_selector("input[name='password']", timeout=10000)
       await page.fill("input[name='password']", password)
       await page.click("button:has-text('Log in')")
       await page.wait_for_load_state("networkidle", timeout=60000)
        print("✅ Login complete")

        # Search
        await page.goto(f"https://x.com/search?q={official}&f=live", timeout=60000)
        await page.wait_for_selector("article[data-testid='tweet']", timeout=30000)
        print("📄 Search page loaded")

        # Scrape tweets
        mentions = await page.evaluate("""
            Array.from(document.querySelectorAll("article[data-testid='tweet']"))
                .slice(0, 5)
                .map(tweet => ({
                    content: tweet.querySelector("div[data-testid='tweetText']")?.innerText || "No text",
                    url: tweet.querySelector("a[href*='/status/']")?.href || ""
                }))
                .filter(m => m.url && m.content);
        """)

        await browser.close()
        return [{"platform": "twitter", **m} for m in mentions]

def scrape_news(official):
    url = f"https://elcomercio.pe/buscar/{official.replace(' ', '+')}/"
    response = requests.get(url)
    soup = BeautifulSoup(response.text, "html.parser")

    articles = soup.select(".fs-bl__item")[:5]
    mentions = []

    for article in articles:
        title_elem = article.select_one(".fs-bl__t")
        link_elem = article.select_one("a")
        if title_elem and link_elem:
            mentions.append({
                "platform": "news",
                "content": title_elem.text.strip(),
                "url": "https://elcomercio.pe" + link_elem["href"]
            })
    return mentions

def scrape_web(official):
    url = f"https://news.google.com/search?q={official}+site:*.pe+-inurl:(login)"
    headers = {"User-Agent": "Mozilla/5.0"}
    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.text, "html.parser")

    articles = soup.select("article")[:5]
    mentions = []

    for article in articles:
        title_elem = article.select_one("h3")
        link_elem = article.select_one("a")
        if title_elem and link_elem:
            mentions.append({
                "platform": "web",
                "content": title_elem.text.strip(),
                "url": link_elem["href"].replace("./articles/", "https://news.google.com/articles/")
            })
    return mentions

if __name__ == "__main__":
    print(asyncio.run(scrape_twitter("Guido Bellido")))
    print(scrape_news("Guido Bellido"))
    print(scrape_web("Guido Bellido"))
