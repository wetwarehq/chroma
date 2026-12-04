# SPEC* — Janeway Falsification Report (`wetwarehq/chroma`)

- **SRC:** `scripts/chroma.py` (`sha256:ebfa3a274d78fea6b5f3cb315153895bb679cbfd36141c1495e202f771c0261c`)
- **Trace head:** `aa0701d6cc5849a35144fd172d543b5fbf7bfb2e0f2ae61459f507c409912fde`
- **Protocol:** Janeway Protocol 2 (`real`, `again`, `sham`, named `mutants`)

## Claims

### `C_iso_lm_exact` — **CORROBORATED** (`corroborates`)
- **Rule ref:** `C1`
- **Formula:** `forall r. (has_lm_contrast(r) & midtone_fill_ok(r)) -> lgn_parvo_driven(r)`
- **Check:** `janeway/checks/check_isoluminance.py` (`real=pass`, `again=pass`, `sham=error`)
- **Mutants:** `M1_break_isoluminance_sign=fail`

### `C_static_still_refused` — **CORROBORATED** (`corroborates`)
- **Rule ref:** `C4,E4`
- **Formula:** `forall r. static_still(r) -> ~sc_striatal_driven(r)`
- **Check:** `janeway/checks/check_static_and_blue_refusal.py` (`real=pass`, `again=pass`, `sham=error`)
- **Mutants:** `M2_allow_static_still=fail`, `M3_disable_blue_guard=pass`

### `E_tamper_and_empty_ledger` — **CORROBORATED** (`corroborates`)
- **Rule ref:** `E2,E3`
- **Formula:** `forall o. missing_evidence(o) -> (~has_evidence_id(o) & status_unknown(o))`
- **Check:** `janeway/checks/check_rea_integrity_and_ledger.py` (`real=pass`, `again=pass`, `sham=error`)
- **Mutants:** `M4_bypass_tamper_check=fail`, `M5_close_empty_ledger=fail`

### `C_hlg_bt2020_roundtrip` — **CORROBORATED** (`corroborates`)
- **Rule ref:** `C2,C7,C8,C9`
- **Formula:** `forall v. true_hlg_signal(v) -> has_sdr_sibling(v)`
- **Check:** `janeway/checks/check_hlg_grade_and_audit.py` (`real=pass`, `again=pass`, `sham=error`)
- **Mutants:** `M6_drop_bt2020_tag=fail`

## Unfalsifiable Offline (Explicit Boundary, `E1`)

- `E_live_x_qaptuur_transcode` — **UNFALSIFIABLE** offline (requires live X account upload + re-probe).
