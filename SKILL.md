---
name: chroma
description: Use when auditing or grading HDR reels. REA + Janeway.
version: 2.0.0
author: wetwarehq
license: MIT
platforms: [linux, macos]
prerequisites:
  commands: [python3, ffmpeg, ffprobe]
metadata:
  hermes:
    tags: [color-theory, hdr, hlg, reels, reverse-engineering, engram, rea, wetware]
    category: media
    homepage: https://github.com/wetwarehq/chroma
    frame: https://github.com/morluto/rea
---

# /chroma — Reverse-Engineered Color-Theoretic Reel Engram

Uses the [`reverse-engineer-anything` (`morluto/rea`)](https://github.com/morluto/rea) evidence-first frame and [`wetwareorg/janeway`](https://github.com/wetwareorg/janeway) Protocol 2 falsification membrane to reverse-engineer, audit, grade, and verify short-form HDR color-salience reels (`@hi_personality` technique) under a Z3-verified First-Order Logic specification (`rules.fol`).

## When to Use

Use `/chroma` when a claim about a reel depends on **shipped media bytes** (container magic, VUI color tags, pixel/LMS distributions, optical-flow deltas) or a **graded reconstruction** — never infer HDR status, opponent contrast, or platform transcode preservation from filenames, screenshots, or visual guesses.

## Route the target first

Choose the narrowest subcommand for the artifact in front of you:

- **Color-code derivation (target-free):** `python3 scripts/chroma.py palette` — derives exact IEC 61966-2-1 sRGB ↔ HPE-LMS isoluminant and multi-pathway anchors.
- **Container & bitstream VUI inspection (static, no decode):** `python3 scripts/chroma.py probe <media>` — hashes bytes (`artifact_sha256`), identifies container magic, reads `ffprobe` VUI (`color_primaries`, `color_transfer`, `color_space`), and emits an authenticated Evidence record.
- **Full reel audit (pixels + optical flow + VUI against `rules.fol`):** `python3 scripts/chroma.py audit <media> [--sdr-sibling <path>] [--detail summary|complete] [--evidence-output <file>]`.
- **Linear-light BT.2020 HLG reconstruction + SDR sibling (`C7`, `C8`, `C9`):** `python3 scripts/chroma.py grade <src.mp4> <dst.mp4> --target x-hlg|hevc-hlg|sdr [--evidence-output <file>]`.
- **Differential comparison without re-running producers:** `python3 scripts/chroma.py compare <left-evidence.json> <right-evidence.json>` — validates both `evidence_id` commitments and computes metric/predicate deltas.
- **Conservative reconstruction closure check:** `python3 scripts/chroma.py build-ledger <bundle.json>` — closes obligations only when positive, negative, and malformed cases pass with matching owner digest and zero residual unknowns.

## Work summary-first

1. Start with `--detail summary --evidence-output evidence.json` when auditing or comparing multiple reels so context stays bounded while the complete authenticated Evidence record persists on disk.
2. Cite `evidence_id` and `artifact_sha256` whenever reporting measurements or passing records to `compare` or `build-ledger`.
3. Never tamper with or hand-edit saved Evidence JSON: `compare` and `build-ledger` recompute `evidence_id` commitments and refuse tampered records with `integrity_mismatch`.
4. Always separate four epistemic classes in every report (`E1`):
   - **Observed:** byte magic, SHA-256, `ffprobe` VUI tags, decoded pixel HSV/Y/LMS distributions, frame-to-frame motion delta.
   - **Derived:** sRGB ↔ HPE-LMS isoluminant pairs, `L–M` percentile spans, predicate evaluations, comparison deltas.
   - **Inferred:** mapping of measured color/motion signals onto LGN/pulvinar/SC-striatal visual relays.
   - **Unknown:** unmeasured live OLED/XDR display luminance, unverified X `X-Qaptuur` server transcode on an untested account, and unmeasured human PET/fMRI striatal firing.

## Continue when a file is unrecognized

A structured refusal (`unsupported_target` / `invalid_input`) names `code`, `category`, `retryable`, `retry_class`, and `remediation.action` (`E4`). When a file is rejected:

1. Read `details.leading_bytes` and `details.artifact_sha256` before guessing format.
2. Check whether the file is a truncated download, an image passed where a moving video is required (`C4_STATIC_STILL_FORBIDDEN`), or an unmigrated `Twitter-vork` strip (missing `color_primaries` / `color_transfer`).
3. Never fake HDR by stamping BT.2020/HLG container metadata onto SDR pixels (`C7`).

## Close reconstruction obligations conservatively

Run `python3 scripts/chroma.py build-ledger <bundle.json>` to verify reconstruction readiness (`E2`, `E3`):

- An empty bundle returns `status: "unknown"` — absence of Evidence never claims closure.
- Static local audits can close local colorimetric, motion, HLG bitstream, and SDR-sibling obligations (`chroma.palette.*`, `chroma.signal.*`, `chroma.motion.*`, `chroma.adaptation.*`) **only** when positive, negative, and malformed cases are present and bound to the current `scripts/chroma.py` SHA-256 digest.
- `chroma.platform.x-qaptuur-live` remains **`open`** unless a post-upload X download Evidence record is included in the bundle (`E1`: static local evidence never proves live platform transcode behavior).

## Read only the relevant guide

- Evidence schema, `evidence_id` commitments, and differential comparison: [references/evidence-workflows.md](references/evidence-workflows.md)
- Reconstruction obligation ledger contract and proof applicability: [references/obligation-ledgers.md](references/obligation-ledgers.md)
- Container magic, ITU-R BT.2408 HLG linear-light pipeline, and X `X-Qaptuur` VUI tags: [references/hdr-container-and-vui.md](references/hdr-container-and-vui.md)
- Janeway Protocol 2/3 falsification membrane (`real`, `again`, `sham`, named `mutants`, hash-chained `trace.txt`): [references/janeway-membrane.md](references/janeway-membrane.md)

## Finish the task

1. Tie every factual claim in the final report to an `evidence_id` or `artifact_sha256`.
2. Explicitly list **open obligations** and **residual unknowns** (e.g., whether the target X account is on `X-Qaptuur` vs `Twitter-vork`, or whether an HDR XDR screen visually verified highlight headroom).
3. After any edit to `rules.fol` or `scripts/chroma.py`, run `python3 check.py` (Z3), `python3 janeway/membrane.py run && python3 janeway/membrane.py audit`, and `python3 -m unittest discover -s tests -v`.
