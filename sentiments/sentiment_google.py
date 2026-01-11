import logging
from google.cloud import language_v1
import os

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

credential_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
if not credential_path or not os.path.exists(credential_path):
    raise EnvironmentError("Google Cloud credentials not found. Please set GOOGLE_APPLICATION_CREDENTIALS environment variable.")
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credential_path
client = language_v1.LanguageServiceClient()

def analyze_sentiment(text):
    logging.info(f"Starting Google sentiment analysis for text: '{text[:50]}...' (length: {len(text)})")
    try:
        document = language_v1.Document(content=text, type_=language_v1.Document.Type.PLAIN_TEXT)
        response = client.analyze_sentiment(request={"document": document})
        sentiment = response.document_sentiment
        score = sentiment.score
        logging.debug(f"Google raw score: {score}")
        if score > 0.25:
            label = "positive"
        elif score < -0.25:
            label = "negative"
        else:
            label = "neutral"
        logging.info(f"Google Sentiment for '{text[:50]}...': {label} (score: {score:.3f})")
        return {"sentiment": label, "score": score}
    except Exception as e:
        logging.error(f"Error in Google sentiment analysis: {e}", exc_info=True)
        return {"sentiment": "unknown", "score": 0.0}