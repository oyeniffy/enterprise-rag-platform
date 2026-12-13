# ADR-003: Structure-aware chunking defaults

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Ingestion and quality maintainers

## Context

Chunk boundaries affect retrieval recall, answer context size, citations and embedding cost. A fixed character splitter loses section/table structure. Very large chunks dilute retrieval; tiny chunks lose context. All settings must be reproducible and evaluable.

## Options

1. Fixed character windows with overlap. Simple but insensitive to headings and tables.
2. Structure-aware token windows with semantic post-processing. More parser logic; preserves useful boundaries.
3. Model-produced semantic chunks. Additional model cost, variance and reproducibility burden.

## Decision

Use deterministic, structure-aware chunking. Default target is 700 tokens, hard maximum 900 and overlap 80 tokens. Keep a heading with its opening paragraph. Preserve a table as one chunk when it fits; otherwise split by row and repeat its header. Keep lists together when possible. Store page ranges, heading path, source offsets and parser warnings. Version tokenizer, parser, normalization and chunker configuration in the document-version fingerprint.

## Consequences

A chunker change creates a new document/index version and must trigger retrieval and grounding evaluation. Token limits use the configured model tokenizer; a conservative fallback applies when it is unavailable. Tables and scanned documents receive dedicated golden-set slices. Duplicate overlap is bounded and may be reduced by the context assembler. This design avoids an LLM call during chunking and produces deterministic local tests.

## Reconsider when

Measured retrieval or citation quality remains below threshold for a document class after parser fixes, and an alternative chunking strategy improves that slice without breaching latency, cost or reproducibility targets.
