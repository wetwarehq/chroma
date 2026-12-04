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
    img = Path(tmp) / "probe.png"
    Image.new("RGB", (64, 64), (255, 0, 0)).save(img)
    ev = mod.audit_media_evidence(img)
    tampered = dict(ev)
    tampered["normalized_result"] = dict(ev["normalized_result"], verdict="TAMPERED")

    caught_tamper = False
    try:
        mod.verify_evidence_record(tampered)
    except mod.ChromaError as e:
        caught_tamper = e.payload.get("code") == "integrity_mismatch"

    empty = mod.build_obligation_ledger({"evidence_format": 2, "records": [], "cases": []})
    empty_unknown = empty.get("overall_status") == "unknown"

    if caught_tamper and empty_unknown:
        print(json.dumps({"verdict": "pass", "witness": {"caught_tamper": True, "empty_status": empty["overall_status"]}}))
    else:
        print(json.dumps({"verdict": "fail", "witness": {"caught_tamper": caught_tamper, "empty_status": empty.get("overall_status")}}))
