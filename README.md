# chroma

Grade a reel so its color does the work: opponent contrast the LGN answers to, a
melanopic band the pulvinar answers to, and motion the colliculus passes to the
striatum. Then prove the file you shipped is the file you graded.

The technique comes from [`@hi_personality`](https://x.com/hi_personality). The
rules are checked by [Z3](MINSPEC.md), the evidence follows
[`morluto/rea`](https://github.com/morluto/rea), and the checks are bounded by
[`wetwareorg/janeway`](https://github.com/wetwareorg/janeway).

## Install

```text
/skills install https://raw.githubusercontent.com/wetwarehq/chroma/main/SKILL.md
```

Or run it directly. You need Python 3, `ffmpeg`, `ffprobe`, and the two packages
in `requirements.txt`.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

## Grade a reel

Four commands, in order. Each one names a rule in [`rules.fol`](rules.fol).

```bash
# C1, C2 — the color targets, derived from sRGB to HPE-LMS, not picked
.venv/bin/python scripts/chroma.py palette

# C7, C8, C9 — linear-light BT.709 to BT.2020 HLG, plus a BT.709 sibling
.venv/bin/python scripts/chroma.py grade input.mp4 output_x.mp4 --target x-hlg

# C10, C11 — pass or refuse, against the rules, with evidence kept on disk
.venv/bin/python scripts/chroma.py audit output_x.mp4 --detail summary --evidence-output audit_ev.json

# E2, E3 — an obligation closes only when its cases are all present
.venv/bin/python scripts/chroma.py build-ledger bundle.json
```

`--target x-hlg` is 8-bit H.264 with BT.2020 HLG tags, which is what X keeps.
`--target hevc-hlg` is 10-bit HEVC for playback on your own HDR screen. Both
write a `*.sdr.mp4` next to the output, because a file that only plays on one
class of screen is not done.

`audit` exits `0` on pass and `2` on refusal. A refusal names the rule it broke
and what to change. `--detail summary` prints the short form and writes the full
record to `--evidence-output`; keep that file, since `compare` and `build-ledger`
recompute its hash and reject anything edited by hand.

```bash
.venv/bin/python scripts/chroma.py compare baseline_ev.json audit_ev.json
```

## What each file is for

| File | Read it to |
|---|---|
| [`MINSPEC.md`](MINSPEC.md) | See the 6 definitions and 17 rules, and the 60 candidates they already imply |
| [`TECHNIQUE.md`](TECHNIQUE.md) | See the measurements: 5 keyframes, the color targets, what is still unknown |
| [`rules.fol`](rules.fol) | Read the rules as formulas, one per line |
| [`SKILL.md`](SKILL.md) | Run chroma as a Hermes skill |
| [`references/`](references) | Look up evidence records, obligation ledgers, the HLG pipeline, or the membrane |

## Check the rules still hold

```bash
.venv/bin/python check.py --reduce          # Z3: nothing redundant, 60 candidates still implied
.venv/bin/python janeway/membrane.py run    # each check passes twice, dies on the sham, kills a mutant
.venv/bin/python janeway/membrane.py audit  # re-derive every verdict from the trace, offline
.venv/bin/python -m unittest discover -s tests -v
```

`check.py` is the verifier. A rule is dropped when the definitions alone prove
it, or when the rules that remain prove it, and both cases are recorded in
[`reduce.txt`](reduce.txt) so the next pass does not derive them again.

## What this does not establish

- Whether X will keep the HLG tags on an account that has not been tested.
  `chroma.platform.x-qaptuur-live` stays open until you upload and re-probe.
- How bright the highlights render on a given screen. The file carries the tags;
  the panel does the rest.
- That the color targets release dopamine. They are derived from cone fundamentals
  and the relays those fundamentals feed. The gap is stated in
  [`TECHNIQUE.md`](TECHNIQUE.md).
