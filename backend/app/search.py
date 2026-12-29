import math
import re
from collections import Counter


TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def bm25_search(source_text: dict[str, str], query: str, limit: int = 8) -> list[dict]:
    terms = [x.lower() for x in TOKEN_RE.findall(query)]
    if not terms:
        return []
    documents = []
    for path, text in source_text.items():
        lines = text.splitlines()
        tokens = [x.lower() for x in TOKEN_RE.findall(text)]
        documents.append((path, text, lines, tokens))
    avg_len = sum(len(d[3]) for d in documents) / max(len(documents), 1)
    doc_freq = Counter(term for _, _, _, tokens in documents for term in set(tokens))
    scored = []
    for path, text, lines, tokens in documents:
        counts = Counter(tokens)
        score = 0.0
        for term in terms:
            if not counts[term]:
                continue
            idf = math.log(1 + (len(documents) - doc_freq[term] + .5) / (doc_freq[term] + .5))
            score += idf * (counts[term] * 2.2) / (counts[term] + 1.2 * (0.75 + 0.25 * len(tokens) / max(avg_len, 1)))
        if score:
            matching = [i for i, line in enumerate(lines, 1) if any(term in line.lower() for term in terms)]
            scored.append({"path": path, "score": round(score, 4), "lines": matching[:20], "text": text[:12000]})
    return sorted(scored, key=lambda x: x["score"], reverse=True)[:limit]

