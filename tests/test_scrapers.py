import pytest
import asyncio
from scrapers.twitter import scrape_twitter
from scrapers.news import scrape_news
from scrapers.web import scrape_web

@pytest.mark.asyncio
async def test_scrape_twitter():
    mentions = await scrape_twitter("Guido Bellido")
    assert isinstance(mentions, list)
    if mentions:
        assert "platform" in mentions[0]
        assert mentions[0]["platform"] == "twitter"

def test_scrape_news():
    mentions = scrape_news("Guido Bellido")
    assert isinstance(mentions, list)
    if mentions:
        assert "platform" in mentions[0]
        assert mentions[0]["platform"] == "news"

def test_scrape_web():
    mentions = scrape_web("Guido Bellido")
    assert isinstance(mentions, list)
    if mentions:
        assert "platform" in mentions[0]
        assert mentions[0]["platform"] == "web"

if __name__ == "__main__":
    pytest.main(["-v"])