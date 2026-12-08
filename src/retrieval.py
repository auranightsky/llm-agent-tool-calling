"""Chunking and keyword (BM25) search over official documents.

Design follows the "hierarchical retrieval interface" idea of A-RAG (Du et al., 2026):
the LLM gets a cheap keyword_search tool that returns short snippets, and a
read_chunk tool that returns the full text of one chunk. The model decides what to
search for and what to read.

Korean has no spaces inside compound words (e.g. 정보융합공학과), so besides whole
words we index Hangul character bigrams. Course codes such as AI7500822 are kept as
single tokens so exact-code queries match strongly.
"""

import math
import re
from collections import Counter, defaultdict

TOKEN_RE = re.compile(r"[A-Za-z]+[0-9]+[A-Za-z]*|[0-9]+[A-Za-z]+|[A-Za-z]+|[0-9]+|[가-힣]+")


def tokenize(text):
    tokens = []
    for match in TOKEN_RE.findall(text.lower()):
        tokens.append(match)
        if "가" <= match[0] <= "힣" and len(match) > 2:
            tokens.extend(match[i:i + 2] for i in range(len(match) - 1))
    return tokens


def chunk_pages(pages, source_id, source_title, url, max_chars=900, overlap=150):
    """Split each page into chunks of at most `max_chars`, never crossing pages.

    Splits on line boundaries so table rows (course code, name, credits) stay intact.
    Each chunk keeps its source and page number, which the agent cites.
    """
    chunks = []
    for page_no, page_text in enumerate(pages, start=1):
        lines = [ln.strip() for ln in page_text.splitlines() if ln.strip()]
        current = ""
        part = 0
        for line in lines:
            if current and len(current) + len(line) + 1 > max_chars:
                chunks.append(_make_chunk(source_id, source_title, url, page_no, part, current))
                part += 1
                current = current[-overlap:] if overlap else ""
            current = f"{current}\n{line}" if current else line
        if current:
            chunks.append(_make_chunk(source_id, source_title, url, page_no, part, current))
    return chunks


def _make_chunk(source_id, source_title, url, page, part, text):
    return {
        "chunk_id": f"{source_id}-p{page}-{part}",
        "source_id": source_id,
        "source_title": source_title,
        "url": url,
        "page": page,
        "text": text.strip(),
    }


class KeywordIndex:
    """Plain BM25 (k1=1.5, b=0.75) with no external dependencies."""

    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks = chunks
        self.by_id = {c["chunk_id"]: c for c in chunks}
        self.k1, self.b = k1, b
        self.doc_tokens = [Counter(tokenize(c["text"])) for c in chunks]
        self.doc_len = [sum(t.values()) for t in self.doc_tokens]
        self.avg_len = (sum(self.doc_len) / len(self.doc_len)) if chunks else 1.0
        df = defaultdict(int)
        for counts in self.doc_tokens:
            for tok in counts:
                df[tok] += 1
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def search(self, query, top_k=5, source_id=None):
        q_tokens = set(tokenize(query))
        scored = []
        for i, counts in enumerate(self.doc_tokens):
            chunk = self.chunks[i]
            if source_id and chunk["source_id"] != source_id:
                continue
            score = 0.0
            for tok in q_tokens:
                tf = counts.get(tok, 0)
                if not tf:
                    continue
                denom = tf + self.k1 * (1 - self.b + self.b * self.doc_len[i] / self.avg_len)
                score += self.idf.get(tok, 0.0) * tf * (self.k1 + 1) / denom
            if score > 0:
                scored.append((score, chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {
                "chunk_id": c["chunk_id"],
                "source": c["source_title"],
                "page": c["page"],
                "score": round(s, 2),
                "snippet": c["text"][:250].replace("\n", " "),
            }
            for s, c in scored[:top_k]
        ]

    def read_chunk(self, chunk_id):
        chunk = self.by_id.get(chunk_id)
        if not chunk:
            return {"error": f"chunk_id '{chunk_id}' not found"}
        return {
            "chunk_id": chunk["chunk_id"],
            "source": chunk["source_title"],
            "url": chunk["url"],
            "page": chunk["page"],
            "text": chunk["text"],
        }


def build_index(documents, max_chars=900, overlap=150):
    chunks = []
    for doc in documents:
        chunks.extend(chunk_pages(doc["pages"], doc["id"], doc["title"], doc["url"], max_chars, overlap))
    return KeywordIndex(chunks)
