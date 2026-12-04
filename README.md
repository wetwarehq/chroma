# chroma 🌈

Grade a reel so its color does the work, then prove the file you shipped is the
file you graded. Or hand it one still and get back a single line describing that
image, short enough to paste into a text-to-image prompt.

The grade is fixed by the cone fundamentals, not by taste. Two colors that differ
only in the L and M cones, at constant luminance, drive one relay. A short-wavelength
band on an expanded-highlight signal drives the second. Motion at a temporal cadence
drives the third, the one that reaches the striatum. A reel passes when it does all
three and ships a standard-dynamic-range sibling beside the graded file.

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
# C1, C2 — the color targets, computed from the primaries, not picked
.venv/bin/python scripts/chroma.py palette

# C7, C8, C9 — expand the highlights and retag the gamut, and write the sibling
.venv/bin/python scripts/chroma.py grade input.mp4 output_x.mp4 --target x-hlg

# C10, C11 — pass or refuse, against the rules, with the evidence kept on disk
.venv/bin/python scripts/chroma.py audit output_x.mp4 --detail summary --evidence-output audit_ev.json

# E2, E3 — an obligation closes only when every required case is present
.venv/bin/python scripts/chroma.py build-ledger bundle.json
```

`--target x-hlg` keeps the graded signal in 8-bit H.264, which is the only form
the platform has been observed to preserve. `--target hevc-hlg` is 10-bit, for
playback on your own screen. Both write a `*.sdr.mp4` next to the output. A file
that plays on one class of screen and breaks on the other is not done.

`audit` exits `0` on pass and `2` on refusal. A refusal names the rule it broke
and the change that fixes it. `--detail summary` prints the short form and writes
the full record to `--evidence-output`. Keep that file. `compare` and
`build-ledger` recompute its hash and reject one that was edited by hand.

```bash
.venv/bin/python scripts/chroma.py compare baseline_ev.json audit_ev.json
```

## Steer the next image

`steer` reads one still and prints a single line, 140 characters at most, naming
the light, the two opposing color bands, and the saturation. That is the whole
of what the grade changes, so that is the whole of what the line says. Paste it
ahead of your own subject.

```bash
.venv/bin/python scripts/chroma.py steer frame.png
```

```text
hard sun, bright midtones, white highlights, crimson and orange against electric cyan and azure, fully saturated
```

A frame with one band names one band. A gray frame says so. `--limit` lowers the
cap, and the command refuses rather than truncating mid-word.

## What each file is for

| File | Read it to |
|---|---|
| [`MINSPEC.md`](MINSPEC.md) | See the 6 definitions and 17 rules, and the 60 candidates they already imply |
| [`TECHNIQUE.md`](TECHNIQUE.md) | See the measurements: 5 keyframes, the color targets, what is still unknown |
| [`rules.fol`](rules.fol) | Read the rules as formulas, one per line |
| [`SKILL.md`](SKILL.md) | Run chroma as a Hermes skill |
| [`references/`](references) | Look up the evidence record, the obligation ledger, the grade pipeline, or the check membrane |

## Check the rules still hold

```bash
.venv/bin/python check.py --reduce          # nothing redundant, and the 60 candidates still implied
.venv/bin/python janeway/membrane.py run    # each check passes twice, errors on an empty source, and kills a mutant
.venv/bin/python janeway/membrane.py audit  # re-derive every verdict from the trace, offline
.venv/bin/python -m unittest discover -s tests -v
```

`check.py` is the verifier. A rule is dropped when the definitions alone prove
it, or when the rules that remain prove it. Both cases are recorded in
[`reduce.txt`](reduce.txt), so the next pass does not derive them again.

## What this does not establish

- Whether the platform keeps the highlight tags on an account that has not been
  tested. `chroma.platform.x-qaptuur-live` stays open until you upload and re-probe.
- How bright the highlights render on a given screen. The file carries the tags.
  The panel does the rest.
- That the color targets release dopamine. They follow from the cone fundamentals
  and from the relays those fundamentals feed. The gap is stated in
  [`TECHNIQUE.md`](TECHNIQUE.md).

## Citations

- The technique is distilled from [`@hi_personality`](https://x.com/hi_personality).
  The measurements are in [`TECHNIQUE.md`](TECHNIQUE.md).
- The evidence rules follow [`morluto/rea`](https://github.com/morluto/rea),
  restated in [`references/evidence-workflows.md`](references/evidence-workflows.md)
  and [`references/obligation-ledgers.md`](references/obligation-ledgers.md).
- The check membrane follows [`wetwareorg/janeway`](https://github.com/wetwareorg/janeway),
  restated in [`references/janeway-membrane.md`](references/janeway-membrane.md).
