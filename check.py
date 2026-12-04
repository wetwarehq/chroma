"""
Verify the `chroma` engram's First-Order Logic specification (`rules.fol`).
Compatible with `wetwareorg/research/first-principles/check.py` and `janeway fol`.

Checks:
1. Every formula parses and is closed; each symbol keeps one role and arity.
   With JANEWAY=<path to janeway>, `janeway fol` must accept each formula too.
2. Duplicate canonical forms are flagged.
3. Tautologies (proved by D.* alone) are flagged.
4. Redundancies (proved by D.* + remaining rules, last first) are flagged.
5. Definitions + standing rules are jointly consistent (Z3: sat).
"""
import os
import re
import subprocess
import sys
from pathlib import Path

import z3

HERE = Path(__file__).resolve().parent
TIMEOUT_MS = 2000
TOK = re.compile(r'\s*(<->|->|!=|<=|>=|[()~&|,.=<>]|"[^"]*"|[A-Za-z_][A-Za-z0-9_]*|[0-9]+)')
fails = []


def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def lex(s):
    out, i = [], 0
    while i < len(s):
        m = TOK.match(s, i)
        if not m or m.end() == i:
            if s[i:].strip() == "":
                break
            raise ValueError(f"bad token at {s[i:i + 10]!r}")
        out.append(m.group(1))
        i = m.end()
    return out


class P:
    """Recursive descent: quantifier < <-> < -> (right) < | < & < ~ < atom."""

    def __init__(self, s):
        self.t, self.i = lex(s), 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def eat(self, x=None):
        tok = self.peek()
        if x is not None and tok != x:
            raise ValueError(f"expected {x!r}, got {tok!r}")
        self.i += 1
        return tok

    def formula(self):
        if self.peek() in ("forall", "exists"):
            q = self.eat()
            vs = [self.eat()]
            while self.peek() == ",":
                self.eat()
                vs.append(self.eat())
            self.eat(".")
            return (q, vs, self.formula())
        return self.iff()

    def iff(self):
        a = self.imp()
        while self.peek() == "<->":
            self.eat()
            a = ("<->", a, self.imp())
        return a

    def imp(self):
        a = self.disj()
        if self.peek() == "->":
            self.eat()
            return ("->", a, self.imp() if self.peek() not in ("forall", "exists") else self.formula())
        return a

    def disj(self):
        a = self.conj()
        while self.peek() == "|":
            self.eat()
            a = ("|", a, self.conj())
        return a

    def conj(self):
        a = self.unary()
        while self.peek() == "&":
            self.eat()
            a = ("&", a, self.unary())
        return a

    def unary(self):
        tok = self.peek()
        if tok == "~":
            self.eat()
            return ("~", self.unary())
        if tok in ("forall", "exists"):
            return self.formula()
        if tok == "(":
            save = self.i
            self.eat()
            f = self.formula()
            if self.peek() == ")":
                self.eat()
                if self.peek() not in ("=", "!=", "<", "<=", ">", ">="):
                    return f
            self.i = save
        if tok in ("true", "false"):
            self.eat()
            return (tok,)
        t = self.term()
        if t[0] == "app" and self.peek() not in ("=", "!=", "<", "<=", ">", ">="):
            return ("pred", t[1], t[2])
        op = self.eat()
        if op not in ("=", "!=", "<", "<=", ">", ">="):
            raise ValueError(f"expected a relation, got {op!r}")
        return ("rel", op, t, self.term())

    def term(self):
        tok = self.eat()
        if tok is None or not (tok == "(" or tok[0] in '"_' or tok[0].isalnum()) or tok in ("forall", "exists", "true", "false"):
            raise ValueError(f"expected a term, got {tok!r}")
        if tok == "(":
            t = self.term()
            self.eat(")")
            return t
        if tok.startswith('"'):
            return ("str", tok)
        if tok.isdigit():
            return ("num", tok)
        if self.peek() == "(":
            self.eat()
            args = [self.term()]
            while self.peek() == ",":
                self.eat()
                args.append(self.term())
            self.eat(")")
            return ("app", tok, args)
        return ("name", tok)


def parse(s):
    p = P(s)
    f = p.formula()
    if p.peek() is not None:
        raise ValueError(f"trailing {p.peek()!r}")
    return f


