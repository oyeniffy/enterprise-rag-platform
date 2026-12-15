"""Conservative token estimate used when no model tokenizer is available.

Counting words and punctuation marks separately over-counts compared with typical subword
tokenizers, so chunks sized with it stay under real model limits. Its version is part of the
ingestion fingerprint.
"""

from __future__ import annotations

import re

APPROX_TOKENIZER_VERSION = "approx-v1"
_TOKEN = re.compile(r"\w+|[^\w\s]")


def count_tokens(text: str) -> int:
    return len(_TOKEN.findall(text))
