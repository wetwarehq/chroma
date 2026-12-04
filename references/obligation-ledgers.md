# Reconstruction Obligation Ledgers

Adapted directly from `morluto/rea`'s `build_reconstruction_obligation_ledger` contract (`docs/reference/reconstruction-obligation-ledgers.md`).

## Conservative closure rules (`E2`, `E3`)

`python3 scripts/chroma.py build-ledger <bundle.json>` consumes an Evidence bundle:

```json
{
  "evidence_format": 2,
  "records": [ ...authenticated Evidence records... ],
  "cases": [
    { "obligation_id": "...", "case_kind": "positive | negative | malformed", "evidence_id": "ev_...", "passed": true }
  ]
}
```

An obligation reaches `status: "closed"` **if and only if**:
1. Every referenced `evidence_id` exists in `records` and passes SHA-256 commitment verification (tampered records fail immediately with `integrity_mismatch`).
2. Every referenced record's `owner_sha256` matches the current `scripts/chroma.py` digest (stale proofs keep the obligation `open`).
3. Every required case kind in `required_case_kinds` (typically `["positive", "negative", "malformed"]`) has a passing case bound to an authenticated Evidence record whose `authority` meets `required_authority`.
4. Zero residual unknowns remain for that obligation.

An empty bundle returns `overall_status: "unknown"` with all obligations `unknown` (`E3`) — absence of Evidence never claims closure.

## Built-in obligations

| Obligation ID | Required Authority | Required Cases | Closes locally? |
|---|---|---|---|
| `chroma.signal.hlg-bt2020` | `static-pixel-and-vui` | positive, negative, malformed | Yes |
| `chroma.signal.sdr-sibling` | `static-pixel-and-vui` | positive, negative | Yes |
| `chroma.color.opponent-and-adaptation` | `static-pixel-and-vui` | positive, negative | Yes |
| `chroma.motion.optical-flow` | `static-pixel-and-vui` | positive, negative | Yes |
| `chroma.platform.x-qaptuur-live` | `runtime-platform-transcode` | positive | **No** — stays `open` until a live post-upload X video capture is supplied (`E1`) |