def canon(f, env=None, depth=0):
    env = env or {}
    k = f[0]
    if k in ("forall", "exists"):
        env2 = dict(env)
        names = []
        for j, v in enumerate(f[1]):
            env2[v] = f"x{depth + j}"
            names.append(env2[v])
        return f"{k} {', '.join(names)}. {canon(f[2], env2, depth + len(f[1]))}"
    if k in ("<->", "->", "|", "&"):
        return f"({canon(f[1], env, depth)} {k} {canon(f[2], env, depth)})"
    if k == "~":
        return f"~{canon(f[1], env, depth)}"
    if k in ("true", "false"):
        return k
    if k == "pred":
        return f"{f[1]}({', '.join(tcanon(a, env) for a in f[2])})"
    return f"{tcanon(f[2], env)} {f[1]} {tcanon(f[3], env)}"


def tcanon(t, env):
    if t[0] == "app":
        return f"{t[1]}({', '.join(tcanon(a, env) for a in t[2])})"
    if t[0] == "name":
        return env.get(t[1], t[1])
    return t[1]


U = z3.DeclareSort("U")
SIG = {}


def sym(name, role, arity):
    if SIG.setdefault(name, (role, arity)) != (role, arity):
        raise ValueError(f"{name} used as {role}/{arity} and as {SIG[name][0]}/{SIG[name][1]}")
    if role == "pred":
        return z3.Function(name, *([U] * arity), z3.BoolSort()) if arity else z3.Bool(name)
    return z3.Function(name, *([U] * arity), U) if arity else z3.Const(name, U)


def lt(op):
    return z3.Function("rel" + {"<": "lt", "<=": "le", ">": "gt", ">=": "ge"}[op], U, U, z3.BoolSort())


def to_z3(f, env):
    k = f[0]
    if k in ("forall", "exists"):
        env2 = dict(env)
        bs = []
        for v in f[1]:
            env2[v] = z3.Const(f"{v}!{len(env2)}", U)
            bs.append(env2[v])
        body = to_z3(f[2], env2)
        return z3.ForAll(bs, body) if k == "forall" else z3.Exists(bs, body)
    if k == "<->":
        return to_z3(f[1], env) == to_z3(f[2], env)
    if k == "->":
        return z3.Implies(to_z3(f[1], env), to_z3(f[2], env))
    if k == "|":
        return z3.Or(to_z3(f[1], env), to_z3(f[2], env))
    if k == "&":
        return z3.And(to_z3(f[1], env), to_z3(f[2], env))
    if k == "~":
        return z3.Not(to_z3(f[1], env))
    if k in ("true", "false"):
        return z3.BoolVal(k == "true")
    if k == "pred":
        return sym(f[1], "pred", len(f[2]))(*[tz3(a, env) for a in f[2]])
    a, b = tz3(f[2], env), tz3(f[3], env)
    return {"=": a == b, "!=": a != b}.get(f[1], None) if f[1] in ("=", "!=") else lt(f[1])(a, b)


LITS = {}


def tz3(t, env):
    if t[0] == "name" and t[1] in env:
        return env[t[1]]
    if t[0] == "app":
        return sym(t[1], "fn", len(t[2]))(*[tz3(a, env) for a in t[2]])
    if t[0] == "name":
        return sym(t[1], "fn", 0)
    return LITS.setdefault(t[1], z3.Const(f"lit!{len(LITS)}", U))


def free(f, bound=frozenset()):
    k = f[0]
    if k in ("forall", "exists"):
        return free(f[2], bound | set(f[1]))
    if k in ("<->", "->", "|", "&"):
        return free(f[1], bound) | free(f[2], bound)
    if k == "~":
        return free(f[1], bound)
    if k in ("true", "false"):
        return set()
    terms = f[2] if k == "pred" else [f[2], f[3]]
    out = set()
    for t in terms:
        out |= tfree(t, bound)
    return out


def tfree(t, bound):
    if t[0] == "app":
        return set().union(*[tfree(a, bound) for a in t[2]])
    return {t[1]} if t[0] == "name" and len(t[1]) == 1 and t[1] not in bound else set()


def names(f):
    k = f[0]
    if k in ("forall", "exists"):
        return names(f[2])
    if k in ("<->", "->", "|", "&"):
        return names(f[1]) | names(f[2])
    if k == "~":
        return names(f[1])
    if k in ("true", "false"):
        return set()
    out = {f[1]} if k == "pred" else set()
    for t in (f[2] if k == "pred" else [f[2], f[3]]):
        out |= tnames(t)
    return out


