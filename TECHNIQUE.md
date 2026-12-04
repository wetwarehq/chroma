# Technique: Dopamine Amplification of Reels Using Color Theory

The measurements and the mapping. The rules distilled from them, and the proof that nothing
else is needed, are the minspec: [`MINSPEC.md`](MINSPEC.md).

**Source subject:** [`@hi_personality`](https://x.com/hi_personality) (AKA `hellopersonality`), including viral HDR reels such as [`grassland special`](https://x.com/hi_personality/status/2115567493565825244), `through the ruins`, `accommodation`, `a dream of a ride`, `path through`, and `a flying road trip`.
**Epistemic frame:** [`reverse-engineer-anything` (`morluto/rea`)](https://github.com/morluto/rea) — every claim below is explicitly tagged **Observed**, **Derived**, **Inferred**, or **Unknown** with artifact SHA-256 hashes and search boundaries.

---

## 1. Observed Corpus Measurements (`@hi_personality`, Static Keyframes)

Direct pixel-level analysis of 5 live `@hi_personality` reel keyframes captured `2026-12-04` (converted from IEC 61966-2-1 sRGB to linear light and Hunt-Pointer-Estevez D65 LMS cone space):

| Reel | Keyframe SHA-256 (first 12) | Mean Sat | `S > 0.50` | Mean `Y` | `p95 Y` | `L–M` Span | Mean `S` | Dominant 30° Hue Bins |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `through_the_ruins` | `a1a1e3ff9be3` | 0.669 | 85.5% | 0.070 | 0.293 | 0.104 | 0.113 | 180° cyan (31.3%), 210° azure (22.6%), 240° blue (9.0%) |
| `accommodation` | `55bcbcdf4ce6` | 0.666 | 80.5% | 0.163 | 0.421 | 0.140 | 0.124 | 60° lime-yellow (27.3%), 240° blue (21.0%), 0° red (17.6%) |
| `a_dream_of_a_ride` | `801de5b7c338` | 0.621 | 83.9% | 0.156 | 0.336 | 0.161 | 0.506 | 240° blue (35.7%), 270° violet (19.9%), 210° azure (16.9%) |
| `path_through` | `93aa0d9de259` | 0.694 | 87.4% | 0.140 | 0.456 | 0.134 | 0.096 | 0° red (59.4%), 30° orange (14.7%), 210° azure (12.2%) |
| `a_flying_road_trip` | `f31da585fa4d` | 0.539 | 62.3% | 0.175 | 0.475 | 0.087 | 0.184 | 0° red (31.2%), 210° azure (21.8%), 60° yellow (20.3%) |

**Observed platform mechanism (`YIAN6557/x-hdr-video`, 129 X files probed through 2026-11-01):**[16][17]
- X operates two video transcoders: `Twitter-vork` (strips all color tags; 79/79 files untagged) and `X-Qaptuur` (migrated per account; `@hi_personality` switched 2026-10-21/22).
- On `X-Qaptuur` accounts, **8-bit H.264 High (`yuv420p`) + BT.2020 + `arib-std-b67` HLG VUI tags** survive transcoding, allowing highlights to render brighter than SDR feed UI white on OLED/XDR displays; HEVC and Dolby Vision are tone-mapped down to BT.709 SDR.

---

## 2. Derived Colorimetric Targets (sRGB / HPE-LMS Physics)

Computed deterministically from IEC 61966-2-1 sRGB → CIE XYZ (D65) → Hunt-Pointer-Estevez LMS (`scripts/chroma.py palette`):

- **Multi-pathway stack (LGN `L–M` + SC luminance + RGB melanopic flux):** `#FF0000` ↔ `#00FFFF` (`L–M = ±0.159`, `Y = 0.213 ↔ 0.787`, `S = 0.018 ↔ 0.982`).
- **Isoluminant LGN parvocellular (`L–M`, exact `dY = 0` & zero S-cone crosstalk):** `#FFA0BD` ↔ `#00D3BA` around linear mid-gray `#BCBCBC` (`ΔL/L = ±12.35%`, `ΔM/M = ∓6.98%`, `ΔS/S = 0%`, `Y = 0.5000`; `2–8 Hz`, `~0.5 cpd`).
- **Melanopic / ipRGC → pulvinar drive (`473–480 nm`):** `#0000FF` (peak melanopic/luminance ratio), `#00B2FF` (~473 nm) to `#00D5FF` (~480 nm peak).
- **Isoluminant koniocellular (`S–(L+M)`, auxiliary):** `#C7AFFF` ↔ `#AFC700` (`ΔS/S = ±86%`, `ΔL = ΔM = 0%`).

---

## 3. Inferred Subcortical Neurophysiological Mapping

The observed visual regularities map onto four peer-reviewed relays feeding striato-thalamic visual pathways:

1. **Parvocellular LGN (`L–M` red–cyan):** Human 4T fMRI shows LGN responses to `L–M` contrast match or exceed achromatic contrast, and single-unit LGN population tuning clusters along **red–cyan (`L–M`)** and **lavender–lime (`S–(L+M)`)**.[1][2]
2. **Melanopsin / ipRGC → Pulvinar & LGN (`473–480 nm`):** Primate giant melanopsin ipRGCs carry `S-Off / (L+M)-On` color opponency to LGN, while short-wavelength blue light recruits the **posterior thalamus / pulvinar** and flips pulvinar → IPS effective connectivity from inhibition to excitation (`Pp ≥ 0.95` in 7T fMRI).[3][4][5][6]
3. **Colliculo-thalamo-striatal transient relay:** Intermediate superior colliculus (SC) neurons respond to isoluminant color at max luminance magnitude, and subcortical visual transients reach dorsal striatal spiny neurons at `115 ± 14 ms` via **SC → Pf / pulvinar thalamus → striatum**, converging with nigrostriatal dopamine.[8][9][10][11]
4. **Pulvinar + striatal co-activation & adaptation guardrail:** Selective attention to color co-activates right pulvinar and right caudate head in PET, `7 Hz` blue-LED checks co-activated bilateral pulvinar, putamen, and caudate in fMRI, and dorsal striatal dopamine tracks learned color–reward contingency.[7][12][13][14] Continuous intense short-wavelength light drives persistent melanopsin activity and net downstream desensitization, favoring opponent/pulsed schedules over static blue flood.[15]

---

## 4. Residual Unknowns & Open Obligations (`E1`–`E3`)

- **Unknown (neurobiology):** No published human PET/fMRI study directly measures striatal dopamine release under HDR BT.2020 HLG vs SDR BT.709 reels; static hex codes alone do not suffice without temporal transients and reward/salience contingency.[1][10][14]
- **Unknown (platform runtime):** Static local inspection of an H.264 HLG `.mp4` cannot prove X `X-Qaptuur` preservation on an untested account (`chroma.platform.x-qaptuur-live` stays `open` in `build-ledger` until a post-upload X video capture is supplied).
- **Unknown (hardware playback):** Encoded HLG code values cannot prove physical peak nit output on an uncalibrated end-user OLED/XDR display.

---

## Sources

- [1] https://pmc.ncbi.nlm.nih.gov/articles/PMC2777261 — Mullen et al. (2008), Color responses of the human LGN (4T fMRI)
- [2] https://pmc.ncbi.nlm.nih.gov/articles/PMC4150219 — Conway (2014), Color signals through dorsal and ventral visual pathways
- [3] https://pubmed.ncbi.nlm.nih.gov/15716953 — Dacey et al. (2005), Melanopsin-expressing ganglion cells in primate retina (Nature)
- [4] https://pmc.ncbi.nlm.nih.gov/articles/PMC10504287 — Paparella et al. (2023), Light modulates task-dependent thalamo-cortical connectivity (7T fMRI)
- [5] https://pmc.ncbi.nlm.nih.gov/articles/PMC4497579 — Vandewalle et al. (2013), Blue light (480 nm) stimulates pulvinar in visually blind individuals
- [6] https://pmc.ncbi.nlm.nih.gov/articles/PMC2082413 — Vandewalle et al. (2007), Brain responses to 430/473/527 nm monochromatic light
- [7] https://pmc.ncbi.nlm.nih.gov/articles/PMC6879998 — Moulton et al. (2019), Blue vs red LED checks activate bilateral pulvinar, putamen, and caudate
- [8] https://pmc.ncbi.nlm.nih.gov/articles/PMC6666157 — White et al. (2009), Color-related signals in the primate superior colliculus
- [9] https://pubmed.ncbi.nlm.nih.gov/27150230 — Chang et al. (2016), Color responses and adaptation in human SC and LGN
- [10] https://pmc.ncbi.nlm.nih.gov/articles/PMC3128488 — Schulz et al. (2009), Short-latency activation of striatal spiny neurons via subcortical visual pathways
- [11] https://pmc.ncbi.nlm.nih.gov/articles/PMC11097988 — Pathways from the Superior Colliculus to the Basal Ganglia
- [12] https://pmc.ncbi.nlm.nih.gov/articles/PMC6871882 — Selective attention to color co-activates right pulvinar and right caudate head (PET)
- [13] https://pmc.ncbi.nlm.nih.gov/articles/PMC11223727 — Contributions of Basal Ganglia Circuits to Perception, Attention, and Consciousness
- [14] https://pmc.ncbi.nlm.nih.gov/articles/PMC4767677 — Anderson et al. (2016), Role of Dopamine in Value-Based Attentional Orienting (Current Biology)
- [15] https://www.alphaxiv.org/abs/10.64898/2026.09.09.750349 — Viet, Caval-Holme, Do et al. (2026), Divergence of Melanopsin's Intrinsic Properties and Downstream Actions
- [16] https://github.com/YIAN6557/x-hdr-video — Empirical analysis of X `X-Qaptuur` vs `Twitter-vork` HLG transcoding
- [17] https://www.emergentmind.com/hdr-videos — Vivid HDR pipeline inspired by `@hi_personality` (`grassland special`) and `@EianLu`
