# HDR Container Magic, Linear-Light BT.2020 HLG, and X `X-Qaptuur` VUI

## Byte-level container recognition

`scripts/chroma.py` inspects the leading bytes before calling `ffprobe` or Pillow:

- **ISO-BMFF (`mp4` / `mov`):** `ftyp` at byte offset `4..8`, major brand at `8..12` (`isom`, `mp42`, `qt  `, etc.).
- **PNG:** `89 50 4E 47 0D 0A 1A 0A`.
- **JPEG:** `FF D8 FF`.
- **WebP:** `RIFF` at `0..4` and `WEBP` at `8..12`.
- Unrecognized magic bytes return `unsupported_target` with `details.leading_bytes_hex` and `details.artifact_sha256` rather than guessing.

## Real linear-light BT.2020 HLG transform (`C7`)

Metadata-only container tagging (`tag_only_hdr`) is forbidden because SDR BT.709 code values mis-tagged as BT.2020 HLG produce wrong chromaticities and flat brightness.

`scripts/chroma.py grade` runs a 32-bit float linear-light `zscale` pipeline anchored to **ITU-R BT.2408** (203 cd/m² SDR reference white inside a 1000 cd/m² HLG container):

1. `eq=saturation=<sat>:gamma=<gamma>` — controlled chroma + highlight lift in source domain.
2. `format=gbrpf32le` — 32-bit float planar RGB.
3. `zscale=pin=709:tin=709:min=gbr:rin=full:p=2020:t=linear:r=full:npl=203` — inverse BT.709 EOTF to linear light + BT.709 → BT.2020 primary conversion.
4. `zscale=pin=2020:tin=linear:min=gbr:rin=full:t=arib-std-b67:r=full:npl=1000` — HLG OETF (`arib-std-b67`) mapping SDR reference white to ~75% HLG with upper highlight headroom.
5. `zscale=pin=2020:tin=arib-std-b67:min=gbr:rin=full:m=2020_ncl:r=tv` — full-range RGB → TV-range BT.2020 non-constant luminance YCbCr.
6. `setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc` + codec bitstream VUI flags.

## Platform transcode boundary (`C8`, `C9`, `E1`)

Empirical X transcoding analysis (`YIAN6557/x-hdr-video`, Nov 2026) observed two server pipelines:
- **`X-Qaptuur`** (migrated accounts, including `@hi_personality` since 2026-10-21/22): preserves HLG **only** for **8-bit H.264 High (`yuv420p`)** carrying BT.2020 / `arib-std-b67` VUI inside the H.264 bitstream (`--target x-hlg`). HEVC 10-bit and Dolby Vision are tone-mapped to BT.709 SDR.
- **`Twitter-vork`** (unmigrated accounts): strips all color tags regardless of upload format, rendering HLG gray/desaturated.
- **Archival / local XDR players (`--target hevc-hlg`):** 10-bit HEVC (`yuv420p10le`, `-tag:v hvc1`) for Apple XDR / Safari / QuickTime.
- **Mandatory SDR sibling (`C8`):** Every HDR grade writes a sibling `.sdr.mp4` (`bt709`) for non-HDR surfaces and visual comparison.
