import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import chroma  # noqa: E402


class TestChromaEngram(unittest.TestCase):
    def test_fol_z3_verification(self):
        res = subprocess.run([sys.executable, str(ROOT / "check.py")], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
        self.assertIn("0 tautologies, 0 redundant", res.stdout)
        self.assertIn("non-vacuous", res.stdout)
        self.assertIn("soundness: static_still(r) entails refused(r)", res.stdout)

    def test_srgb_lms_roundtrip_and_isoluminance(self):
        for hx in ("#FF0000", "#00FFFF", "#0000FF", "#BCBCBC", "#FFA0BD", "#00D3BA"):
            lin = chroma.hex_to_linear_rgb(hx)
            back = chroma.lms_to_linear_rgb(chroma.linear_rgb_to_lms(lin))
            for a, b in zip(lin, back):
                self.assertAlmostEqual(a, b, places=6)

        pal = chroma.compute_palette()
        lm = pal["isoluminant_L_minus_M_parvocellular"]
        self.assertAlmostEqual(lm["Y_positive"], lm["Y_negative"], delta=0.005)
        self.assertAlmostEqual(lm["positive_weber_lms"][2], 0.0, places=3)
        self.assertAlmostEqual(lm["negative_weber_lms"][2], 0.0, places=3)
        self.assertGreater(lm["positive_weber_lms"][0], 0.09)

        s_ax = pal["isoluminant_S_minus_LM_koniocellular"]
        self.assertAlmostEqual(s_ax["positive_weber_lms"][0], 0.0, places=3)
        self.assertAlmostEqual(s_ax["positive_weber_lms"][1], 0.0, places=3)
        self.assertGreater(s_ax["positive_weber_lms"][2], 0.80)

    def test_audit_refuses_static_gray_and_solid_blue(self):
        with tempfile.TemporaryDirectory() as tmp:
            gray = Path(tmp) / "gray.png"
            Image.new("RGB", (160, 160), (90, 90, 90)).save(gray)
            res_gray = chroma.audit_media(gray)
            self.assertEqual(res_gray["verdict"], "REFUSE")
            self.assertIn("C1_LGN_PARVO_INSUFFICIENT", res_gray["refusal_codes"])
            self.assertIn("C4_STATIC_STILL_FORBIDDEN", res_gray["refusal_codes"])

            blue = Path(tmp) / "solid_blue.png"
            Image.new("RGB", (160, 160), (0, 0, 255)).save(blue)
            res_blue = chroma.audit_media(blue)
            self.assertEqual(res_blue["verdict"], "REFUSE")
            self.assertIn("C5_MELANOPSIN_ADAPTATION_RISK", res_blue["refusal_codes"])

    def test_grade_x_hlg_and_audit_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            # Generate 2s moving high-chroma opponent-color reel (cyan sky + moving crimson arch + white highlights)
            for idx in range(20):
                im = Image.new("RGB", (320, 180), (0, 213, 255))  # #00D5FF melanopic cyan-blue
                draw = ImageDraw.Draw(im)
                shift = idx * 14
                # Moving crimson/red foreground bands for strong L-M opposition + optical flow
                draw.rectangle([(shift % 320) - 60, 90, (shift % 320) + 120, 180], fill=(255, 16, 16))
                draw.rectangle([((shift + 160) % 320) - 40, 110, ((shift + 160) % 320) + 90, 180], fill=(255, 110, 0))
                # Bright white architectural rim for HLG highlight headroom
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
            graded = chroma.grade_video(src, out_x, target="x-hlg")
            stream = graded["stream"]
            self.assertEqual(stream["codec_name"], "h264")
            self.assertEqual(stream["pix_fmt"], "yuv420p")
            self.assertEqual(stream["color_primaries"], "bt2020")
            self.assertEqual(stream["color_transfer"], "arib-std-b67")
            self.assertEqual(stream["color_space"], "bt2020nc")
            self.assertTrue(Path(graded["sdr_sibling"]).exists())

            audit = chroma.audit_media(out_x)
            self.assertEqual(audit["verdict"], "PASS", msg=audit)
            self.assertEqual(audit["refusal_codes"], [])
            self.assertTrue(audit["predicates"]["h264_8bit_hlg"])

            # Removing SDR sibling must flip verdict to REFUSE with C8
            Path(graded["sdr_sibling"]).unlink()
            audit_no_sdr = chroma.audit_media(out_x)
            self.assertEqual(audit_no_sdr["verdict"], "REFUSE")
            self.assertIn("C8_MISSING_SDR_SIBLING", audit_no_sdr["refusal_codes"])


if __name__ == "__main__":
    unittest.main()
