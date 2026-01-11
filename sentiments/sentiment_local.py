import logging
from transformers import pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

sentiment_analyzer = pipeline(
    "sentiment-analysis",
    model="cardiffnlp/twitter-roberta-base-sentiment",
    framework="pt",
    truncation=True,
    max_length=128
)

def analyze_sentiment(text):
    logging.info(f"Starting local sentiment analysis for text: '{text[:50]}...' (length: {len(text)})")
    try:
        result = sentiment_analyzer(text)[0]
        logging.debug(f"Raw model output: label={result['label']}, score={result['score']}")
        label_map = {
            "LABEL_0": "negative",
            "LABEL_1": "neutral",
            "LABEL_2": "positive"
        }
        sentiment = label_map.get(result["label"], "unknown")
        logging.info(f"Local Sentiment for '{text[:50]}...': {sentiment} (score: {result['score']:.3f}, raw_label: {result['label']})")
        return {"sentiment": sentiment, "score": result["score"]}
    except Exception as e:
        logging.error(f"Error in local sentiment analysis: {e}", exc_info=True)
        return {"sentiment": "unknown", "score": 0.0}