from sqlalchemy import DateTime

TIMESTAMPTZ = DateTime(timezone=True)


SENTIMENT_LABELS = ("positive", "neutral", "negative", "frustrated", "unknown")
