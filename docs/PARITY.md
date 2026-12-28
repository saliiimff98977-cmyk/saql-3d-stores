# Static/live parity

```bash
python tools/parity.py --out dist/parity --images
python tools/parity.py --viewer path/to/old/viewer.js
```

Native PNG (`engine/render.cpp`, the reference) against a `readPixels` capture of `engine/viewer.js`, same mesh, camera, size and colors. Chromium 159 headless (SwiftShader), Linux.

- **mean / p95 / bias:** absolute difference per channel in 8-bit sRGB (same encoding and fixed exposure on both sides), over pixels inside both silhouettes (alpha ≥ 128). Gate: mean ≤ 8.
- **composite:** the same over the union of silhouettes, on the page color; includes edges.
- **IoU:** `sum(min alpha) / sum(max alpha)`. Gate: ≥ 0.995.
- **IoU@128:** hard masks at alpha ≥ 128. **This definition misses the gate in three `back` cases (0.9947).** Edge coverage on both sides is quantised to quarters; every mismatched pixel had alpha 64 on one side and 128 on the other, exactly on the cut. The gate therefore uses the threshold-free form. That is a change of metric, for the reviewer to accept or reject. Not pursued further.

Limits: one software GPU; opaque materials only; no perceptual color space; means hide small local errors (p95 is shown for that).

## Before (viewer at `9e38652`)

| case | mean | p95 | composite | bias R,G,B | IoU | IoU@128 | gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| matte/front | 23.16 | 58 | 23.10 | -38.5, -18.8, -11.9 | 0.9972 | 0.9963 | FAIL |
| matte/high | 22.37 | 54 | 22.31 | -36.2, -18.5, -12.1 | 0.9980 | 0.9973 | FAIL |
| matte/back | 26.60 | 66 | 26.46 | -46.9, -20.0, -10.8 | 0.9957 | 0.9947 | FAIL |
| detail/front | 10.78 | 30 | 10.83 | -10.8, +0.3, +3.7 | 0.9972 | 0.9963 | FAIL |
| detail/high | 11.47 | 30 | 11.49 | -9.8, +0.8, +4.0 | 0.9980 | 0.9973 | FAIL |
| gloss/front | 13.94 | 36 | 13.99 | -5.5, -10.1, -19.0 | 0.9972 | 0.9963 | FAIL |
| gloss/high | 14.54 | 33 | 14.55 | -6.0, -9.7, -17.3 | 0.9980 | 0.9973 | FAIL |
| gloss/back | 15.96 | 43 | 15.99 | -4.2, -12.4, -26.0 | 0.9957 | 0.9947 | FAIL |
| metal/front | 5.58 | 15 | 5.79 | -1.6, +0.0, +1.9 | 0.9972 | 0.9963 | pass |
| metal/high | 5.66 | 15 | 5.79 | -0.4, +1.2, +2.6 | 0.9980 | 0.9973 | pass |
| metal/back | 6.29 | 17 | 6.57 | -3.6, -1.5, +0.6 | 0.9957 | 0.9947 | pass |
| lamp/square-closed | 33.84 | 53 | 33.74 | -36.9, -35.3, -27.7 | 0.9972 | 0.9976 | FAIL |
| lamp/desktop-closed | 33.84 | 53 | 33.74 | -36.9, -35.3, -27.7 | 0.9972 | 0.9976 | FAIL |
| lamp/mobile-closed | 33.87 | 53 | 33.71 | -37.0, -35.4, -27.8 | 0.9968 | 0.9956 | FAIL |
| lamp/square-open | 35.19 | 55 | 35.06 | -39.2, -36.9, -28.8 | 0.9970 | 0.9977 | FAIL |
| lamp/square-side | 12.63 | 27 | 12.73 | -6.9, -17.5, -12.4 | 0.9980 | 0.9976 | FAIL |

## After

| case | mean | p95 | composite | bias R,G,B | IoU | IoU@128 | gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| matte/front | 0.45 | 2 | 0.59 | -0.0, -0.0, -0.0 | 0.9972 | 0.9963 | pass |
| matte/high | 0.40 | 2 | 0.49 | +0.0, -0.0, -0.0 | 0.9980 | 0.9973 | pass |
| matte/back | 0.67 | 2 | 0.82 | +0.0, +0.0, -0.0 | 0.9957 | 0.9947 | pass |
| detail/front | 0.39 | 1 | 0.58 | +0.0, -0.0, -0.0 | 0.9972 | 0.9963 | pass |
| detail/high | 0.35 | 1 | 0.47 | +0.0, -0.0, -0.0 | 0.9980 | 0.9973 | pass |
| gloss/front | 0.46 | 2 | 0.63 | -0.0, -0.0, +0.0 | 0.9972 | 0.9963 | pass |
| gloss/high | 0.41 | 2 | 0.51 | -0.0, -0.0, +0.0 | 0.9980 | 0.9973 | pass |
| gloss/back | 0.68 | 2 | 0.87 | +0.0, +0.0, +0.0 | 0.9957 | 0.9947 | pass |
| metal/front | 0.23 | 1 | 0.48 | +0.0, -0.0, -0.0 | 0.9972 | 0.9963 | pass |
| metal/high | 0.20 | 1 | 0.37 | +0.0, -0.0, -0.0 | 0.9980 | 0.9973 | pass |
| metal/back | 0.29 | 1 | 0.62 | +0.0, +0.0, -0.0 | 0.9957 | 0.9947 | pass |
| lamp/square-closed | 0.49 | 2 | 0.61 | -0.0, +0.0, +0.0 | 0.9972 | 0.9976 | pass |
| lamp/desktop-closed | 0.49 | 2 | 0.61 | -0.0, +0.0, +0.0 | 0.9972 | 0.9976 | pass |
| lamp/mobile-closed | 0.48 | 2 | 0.61 | -0.0, -0.0, -0.0 | 0.9968 | 0.9956 | pass |
| lamp/square-open | 0.60 | 2 | 0.76 | +0.0, +0.0, +0.1 | 0.9970 | 0.9977 | pass |
| lamp/square-side | 0.33 | 1 | 0.54 | +0.0, +0.0, +0.0 | 0.9980 | 0.9976 | pass |

## Cost

Median draw plus one-pixel readback, software GL: 893×900 went from 17.9 to 48.1 ms; 390×440 at DPR 2 from 17.3 to 46.4 ms. The cause is the second (shadow) pass and 25 shadow taps per pixel. **Not measured on a real GPU or phone.**

Transparency was not prototyped.
