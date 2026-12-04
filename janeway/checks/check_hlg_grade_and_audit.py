import importlib.util
import json
import os
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw

src_path = Path(os.environ["JANEWAY_SRC"]) / "chroma.py"
spec = importlib.util.spec_from_file_location("chroma_target", src_path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    for idx in range(16):
        im = Image.new("RGB", (240, 140), (0, 213, 255))
        draw = ImageDraw.Draw(im)
        s = idx * 14
        draw.rectangle([(s % 240) - 40, 70, (s % 240) + 90, 140], fill=(255, 16, 16))
        draw.rectangle([((s + 110) % 240) - 30, 15, ((s + 110) % 240) + 45, 60], fill=(255, 255, 255))
        im.save(d / f"f_{idx:03d}.png")
    src = d / "in.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-framerate", "10", "-i", str(d / "f_%03d.png"),
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(src)],
        check=True,
    )
    out = d / "out_x.mp4"
    g = mod.grade_video_evidence(src, out, target="x-hlg")
    st = g["normalized_result"]["stream"]
    ev = mod.audit_media_evidence(out)
    ok_tags = st.get("color_primaries") == "bt2020" and st.get("color_transfer") == "arib-std-b67"
    ok_pass = ev["normalized_result"]["verdict"] == "PASS"
    if ok_tags and ok_pass:
        print(json.dumps({"verdict": "pass", "witness": {"primaries": st.get("color_primaries"), "transfer": st.get("color_transfer"), "verdict": ev["normalized_result"]["verdict"]}}))
    else:
        print(json.dumps({"verdict": "fail", "witness": {"ok_tags": ok_tags, "ok_pass": ok_pass, "codes": ev["normalized_result"]["refusal_codes"]}}))
