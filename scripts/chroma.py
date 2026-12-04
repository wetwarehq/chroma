#!/usr/bin/env python3
"""
First-principles color-theoretic reel engine for the `chroma` engram.

Subcommands:
  palette  Derive sRGB / HPE-LMS cone-opponent color codes from IEC 61966-2-1 physics.
  audit    Measure image or video against `rules.fol` predicates (PASS / REFUSE).
  grade    Convert BT.709 SDR video through linear light into BT.2020 HLG + SDR sibling.
  probe    Inspect video bitstream color tags (codec, pix_fmt, primaries, transfer, space).
"""
from __future__ import annotations

import argparse
import colorsys
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image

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
    # Exact isoluminant L-M direction: dL * Y_L + dM * Y_M = 0, dS = 0 (strict dY = 0)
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


def probe_video(path: Path) -> dict[str, Any]:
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
        raise RuntimeError(f"ffprobe failed: {res.stderr.strip()}")
    data = json.loads(res.stdout)
    streams = data.get("streams", [])
    if not streams:
        raise RuntimeError(f"no video stream found in {path}")
    return streams[0]


def _analyze_image(img: Image.Image) -> dict[str, Any]:
    im = img.convert("RGB").resize((160, 160))
    px = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
    n = len(px)
    sats, ys, lm_diffs, s_vals = [], [], [], []
    hi_sat = 0
    blue_band = 0
    warm_band = 0
    chromatic = 0
    for r8, g8, b8 in px:
        r, g, b = r8 / 255.0, g8 / 255.0, b8 / 255.0
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        sats.append(s)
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
    lm_diffs.sort()
    chrom_denom = chromatic or 1
    return {
        "mean_sat": round(sum(sats) / n, 4),
        "hi_sat_pct": round(100.0 * hi_sat / n, 2),
        "mean_Y": round(sum(ys) / n, 4),
        "p95_Y": round(ys[int(0.95 * (n - 1))], 4),
        "lm_span_p5_p95": round(lm_diffs[int(0.95 * (n - 1))] - lm_diffs[int(0.05 * (n - 1))], 4),
        "mean_S": round(sum(s_vals) / n, 4),
        "melanopic_hue_pct": round(100.0 * blue_band / chrom_denom, 2),
        "warm_hue_pct": round(100.0 * warm_band / chrom_denom, 2),
        "rgb_flat": [c for rgb in px for c in rgb],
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
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-vf",
            vf,
            "-frames:v",
            str(max_frames),
            out_pat,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg frame extract failed: {res.stderr.strip()}")
        frames = sorted(Path(tmp).glob("frame_*.png"))
        return [Image.open(fp).copy() for fp in frames]


def audit_media(path: Path, sdr_sibling: Path | None = None) -> dict[str, Any]:
    is_image = path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    stream: dict[str, Any] | None = None
    if is_image:
        frames = [Image.open(path)]
    else:
        stream = probe_video(path)
        frames = _extract_video_frames(path, stream=stream)
        if not frames:
            raise RuntimeError(f"no frames decoded from {path}")

    per_frame = [_analyze_image(im) for im in frames]
    mean_motion = 0.0
    if len(per_frame) >= 2:
        diffs = []
        for a, b in zip(per_frame[:-1], per_frame[1:]):
            fa, fb = a["rgb_flat"], b["rgb_flat"]
            diffs.append(sum(abs(x - y) for x, y in zip(fa, fb)) / (len(fa) * 255.0))
        mean_motion = round(sum(diffs) / len(diffs), 4)

    n = len(per_frame)
    metrics = {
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

    # Evaluate predicates aligned with rules.fol
    sat_share_ok = metrics["hi_sat_pct"] >= 50.0
    midtone_fill_ok = metrics["mean_Y"] >= 0.05 and metrics["p95_Y"] >= 0.25
    has_lm_contrast = metrics["lm_span_p5_p95"] >= 0.08
    has_melanopic_band = metrics["melanopic_hue_pct"] >= 10.0 or metrics["mean_S"] >= 0.09
    hyper_chromatic = sat_share_ok and midtone_fill_ok

    static_still = is_image or metrics["mean_frame_diff"] < 0.015
    optical_flow = not static_still
    temporal_cadence_ok = optical_flow
    transient_drive = optical_flow and temporal_cadence_ok

    # C5 / C6: pure unmodulated blue flood (>90% melanopic blue, <2% warm opposition, minimal motion)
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
        hlg_vui_tagged = False
        highlight_expanded = False
        linear_bt2020 = False
        true_hlg_signal = False
        h264_8bit_hlg = False

    if sdr_sibling is None and not is_image:
        auto_sdr = path.with_suffix(".sdr.mp4")
        has_sdr_sibling = auto_sdr.exists()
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

    return {
        "path": str(path),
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


def grade_video(
    src: Path,
    dst: Path,
    target: str = "x-hlg",
    sat: float = 1.15,
    highlight_gamma: float = 1.10,
) -> dict[str, Any]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    sdr_dst = dst.with_suffix(".sdr.mp4")

    # 1. Always render clean BT.709 SDR sibling (C8)
    sdr_vf = f"eq=saturation={sat:.3f}:gamma={highlight_gamma:.3f},format=yuv420p"
    sdr_cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        str(src),
        "-vf",
        sdr_vf,
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-crf",
        "18",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-movflags",
        "+faststart",
        str(sdr_dst if target != "sdr" else dst),
    ]
    res = subprocess.run(sdr_cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"SDR encode failed: {res.stderr.strip()}")
    if target == "sdr":
        return {"output": str(dst), "target": "sdr", "stream": probe_video(dst)}

    # 2. Real linear-light BT.709 (ITU-R BT.2408 203-nit ref white) -> BT.2020 -> HLG (1000-nit)
    hdr_vf = (
        f"eq=saturation={sat:.3f}:gamma={highlight_gamma:.3f},"
        "format=gbrpf32le,"
        "zscale=pin=709:tin=709:min=gbr:rin=full:p=2020:t=linear:r=full:npl=203,"
        "zscale=pin=2020:tin=linear:min=gbr:rin=full:t=arib-std-b67:r=full:npl=1000,"
        "zscale=pin=2020:tin=arib-std-b67:min=gbr:rin=full:m=2020_ncl:r=tv"
    )
    if target == "x-hlg":
        # X-Qaptuur requires 8-bit H.264 High with BT.2020/HLG VUI written in bitstream
        cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(src),
            "-vf",
            hdr_vf + ",format=yuv420p,setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc",
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-x264-params",
            "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc",
            "-color_primaries",
            "bt2020",
            "-color_trc",
            "arib-std-b67",
            "-colorspace",
            "bt2020nc",
            "-movflags",
            "+faststart",
            str(dst),
        ]
    elif target == "hevc-hlg":
        cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(src),
            "-vf",
            hdr_vf + ",format=yuv420p10le,setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc",
            "-c:v",
            "libx265",
            "-tag:v",
            "hvc1",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p10le",
            "-x265-params",
            "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc",
            "-color_primaries",
            "bt2020",
            "-color_trc",
            "arib-std-b67",
            "-colorspace",
            "bt2020nc",
            "-movflags",
            "+faststart",
            str(dst),
        ]
    else:
        raise ValueError(f"unknown target: {target}")

    res2 = subprocess.run(cmd, capture_output=True, text=True)
    if res2.returncode != 0:
        raise RuntimeError(f"HDR encode failed: {res2.stderr.strip()}")
    return {
        "output": str(dst),
        "sdr_sibling": str(sdr_dst),
        "target": target,
        "stream": probe_video(dst),
        "sdr_stream": probe_video(sdr_dst),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="chroma", description="Color-theoretic reel engram CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("palette", help="Print first-principles sRGB / HPE-LMS color codes")

    p_audit = sub.add_parser("audit", help="Audit an image or video against rules.fol")
    p_audit.add_argument("path", type=Path)
    p_audit.add_argument("--sdr-sibling", type=Path, default=None)

    p_grade = sub.add_parser("grade", help="Grade SDR video to linear-light BT.2020 HLG + SDR sibling")
    p_grade.add_argument("src", type=Path)
    p_grade.add_argument("dst", type=Path)
    p_grade.add_argument("--target", choices=["x-hlg", "hevc-hlg", "sdr"], default="x-hlg")
    p_grade.add_argument("--sat", type=float, default=1.15)
    p_grade.add_argument("--highlight-gamma", type=float, default=1.10)

    p_probe = sub.add_parser("probe", help="Inspect video color bitstream tags via ffprobe")
    p_probe.add_argument("path", type=Path)

    args = parser.parse_args(argv)
    if args.cmd == "palette":
        print(json.dumps(compute_palette(), indent=2))
        return 0
    if args.cmd == "probe":
        print(json.dumps(probe_video(args.path), indent=2))
        return 0
    if args.cmd == "audit":
        out = audit_media(args.path, sdr_sibling=args.sdr_sibling)
        print(json.dumps(out, indent=2))
        return 0 if out["verdict"] == "PASS" else 2
    if args.cmd == "grade":
        out = grade_video(args.src, args.dst, target=args.target, sat=args.sat, highlight_gamma=args.highlight_gamma)
        print(json.dumps(out, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
