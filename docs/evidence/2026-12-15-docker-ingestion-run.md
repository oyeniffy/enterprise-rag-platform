# Evidence: ingestion run in a real container (15 December 2026)

**Code:** the branch merged as pull request #26 (commit `6e6c7ad`).
**Environment:** Windows, Docker Desktop (engine 28.0.4), image built from this repository's
Dockerfile, running read-only as a non-root user, bound to `127.0.0.1`.
**Run by:** the maintainer, by hand, with `curl`.

## 1. Upload a Markdown document as a knowledge owner

```
POST /v1/documents            -> HTTP/1.1 202 Accepted
{"document_id":"976221f3e409bf0c2349e7b03dc4e22d",
 "version_id":"a5d2a9c3aec96edf100d1efa4b27b9ee",
 "state":"discovered","unchanged":false}
```

The response also carried the request id and the security headers:
`x-request-id`, `x-content-type-options: nosniff`, `cache-control: no-store`,
`referrer-policy: no-referrer`.

## 2. The background worker published it

```
GET /v1/documents/976221f3.../versions/a5d2a9c3...
{"version_id":"a5d2a9c3aec96edf100d1efa4b27b9ee","state":"published","failure_reason":null}
```

## 3. Search found it for a member of the allowed group

```
POST /v1/search {"query":"how are secrets removed?"}
{"results":[{"document_id":"976221f3e409bf0c2349e7b03dc4e22d",
  "text":"Guide\n\nAzure Kubernetes Service runs the platform.\n\nSecurity\n\nWorkload identity removes stored secrets.",
  "source_location":"Guide [0-108]", ...}]}
```

## 4. Access control held

```
POST /v1/search as a user in another group   -> {"results":[]}
POST /v1/documents without the owner role     -> 403
```

## 5. Deletion took effect immediately

```
DELETE /v1/documents/976221f3...              -> {"document_id":"976221f3...","status":"deleted"}
POST /v1/search (same query, same user)       -> {"results":[]}
```

## Not shown by this run

Answer generation, evaluation scores and the Azure deployment did not exist yet. See
[verify.md](../verify.md) for what is real today and what is a stand-in.
