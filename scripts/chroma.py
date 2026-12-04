#!/usr/bin/env python3
"""
First-principles color-theoretic reel engine for the `chroma` engram,
framed under `reverse-engineer-anything` (`morluto/rea`) evidence-first discipline
and bounded by `wetwareorg/janeway` Protocol 2/3 falsification checks.

Subcommands:
  palette       Derive sRGB / HPE-LMS cone-opponent color codes from IEC 61966-2-1 physics.
  probe         Inspect container magic, SHA-256, and bitstream VUI tags (static Evidence).
  audit         Audit image/video pixels, motion, and VUI against `rules.fol` (Evidence v2).
  grade         Convert BT.709 SDR video via linear light into BT.2020 HLG + SDR sibling.
  compare       Compare two authenticated Evidence records without re-running producers.
  steer         Reduce an image to one steering line for a text-to-image engine.
"""
from __future__ import annotations

import argparse
import colorsys
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image

EVIDENCE_FORMAT = 2

# IEC 61966-2-1 sRGB -> CIE XYZ (D65)
M_SRGB_XYZ = (
    (0.4124564, 0.3575761, 0.1804375),
    (0.2126729, 0.7151522, 0.0721750),
    (0.0193339, 0.1191920, 0.9503041),
)
# Hunt-Pointer-Estevez (D65 normalized) CIE XYZ -> LMS
M_XYZ_LMS = (
    (0.4002, 0.7076, -0.0808),
    (-0.2263, 1.1653, 0.0457),
    (0.0000, 0.0000, 0.9182),
)


def _matmul3(a, b):
    return tuple(
        tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3))
        for i in range(3)
    )


