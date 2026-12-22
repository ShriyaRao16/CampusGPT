"""Smart matching between lost and found reports.

Every lost/found pair gets a score out of 100:
    category      30 points  (same category)
    description   40 points  (shared keywords in name + description)
    location      20 points  (shared words in the location)
    date          10 points  (found within 14 days after it was lost)
Pairs scoring at least MATCH_THRESHOLD are shown as "possible matches".
"""
import re

from ..models import LostFoundItem

W_CATEGORY = 30
W_TEXT = 40
W_LOCATION = 20
W_DATE = 10
DATE_WINDOW_DAYS = 14
MATCH_THRESHOLD = 40
MAX_MATCHES = 5

# Common words that say nothing about an item, so they are ignored when comparing.
STOPWORDS = {
    "the", "and", "for", "with", "was", "were", "has", "have", "had", "this", "that", "from",
    "near", "lost", "found", "left", "item", "its", "are", "not", "but", "you", "your", "our",
    "someone", "please", "inside", "around", "very", "also", "any", "can", "will", "got", "get",
    "into", "there", "been", "behind", "next", "back", "kind", "type",
}


def tokens(text):
    """Turn text into a set of useful lowercase keywords."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def overlap(a, b):
    """Share of the smaller keyword set that also appears in the other (0.0 to 1.0).

    The smaller set is used so a short report ("black wallet") still matches
    a longer one ("black leather wallet with a metro card").
    """
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def score_pair(lost, found):
    """Return (score, reasons) for one lost report and one found report."""
    score = 0
    reasons = []

    if lost.category == found.category:
        score += W_CATEGORY
        reasons.append("Same category")

    text_sim = overlap(tokens(lost.item_name + " " + lost.description),
                       tokens(found.item_name + " " + found.description))
    score += round(W_TEXT * text_sim)
    if text_sim >= 0.3:
        reasons.append("Similar description")

    loc_sim = overlap(tokens(lost.location), tokens(found.location))
    score += round(W_LOCATION * loc_sim)
    if loc_sim >= 0.5:
        reasons.append("Similar location")

    days_apart = (found.event_date - lost.event_date).days
    if 0 <= days_apart <= DATE_WINDOW_DAYS:
        score += W_DATE
        reasons.append("Dates are close")

    return score, reasons


def find_matches(item):
    """Best matching open reports of the opposite type for the given report."""
    opposite = "found" if item.report_type == "lost" else "lost"
    candidates = LostFoundItem.query.filter_by(report_type=opposite, status="open").all()

    results = []
    for other in candidates:
        lost, found = (item, other) if item.report_type == "lost" else (other, item)
        score, reasons = score_pair(lost, found)
        if score >= MATCH_THRESHOLD:
            results.append({"item": other, "score": score, "reasons": reasons})

    results.sort(key=lambda r: r["score"], reverse=True)
    return results[:MAX_MATCHES]