# chroma

An executable **engram** distilling **Dopamine Amplification of Reels Using Color Theory** (observed empirically on [`@hi_personality`](https://x.com/hi_personality) and grounded in subcortical striato-thalamic visual neuroscience) into:

1. **[`TECHNIQUE.md`](TECHNIQUE.md)** — empirical color-space measurements across 5 live `@hi_personality` reels, subcortical relay mapping (LGN `L–M`, melanopsin/ipRGC → pulvinar `473–480 nm`, SC → Pf/pulvinar → dorsal striatum transients), and IEC 61966-2-1 sRGB → HPE-LMS color codes.
2. **[`rules.fol`](rules.fol) + [`check.py`](check.py)** — First-Order Logic specification in `janeway fol` grammar (6 definitions, 11 standing rules) verified by Z3 for zero duplicates, zero tautologies, zero redundancies, joint consistency, non-vacuity, and refusal soundness ([`check.txt`](check.txt)).
3. **[`scripts/chroma.py`](scripts/chroma.py)** — first-principles CLI for sRGB↔LMS palette derivation, pixel + optical-flow + `ffprobe` HLG auditing, and linear-light BT.709 → BT.2020 HLG video grading (`x-hlg` 8-bit H.264 VUI for X `X-Qaptuur`, `hevc-hlg` 10-bit `hvc1` for archival XDR, plus automatic SDR sibling export).
4. **[`SKILL.md`](SKILL.md)** — reusable Hermes Agent skill.

## Install as a Hermes Skill

```text
/skills install https://raw.githubusercontent.com/wetwarehq/chroma/main/SKILL.md
```

## Quickstart

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 1. Verify First-Order Logic rules with Z3
.venv/bin/python check.py

# 2. Print first-principles sRGB / HPE-LMS color targets
.venv/bin/python scripts/chroma.py palette

# 3. Grade a clip to BT.2020 HLG + automatic SDR sibling
.venv/bin/python scripts/chroma.py grade input.mp4 output_x.mp4 --target x-hlg

# 4. Audit a reel against rules.fol predicates
.venv/bin/python scripts/chroma.py audit output_x.mp4 --sdr-sibling output_x.sdr.mp4

# 5. Run the test suite
.venv/bin/python -m unittest discover -s tests -v
```
