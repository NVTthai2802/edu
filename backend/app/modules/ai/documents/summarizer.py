"""Vietnamese Extractive Summarizer migrated from Do-an-co-so summarizer.py."""
import re
import unicodedata


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text).strip()


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in parts if s.strip() and len(s.strip()) > 5]


def _word_frequencies(text: str) -> dict[str, int]:
    stop_words = {
        "và", "của", "là", "có", "được", "trong", "cho", "với", "này",
        "đã", "các", "một", "không", "những", "để", "từ", "theo",
        "về", "đến", "khi", "người", "trên", "ra", "còn", "hay",
        "hoặc", "nhưng", "nếu", "thì", "bị", "đó", "cũng", "rất",
        "hơn", "tại", "vào", "sau", "như", "do", "lại", "sẽ",
        "mà", "đang", "nên", "vì", "thế", "bởi", "qua",
        "the", "a", "an", "is", "are", "was", "were", "be",
        "in", "on", "at", "to", "for", "of", "and", "or", "but",
    }
    words = re.findall(r"\w+", text.lower())
    freq: dict[str, int] = {}
    for w in words:
        if w not in stop_words and len(w) > 1:
            freq[w] = freq.get(w, 0) + 1
    return freq


def summarize_text(
    text: str, ratio: float = 0.3, max_sentences: int = 5, min_sentences: int = 1
) -> dict:
    text = _normalize(text)
    if not text:
        return {"summary": "", "original_length": 0, "summary_length": 0, "sentence_count": 0}

    sentences = _split_sentences(text)
    if len(sentences) <= min_sentences:
        return {
            "summary": text,
            "original_length": len(text),
            "summary_length": len(text),
            "sentence_count": len(sentences),
        }

    word_freq = _word_frequencies(text)
    scored = []
    for idx, sent in enumerate(sentences):
        words = re.findall(r"\w+", sent.lower())
        score = sum(word_freq.get(w, 0) for w in words) / (len(words) ** 0.5) if words else 0
        scored.append((idx, sent, score))

    n = max(min_sentences, min(max_sentences, int(len(sentences) * ratio)))
    top = sorted(scored, key=lambda x: x[2], reverse=True)[:n]
    top_ordered = sorted(top, key=lambda x: x[0])
    summary = " ".join(s for _, s, _ in top_ordered)

    return {
        "summary": summary,
        "original_length": len(text),
        "summary_length": len(summary),
        "sentence_count": len(top_ordered),
    }