def _matvec3(m, v):
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def _inv3(m):
    a, b, c = m[0]
    d, e, f = m[1]
    g, h, i = m[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return (
        ((e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det),
        ((f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det),
        ((d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det),
    )


M_RGB_LMS = _matmul3(M_XYZ_LMS, M_SRGB_XYZ)
M_LMS_RGB = _inv3(M_RGB_LMS)
M_LMS_XYZ = _inv3(M_XYZ_LMS)
# Exact CIE luminance Y weights in HPE-LMS space (middle row of inv(M_XYZ_LMS))
Y_WEIGHTS_LMS = M_LMS_XYZ[1]


# ---------- REA Error Contract (E4) ----------
class ChromaError(Exception):
    def __init__(
        self,
        code: str,
        category: str,
        message: str,
        remediation_action: str,
        retryable: bool = False,
        retry_class: str = "change_first",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.payload = {
            "code": code,
            "category": category,
            "message": message,
            "retryable": retryable,
            "retry_class": retry_class,
            "remediation": {"action": remediation_action},
            "details": details or {},
        }


def make_refusal_contract(refusal_codes: list[str], path: str) -> dict[str, Any]:
    return {
        "code": "audit_refused",
        "category": "policy_refusal",
        "message": f"Audit refused {path} with {len(refusal_codes)} violated FOL rule(s).",
        "retryable": False,
        "retry_class": "change_first",
        "remediation": {
            "action": "Resolve each refusal_code in rules.fol (palette contrast, kinetic motion, linear BT.2020 HLG grade, and SDR sibling) and re-run audit."
        },
        "details": {"refusal_codes": refusal_codes},
    }


# ---------- REA Artifact Identity & Evidence Commitments ----------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def owner_sha256() -> str:
    return sha256_file(Path(__file__).resolve())


def sniff_artifact(path: Path) -> dict[str, Any]:
    raw_str = str(path)
    if not raw_str or "\x00" in raw_str:
        raise ChromaError(
            "invalid_input",
            "invalid_input",
            "Path must be non-empty and contain no NUL bytes.",
            "Supply a valid local file path.",
        )
    if not path.exists() or not path.is_file():
        raise ChromaError(
            "invalid_input",
            "invalid_input",
            f"Target file does not exist: {path}",
            "Verify the file path exists and retry.",
            details={"path": str(path)},
        )
    size = path.stat().st_size
    with path.open("rb") as f:
        head = f.read(16)
    digest = sha256_file(path)
    if size < 4:
        raise ChromaError(
            "unsupported_target",
            "unsupported_target",
            f"File is too short ({size} bytes) to contain a recognized media header.",
            "Supply a complete image (PNG/JPEG/WebP) or ISO-BMFF video (MP4/MOV).",
            details={
                "path": str(path),
                "byte_length": size,
                "artifact_sha256": digest,
                "leading_bytes_hex": head.hex(),
            },
        )
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        magic, kind = "png", "image"
    elif head.startswith(b"\xff\xd8\xff"):
        magic, kind = "jpeg", "image"
    elif head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        magic, kind = "webp", "image"
    elif len(head) >= 12 and head[4:8] == b"ftyp":
        brand = head[8:12].decode("ascii", errors="replace").strip()
        magic, kind = f"isobmff:{brand}", "video"
    elif head.startswith(b"\x1a\x45\xdf\xa3"):
        magic, kind = "matroska", "video"
    else:
        raise ChromaError(
            "unsupported_target",
            "unsupported_target",
            "Unrecognized media container magic bytes.",
            "Inspect details.leading_bytes_hex and convert to PNG/JPEG/WebP or MP4/MOV before auditing.",
            details={
                "path": str(path),
                "byte_length": size,
                "artifact_sha256": digest,
                "leading_bytes_hex": head.hex(),
            },
        )
    return {
        "path": str(path),
        "artifact_sha256": digest,
        "byte_length": size,
        "container_magic": magic,
        "media_kind": kind,
        "leading_bytes_hex": head.hex(),
    }


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def compute_evidence_id(record_without_id: dict[str, Any]) -> str:
    payload = {k: v for k, v in record_without_id.items() if k != "evidence_id"}
    return "ev_" + hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()[:16]


def build_evidence(
    operation: str,
    authority: str,
    artifact: dict[str, Any] | None,
    normalized_result: dict[str, Any],
    epistemic: dict[str, list[str]],
    limitations: list[str],
    unknowns: list[str],
    source_evidence_ids: list[str] | None = None,
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "evidence_format": EVIDENCE_FORMAT,
        "operation": operation,
        "authority": authority,
        "owner_sha256": owner_sha256(),
        "artifact": artifact,
        "source_evidence_ids": source_evidence_ids or [],
        "normalized_result": normalized_result,
        "epistemic": epistemic,
        "limitations": limitations,
        "unknowns": unknowns,
    }
    rec["evidence_id"] = compute_evidence_id(rec)
    return rec


def verify_evidence_record(rec: dict[str, Any], label: str = "evidence") -> None:
    if not isinstance(rec, dict) or rec.get("evidence_format") != EVIDENCE_FORMAT:
        raise ChromaError(
            "invalid_input",
            "invalid_input",
            f"{label} is not a valid evidence_format={EVIDENCE_FORMAT} record.",
            "Generate the Evidence file with `chroma.py audit|probe|grade --evidence-output ...`.",
        )
    expected = compute_evidence_id(rec)
    actual = rec.get("evidence_id")
    if actual != expected:
        raise ChromaError(
            "integrity_mismatch",
            "integrity_mismatch",
            f"Evidence commitment mismatch on {label}: expected {expected}, got {actual}.",
            "Re-export an unmodified Evidence record from the producer; never hand-edit Evidence JSON.",
            retryable=False,
            retry_class="never",
            details={"expected_evidence_id": expected, "actual_evidence_id": actual},
        )


def project_summary(rec: dict[str, Any]) -> dict[str, Any]:
    nr = rec.get("normalized_result", {})
    summary_nr = {
        k: nr[k]
        for k in ("verdict", "refusal_codes", "error_contract", "target", "output", "sdr_sibling")
        if k in nr
    }
    if "metrics" in nr and isinstance(nr["metrics"], dict):
        summary_nr["metrics_summary"] = {
            k: nr["metrics"][k]
            for k in ("hi_sat_pct", "mean_Y", "p95_Y", "lm_span_p5_p95", "mean_frame_diff")
            if k in nr["metrics"]
        }
    return {
        "evidence_format": rec["evidence_format"],
        "detail": "summary",
        "parent_evidence_id": rec["evidence_id"],
        "operation": rec["operation"],
        "authority": rec["authority"],
        "owner_sha256": rec["owner_sha256"],
        "artifact_sha256": (rec.get("artifact") or {}).get("artifact_sha256"),
        "normalized_result": summary_nr,
        "unknowns_count": len(rec.get("unknowns", [])),
    }


# ---------- First-Principles Colorimetry ----------
def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def linear_rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(round(linear_to_srgb(x) * 255) for x in rgb))


def hex_to_linear_rgb(hx: str) -> tuple[float, float, float]:
    hx = hx.lstrip("#")
    return tuple(srgb_to_linear(int(hx[i : i + 2], 16) / 255.0) for i in (0, 2, 4))


def linear_rgb_to_lms(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    return _matvec3(M_RGB_LMS, rgb)


def lms_to_linear_rgb(lms: tuple[float, float, float]) -> tuple[float, float, float]:
    return _matvec3(M_LMS_RGB, lms)


def linear_luminance(rgb: tuple[float, float, float]) -> float:
    return 0.2126729 * rgb[0] + 0.7151522 * rgb[1] + 0.0721750 * rgb[2]


def derive_isoluminant_pair(dl: float, dm: float, ds: float) -> dict[str, Any]:
    base = (0.5, 0.5, 0.5)
    lms0 = linear_rgb_to_lms(base)
    drgb = lms_to_linear_rgb((dl, dm, ds))
    tmax, tmin = 1e9, -1e9
    for b, dr in zip(base, drgb):
        if dr > 1e-12:
            tmax = min(tmax, (1.0 - b) / dr)
            tmin = max(tmin, (0.0 - b) / dr)
        elif dr < -1e-12:
            tmax = min(tmax, (0.0 - b) / dr)
            tmin = max(tmin, (1.0 - b) / dr)
    rgb_pos = tuple(base[k] + tmax * drgb[k] for k in range(3))
    rgb_neg = tuple(base[k] + tmin * drgb[k] for k in range(3))
    lms_pos = tuple(lms0[k] + tmax * d for k, d in enumerate((dl, dm, ds)))
    lms_neg = tuple(lms0[k] + tmin * d for k, d in enumerate((dl, dm, ds)))
    return {
        "mid_gray": linear_rgb_to_hex(base),
        "positive_hex": linear_rgb_to_hex(rgb_pos),
        "negative_hex": linear_rgb_to_hex(rgb_neg),
        "positive_weber_lms": [round((lms_pos[k] - lms0[k]) / lms0[k], 4) for k in range(3)],
        "negative_weber_lms": [round((lms_neg[k] - lms0[k]) / lms0[k], 4) for k in range(3)],
        "Y_positive": round(linear_luminance(rgb_pos), 4),
        "Y_negative": round(linear_luminance(rgb_neg), 4),
    }


def compute_palette() -> dict[str, Any]:
    lm_iso = derive_isoluminant_pair(Y_WEIGHTS_LMS[1], -Y_WEIGHTS_LMS[0], 0.0)
    s_iso = derive_isoluminant_pair(0.0, 0.0, 1.0)
    anchors = {}
    for label, hx in (
        ("multi_pathway_red", "#FF0000"),
        ("multi_pathway_cyan", "#00FFFF"),
        ("melanopic_blue_led", "#0000FF"),
        ("melanopic_473nm_approx", "#00B2FF"),
        ("melanopic_480nm_approx", "#00D5FF"),
    ):
        lin = hex_to_linear_rgb(hx)
        l_val, m_val, s_val = linear_rgb_to_lms(lin)
        anchors[label] = {
            "hex": hx,
            "Y": round(linear_luminance(lin), 4),
            "LMS": [round(l_val, 4), round(m_val, 4), round(s_val, 4)],
            "L_minus_M": round(l_val - m_val, 4),
        }
    return {
        "isoluminant_L_minus_M_parvocellular": lm_iso,
        "isoluminant_S_minus_LM_koniocellular": s_iso,
        "anchors": anchors,
    }


# ---------- Static Video Probe & Pixel Analysis ----------
def _ffprobe_stream(path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_name,profile,pix_fmt,width,height,r_frame_rate,duration,color_primaries,color_transfer,color_space,color_range",
        "-of",
        "json",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise ChromaError(
            "execution_failure",
            "execution_failure",
            f"ffprobe failed: {res.stderr.strip()}",
            "Confirm the input is a valid, non-truncated video container.",
            details={"path": str(path)},
        )
    streams = json.loads(res.stdout).get("streams", [])
    if not streams:
        raise ChromaError(
            "unsupported_target",
            "unsupported_target",
            f"No video stream found in {path}.",
            "Provide a container with at least one video stream.",
            details={"path": str(path)},
        )
    return streams[0]


def probe_video_evidence(path: Path) -> dict[str, Any]:
    art = sniff_artifact(path)
    if art["media_kind"] != "video":
        raise ChromaError(
            "unsupported_target",
            "unsupported_target",
            f"probe expects a video container, found {art['container_magic']}.",
            "Run `chroma.py audit` for still images or supply an MP4/MOV video.",
            details=art,
        )
    stream = _ffprobe_stream(path)
    return build_evidence(
        operation="probe",
        authority="static-container-vui",
        artifact=art,
        normalized_result={"stream": stream},
        epistemic={
            "observed": [
                f"container_magic={art['container_magic']}",
                f"codec={stream.get('codec_name')}",
                f"pix_fmt={stream.get('pix_fmt')}",
                f"color_primaries={stream.get('color_primaries', 'absent')}",
                f"color_transfer={stream.get('color_transfer', 'absent')}",
                f"color_space={stream.get('color_space', 'absent')}",
            ],
            "derived": [],
            "inferred": [],
            "unknown": [
                "Live OLED/XDR peak luminance rendered on end-user hardware is not observed statically (E1).",
                "Whether an X upload preserves these tags depends on account X-Qaptuur migration status.",
            ],
        },
        limitations=["Static header/VUI parse only; video frames were not decoded."],
        unknowns=[
            "pixel_colorimetric_distribution_unmeasured",
            "live_platform_transcode_unobserved",
        ],
    )


def _analyze_image(img: Image.Image) -> dict[str, Any]:
    im = img.convert("RGB").resize((160, 160))
    px = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
    n = len(px)
    sats, ys, lm_diffs, s_vals = [], [], [], []
    hi_sat = blue_band = warm_band = chromatic = 0
    vals = []
    for r8, g8, b8 in px:
        r, g, b = r8 / 255.0, g8 / 255.0, b8 / 255.0
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        sats.append(s)
        vals.append(v)
        if s > 0.50:
            hi_sat += 1
        if s > 0.25 and v > 0.15:
            chromatic += 1
            deg = h * 360.0
            if 165.0 <= deg <= 265.0:
                blue_band += 1
            if deg <= 45.0 or deg >= 330.0:
                warm_band += 1
        rl, gl, bl = srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b)
        ys.append(linear_luminance((rl, gl, bl)))
        l_val, m_val, s_val = linear_rgb_to_lms((rl, gl, bl))
        lm_diffs.append(l_val - m_val)
        s_vals.append(s_val)
    ys.sort()
    vals.sort()
    lm_diffs.sort()
    chrom_denom = chromatic or 1
    return {
        "mean_sat": round(sum(sats) / n, 4),
        "hi_sat_pct": round(100.0 * hi_sat / n, 2),
        "mean_Y": round(sum(ys) / n, 4),
        "p95_Y": round(ys[int(0.95 * (n - 1))], 4),
        "mean_V": round(sum(vals) / n, 4),
        "p95_V": round(vals[int(0.95 * (n - 1))], 4),
        "lm_span_p5_p95": round(lm_diffs[int(0.95 * (n - 1))] - lm_diffs[int(0.05 * (n - 1))], 4),
        "mean_S": round(sum(s_vals) / n, 4),
        "melanopic_hue_pct": round(100.0 * blue_band / chrom_denom, 2),
        "warm_hue_pct": round(100.0 * warm_band / chrom_denom, 2),
        "rgb_flat": [c for rgb in px for c in rgb],
    }


def steer(path: Path, limit: int = 140) -> dict[str, Any]:
    """Reduce an image to one steering line for a text-to-image engine.

    The line names only what changes the next image: the light, the two opposing
    color bands, and how saturated the frame is. 140 characters is the whole
    budget, so nothing else is said.
    """
    art = sniff_artifact(path)
    if art["media_kind"] != "image":
        raise ChromaError(
            "unsupported_target",
            "unsupported_target",
            f"steer reads an image, and {path} is {art['container_magic']}.",
            "Pass a PNG, JPEG, or WebP still, or grade the clip with `chroma.py grade`.",
            details=art,
        )
    m = _analyze_image(Image.open(path))

    if m["mean_V"] < 0.30:
        light = "dim light, crushed shadows"
    elif m["p95_V"] > 0.85 and m["mean_V"] > 0.45:
        light = "hard sun, bright midtones, white highlights"
    elif m["mean_V"] > 0.45:
        light = "bright and evenly lit"
    else:
        light = "low light, no highlights"

    # The two bands are named only when each holds a real share of the frame,
    # so a one-color image is not described as an opposition it does not have.
    bands = []
    if m["melanopic_hue_pct"] >= 15.0:
        bands.append("electric cyan and azure")
    if m["warm_hue_pct"] >= 15.0:
        bands.append("crimson and orange")
    if len(bands) == 2:
        color = f"{bands[1]} against {bands[0]}"
    elif len(bands) == 1:
        color = f"{bands[0]} throughout"
    elif m["mean_sat"] < 0.15:
        color = "near gray, almost no color"
    else:
        color = "muted mixed color"

    if m["hi_sat_pct"] >= 60.0:
        grade = "fully saturated"
    elif m["hi_sat_pct"] >= 30.0:
        grade = "saturated"
    else:
        grade = "desaturated"

    line = f"{light}, {color}, {grade}"
    if len(line) > limit:
        raise ChromaError(
            "execution_failure",
            "execution_failure",
            f"Steering line is {len(line)} characters, over the {limit} limit.",
            "Lower the limit only if the template still fits.",
            details={"line": line, "length": len(line)},
        )
    return {
        "line": line,
        "chars": len(line),
        "limit": limit,
        "measured": {
            "mean_Y": m["mean_Y"],
            "mean_V": m["mean_V"],
            "p95_V": m["p95_V"],
            "hi_sat_pct": m["hi_sat_pct"],
            "melanopic_hue_pct": m["melanopic_hue_pct"],
            "warm_hue_pct": m["warm_hue_pct"],
        },
    }


def _extract_video_frames(path: Path, stream: dict[str, Any] | None = None, max_frames: int = 8) -> list[Image.Image]:
    with tempfile.TemporaryDirectory() as tmp:
        out_pat = str(Path(tmp) / "frame_%03d.png")
        is_hlg_2020 = (
            stream is not None
            and stream.get("color_primaries") == "bt2020"
            and stream.get("color_transfer") == "arib-std-b67"
        )
        if is_hlg_2020:
            vf = (
                "fps=2,scale=160:160,"
                "format=gbrpf32le,"
                "zscale=pin=2020:tin=arib-std-b67:min=gbr:rin=full:p=709:t=linear:r=full:npl=1000,"
                "zscale=pin=709:tin=linear:min=gbr:rin=full:t=bt709:r=full:npl=203"
            )
        else:
            vf = "fps=2,scale=160:160"
        cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-vf", vf, "-frames:v", str(max_frames), out_pat]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise ChromaError(
                "execution_failure",
                "execution_failure",
                f"ffmpeg frame extraction failed: {res.stderr.strip()}",
                "Verify the video bitstream is decodable with ffmpeg.",
                details={"path": str(path)},
            )
        return [Image.open(fp).copy() for fp in sorted(Path(tmp).glob("frame_*.png"))]


def audit_media_evidence(path: Path, sdr_sibling: Path | None = None) -> dict[str, Any]:
    art = sniff_artifact(path)
    is_image = art["media_kind"] == "image"
    stream: dict[str, Any] | None = None
    if is_image:
        frames = [Image.open(path)]
    else:
        stream = _ffprobe_stream(path)
        frames = _extract_video_frames(path, stream=stream)
        if not frames:
            raise ChromaError(
                "execution_failure",
                "execution_failure",
                f"No decodable frames found in {path}.",
                "Re-encode or verify video stream integrity.",
                details=art,
            )

    per_frame = [_analyze_image(im) for im in frames]
    mean_motion = 0.0
    if len(per_frame) >= 2:
        diffs = []
        for a, b in zip(per_frame[:-1], per_frame[1:]):
            fa, fb = a["rgb_flat"], b["rgb_flat"]
            diffs.append(sum(abs(x - y) for x, y in zip(fa, fb)) / (len(fa) * 255.0))
        mean_motion = round(sum(diffs) / len(diffs), 4)

    n = len(per_frame)
    metrics: dict[str, Any] = {
        "frames_sampled": n,
        "mean_sat": round(sum(f["mean_sat"] for f in per_frame) / n, 4),
        "hi_sat_pct": round(sum(f["hi_sat_pct"] for f in per_frame) / n, 2),
        "mean_Y": round(sum(f["mean_Y"] for f in per_frame) / n, 4),
        "p95_Y": round(sum(f["p95_Y"] for f in per_frame) / n, 4),
        "lm_span_p5_p95": round(sum(f["lm_span_p5_p95"] for f in per_frame) / n, 4),
        "mean_S": round(sum(f["mean_S"] for f in per_frame) / n, 4),
        "melanopic_hue_pct": round(sum(f["melanopic_hue_pct"] for f in per_frame) / n, 2),
        "warm_hue_pct": round(sum(f["warm_hue_pct"] for f in per_frame) / n, 2),
        "mean_frame_diff": mean_motion,
    }
    if stream is not None:
        metrics["stream"] = stream

    sat_share_ok = metrics["hi_sat_pct"] >= 50.0
    midtone_fill_ok = metrics["mean_Y"] >= 0.05 and metrics["p95_Y"] >= 0.25
    has_lm_contrast = metrics["lm_span_p5_p95"] >= 0.08
    has_melanopic_band = metrics["melanopic_hue_pct"] >= 10.0 or metrics["mean_S"] >= 0.09
    hyper_chromatic = sat_share_ok and midtone_fill_ok

    static_still = is_image or metrics["mean_frame_diff"] < 0.015
    optical_flow = not static_still
    transient_drive = optical_flow

    continuous_unmodulated_blue = (
        metrics["melanopic_hue_pct"] >= 90.0
        and metrics["warm_hue_pct"] < 2.0
        and metrics["lm_span_p5_p95"] < 0.05
    )
    opponent_alternating = (not continuous_unmodulated_blue) and (
        metrics["warm_hue_pct"] >= 5.0 or metrics["lm_span_p5_p95"] >= 0.08
    )
    avoids_adaptation = opponent_alternating and not continuous_unmodulated_blue

    if stream is not None:
        hlg_vui_tagged = (
            stream.get("color_primaries") == "bt2020"
            and stream.get("color_transfer") == "arib-std-b67"
        )
        highlight_expanded = metrics["p95_Y"] >= 0.30
        linear_bt2020 = hlg_vui_tagged and stream.get("color_space") == "bt2020nc"
        true_hlg_signal = linear_bt2020 and highlight_expanded and hlg_vui_tagged
        h264_8bit_hlg = (
            stream.get("codec_name") == "h264"
            and stream.get("pix_fmt") == "yuv420p"
            and hlg_vui_tagged
        )
    else:
        hlg_vui_tagged = highlight_expanded = linear_bt2020 = true_hlg_signal = h264_8bit_hlg = False

    if sdr_sibling is None and not is_image:
        has_sdr_sibling = path.with_suffix(".sdr.mp4").exists()
    elif sdr_sibling is not None:
        has_sdr_sibling = sdr_sibling.exists()
    else:
        has_sdr_sibling = False

    lgn_parvo_driven = has_lm_contrast and midtone_fill_ok
    pulvinar_driven = has_melanopic_band and true_hlg_signal
    sc_striatal_driven = (not static_still) and transient_drive and hyper_chromatic
    max_striato_thalamic = (
        lgn_parvo_driven and pulvinar_driven and sc_striatal_driven and avoids_adaptation
    )
    audit_pass = max_striato_thalamic and has_sdr_sibling

    refusal_codes = []
    if not lgn_parvo_driven:
        refusal_codes.append("C1_LGN_PARVO_INSUFFICIENT")
    if not pulvinar_driven:
        refusal_codes.append("C2_PULVINAR_HLG_OR_MELANOPIC_MISSING")
    if static_still:
        refusal_codes.append("C4_STATIC_STILL_FORBIDDEN")
    elif not sc_striatal_driven:
        refusal_codes.append("C3_SC_STRIATAL_SALIENCE_INSUFFICIENT")
    if continuous_unmodulated_blue or not avoids_adaptation:
        refusal_codes.append("C5_MELANOPSIN_ADAPTATION_RISK")
    if not has_sdr_sibling:
        refusal_codes.append("C8_MISSING_SDR_SIBLING")

    nr: dict[str, Any] = {
        "verdict": "PASS" if audit_pass else "REFUSE",
        "refusal_codes": refusal_codes,
        "metrics": metrics,
        "predicates": {
            "has_lm_contrast": has_lm_contrast,
            "has_melanopic_band": has_melanopic_band,
            "sat_share_ok": sat_share_ok,
            "midtone_fill_ok": midtone_fill_ok,
            "hyper_chromatic": hyper_chromatic,
            "static_still": static_still,
            "transient_drive": transient_drive,
            "continuous_unmodulated_blue": continuous_unmodulated_blue,
            "avoids_adaptation": avoids_adaptation,
            "true_hlg_signal": true_hlg_signal,
            "h264_8bit_hlg": h264_8bit_hlg,
            "has_sdr_sibling": has_sdr_sibling,
            "lgn_parvo_driven": lgn_parvo_driven,
            "pulvinar_driven": pulvinar_driven,
            "sc_striatal_driven": sc_striatal_driven,
            "max_striato_thalamic": max_striato_thalamic,
            "audit_pass": audit_pass,
        },
    }
    if not audit_pass:
        nr["error_contract"] = make_refusal_contract(refusal_codes, str(path))

    return build_evidence(
        operation="audit",
        authority="static-pixel-and-vui",
        artifact=art,
        normalized_result=nr,
        epistemic={
            "observed": [
                f"sampled {n} frame(s) from {art['container_magic']}",
                f"hi_sat_pct={metrics['hi_sat_pct']}%",
                f"mean_frame_diff={metrics['mean_frame_diff']}",
            ],
            "derived": [
                f"HPE-LMS lm_span_p5_p95={metrics['lm_span_p5_p95']}",
                f"verdict={nr['verdict']}",
            ],
            "inferred": [
                "Subcortical relay drive (LGN/pulvinar/SC-striatum) is inferred from colorimetric/motion predicates in TECHNIQUE.md."
            ],
            "unknown": [
                "Live OLED/XDR display nit output is not observed statically (E1).",
                "Live X X-Qaptuur server transcode preservation is unverified without a post-upload capture.",
                "Direct human striatal PET/fMRI firing is not measured by pixel auditing.",
            ],
        },
        limitations=[
            "Static sampling at 2 fps (up to 8 frames, 160x160 downscale); fast sub-500ms flashes may be missed."
        ],
        unknowns=[
            "live_display_luminance_unobserved",
            "live_x_qaptuur_transcode_unobserved",
        ],
    )


def grade_video_evidence(
    src: Path,
    dst: Path,
    target: str = "x-hlg",
    sat: float = 1.15,
    highlight_gamma: float = 1.10,
) -> dict[str, Any]:
    src_art = sniff_artifact(src)
    if src_art["media_kind"] != "video":
        raise ChromaError(
            "unsupported_target",
            "unsupported_target",
            f"grade requires a video input, got {src_art['container_magic']}.",
            "Animate the still frame into a moving clip before grading (C4).",
            details=src_art,
        )
    dst.parent.mkdir(parents=True, exist_ok=True)
    sdr_dst = dst.with_suffix(".sdr.mp4")

    sdr_vf = f"eq=saturation={sat:.3f}:gamma={highlight_gamma:.3f},format=yuv420p"
    sdr_cmd = [
        "ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", sdr_vf,
        "-c:v", "libx264", "-profile:v", "high", "-crf", "18",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-movflags", "+faststart", str(sdr_dst if target != "sdr" else dst),
    ]
    res = subprocess.run(sdr_cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise ChromaError("execution_failure", "execution_failure", f"SDR encode failed: {res.stderr.strip()}", "Check ffmpeg libx264 support.")

    if target == "sdr":
        out_art = sniff_artifact(dst)
        return build_evidence(
            operation="grade",
            authority="synthetic-grade",
            artifact=out_art,
            normalized_result={"target": "sdr", "output": str(dst), "stream": _ffprobe_stream(dst), "source_sha256": src_art["artifact_sha256"]},
            epistemic={"observed": ["encoded BT.709 SDR stream"], "derived": [], "inferred": [], "unknown": ["Live playback appearance is unobserved."]},
            limitations=["SDR-only grade; no HLG highlight headroom."],
            unknowns=["live_display_luminance_unobserved"],
        )

    hdr_vf = (
        f"eq=saturation={sat:.3f}:gamma={highlight_gamma:.3f},"
        "format=gbrpf32le,"
        "zscale=pin=709:tin=709:min=gbr:rin=full:p=2020:t=linear:r=full:npl=203,"
        "zscale=pin=2020:tin=linear:min=gbr:rin=full:t=arib-std-b67:r=full:npl=1000,"
        "zscale=pin=2020:tin=arib-std-b67:min=gbr:rin=full:m=2020_ncl:r=tv"
    )
    if target == "x-hlg":
        cmd = [
            "ffmpeg", "-y", "-v", "error", "-i", str(src),
            "-vf", hdr_vf + ",format=yuv420p,setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc",
            "-c:v", "libx264", "-profile:v", "high", "-crf", "17", "-pix_fmt", "yuv420p",
            "-x264-params", "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc",
            "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
            "-movflags", "+faststart", str(dst),
        ]
    elif target == "hevc-hlg":
        cmd = [
            "ffmpeg", "-y", "-v", "error", "-i", str(src),
            "-vf", hdr_vf + ",format=yuv420p10le,setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc",
            "-c:v", "libx265", "-tag:v", "hvc1", "-crf", "18", "-pix_fmt", "yuv420p10le",
            "-x265-params", "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc",
            "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
            "-movflags", "+faststart", str(dst),
        ]
    else:
        raise ChromaError("invalid_input", "invalid_input", f"Unknown target: {target}", "Use x-hlg, hevc-hlg, or sdr.")

    res2 = subprocess.run(cmd, capture_output=True, text=True)
    if res2.returncode != 0:
        raise ChromaError("execution_failure", "execution_failure", f"HDR encode failed: {res2.stderr.strip()}", "Check ffmpeg zscale/libx264/libx265 build.")

    out_art = sniff_artifact(dst)
    out_stream = _ffprobe_stream(dst)
    sdr_stream = _ffprobe_stream(sdr_dst)
    return build_evidence(
        operation="grade",
        authority="synthetic-grade",
        artifact=out_art,
        normalized_result={
            "target": target,
            "output": str(dst),
            "sdr_sibling": str(sdr_dst),
            "source_sha256": src_art["artifact_sha256"],
            "stream": out_stream,
            "sdr_stream": sdr_stream,
        },
        epistemic={
            "observed": [
                f"encoded {target} ({out_stream.get('codec_name')}, {out_stream.get('pix_fmt')})",
                f"vui={out_stream.get('color_primaries')}/{out_stream.get('color_transfer')}/{out_stream.get('color_space')}",
                f"wrote SDR sibling {sdr_dst}",
            ],
            "derived": ["ITU-R BT.2408 203-nit linear-light transform to 1000-nit BT.2020 HLG"],
            "inferred": [],
            "unknown": [
                "Live X X-Qaptuur preservation requires uploading and re-probing the transcoded X asset (E1)."
            ],
        },
        limitations=["Local encode verification only; platform server transcode not executed."],
        unknowns=["live_x_qaptuur_transcode_unobserved"],
    )


# ---------- REA Evidence Comparison ----------
def compare_evidence_records(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    verify_evidence_record(left, "left")
    verify_evidence_record(right, "right")
    lm = left.get("normalized_result", {}).get("metrics", {})
    rm = right.get("normalized_result", {}).get("metrics", {})
    deltas = {}
    for k in ("mean_sat", "hi_sat_pct", "mean_Y", "p95_Y", "lm_span_p5_p95", "mean_S", "mean_frame_diff"):
        if k in lm and k in rm:
            deltas[k] = round(rm[k] - lm[k], 4)
    lp = left.get("normalized_result", {}).get("predicates", {})
    rp = right.get("normalized_result", {}).get("predicates", {})
    gained = sorted(k for k in rp if rp.get(k) is True and lp.get(k) is not True)
    lost = sorted(k for k in lp if lp.get(k) is True and rp.get(k) is not True)
    return build_evidence(
        operation="compare",
        authority="evidence-comparison",
        artifact=None,
        source_evidence_ids=[left["evidence_id"], right["evidence_id"]],
        normalized_result={
            "left_evidence_id": left["evidence_id"],
            "right_evidence_id": right["evidence_id"],
            "left_sha256": (left.get("artifact") or {}).get("artifact_sha256"),
            "right_sha256": (right.get("artifact") or {}).get("artifact_sha256"),
            "left_verdict": left.get("normalized_result", {}).get("verdict"),
            "right_verdict": right.get("normalized_result", {}).get("verdict"),
            "metric_deltas_right_minus_left": deltas,
            "predicates_gained": gained,
            "predicates_lost": lost,
        },
        epistemic={
            "observed": [f"authenticated {left['evidence_id']} and {right['evidence_id']}"],
            "derived": [f"computed {len(deltas)} metric deltas and predicate transitions"],
            "inferred": [],
            "unknown": sorted(set(left.get("unknowns", []) + right.get("unknowns", []))),
        },
        limitations=["Comparison preserves source authorities and never upgrades static evidence to runtime."],
        unknowns=sorted(set(left.get("unknowns", []) + right.get("unknowns", []))),
    )


# ---------- REA Reconstruction Obligation Ledger (E2, E3) ----------
DEFAULT_OBLIGATIONS = (
    {
        "obligation_id": "chroma.signal.hlg-bt2020",
        "obligation_version": 1,
        "title": "Linear-light BT.2020 HLG VUI encoding and rejection of tag-only / non-HDR inputs",
        "required_authority": "static-pixel-and-vui",
        "required_case_kinds": ["positive", "negative", "malformed"],
    },
    {
        "obligation_id": "chroma.signal.sdr-sibling",
        "obligation_version": 1,
        "title": "Mandatory BT.709 SDR sibling alongside every HLG master (C8)",
        "required_authority": "static-pixel-and-vui",
        "required_case_kinds": ["positive", "negative"],
    },
    {
        "obligation_id": "chroma.color.opponent-and-adaptation",
        "obligation_version": 1,
        "title": "L-M cone-opponent contrast and melanopsin solid-blue refusal (C1, C5, C6)",
        "required_authority": "static-pixel-and-vui",
        "required_case_kinds": ["positive", "negative"],
    },
    {
        "obligation_id": "chroma.motion.optical-flow",
        "obligation_version": 1,
        "title": "Continuous kinetic motion required; static stills refused (C3, C4)",
        "required_authority": "static-pixel-and-vui",
        "required_case_kinds": ["positive", "negative"],
    },
    {
        "obligation_id": "chroma.platform.x-qaptuur-live",
        "obligation_version": 1,
        "title": "Live X-Qaptuur server preservation of 8-bit H.264 HLG post-upload (E1)",
        "required_authority": "runtime-platform-transcode",
        "required_case_kinds": ["positive"],
    },
)


def build_obligation_ledger(bundle: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(bundle, dict) or bundle.get("evidence_format") != EVIDENCE_FORMAT:
        raise ChromaError(
            "invalid_input",
            "invalid_input",
            f"Bundle must declare evidence_format={EVIDENCE_FORMAT}.",
            "Provide a JSON bundle with evidence_format=2, records=[], and cases=[].",
        )
    records = bundle.get("records", [])
    cases = bundle.get("cases", [])
    current_owner = owner_sha256()

    index: dict[str, dict[str, Any]] = {}
    for i, rec in enumerate(records):
        verify_evidence_record(rec, label=f"records[{i}]")
        index[rec["evidence_id"]] = rec

    if not records and not cases:
        return {
            "schema": "ChromaReconstructionObligationLedger",
            "schema_version": 1,
            "owner_sha256": current_owner,
            "overall_status": "unknown",
            "obligations": [
                {
                    **o,
                    "status": "unknown",
                    "open_reasons": ["missing_source_evidence"],
                    "bound_evidence_ids": [],
                }
                for o in DEFAULT_OBLIGATIONS
            ],
        }

    out_obligations = []
    for o in DEFAULT_OBLIGATIONS:
        oid = o["obligation_id"]
        matching = [c for c in cases if c.get("obligation_id") == oid]
        reasons = []
        bound_ids = []
        covered_kinds = set()

        for c in matching:
            ev_id = c.get("evidence_id")
            kind = c.get("case_kind")
            if ev_id not in index:
                reasons.append(f"unreferenced_evidence_id:{ev_id}")
                continue
            rec = index[ev_id]
            if rec.get("owner_sha256") != current_owner:
                reasons.append(f"stale_owner_digest:{ev_id}")
                continue
            if rec.get("authority") != o["required_authority"] and not (
                kind == "malformed" and rec.get("authority") == "error-contract-malformed"
            ):
                reasons.append(
                    f"insufficient_authority:{ev_id}:{rec.get('authority')}<{o['required_authority']}"
                )
                continue
            if c.get("passed") is not True:
                reasons.append(f"failed_case:{kind}:{ev_id}")
                continue
            covered_kinds.add(kind)
            bound_ids.append(ev_id)

        missing_kinds = [k for k in o["required_case_kinds"] if k not in covered_kinds]
        for mk in missing_kinds:
            reasons.append(f"missing_case_kind:{mk}")

        if not matching:
            status = "open"
        elif reasons:
            status = "failed" if any(r.startswith("failed_case:") for r in reasons) else "open"
        else:
            status = "closed"

        out_obligations.append(
            {
                **o,
                "status": status,
                "open_reasons": reasons,
                "bound_evidence_ids": sorted(set(bound_ids)),
            }
        )

    statuses = {x["status"] for x in out_obligations}
    overall = "closed" if statuses == {"closed"} else ("failed" if "failed" in statuses else "open")
    return {
        "schema": "ChromaReconstructionObligationLedger",
        "schema_version": 1,
        "owner_sha256": current_owner,
        "overall_status": overall,
        "closed_count": sum(1 for x in out_obligations if x["status"] == "closed"),
        "open_count": sum(1 for x in out_obligations if x["status"] != "closed"),
        "obligations": out_obligations,
    }


def _emit(rec: dict[str, Any], detail: str = "complete", evidence_output: Path | None = None) -> None:
    if evidence_output is not None:
        evidence_output.parent.mkdir(parents=True, exist_ok=True)
        evidence_output.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    out = project_summary(rec) if detail == "summary" else rec
    print(json.dumps(out, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="chroma", description="REA-framed color-theoretic reel engram CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("palette", help="Print first-principles sRGB / HPE-LMS color codes")

    p_probe = sub.add_parser("probe", help="Inspect container magic and VUI color tags")
    p_probe.add_argument("path", type=Path)
    p_probe.add_argument("--detail", choices=["summary", "complete"], default="complete")
    p_probe.add_argument("--evidence-output", type=Path, default=None)

    p_audit = sub.add_parser("audit", help="Audit an image or video against rules.fol")
    p_audit.add_argument("path", type=Path)
    p_audit.add_argument("--sdr-sibling", type=Path, default=None)
    p_audit.add_argument("--detail", choices=["summary", "complete"], default="complete")
    p_audit.add_argument("--evidence-output", type=Path, default=None)

    p_grade = sub.add_parser("grade", help="Grade SDR video to linear-light BT.2020 HLG + SDR sibling")
    p_grade.add_argument("src", type=Path)
    p_grade.add_argument("dst", type=Path)
    p_grade.add_argument("--target", choices=["x-hlg", "hevc-hlg", "sdr"], default="x-hlg")
    p_grade.add_argument("--sat", type=float, default=1.15)
    p_grade.add_argument("--highlight-gamma", type=float, default=1.10)
    p_grade.add_argument("--detail", choices=["summary", "complete"], default="complete")
    p_grade.add_argument("--evidence-output", type=Path, default=None)

    p_cmp = sub.add_parser("compare", help="Compare two saved authenticated Evidence JSON files")
    p_cmp.add_argument("left", type=Path)
    p_cmp.add_argument("right", type=Path)
    p_cmp.add_argument("--evidence-output", type=Path, default=None)

    p_led = sub.add_parser("build-ledger", help="Build a conservative Reconstruction Obligation Ledger")
    p_led.add_argument("bundle", type=Path)

    p_steer = sub.add_parser("steer", help="Reduce an image to one text-to-image steering line")
    p_steer.add_argument("path", type=Path)
    p_steer.add_argument("--limit", type=int, default=140)

    args = parser.parse_args(argv)
    try:
        if args.cmd == "palette":
            print(json.dumps(compute_palette(), indent=2))
            return 0
        if args.cmd == "probe":
            ev = probe_video_evidence(args.path)
            _emit(ev, detail=args.detail, evidence_output=args.evidence_output)
            return 0
        if args.cmd == "audit":
            ev = audit_media_evidence(args.path, sdr_sibling=args.sdr_sibling)
            _emit(ev, detail=args.detail, evidence_output=args.evidence_output)
            return 0 if ev["normalized_result"]["verdict"] == "PASS" else 2
        if args.cmd == "grade":
            ev = grade_video_evidence(
                args.src, args.dst, target=args.target, sat=args.sat, highlight_gamma=args.highlight_gamma
            )
            _emit(ev, detail=args.detail, evidence_output=args.evidence_output)
            return 0
        if args.cmd == "compare":
            left = json.loads(args.left.read_text(encoding="utf-8"))
            right = json.loads(args.right.read_text(encoding="utf-8"))
            ev = compare_evidence_records(left, right)
            _emit(ev, detail="complete", evidence_output=args.evidence_output)
            return 0
        if args.cmd == "build-ledger":
            bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
            ledger = build_obligation_ledger(bundle)
            print(json.dumps(ledger, indent=2))
            return 0
        if args.cmd == "steer":
            out = steer(args.path, limit=args.limit)
            print(out["line"])
            return 0
        return 1
    except ChromaError as e:
        print(json.dumps(e.payload, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
