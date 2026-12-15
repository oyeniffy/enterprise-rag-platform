# Document ingestion

How a document becomes searchable, and what happens when something goes wrong.

## The flow

```
POST /v1/documents ──► validate ──► store the original (content-addressed) ──► queue a job
                                                                                    │
   worker:  parse ─► chunk ─► embed (batches of 64) ─► index ─► verify ─► publish ◄─┘
```

1. **Submit.** The caller needs the `knowledge_owner` role. Size, type and content are checked
   before anything is stored: executables, binary data and invalid UTF-8 are refused.
2. **Access control.** With no `acl`, only the uploader can see the document. An uploader can
   grant access only to themselves and to groups they belong to; anything wider is refused.
3. **Identity.** The same source, key, bytes, ACL and ingestion settings always produce the same
   version id, so re-uploading unchanged content is a no-op (`"unchanged": true`).
4. **Worker.** Parsing, chunking (target 700 tokens, hard maximum 900, overlap 80), embedding and
   indexing run in the background. The version only becomes searchable in the final, atomic
   **publish** step, after the worker has checked that the index holds every chunk and can
   retrieve one of them.
5. **Updates.** Publishing a new version marks the old one `superseded` and removes its chunks.
6. **Delete.** Access ends immediately (the document is tombstoned first); index entries are
   purged by a follow-up job. Raw uploaded bytes are kept until a retention job exists.

## Failure handling

| Situation | What happens |
|---|---|
| Throttling, timeouts, brief outages | Retried with exponential backoff and jitter (1 s up to 5 min), honouring a provider's Retry-After |
| Bad input (no text, unreadable, missing source) | Marked `failed` with a reason; not retried |
| Still failing after 8 attempts | Marked `failed` (`retries_exhausted:...`) and dead-lettered |
| Worker dies mid-way | The job's lease expires and it is delivered again; every step is idempotent |
| Delete while ingesting | The version is skipped and its chunks removed; nothing becomes visible |

A failed version is never searchable. Re-submitting the same document replays it.

## Trying it locally

```bash
export TOKEN=$(python scripts/dev_token.py --role knowledge_owner --group staff)

curl -s -X POST localhost:8000/v1/documents -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"source_id":"wiki","external_key":"guide.md","mime_type":"text/markdown",
       "content":"# Guide\n\nWorkload identity removes stored secrets.","acl":["g:staff"]}'
# -> {"document_id":"...","version_id":"...","state":"discovered","unchanged":false}

curl -s localhost:8000/v1/documents/<document_id>/versions/<version_id> \
  -H "Authorization: Bearer $TOKEN"                      # wait for "published"

curl -s -X POST localhost:8000/v1/search -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"query":"how are secrets removed?"}'

curl -s -X DELETE localhost:8000/v1/documents/<document_id> -H "Authorization: Bearer $TOKEN"
```

## Known limits in this version

- Only plain text and Markdown are parsed. PDF and Word parsers arrive later; the parser port
  is ready for them.
- The local profile keeps the index and metadata in memory, so a restart forgets documents.
  The persistent adapters arrive with the Azure profile.
- A replayed job recomputes chunks and embeddings instead of skipping unchanged ones. That
  optimisation needs a persistent chunk store.
- Search returns passages only. Answer generation with citations is the next slice.
