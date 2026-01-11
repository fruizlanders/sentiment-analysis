# sentiment.py
import logging
from transformers import pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

emotion_analyzer = pipeline(
    "text-classification",
    model="j-hartmann/emotion-english-distilroberta-base",
    framework="pt",
    truncation=True,
    max_length=128,
    return_all_scores=True  # Get scores for all emotions
)

def analyze_sentiment(text):
    logging.info(f"Starting sentiment analysis for text: '{text[:50]}...' (length: {len(text)})")
    try:
        results = emotion_analyzer(text)[0]
        logging.debug(f"Raw model output: {results}")

        # Map emotions to sentiment and find dominant emotion
        emotion_scores = {result["label"]: result["score"] for result in results}
        dominant_emotion = max(emotion_scores, key=emotion_scores.get)
        dominant_score = emotion_scores[dominant_emotion]

        # Simple sentiment mapping based on emotion
        positive_emotions = ["joy", "surprise"]
        negative_emotions = ["anger", "disgust", "fear", "sadness"]
        sentiment = (
            "positive" if dominant_emotion in positive_emotions else
            "negative" if dominant_emotion in negative_emotions else
            "neutral"
        )

        logging.info(f"Sentiment for '{text[:50]}...': {sentiment} (emotion: {dominant_emotion}, score: {dominant_score:.3f})")
        return {
            "sentiment": sentiment,
            "emotion": dominant_emotion,
            "score": dominant_score,
            "all_emotions": emotion_scores  # Include full breakdown
        }
    except Exception as e:
        logging.error(f"Error in sentiment analysis: {e}", exc_info=True)
        return {
            "sentiment": "unknown",
            "emotion": "unknown",
            "score": 0.0,
            "all_emotions": {}
        }