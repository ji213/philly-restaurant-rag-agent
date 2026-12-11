"""
aggregation.py
Collapses review-level Pinecone matches into restaurant-level results.

Pinecone stores one vector per review, so a raw top-k query can return several
reviews of the same restaurant. These helpers group matches by business and rank
each restaurant by its single best-matching review.
"""

import logging
from typing import Any, Dict, List

from models.schemas import RestaurantCard

logger = logging.getLogger(__name__)

# How many raw review matches to request per restaurant we want to return.
# Popular restaurants have many reviews, so over-fetching leaves room for
# distinct restaurants after grouping.
FETCH_MULTIPLIER = 6

# Upper bound on raw matches requested from Pinecone in one query.
MAX_FETCH = 120

# Review snippets kept per restaurant (sent to the LLM and the UI).
MAX_REVIEWS_PER_RESTAURANT = 3


def fetch_size_for(top_k: int) -> int:
    """Number of raw review matches to request so that top_k restaurants survive grouping."""
    return min(max(top_k, 1) * FETCH_MULTIPLIER, MAX_FETCH)


def _get(obj: Any, key: str, default: Any = None) -> Any:
    """Read a field from a dict or from a Pinecone response object."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    getter = getattr(obj, "get", None)
    if callable(getter):
        return getter(key, default)
    return getattr(obj, key, default)


def _group_key(meta: Dict[str, Any], fallback: str) -> str:
    """Business id, or name + address for records ingested without one."""
    bid = meta.get("business_id")
    if bid:
        return str(bid)
    name = meta.get("restaurant_name")
    address = meta.get("full_address")
    if name or address:
        return f"{name}|{address}"
    return fallback


def aggregate_matches_by_restaurant(
    matches: List[Any],
    top_k: int,
    max_reviews: int = MAX_REVIEWS_PER_RESTAURANT,
    min_score: float = 0.0,
) -> List[RestaurantCard]:
    """
    Groups review matches by restaurant and returns up to top_k RestaurantCards.

    Ranking: each restaurant scores as its best-matching review, so a single
    highly relevant review is enough to rank a place highly and review volume
    alone cannot push a restaurant up. Ties keep Pinecone's original order.

    Filtering: restaurants whose best score is below min_score are dropped before
    the top_k cut, so a weak match is never recommended just to fill a slot. If none
    pass, the result is an empty list. min_score=0.0 keeps everything.
    """
    groups: Dict[str, Dict[str, Any]] = {}

    for position, match in enumerate(matches):
        meta = _get(match, "metadata") or {}
        score = float(_get(match, "score", 0.0) or 0.0)
        key = _group_key(meta, fallback=str(_get(match, "id") or f"match-{position}"))

        group = groups.get(key)
        if group is None:
            group = groups[key] = {
                "meta": meta,
                "best_score": score,
                "first_position": position,
                "reviews": [],  # (score, text)
                "count": 0,
            }
        elif score > group["best_score"]:
            group["best_score"] = score
            group["meta"] = meta

        group["count"] += 1
        text = (meta.get("review_text") or "").strip()
        if text:
            group["reviews"].append((score, text))

    ranked = sorted(groups.items(), key=lambda kv: (-kv[1]["best_score"], kv[1]["first_position"]))

    # Drop restaurants that don't match well enough, before taking the top_k
    passing = [(key, group) for key, group in ranked if group["best_score"] >= min_score]

    if ranked:
        logger.info(
            "Score filter: %d of %d restaurants passed min score %.3f (top score %.3f)",
            len(passing), len(ranked), min_score, ranked[0][1]["best_score"],
        )

    cards: List[RestaurantCard] = []
    for key, group in passing[: max(top_k, 0)]:
        meta = group["meta"]
        best_reviews = sorted(group["reviews"], key=lambda r: -r[0])[:max_reviews]
        cards.append(
            RestaurantCard(
                business_id=key,
                restaurant_name=meta.get("restaurant_name") or "Unknown",
                full_address=meta.get("full_address") or "",
                postal_code=meta.get("postal_code") or "",
                stars_business=float(meta.get("stars_business") or 0.0),
                categories=list(meta.get("categories") or []),
                features=list(meta.get("features") or []),
                reviews=[text for _, text in best_reviews],
                score=group["best_score"],
                matched_review_count=group["count"],
            )
        )

    return cards
