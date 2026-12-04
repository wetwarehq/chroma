import importlib.util
import json
import os
from pathlib import Path

src_path = Path(os.environ["JANEWAY_SRC"]) / "chroma.py"
spec = importlib.util.spec_from_file_location("chroma_target", src_path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

pal = mod.compute_palette()
lm = pal["isoluminant_L_minus_M_parvocellular"]
dy = abs(lm["Y_positive"] - lm["Y_negative"])
ds = abs(lm["positive_weber_lms"][2])
dl = lm["positive_weber_lms"][0]
dm = lm["positive_weber_lms"][1]

if dy < 1e-3 and ds < 1e-3 and dl > 0.08 and dm < -0.05:
    print(json.dumps({"verdict": "pass", "witness": {"Y_pos": lm["Y_positive"], "Y_neg": lm["Y_negative"], "dL": dl, "dM": dm}}))
else:
    print(json.dumps({"verdict": "fail", "witness": {"dy": dy, "ds": ds, "dL": dl, "dM": dm}}))
