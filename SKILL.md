---
name: chroma
description: Use when grading or auditing reels for HDR opponent-color salience.
version: 1.0.0
author: wetwarehq
license: MIT
platforms: [linux, macos]
prerequisites:
  commands: [python3, ffmpeg, ffprobe]
metadata:
  hermes:
    tags: [color-theory, hdr, hlg, reels, visual-neuroscience, engram, wetware]
    category: media
    homepage: https://github.com/wetwarehq/chroma
---

# /chroma — Color-Theoretic Reel Amplification Engram

Distills the `@hi_personality` HDR color-salience reel technique into a formal First-Order Logic specification (`rules.fol`), a first-principles colorimetric & bitstream auditor, and a linear-light BT.2020 HLG encoder (`scripts/chroma.py`).

## When to Use

Use when designing, auditing, or color-grading short-form video reels (`5–10 s`) to maximize subcortical visual salience (LGN `L–M` opponent contrast, melanopic `473–480 nm` pulvinar headroom, and continuous optical-flow transients) while guaranteeing verified HLG HDR + SDR sibling delivery.

## Procedure

1. **Select opponent palette anchors before generating frames (`C1`, `C2`, `C6`):**
   - Run `python3 scripts/chroma.py palette` to inspect the IEC 61966-2-1 sRGB → HPE-LMS cone-opponent targets.
   - Anchor scenes with **bright sunlit midtone fill** (never dark crushed exposure), **luminous white specular edges** (clouds, architecture, water rims for HDR highlight expansion), **electric cyan/azure (`#00B2FF`–`#00FFFF`)** for melanopic flux, and **warm red/orange (`#FF0000`–`#FF6A00`)** accents for `L–M` parvocellular opposition.
   - Avoid uniform unmodulated blue washes across the entire clip (`C5`: continuous short-wavelength stimulation desensitizes melanopsin via persistent-activity adaptation).

2. **Enforce real forward kinetic flow (`C3`, `C4`):**
   - Animate the keyframe with continuous forward/FPV motion (riding, skating, flying, walking past close foreground parallax) rather than a slow zoom over a still image.
   - Static stills fail `C4` (`static_still(r) -> ~sc_striatal_driven(r)`).

3. **Grade with real linear-light BT.2020 HLG expansion (`C7`, `C8`, `C9`):**
   - Never fake HDR by attaching BT.2020/HLG container metadata to SDR pixels (`C7`).
   - Run the verified FFmpeg linear-light pipeline:
     ```bash
     # For X (Twitter) accounts migrated to X-Qaptuur (8-bit H.264 High + HLG VUI):
     python3 scripts/chroma.py grade input.mp4 out_x.mp4 --target x-hlg

     # For local Apple XDR / archival HDR players (10-bit HEVC hvc1 + HLG):
     python3 scripts/chroma.py grade input.mp4 out_hevc.mp4 --target hevc-hlg
     ```
   - Both modes automatically generate a BT.709 SDR sibling (`*.sdr.mp4`) as required by `C8`.

4. **Audit against the FOL predicates before shipping (`C10`, `C11`):**
   ```bash
   python3 scripts/chroma.py audit out_x.mp4 --sdr-sibling out_x.sdr.mp4
   ```
   - Confirm `verdict == "PASS"` and zero `refusal_codes`. Every refusal code maps 1-to-1 to a violated rule in `rules.fol`.

5. **Verify FOL specification integrity after any rule edit:**
   ```bash
   python3 check.py
   ```

## Pitfalls

- **X (`Twitter-vork` vs `X-Qaptuur`) platform gate (`C9`):** X strips color metadata completely on unmigrated `Twitter-vork` accounts (making HLG look washed-out gray), and tone-maps HEVC/Dolby Vision back to BT.709 even on migrated `X-Qaptuur` accounts. Use `--target x-hlg` (8-bit H.264 High + bitstream VUI tags) for X and disable "Data Saver" in the X mobile app.
- **Dark source frames cannot be rescued by HLG:** Expanding highlights on an underexposed clip crushes midtones and fails `midtone_fill_ok`. Compose bright first frames.
- **Sustained solid blue fatigues ipRGC gain (`C5`):** Pair cyan-blue fields with opposing red/orange focal elements and moving specular highlights rather than static blue flood fill.
