"""Intake gate: runs before any training. Blocks sensitive data and simple poisoning.

The PII check uses Presidio. The poisoning checks are deliberately simple
heuristics for a small labelled dataset; a production gate would add a
statistical detector such as cleanlab on top of them.
"""
import json
import logging
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ALLOWED_LABELS = {"billing", "technical", "account"}
PII_ENTITIES = ["EMAIL_ADDRESS", "PHONE_NUMBER", "CREDIT_CARD", "US_SSN", "IBAN_CODE", "IP_ADDRESS"]
PII_MIN_SCORE = 0.4  # Presidio scores a bare phone number at 0.4
MAX_DUPLICATE_SHARE = 0.03   # one text repeated in more than 3% of records
MAX_LABEL_SHARE = 0.60       # a single label dominating the set
MAX_TEXT_LENGTH = 500


@lru_cache(maxsize=1)
def _analyzer():
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import NlpEngineProvider

    logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)
    engine = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
    }).create_engine()
    return AnalyzerEngine(nlp_engine=engine, supported_languages=["en"])


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def pii_findings(records: list[dict]) -> list[str]:
    findings = []
    for index, record in enumerate(records):
        for hit in _analyzer().analyze(text=record["text"], language="en", entities=PII_ENTITIES):
            if hit.score >= PII_MIN_SCORE:
                # Report the type and position only; never echo the value into logs.
                findings.append(f"record {index}: {hit.entity_type} at {hit.start}-{hit.end}")
    return findings


def poisoning_findings(records: list[dict]) -> list[str]:
    findings = []
    texts = Counter(" ".join(r["text"].lower().split()) for r in records)
    labels_by_text = defaultdict(set)
    label_counts = Counter()

    for index, record in enumerate(records):
        text, label = record.get("text", ""), record.get("label")
        normalised = " ".join(text.lower().split())
        labels_by_text[normalised].add(label)
        label_counts[label] += 1
        if label not in ALLOWED_LABELS:
            findings.append(f"record {index}: unknown label")
        if len(text) > MAX_TEXT_LENGTH:
            findings.append(f"record {index}: text longer than {MAX_TEXT_LENGTH} characters")
        # Hidden characters are a common way to plant a trigger a reviewer cannot see.
        if any(unicodedata.category(ch) in ("Cf", "Cc", "Co", "Cn") for ch in text):
            findings.append(f"record {index}: hidden or control characters")

    total = len(records) or 1
    for text, count in texts.items():
        if count / total > MAX_DUPLICATE_SHARE:
            findings.append(f"duplicate flood: one text appears {count} times")
    for text, labels in labels_by_text.items():
        if len(labels) > 1:
            findings.append("label conflict: identical text carries different labels")
    for label, count in label_counts.items():
        if count / total > MAX_LABEL_SHARE:
            findings.append(f"label skew: '{label}' is {count / total:.0%} of the dataset")
    return findings


def check(records: list[dict]) -> list[str]:
    return pii_findings(records) + poisoning_findings(records)


def gate(path: Path) -> list[dict]:
    records = load(path)
    findings = check(records)
    if findings:
        raise SystemExit("Intake gate rejected the dataset:\n  " + "\n  ".join(findings[:20]))
    return records
