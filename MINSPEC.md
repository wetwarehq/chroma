# chroma minspec

The reduction of the chroma engram to the rules nothing else in the spec implies.
Method: `wetwareorg/research/first-principles` — one closed formula per line in janeway's FOL
grammar, definitions (`D.*`) separated from rules, each rule with exactly one home. A rule the
definitions alone prove is a tautology; a rule the standing set proves is redundant. Both are
dropped, and every dropped candidate is recorded in [`reduce.txt`](reduce.txt) with what implies
it, so the next pass does not re-derive it.

[`check.py`](check.py) reproduces the verdict (`python3 check.py --reduce`). Last run:
[`check.txt`](check.txt).

## What stands

6 definitions and 17 rules. Z3 finds them jointly consistent, finds none proved by the others,
and finds a model in which a reel both passes audit and outshines the X feed.

| Home | Rules |
|---|---|
| `rules.fol` (definitions) | `D.opponent`, `D.chroma_sat`, `D.hdr_signal`, `D.x_delivery`, `D.kinetic`, `D.subcort` |
| `TECHNIQUE.md` | `C1` L–M contrast drives LGN, `C2` melanopic HLG drives pulvinar, `C3` motion and chroma drive the colliculo-striatal relay, `C4` a still does not, `C5` unmodulated blue does not avoid adaptation, `C6` opponent alternation does |
| `SKILL.md` | `C7` tag-only HDR is not a linear BT.2020 signal, `C8` a true HLG signal ships an SDR sibling, `C9` HEVC and Dolby Vision are not the X delivery codec |
| `scripts/chroma.py` | `C10` audit passes iff subcortical drive and an SDR sibling, `C11` refused iff audit fails, `E4` a refusal carries a code and a remediation |
| `references/evidence-workflows.md` | `E1` static evidence proves no runtime behavior |
| `references/obligation-ledgers.md` | `E2` an obligation closes iff evidenced, digest-bound, case-complete, and free of unknowns, `E3` missing evidence is unknown |
| `janeway/membrane.py` | `J1` corroborated iff the source passes twice, the sham errors, and a mutant dies, `J2` vacuous, insensitive, and flaky are not corroborated |

## What goes

60 candidate rules were tested against the standing set (`candidates.fol`). All 60 are implied,
so none is added. 17 are tautologies — each unpacks one direction of a `D.*` biconditional, which
the definition already states. 43 follow from one to five standing rules; the longest chain is
`K21`, the full audit antecedent, which `C1`, `C2`, `C3`, `C6`, and `C10` prove jointly.

| Dropped | Count | Implied by |
|---|---|---|
| `K1`–`K17` | 17 | definitions alone |
| `K18`, `K19`, `K52` | 3 | `C10` |
| `K20`, `K54`, `K55` | 3 | `C11` |
| `K21` | 1 | `C1`, `C2`, `C3`, `C6`, `C10` |
| `K22`, `K59`, `K60` | 3 | `C4` (`K22` also `C10`, `C11`) |
| `K23` | 1 | `C4`, `C10`, `C11`, `E4` |
| `K24`, `K48` | 2 | `C7` |
| `K25`, `K49` | 2 | `C9` |
| `K26` | 1 | `E1` |
| `K27`–`K30`, `K51`, `K56` | 6 | `E2` |
| `K31`, `K33` | 2 | `E2`, `E3` |
| `K32`, `K58` | 2 | `E3` |
| `K34`–`K36`, `K50` | 4 | `J1` |
| `K37`–`K39`, `K53` | 4 | `J2` |
| `K40`, `K41`, `K57` | 3 | `C5` (`K41` also `C10`) |
| `K42`–`K47` | 6 | `C6`, `E4`, `C3`, `C1`, `C2`, `C8` respectively |

## Limits

- The encoding is a choice. Each formula names the clause that matters, so a verdict holds for
  this vocabulary. The definitions are explicit in `rules.fol`; reject one and rerun.
- Proof, not falsification. Z3 proves entailment. It does not test the rules against pixels.
  `janeway/membrane.py` remains the evidence for the claims the rules name.
- Not every statement in the prose is encoded. Measured thresholds, hex codes, and the `X-Qaptuur`
  transcode observations are data, not rules, and stay in `TECHNIQUE.md`.
