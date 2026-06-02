"""
Rule_Endogeny · Dual-Track Memory Store

Working Buffer (WB): bounded capacity, fast-access, most recent N entries.
Long-term Store (LTS): vector-indexed, supports similarity retrieval.

Lightweight implementation (Python dict + text similarity).
Upgradable to FAISS / Chroma vector database.
"""

import time
import re
from typing import Any, Dict, List, Optional, Tuple, Set


def _tokenize(text: str) -> List[str]:
    """Simple tokenization: character n-grams"""
    if not text:
        return []
    chars = list(text)
    tokens = chars + ["".join(chars[i:i + 2]) for i in range(len(chars) - 1)]
    return [t.lower() for t in tokens if t.strip()]


def _jaccard(a: List[str], b: List[str]) -> float:
    """Jaccard similarity"""
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


class MemoryStore:
    """Dual-track memory: working buffer + long-term store"""

    def __init__(self, wb_capacity: int = 50):
        self.wb: List[dict] = []               # [{content, ts, tags, weight}]
        self.lts: List[dict] = []              # [{content, ts, tags, tokens, access_count}]
        self.wb_capacity = wb_capacity
        self.lts_capacity = 500                # cap long-term store
        self._lts_token_index: Dict[str, Set[int]] = {}  # token -> {entry_indices}

    # ── Working Buffer operations ────────────────────

    def wb_push(self, content: Any, tags: Optional[List[str]] = None) -> None:
        """Push entry into working buffer"""
        entry = {
            "content": content,
            "ts": time.time(),
            "tags": tags or [],
            "weight": 1.0,
        }
        self.wb.append(entry)
        if len(self.wb) > self.wb_capacity:
            oldest = self.wb.pop(0)
            self._promote_to_lts(oldest)

    def wb_recall(self, n: int = 10) -> List[dict]:
        """Recall most recent entries"""
        return list(reversed(self.wb[-n:]))

    def wb_search(self, keyword: str) -> List[dict]:
        """Keyword search in working buffer"""
        results = []
        for entry in reversed(self.wb):
            text = str(entry["content"])
            if keyword.lower() in text.lower():
                results.append(entry)
        return results

    def wb_clear(self) -> None:
        """Clear working buffer"""
        self.wb.clear()

    # ── Long-Term Store operations ───────────────────

    def _promote_to_lts(self, entry: dict) -> None:
        content_text = str(entry["content"])
        tokens = _tokenize(content_text)
        lts_entry = {
            "content": entry["content"],
            "ts": entry["ts"],
            "tags": entry["tags"],
            "tokens": tokens,
            "access_count": 0,
            "last_access": 0,
        }
        lts_idx = len(self.lts)
        self.lts.append(lts_entry)
        for token in set(tokens):
            self._lts_token_index.setdefault(token, set()).add(lts_idx)
        # Cap enforcement: evict oldest
        if len(self.lts) > self.lts_capacity:
            self._evict_lts_oldest()

    def lts_store(self, content: Any, tags: Optional[List[str]] = None) -> None:
        """Store directly to long-term"""
        self._promote_to_lts({"content": content, "ts": time.time(), "tags": tags or []})

    def lts_search(self, query: str, top_k: int = 10, min_score: float = 0.0) -> List[dict]:
        """Semantic search in long-term store using inverted index."""
        query_tokens = _tokenize(query)
        if not query_tokens or not self.lts:
            return []

        # Use inverted index for O(k) candidate retrieval
        candidate_indices: Set[int] = set()
        for token in set(query_tokens):
            candidate_indices.update(self._lts_token_index.get(token, set()))

        if not candidate_indices:
            return []

        scored = []
        for i in candidate_indices:
            if i >= len(self.lts):
                continue
            entry = self.lts[i]
            score = _jaccard(query_tokens, entry["tokens"])
            tag_match = sum(1 for t in entry.get("tags", []) if t.lower() in query.lower())
            score += tag_match * 0.15
            if score >= min_score:
                scored.append((score, i, entry))

        scored.sort(key=lambda x: x[0], reverse=True)
        result = []
        for score, idx, entry in scored[:top_k]:
            self.lts[idx]["access_count"] += 1
            self.lts[idx]["last_access"] = time.time()
            result.append({"score": round(score, 3), **entry})
        return result

    def _evict_lts_oldest(self) -> None:
        """Evict the oldest single entry, maintaining the index."""
        if not self.lts:
            return
        # Simple: evict oldest by timestamp
        oldest_idx = min(range(len(self.lts)), key=lambda i: self.lts[i]["ts"])
        evicted = self.lts.pop(oldest_idx)
        # Remove tokens from index
        for token in set(evicted["tokens"]):
            if token in self._lts_token_index:
                self._lts_token_index[token].discard(oldest_idx)
                if not self._lts_token_index[token]:
                    del self._lts_token_index[token]
        # Shift indices for remaining entries in the index
        for token_set in self._lts_token_index.values():
            to_update = {i for i in token_set if i > oldest_idx}
            token_set.difference_update(to_update)
            token_set.update(i - 1 for i in to_update)

    def lts_prune(self, threshold: int = 0, max_age_hours: float = 72) -> int:
        """Remove stale low-access entries"""
        now = time.time()
        removed = 0
        keep = []
        for entry in self.lts:
            age_hours = (now - entry["ts"]) / 3600
            if entry["access_count"] <= threshold and age_hours > max_age_hours:
                removed += 1
            else:
                keep.append(entry)
        self.lts = keep
        return removed

    def stats(self) -> dict:
        return {
            "wb_size": len(self.wb),
            "wb_capacity": self.wb_capacity,
            "lts_size": len(self.lts),
            "total_tokens": sum(len(e["tokens"]) for e in self.lts),
        }
