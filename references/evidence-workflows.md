# Evidence, Comparison, and Verification Workflows

Follows the `reverse-engineer-anything` (`morluto/rea`) evidence-first contract.

## Evidence record schema (`evidence_format: 2`)

Every producer command (`probe`, `audit`, `grade`, `compare`) emits a JSON object with:

- `evidence_format`: `2`
- `evidence_id`: `"ev_" + sha256(canonical_json(payload_without_evidence_id))[:16]`
- `operation`: `"probe" | "audit" | "grade" | "compare"`
- `authority`: `"static-container-vui" | "static-pixel-and-vui" | "synthetic-grade" | "evidence-comparison"`
- `owner_sha256`: SHA-256 of `scripts/chroma.py` at execution time (used by `build-ledger` for stale-digest rejection)
- `artifact`: `{ path, artifact_sha256, byte_length, container_magic, leading_bytes_hex }`
- `detail`: `"summary" | "complete"`
- `normalized_result`: operation metrics, predicates, verdict, refusal codes
- `epistemic`: `{ observed: [...], derived: [...], inferred: [...], unknown: [...] }`
- `limitations`: list of explicit measurement/scope bounds
- `unknowns`: list of residual unknowns carried forward to downstream consumers

## Summary-first retention

- Use `--detail summary --evidence-output /path/to/ev.json` to keep stdout compact while writing the **complete** authenticated Evidence record to disk.
- The saved file's `evidence_id` commits to the full `complete` payload so `compare` and `build-ledger` authenticate the full file without re-running `ffmpeg`.

## Differential comparison (`compare`)

```bash
python3 scripts/chroma.py compare baseline_ev.json candidate_ev.json
```

`compare`:
1. Recomputes and verifies `evidence_id` on both inputs; rejects any tampered JSON with `code: "integrity_mismatch"`.
2. Preserves both `artifact_sha256` and `evidence_id` links (`source_evidence_ids`).
3. Reports exact metric deltas (`hi_sat_pct`, `mean_Y`, `p95_Y`, `lm_span_p5_p95`, `mean_frame_diff`) and predicate transitions (`gained`, `lost`) without inferring live playback equivalence (`E1`).

## Structured error contract (`E4`)

All errors and refusals serialize to:

```json
{
  "code": "invalid_input | unsupported_target | integrity_mismatch | execution_failure | audit_refused",
  "category": "invalid_input | unsupported_target | integrity_mismatch | execution_failure | policy_refusal",
  "message": "...",
  "retryable": false,
  "retry_class": "never | change_first | same_call",
  "remediation": { "action": "..." },
  "details": {}
}
```
