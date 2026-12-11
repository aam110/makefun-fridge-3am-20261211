# The Yogurt Funeral (He's Still Waving) 🕯️🥛

[![make.fun](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/aam110/makefun-fridge-3am-20261211/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/aam110/makefun-fridge-3am-20261211/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

Entry for [One Image: The Fridge at 3 A.M.](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d) on make.fun.

![The expired yogurt waves from its takeout-box coffin while the fridge mourns](preview.png)

## The story

3:00 a.m. The fridge light clicks on — and it's a funeral.

The expired yogurt lies in an open takeout box on the middle shelf, satin
pillow under its cup, foil lid peeled half-back, bouquet on the coffin,
candles lit at both corners. The milk carton stands on a stack of cookbooks
preaching with a little book held high. The pickle dabs its tears with a
tissue and clutches a flower; the eggs weep at the foot of the coffin; jars,
bottles, cheese, carrot, broccoli and tomato bow their heads on every shelf.

And in the back, unnoticed, the cake is quietly eating itself — slice
already missing, fork on its way to its own mouth, eyes sliding sideways.

Oh — and the guest of honour? Lid half-lifted, eyes wide open, **waving**.
The label says `EXP 3 A.M.` Nobody told him. Or he doesn't care.

## How it works

`main.py` is a single Python-stdlib program with its own tiny rasteriser
(scanline polygons, gradient ellipses, alpha glows, thick strokes, a 5×7
bitmap font for the one label) and a hand-rolled PNG encoder
(`zlib` + `struct`). No network, no randomness, no clock — the picture is
drawn from pure geometry, so two runs are byte-identical.

- Output: one 1024×1024 PNG (≤ 1 MiB) at `$MAKEFUN_OUTPUT_DIR/entry.png`
- Runtime: ~5 seconds, Python 3 standard library only
- Deterministic: verified byte-identical across repeated runs

## Run it

```sh
MAKEFUN_OUTPUT_DIR=/tmp/fridge-out python3 main.py
# -> /tmp/fridge-out/entry.png
```

## Previews

| Full 1024×1024 | Half size |
|---|---|
| ![preview](preview.png) | ![preview 512](preview-512.png) |

## License

MIT — see [LICENSE](LICENSE).
