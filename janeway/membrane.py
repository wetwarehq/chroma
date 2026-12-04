#!/usr/bin/env python3
"""
Janeway Protocol 2/3 falsification membrane for `wetwarehq/chroma`.
Mirrors `wetwareorg/janeway` (`src/rule.rs`, `charters/critic.md`):

- Runs every check in `janeway/checks/*.py` on:
    1. `real`    (frozen copy of `scripts/chroma.py`)
    2. `again`   (second independent run; detects `flaky`)
    3. `sham`    (empty sham directory; detects `vacuous`)
    4. `mutants` (named single-operator edits of `scripts/chroma.py`; detects `insensitive`)
- Applies the exact `outcome2(real, again, sham, mutants)` truth table.
- Writes SHA-256 hash-chained `janeway/trace.txt`, `janeway/spec.json`, and `janeway/SPEC.md`.
- `audit` verifies the hash chain and re-derives every verdict offline.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC_FILE = ROOT / "scripts" / "chroma.py"
CHECKS_DIR = HERE / "checks"
TRACE_PATH = HERE / "trace.txt"
SPEC_JSON = HERE / "spec.json"
SPEC_MD = HERE / "SPEC.md"
GENESIS = "0" * 64

# Named single-operator mutations of `scripts/chroma.py`
MUTANTS: dict[str, tuple[str, str, str]] = {
    "M1_break_isoluminance_sign": (
        "lm_iso = derive_isoluminant_pair(Y_WEIGHTS_LMS[1], -Y_WEIGHTS_LMS[0], 0.0)",
        "lm_iso = derive_isoluminant_pair(Y_WEIGHTS_LMS[1], Y_WEIGHTS_LMS[0], 0.0)",
        "Flip sign in L-M Y-nullspace direction so L-M pair is no longer isoluminant",
    ),
    "M2_allow_static_still": (
        "static_still = is_image or metrics[\"mean_frame_diff\"] < 0.015",
        "static_still = False",
        "Disable static_still detection (breaks C4)",
    ),
    "M3_disable_blue_guard": (
        "avoids_adaptation = opponent_alternating and not continuous_unmodulated_blue",
        "avoids_adaptation = True",
        "Disable melanopsin adaptation guardrail (breaks C5/C6)",
    ),
    "M4_bypass_tamper_check": (
        "if actual != expected:",
        "if False and actual != expected:",
        "Bypass SHA-256 evidence_id integrity commitment check",
    ),
    "M5_close_empty_ledger": (
        '"overall_status": "unknown",',
        '"overall_status": "closed",',
        "Falsely mark empty obligation ledger as closed (breaks E3)",
    ),
    "M6_drop_bt2020_tag": (
        '"-vf", hdr_vf + ",format=yuv420p,setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc",\n'
        '            "-c:v", "libx264", "-profile:v", "high", "-crf", "17", "-pix_fmt", "yuv420p",\n'
        '            "-x264-params", "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc",\n'
        '            "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",',
        '"-vf", "format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",\n'
        '            "-c:v", "libx264", "-profile:v", "high", "-crf", "17", "-pix_fmt", "yuv420p",\n'
        '            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",',
        "Downgrade x-hlg encode to BT.709 SDR (breaks C2/C7/C9)",
    ),
}

CLAIMS: list[dict[str, Any]] = [
    {
        "id": "C_iso_lm_exact",
        "rule_ref": "C1",
        "formula": "forall r. (has_lm_contrast(r) & midtone_fill_ok(r)) -> lgn_parvo_driven(r)",
        "check": "check_isoluminance.py",
        "mutants": ["M1_break_isoluminance_sign"],
    },
    {
        "id": "C_static_still_refused",
        "rule_ref": "C4,E4",
        "formula": "forall r. static_still(r) -> ~sc_striatal_driven(r)",
        "check": "check_static_and_blue_refusal.py",
        "mutants": ["M2_allow_static_still", "M3_disable_blue_guard"],
    },
    {
        "id": "E_tamper_and_empty_ledger",
        "rule_ref": "E2,E3",
        "formula": "forall o. missing_evidence(o) -> (~has_evidence_id(o) & status_unknown(o))",
        "check": "check_rea_integrity_and_ledger.py",
        "mutants": ["M4_bypass_tamper_check", "M5_close_empty_ledger"],
    },
    {
        "id": "C_hlg_bt2020_roundtrip",
        "rule_ref": "C2,C7,C8,C9",
        "formula": "forall v. true_hlg_signal(v) -> has_sdr_sibling(v)",
        "check": "check_hlg_grade_and_audit.py",
        "mutants": ["M6_drop_bt2020_tag"],
    },
]


def outcome2(real: str, again: str, sham: str, mutants: list[str]) -> str:
    """Exact mirror of `wetwareorg/janeway/src/rule.rs::outcome2`."""
    if sham in ("pass", "fail"):
        return "vacuous"
    if real == "fail" and again == "fail" and sham == "error":
        return "refutes"
    if real == "pass" and again == "pass" and sham == "error":
        if any(m != "pass" for m in mutants):
            return "corroborates"
        return "insensitive"
    if sham == "error" and ((real == "pass" and again == "fail") or (real == "fail" and again == "pass")):
        return "flaky"
    return "inconclusive"


def claim_status(outcomes: list[str]) -> str:
    if any(o == "refutes" for o in outcomes):
        return "refuted"
    if any(o == "flaky" for o in outcomes):
        return "flaky"
    if any(o == "corroborates" for o in outcomes):
        return "corroborated"
    return "inconclusive"


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _run_check(check_path: Path, src_dir: Path) -> tuple[str, Any]:
    env = dict(os.environ)
    env["JANEWAY_SRC"] = str(src_dir)
    with tempfile.TemporaryDirectory() as workdir:
        try:
            res = subprocess.run(
                [sys.executable, str(check_path)],
                cwd=workdir,
                env=env,
                capture_output=True,
                text=True,
                timeout=45,
            )
        except subprocess.TimeoutExpired:
            return "error", {"error": "timeout"}
    if res.returncode != 0:
        return "error", {"returncode": res.returncode, "stderr": res.stderr.strip()[-240:]}
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    if not lines:
        return "error", {"error": "empty_stdout"}
    try:
        obj = json.loads(lines[-1])
        v = obj.get("verdict")
        if v not in ("pass", "fail"):
            return "error", {"error": f"invalid_verdict:{v}"}
        return v, obj.get("witness")
    except Exception as e:
        return "error", {"error": f"non_json_last_line:{e}"}


def _append_trace(lines: list[str], prev: str, payload: str) -> str:
    h = hashlib.sha256(f"{prev} {payload}".encode("utf-8")).hexdigest()
    lines.append(f"{h} {prev} {payload}")
    return h


def run_membrane() -> dict[str, Any]:
    src_text = SRC_FILE.read_text(encoding="utf-8")
    src_hash = _sha256_bytes(src_text.encode("utf-8"))
    trace_lines: list[str] = []
    head = _append_trace(trace_lines, GENESIS, f"src chroma.py sha256={src_hash}")

    spec_claims = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        real_dir = tmp_path / "real"
        real_dir.mkdir()
        (real_dir / "chroma.py").write_text(src_text, encoding="utf-8")

        sham_dir = tmp_path / "sham"
        sham_dir.mkdir()  # Empty sham: checks must error without SRC

        for c in CLAIMS:
            chk_path = CHECKS_DIR / c["check"]
            chk_hash = _sha256_bytes(chk_path.read_bytes())
            head = _append_trace(trace_lines, head, f"check {c['id']} file={c['check']} sha256={chk_hash}")

            real_v, real_w = _run_check(chk_path, real_dir)
            again_v, again_w = _run_check(chk_path, real_dir)
            sham_v, sham_w = _run_check(chk_path, sham_dir)

            mut_results = {}
            mut_verdicts = []
            for mid in c["mutants"]:
                old, new, desc = MUTANTS[mid]
                if old not in src_text:
                    raise RuntimeError(f"Mutant {mid} anchor not found in scripts/chroma.py")
                mdir = tmp_path / f"mut_{mid}"
                mdir.mkdir(exist_ok=True)
                (mdir / "chroma.py").write_text(src_text.replace(old, new, 1), encoding="utf-8")
                mv, mw = _run_check(chk_path, mdir)
                mut_results[mid] = {"verdict": mv, "witness": mw, "description": desc}
                mut_verdicts.append(mv)

            out = outcome2(real_v, again_v, sham_v, mut_verdicts)
            st = claim_status([out])
            ev_payload = json.dumps(
                {
                    "claim": c["id"],
                    "real": real_v,
                    "again": again_v,
                    "sham": sham_v,
                    "mutants": {k: v["verdict"] for k, v in mut_results.items()},
                    "outcome": out,
                    "status": st,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
            head = _append_trace(trace_lines, head, f"verdict {ev_payload}")
            spec_claims.append(
                {
                    "id": c["id"],
                    "rule_ref": c["rule_ref"],
                    "formula": c["formula"],
                    "check": c["check"],
                    "check_sha256": chk_hash,
                    "real": {"verdict": real_v, "witness": real_w},
                    "again": {"verdict": again_v, "witness": again_w},
                    "sham": {"verdict": sham_v, "witness": sham_w},
                    "mutants": mut_results,
                    "outcome": out,
                    "status": st,
                }
            )

    spec = {
        "schema": "JanewayChromaSpecStar",
        "protocol": 2,
        "src_sha256": src_hash,
        "trace_head": head,
        "claims": spec_claims,
        "unfalsifiable_offline": [
            {
                "id": "E_live_x_qaptuur_transcode",
                "status": "unfalsifiable",
                "reason": "Requires live X upload + post-transcode download; static SRC cannot observe server-side X-Qaptuur behavior (E1).",
            }
        ],
    }

    TRACE_PATH.write_text("\n".join(trace_lines) + "\n", encoding="utf-8")
    SPEC_JSON.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# SPEC* — Janeway Falsification Report (`wetwarehq/chroma`)",
        "",
        f"- **SRC:** `scripts/chroma.py` (`sha256:{src_hash}`)",
        f"- **Trace head:** `{head}`",
        f"- **Protocol:** Janeway Protocol 2 (`real`, `again`, `sham`, named `mutants`)",
        "",
        "## Claims",
        "",
    ]
    for sc in spec_claims:
        mut_str = ", ".join(f"`{k}={v['verdict']}`" for k, v in sc["mutants"].items())
        md_lines.extend(
            [
                f"### `{sc['id']}` — **{sc['status'].upper()}** (`{sc['outcome']}`)",
                f"- **Rule ref:** `{sc['rule_ref']}`",
                f"- **Formula:** `{sc['formula']}`",
                f"- **Check:** `janeway/checks/{sc['check']}` (`real={sc['real']['verdict']}`, `again={sc['again']['verdict']}`, `sham={sc['sham']['verdict']}`)",
                f"- **Mutants:** {mut_str}",
                "",
            ]
        )
    md_lines.extend(
        [
            "## Unfalsifiable Offline (Explicit Boundary, `E1`)",
            "",
            "- `E_live_x_qaptuur_transcode` — **UNFALSIFIABLE** offline (requires live X account upload + re-probe).",
            "",
        ]
    )
    SPEC_MD.write_text("\n".join(md_lines), encoding="utf-8")
    return spec


def audit_trace() -> dict[str, Any]:
    lines = [ln for ln in TRACE_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    prev = GENESIS
    verdicts_checked = 0
    for idx, line in enumerate(lines, 1):
        parts = line.split(" ", 2)
        if len(parts) != 3:
            raise RuntimeError(f"trace line {idx} malformed")
        h, p, payload = parts
        if p != prev:
            raise RuntimeError(f"trace chain broken at line {idx}: prev={p} != {prev}")
        expected = hashlib.sha256(f"{p} {payload}".encode("utf-8")).hexdigest()
        if h != expected:
            raise RuntimeError(f"trace hash mismatch at line {idx}: {h} != {expected}")
        if payload.startswith("verdict "):
            obj = json.loads(payload[len("verdict ") :])
            rederived = outcome2(obj["real"], obj["again"], obj["sham"], list(obj["mutants"].values()))
            if rederived != obj["outcome"]:
                raise RuntimeError(f"outcome mismatch for {obj['claim']}: recorded={obj['outcome']} rederived={rederived}")
            verdicts_checked += 1
        prev = h

    spec = json.loads(SPEC_JSON.read_text(encoding="utf-8"))
    if spec.get("trace_head") != prev:
        raise RuntimeError(f"spec.json trace_head {spec.get('trace_head')} != trace tail {prev}")
    return {"audit": "ok", "lines_verified": len(lines), "verdicts_rederived": verdicts_checked, "trace_head": prev}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="membrane", description="Janeway Protocol 2/3 falsification membrane")
    parser.add_argument("action", choices=["run", "audit"])
    args = parser.parse_args(argv)
    if args.action == "run":
        spec = run_membrane()
        print(json.dumps({"trace_head": spec["trace_head"], "claims": {c["id"]: c["status"] for c in spec["claims"]}}, indent=2))
        return 0 if all(c["status"] == "corroborated" for c in spec["claims"]) else 1
    out = audit_trace()
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
