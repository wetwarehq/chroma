import importlib.util
import json
import os
import tempfile
from pathlib import Path
from PIL import Image

src_path = Path(os.environ["JANEWAY_SRC"]) / "chroma.py"
spec = importlib.util.spec_from_file_location("chroma_target", src_path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as tmp:
    blue = Path(tmp) / "solid_blue.png"
    Image.new("RGB", (160, 160), (0, 0, 255)).save(blue)
    ev = mod.audit_media_evidence(blue)
    codes = ev["normalized_result"]["refusal_codes"]
    err = ev["normalized_result"].get("error_contract", {})
    ok_still = "C4_STATIC_STILL_FORBIDDEN" in codes
    ok_blue = "C5_MELANOPSIN_ADAPTATION_RISK" in codes
    ok_err = err.get("code") == "audit_refused" and bool(err.get("remediation", {}).get("action"))
    if ok_still and ok_blue and ok_err:
        print(json.dumps({"verdict": "pass", "witness": {"refusal_codes": codes}}))
    else:
        print(json.dumps({"verdict": "fail", "witness": {"ok_still": ok_still, "ok_blue": ok_blue, "ok_err": ok_err, "codes": codes}}))
