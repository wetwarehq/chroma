# chroma

An executable **engram** distilling **Dopamine Amplification of Reels Using Color Theory** (observed on [`@hi_personality`](https://x.com/hi_personality) and grounded in subcortical striato-thalamic visual neuroscience), framed under [`reverse-engineer-anything` (`morluto/rea`)](https://github.com/morluto/rea) and bounded by [`wetwareorg/janeway`](https://github.com/wetwareorg/janeway):

1. **[`MINSPEC.md`](MINSPEC.md)** — the reduction: 6 definitions and 17 rules, with the 60 candidate rules they already imply recorded in [`reduce.txt`](reduce.txt).
2. **[`SKILL.md`](SKILL.md) + `references/`** — REA-framed Hermes Agent skill (`evidence-workflows.md`, `obligation-ledgers.md`, `hdr-container-and-vui.md`, `janeway-membrane.md`).
3. **[`TECHNIQUE.md`](TECHNIQUE.md)** — SHA-256-bound empirical measurements across 5 `@hi_personality` keyframes, ITU-R BT.2408 HLG and X `X-Qaptuur` transcode analysis, sRGB to HPE-LMS color targets, and the residual unknowns.
4. **[`rules.fol`](rules.fol) + [`check.py`](check.py)** — the minspec in janeway's FOL grammar, 6 definitions and 17 rules, verified by Z3 (`python3 check.py --reduce` re-derives the 60 rejected candidates into [`reduce.txt`](reduce.txt)). Last run: [`check.txt`](check.txt).
5. **[`janeway/membrane.py`](janeway/membrane.py) + [`janeway/SPEC.md`](janeway/SPEC.md)** — Janeway Protocol 2 falsification membrane running every executable attack in `janeway/checks/` across `real`, `again`, empty `sham`, and 6 named single-operator mutants of `scripts/chroma.py`, sealed into hash-chained `janeway/trace.txt`.
6. **[`scripts/chroma.py`](scripts/chroma.py)** — first-principles CLI emitting SHA-256-authenticated `evidence_format: 2` records (`palette`, `probe`, `audit`, `grade`, `compare`, `build-ledger`) and structured REA error contracts.

## Install as a Hermes Skill

```text
/skills install https://raw.githubusercontent.com/wetwarehq/chroma/main/SKILL.md
```

## Quickstart

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 1. Verify First-Order Logic rules (technique + REA axioms) with Z3
.venv/bin/python check.py

# 2. Print first-principles sRGB / HPE-LMS color targets
.venv/bin/python scripts/chroma.py palette

# 3. Grade a clip to linear-light BT.2020 HLG + SDR sibling
.venv/bin/python scripts/chroma.py grade input.mp4 output_x.mp4 --target x-hlg --evidence-output grade_ev.json

# 4. Audit summary-first while retaining complete authenticated Evidence
.venv/bin/python scripts/chroma.py audit output_x.mp4 --detail summary --evidence-output audit_ev.json

# 5. Compare two retained Evidence records without re-running ffmpeg
.venv/bin/python scripts/chroma.py compare baseline_ev.json audit_ev.json

# 6. Build a conservative Reconstruction Obligation Ledger
.venv/bin/python scripts/chroma.py build-ledger bundle.json

# 7. Run the reduction, the membrane, and the suite
.venv/bin/python check.py --reduce
.venv/bin/python janeway/membrane.py run && .venv/bin/python janeway/membrane.py audit
.venv/bin/python -m unittest discover -s tests -v
```
