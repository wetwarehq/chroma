import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import chroma  # noqa: E402


class TestChromaEngramREA(unittest.TestCase):
    def test_fol_z3_verification(self):
        res = subprocess.run([sys.executable, str(ROOT / "check.py")], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
        self.assertIn("17 rules: 0 tautologies, 0 redundant, 17 stand", res.stdout)
        self.assertIn("soundness: missing_evidence(o) entails ~obligation_closed(o) & status_unknown(o)", res.stdout)
        self.assertIn("soundness: static_still(r) entails has_error_code(r) & has_remediation(r)", res.stdout)

    def test_janeway_membrane_corroboration_and_offline_audit(self):
        res_run = subprocess.run([sys.executable, str(ROOT / "janeway" / "membrane.py"), "run"], capture_output=True, text=True)
        self.assertEqual(res_run.returncode, 0, msg=res_run.stdout + res_run.stderr)
        res_audit = subprocess.run([sys.executable, str(ROOT / "janeway" / "membrane.py"), "audit"], capture_output=True, text=True)
        self.assertEqual(res_audit.returncode, 0, msg=res_audit.stdout + res_audit.stderr)
        audit_obj = json.loads(res_audit.stdout)
        self.assertEqual(audit_obj["audit"], "ok")
        self.assertGreaterEqual(audit_obj["verdicts_rederived"], 4)

    def test_srgb_lms_roundtrip_and_exact_isoluminance(self):
        for hx in ("#FF0000", "#00FFFF", "#0000FF", "#BCBCBC", "#FFA0BD", "#00D3BA"):
            lin = chroma.hex_to_linear_rgb(hx)
            back = chroma.lms_to_linear_rgb(chroma.linear_rgb_to_lms(lin))
            for a, b in zip(lin, back):
                self.assertAlmostEqual(a, b, places=6)

        pal = chroma.compute_palette()
        lm = pal["isoluminant_L_minus_M_parvocellular"]
        self.assertAlmostEqual(lm["Y_positive"], lm["Y_negative"], places=4)
        self.assertAlmostEqual(lm["positive_weber_lms"][2], 0.0, places=3)
        self.assertGreater(lm["positive_weber_lms"][0], 0.10)

        s_ax = pal["isoluminant_S_minus_LM_koniocellular"]
        self.assertAlmostEqual(s_ax["positive_weber_lms"][0], 0.0, places=3)
        self.assertAlmostEqual(s_ax["positive_weber_lms"][1], 0.0, places=3)
        self.assertGreater(s_ax["positive_weber_lms"][2], 0.80)

    def test_rea_error_contract_on_unrecognized_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "junk.bin"
            bad.write_bytes(b"NOT_A_MEDIA_HEADER_1234567890")
            with self.assertRaises(chroma.ChromaError) as ctx:
                chroma.audit_media_evidence(bad)
            err = ctx.exception.payload
            self.assertEqual(err["code"], "unsupported_target")
            self.assertIn("action", err["remediation"])
            self.assertIn("leading_bytes_hex", err["details"])
            self.assertIn("artifact_sha256", err["details"])

            missing = Path(tmp) / "does_not_exist.mp4"
            with self.assertRaises(chroma.ChromaError) as ctx2:
                chroma.probe_video_evidence(missing)
            self.assertEqual(ctx2.exception.payload["code"], "invalid_input")

    def test_grade_audit_compare_and_obligation_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # 1. Positive fixture: 2s moving high-chroma opponent reel graded to x-hlg + SDR sibling
            for idx in range(20):
                im = Image.new("RGB", (320, 180), (0, 213, 255))
                draw = ImageDraw.Draw(im)
                shift = idx * 14
                draw.rectangle([(shift % 320) - 60, 90, (shift % 320) + 120, 180], fill=(255, 16, 16))
                draw.rectangle([((shift + 160) % 320) - 40, 110, ((shift + 160) % 320) + 90, 180], fill=(255, 110, 0))
                draw.rectangle([(shift * 2) % 280, 20, ((shift * 2) % 280) + 60, 75], fill=(255, 255, 255))
                im.save(tmp_dir / f"f_{idx:03d}.png")

            src = tmp_dir / "input_sdr.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-framerate", "10", "-i", str(tmp_dir / "f_%03d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    str(src),
                ],
                check=True,
            )

            out_x = tmp_dir / "reel_x_hlg.mp4"
            grade_ev = chroma.grade_video_evidence(src, out_x, target="x-hlg")
            chroma.verify_evidence_record(grade_ev)
            self.assertEqual(grade_ev["normalized_result"]["stream"]["color_transfer"], "arib-std-b67")

            ev_pass = chroma.audit_media_evidence(out_x)
            chroma.verify_evidence_record(ev_pass)
            self.assertEqual(ev_pass["normalized_result"]["verdict"], "PASS", msg=ev_pass)
            self.assertEqual(ev_pass["normalized_result"]["refusal_codes"], [])

            # Summary projection retains parent_evidence_id
            summary = chroma.project_summary(ev_pass)
            self.assertEqual(summary["parent_evidence_id"], ev_pass["evidence_id"])
            self.assertEqual(summary["detail"], "summary")

            # 2. Negative fixtures: SDR input (no HLG/no sibling), static solid blue (C4+C5)
            ev_sdr = chroma.audit_media_evidence(src)
            self.assertEqual(ev_sdr["normalized_result"]["verdict"], "REFUSE")
            self.assertIn("C2_PULVINAR_HLG_OR_MELANOPIC_MISSING", ev_sdr["normalized_result"]["refusal_codes"])
            self.assertIn("error_contract", ev_sdr["normalized_result"])

            blue = tmp_dir / "solid_blue.png"
            Image.new("RGB", (160, 160), (0, 0, 255)).save(blue)
            ev_blue = chroma.audit_media_evidence(blue)
            self.assertEqual(ev_blue["normalized_result"]["verdict"], "REFUSE")
            self.assertIn("C4_STATIC_STILL_FORBIDDEN", ev_blue["normalized_result"]["refusal_codes"])
            self.assertIn("C5_MELANOPSIN_ADAPTATION_RISK", ev_blue["normalized_result"]["refusal_codes"])

            # 3. Differential compare without re-running ffmpeg
            cmp_ev = chroma.compare_evidence_records(ev_sdr, ev_pass)
            chroma.verify_evidence_record(cmp_ev)
            self.assertIn("true_hlg_signal", cmp_ev["normalized_result"]["predicates_gained"])
            self.assertEqual(cmp_ev["source_evidence_ids"], [ev_sdr["evidence_id"], ev_pass["evidence_id"]])

            # 4. Tampering detection
            tampered = dict(ev_pass)
            tampered["normalized_result"] = dict(ev_pass["normalized_result"], verdict="TAMPERED")
            with self.assertRaises(chroma.ChromaError) as t_ctx:
                chroma.compare_evidence_records(tampered, ev_sdr)
            self.assertEqual(t_ctx.exception.payload["code"], "integrity_mismatch")

            # 5. Empty ledger returns unknown (E3)
            empty_ledger = chroma.build_obligation_ledger({"evidence_format": 2, "records": [], "cases": []})
            self.assertEqual(empty_ledger["overall_status"], "unknown")

            # 6. Full local bundle closes static obligations while keeping live X-Qaptuur open (E1, E2)
            malformed_ev = chroma.build_evidence(
                operation="audit",
                authority="error-contract-malformed",
                artifact=None,
                normalized_result={"code": "unsupported_target"},
                epistemic={"observed": ["rejected non-media bytes"], "derived": [], "inferred": [], "unknown": []},
                limitations=[],
                unknowns=[],
            )
            bundle = {
                "evidence_format": 2,
                "records": [ev_pass, ev_sdr, ev_blue, malformed_ev],
                "cases": [
                    {"obligation_id": "chroma.signal.hlg-bt2020", "case_kind": "positive", "evidence_id": ev_pass["evidence_id"], "passed": True},
                    {"obligation_id": "chroma.signal.hlg-bt2020", "case_kind": "negative", "evidence_id": ev_sdr["evidence_id"], "passed": True},
                    {"obligation_id": "chroma.signal.hlg-bt2020", "case_kind": "malformed", "evidence_id": malformed_ev["evidence_id"], "passed": True},
                    {"obligation_id": "chroma.signal.sdr-sibling", "case_kind": "positive", "evidence_id": ev_pass["evidence_id"], "passed": True},
                    {"obligation_id": "chroma.signal.sdr-sibling", "case_kind": "negative", "evidence_id": ev_sdr["evidence_id"], "passed": True},
                    {"obligation_id": "chroma.color.opponent-and-adaptation", "case_kind": "positive", "evidence_id": ev_pass["evidence_id"], "passed": True},
                    {"obligation_id": "chroma.color.opponent-and-adaptation", "case_kind": "negative", "evidence_id": ev_blue["evidence_id"], "passed": True},
                    {"obligation_id": "chroma.motion.optical-flow", "case_kind": "positive", "evidence_id": ev_pass["evidence_id"], "passed": True},
                    {"obligation_id": "chroma.motion.optical-flow", "case_kind": "negative", "evidence_id": ev_blue["evidence_id"], "passed": True},
                ],
            }
            ledger = chroma.build_obligation_ledger(bundle)
            by_id = {o["obligation_id"]: o for o in ledger["obligations"]}
            self.assertEqual(by_id["chroma.signal.hlg-bt2020"]["status"], "closed")
            self.assertEqual(by_id["chroma.signal.sdr-sibling"]["status"], "closed")
            self.assertEqual(by_id["chroma.color.opponent-and-adaptation"]["status"], "closed")
            self.assertEqual(by_id["chroma.motion.optical-flow"]["status"], "closed")
            self.assertEqual(by_id["chroma.platform.x-qaptuur-live"]["status"], "open")
            self.assertEqual(ledger["overall_status"], "open")

            # 7. Stale owner digest rejection
            stale_rec = dict(ev_pass, owner_sha256="0" * 64)
            stale_rec["evidence_id"] = chroma.compute_evidence_id(stale_rec)
            stale_ledger = chroma.build_obligation_ledger({
                "evidence_format": 2,
                "records": [stale_rec],
                "cases": [{"obligation_id": "chroma.motion.optical-flow", "case_kind": "positive", "evidence_id": stale_rec["evidence_id"], "passed": True}],
            })
            stale_mot = {o["obligation_id"]: o for o in stale_ledger["obligations"]}["chroma.motion.optical-flow"]
            self.assertEqual(stale_mot["status"], "open")
            self.assertTrue(any(r.startswith("stale_owner_digest:") for r in stale_mot["open_reasons"]))


if __name__ == "__main__":
    unittest.main()
