# retro-01 — Unicorn Viz effect pack

**Version 0.9.2**


classic / vintage / painterly demoscene visuals

Each effect subclasses `unicornviz.effects.base.BaseEffect` and is auto-discovered.

## Changelog

- **0.9.2** — ANSI Viewer and Fractal Zoom integrate speed on the CPU and now declare `SPEED_TIME_BIAS` / `SPEED_TIME_SCALE` 1 / 0 so core's `apply_speed` leaves their clock alone on a speed change (audit 2026-11-26 P2-1).
- **0.9.1** — Van Gogh: star/streak hashes and the brush fbm wrap their time terms before hashing (audit 2026-08-03 §8 Class B) — the signature stars and streaklets degraded into banded/frozen patterns at large time phases.
- **0.9.0** — initial versioned release.
