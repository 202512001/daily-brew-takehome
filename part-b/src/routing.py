"""Low-risk intent rules for the fixed order-status handoff."""

import re

from src.retrieval import tokenize


ANGRY_TERMS = {
    "angry", "furious", "terrible", "ridiculous", "unacceptable", "disgusted",
    "cheated", "scam", "refund", "complaint", "worst", "परेशान", "गुस्सा",
}


def is_angry(query):
    lowered = query.lower()
    return any(term in lowered for term in ANGRY_TERMS)


def is_order_status(query):
    lowered = query.lower()
    words = set(tokenize(query))
    informational = (
        "how long", "when should", "how many days", "ship in", "delivery take",
        "kitne din",
    )
    if any(phrase in lowered for phrase in informational):
        return False

    personal_phrases = (
        "my order", "mera order", "hasn't arrived", "hasnt arrived",
        "has not arrived", "where is my order", "order status", "track",
        "order nahi aaya", "order kab", "parcel nahi aaya", "delivery nahi aayi",
    )
    if any(phrase in lowered for phrase in personal_phrases):
        return True

    personal_order = "order" in words and bool(words & {
        "where", "arrived", "arrive", "arriving", "arrival", "coming", "late",
        "missing", "delivered", "shipped", "hasnt", "not",
    })
    return personal_order or bool(words & {"track", "tracking"})


def should_bypass_order(query):
    return is_order_status(query) and not is_angry(query)


def fixed_hinglish_order_handoff():
    return "Maaf kijiye, main yahan aapke order ki details nahi dekh sakta. Kripya apna order number share karein; main ise support team ko bhej dunga."


def is_roman_hinglish_order(query):
    lowered = query.lower()
    return any(phrase in lowered for phrase in (
        "mera order", "order nahi aaya", "parcel nahi aaya", "status kaise pata",
        "order kaha", "order kab",
    ))


def fixed_order_handoff():
    return "I’m sorry, I can’t view individual order records here. Please share your order number and I’ll hand this over to our support team."
