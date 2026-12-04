# Janeway Protocol 2/3 Falsification Membrane

Mixed from [`wetwareorg/janeway`](https://github.com/wetwareorg/janeway) (`src/rule.rs`, `charters/critic.md`).

## The Decision Rule (`J1`, `J2`)

Every executable attack check in `janeway/checks/*.py` receives a read-only copy of `SRC` via `JANEWAY_SRC`, loads `scripts/chroma.py` dynamically (never reimplementing `SRC`), and prints `{"verdict": "pass" | "fail", "witness": ...}` as its final stdout line.

Each check executes four ways:
1. **`real`**: on frozen `SRC` (`scripts/chroma.py`)
2. **`again`**: second independent run on `SRC` (kills `flaky`)
3. **`sham`**: on an empty sham `SRC` (kills `vacuous` checks that do not depend on `SRC`)
4. **`mutants`**: on named single-operator edits of `SRC` (kills `insensitive` checks)

Exact `outcome2(real, again, sham, mutants)` truth table:

| `real` | `again` | `sham` | `mutants` | Outcome |
|---|---|---|---|---|
| any | any | `pass` or `fail` | any | `vacuous` |
| `fail` | `fail` | `error` | any | `refutes` |
| `pass` | `pass` | `error` | at least one `!= pass` | `corroborates` |
| `pass` | `pass` | `error` | all `pass` (or none) | `insensitive` |
| `pass`/`fail` | opposite | `error` | any | `flaky` |
| otherwise | | | | `inconclusive` |

## Artifacts & Offline Audit

- `python3 janeway/membrane.py run` executes all checks across `real`, `again`, `sham`, and named mutants, writing `janeway/spec.json`, `janeway/SPEC.md`, and the SHA-256 hash-chained `janeway/trace.txt`.
- `python3 janeway/membrane.py audit` verifies every SHA-256 chain link in `janeway/trace.txt` and re-derives every `outcome2` verdict offline without re-running `ffmpeg` or checks.