def tnames(t):
    return {t[1]}.union(*[tnames(a) for a in t[2]]) if t[0] == "app" else set()


def dependents(parsed, r, pool):
    mine = names(parsed[r][1])
    return [x for x in pool if names(parsed[x][1]) & mine]


def proves(premises, goal):
    s = z3.Solver()
    s.set("timeout", TIMEOUT_MS)
    s.add(*premises)
    s.add(z3.Not(goal))
    r = s.check()
    return "proved" if r == z3.unsat else "no" if r == z3.sat else "unknown"


def main():
    rows = []
    for n, line in enumerate((HERE / "rules.fol").read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"(\S+)\s+@(\S+)\s*:\s+(.+)$", line)
        ok(m is not None, f"line {n} has the form `ID @home : formula`")
        if m:
            rows.append(m.groups())
    print(f"\n## 1. Parse ({len(rows)} formulas)")
    jw = os.environ.get("JANEWAY")
    parsed = {}
    for rid, home, src in rows:
        try:
            f = parse(src)
            fv = free(f)
            ok(not fv, f"{rid} parses and is closed" + (f" (free: {sorted(fv)})" if fv else ""))
            ok(rid not in parsed, f"{rid} is the only line with this ID")
            parsed[rid] = (home, f, canon(f), to_z3(f, {}))
        except ValueError as e:
            ok(False, f"{rid} parses: {e}")
            continue
        if jw:
            out = subprocess.run([jw, "fol", src], capture_output=True, text=True)
            ok(out.returncode == 0, f"{rid}: janeway fol accepts it")
    defs = [r for r in parsed if r.startswith("D.")]
    rules = [r for r in parsed if not r.startswith("D.")]
    D = [parsed[r][3] for r in defs]

    print("\n## 2. Duplicates (same canonical form)")
    seen = {}
    dups = 0
    for r in defs + rules:
        c = parsed[r][2]
        if c in seen:
            print(f"dup  {r} = {seen[c]}")
            dups += 1
        else:
            seen[c] = r
    ok(dups == 0, "zero duplicate formulas")

    print("\n## 3. Tautologies (proved by the definitions alone)")
    taut = []
    for r in rules:
        v = proves(D, parsed[r][3])
        if v != "no":
            print(f"{'taut' if v == 'proved' else '?   '} {r} @{parsed[r][0]} ({v})")
        if v == "proved":
            taut.append(r)
    ok(len(taut) == 0, "zero tautologies")

    print("\n## 4. Redundancies (proved by the definitions and standing rules, last first)")
    standing = [r for r in rules if r not in taut]
    dropped = {}
    for r in reversed(list(standing)):
        rest = [x for x in standing if x != r]
        v = proves(D + [parsed[x][3] for x in rest], parsed[r][3])
        if v == "proved":
            standing.remove(r)
            dropped[r] = None
        elif v == "unknown":
            print(f"?    {r} @{parsed[r][0]} (unknown, kept)")
    for r in [x for x in rules if x in dropped]:
        need = dependents(parsed, r, standing)
        if proves(D + [parsed[y][3] for y in need], parsed[r][3]) != "proved":
            need = list(standing)
        for x in list(need):
            trial = [y for y in need if y != x]
            if proves(D + [parsed[y][3] for y in trial], parsed[r][3]) == "proved":
                need = trial
        dropped[r] = need
        print(f"red  {r} @{parsed[r][0]} <= {', '.join(need) or 'definitions'}")
    ok(len(dropped) == 0, "zero redundant rules")

    print("\n## 5. What stands")
    s = z3.Solver()
    s.set("timeout", TIMEOUT_MS)
    s.add(*D, *[parsed[r][3] for r in standing])
    ok(s.check() == z3.sat, f"definitions + {len(standing)} standing rules are consistent")

    # Non-vacuity check: verify a valid reel can satisfy audit_pass(r) & outshines_x_feed(r)
    s2 = z3.Solver()
    s2.set("timeout", TIMEOUT_MS)
    r0 = z3.Const("sample_reel", U)
    s2.add(*D, *[parsed[r][3] for r in standing])
    s2.add(sym("audit_pass", "pred", 1)(r0), sym("outshines_x_feed", "pred", 1)(r0))
    ok(s2.check() == z3.sat, "non-vacuous: a reel satisfying audit_pass & outshines_x_feed exists")

    # Refusal soundness: verify static_still(r) forces refused(r)
    s3 = z3.Solver()
    s3.set("timeout", TIMEOUT_MS)
    r1 = z3.Const("still_reel", U)
    s3.add(*D, *[parsed[r][3] for r in standing])
    s3.add(sym("static_still", "pred", 1)(r1), z3.Not(sym("refused", "pred", 1)(r1)))
    ok(s3.check() == z3.unsat, "soundness: static_still(r) entails refused(r)")

    # Refusal soundness: verify tag_only_hdr(r) entails ~true_hlg_signal(r)
    s4 = z3.Solver()
    s4.set("timeout", TIMEOUT_MS)
    r2 = z3.Const("fake_hdr", U)
    s4.add(*D, *[parsed[r][3] for r in standing])
    s4.add(sym("tag_only_hdr", "pred", 1)(r2), sym("true_hlg_signal", "pred", 1)(r2))
    ok(s4.check() == z3.unsat, "soundness: tag_only_hdr(v) entails ~true_hlg_signal(v)")

    # REA ledger soundness: missing_evidence(o) entails ~obligation_closed(o) & status_unknown(o)
    s5 = z3.Solver()
    s5.set("timeout", TIMEOUT_MS)
    o0 = z3.Const("empty_obl", U)
    s5.add(*D, *[parsed[r][3] for r in standing])
    s5.add(
        sym("missing_evidence", "pred", 1)(o0),
        z3.Or(sym("obligation_closed", "pred", 1)(o0), z3.Not(sym("status_unknown", "pred", 1)(o0))),
    )
    ok(s5.check() == z3.unsat, "soundness: missing_evidence(o) entails ~obligation_closed(o) & status_unknown(o)")

    # REA error contract soundness: static_still(r) entails has_error_code(r) & has_remediation(r)
    s6 = z3.Solver()
    s6.set("timeout", TIMEOUT_MS)
    r3 = z3.Const("still_err", U)
    s6.add(*D, *[parsed[r][3] for r in standing])
    s6.add(
        sym("static_still", "pred", 1)(r3),
        z3.Not(z3.And(sym("has_error_code", "pred", 1)(r3), sym("has_remediation", "pred", 1)(r3))),
    )
    ok(s6.check() == z3.unsat, "soundness: static_still(r) entails has_error_code(r) & has_remediation(r)")

    for r in standing:
        print(f"keep {r} @{parsed[r][0]}")
    print(f"\n{len(rules)} rules: {len(taut)} tautologies, {len(dropped)} redundant, {len(standing)} stand")

    if "--reduce" in sys.argv:
        # MAPREDUCE: for every candidate rule not in the standing set, name the
        # smallest subset of standing rules that proves it, so the next pass does
        # not re-derive it. A candidate proved by the definitions alone is a tautology.
        cands = []
        for line in (HERE / "candidates.fol").read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            m = re.match(r"(\S+)\s+@(\S+)\s*:\s+(.+)$", line)
            if not m:
                continue
            rid, home, src = m.groups()
            cands.append((rid, home, src, to_z3(parse(src), {})))
        print(f"\n## 6. MAPREDUCE candidates ({len(cands)})")
        implied = []
        for rid, home, src, z in cands:
            v = proves(D, z)
            if v == "proved":
                print(f"taut {rid} @{home} <= definitions")
                implied.append((rid, home, []))
                continue
            need = list(standing)
            if proves(D + [parsed[y][3] for y in need], z) != "proved":
                print(f"keep {rid} @{home} (independent of the standing set)")
                continue
            for x in list(need):
                trial = [y for y in need if y != x]
                if proves(D + [parsed[y][3] for y in trial], z) == "proved":
                    need = trial
            implied.append((rid, home, need))
            print(f"red  {rid} @{home} <= {', '.join(need) or 'definitions'}")
        out = HERE / "reduce.txt"
        lines = ["# MAPREDUCE: dropped candidate rules and what implies them", ""]
        for rid, home, need in implied:
            lines.append(f"{rid} @{home} <= {', '.join(need) or 'definitions'}")
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n{len(implied)} of {len(cands)} candidates implied; recorded in {out.name}")

    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
