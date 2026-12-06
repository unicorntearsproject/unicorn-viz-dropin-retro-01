# effects-retro — Unicorn Viz effect pack

**Version 0.9.4**


classic / vintage / painterly demoscene visuals

Each effect subclasses `unicornviz.effects.base.BaseEffect` and is auto-discovered.

## Changelog

- **0.9.4** — ANSI Viewer releases the previous art texture when a file fails to load instead of leaking it (audit 2026-11-26 P3-22); what is drawn is unchanged.
- **0.9.3** — Fractal Zoom stays sharp all the way down: past zoom ~8e3 it iterates each pixel against a float64 reference orbit (perturbation) instead of summing the centre in float32, which turned the last third of every voyage into blocks up to 38 px wide at 1080p (audit 2026-11-26 P2-15; the deep phase costs about twice the GPU time, the shallow phase is unchanged).  Van Gogh's canvas no longer jumps at its time wrap (3.8x a frame step, now 1.0x) and its stars no longer jump at every flow retarget; Van Gogh and Dali bound their hashes so stars and background noise stay alive at long run times (audits 2026-09-30 E2/E4, 2026-11-26 P2-9/P2-14).
- **0.9.2** — ANSI Viewer and Fractal Zoom integrate speed on the CPU and now declare `SPEED_TIME_BIAS` / `SPEED_TIME_SCALE` 1 / 0 so core's `apply_speed` leaves their clock alone on a speed change (audit 2026-11-26 P2-1).
- **0.9.1** — Van Gogh: star/streak hashes and the brush fbm wrap their time terms before hashing (audit 2026-08-03 §8 Class B) — the signature stars and streaklets degraded into banded/frozen patterns at large time phases.
- **0.9.0** — initial versioned release.
