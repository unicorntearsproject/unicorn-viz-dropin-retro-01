"""
Fractal Zoom 2.0 — non-black Mandelbrot voyage with nebula interior shading.

Fixes and upgrades:
  - No hard-black trap: inside-set pixels render as animated dark-nebula detail
  - Orbit-trap based colouring for richer structures during deep zoom
  - Safer precision lifecycle: reset before precision collapse
  - Slow camera drift + target jitter for long-run non-repeating motion
  - Beat pulses zoom and palette, but settles quickly
"""
from __future__ import annotations

__version__ = '0.9.3'

import math

import moderngl
import numpy as np

from unicornviz.effects.base import AudioData, BaseEffect

# Reference-orbit texture width: Z_0..Z_255.  The shader rebases a pixel when
# it reaches the end, so iMaxIter may exceed it.
_REF_SIZE = 256
# Switch to the perturbation path once a pixel step falls below this many
# float32 spacings at the centre (about zoom 8e3 at 1080p, where the plain
# loop's blocks start to exceed a pixel).
_PERTURB_ULPS = 4.0

_VERT = """
#version 330
in vec2 in_vert;
out vec2 v_uv;
void main() {
    v_uv = in_vert;
    gl_Position = vec4(in_vert, 0.0, 1.0);
}
"""

_FRAG = """
#version 330
uniform vec2  iResolution;
uniform vec2  iCenter;
// 1 once float32 can no longer resolve a pixel step around the centre.
uniform int   iPerturb;
// Reference orbit Z_n of the view centre, computed in float64 on the CPU:
// texel n holds Z_n (Z_0 = 0); iRefLen is the last valid index.
uniform sampler2D iRef;
uniform int   iRefLen;
uniform float iZoom;
uniform float iPalShift;
uniform float iBass;
uniform float iMid;
uniform float iTreble;
uniform float iBeat;
uniform float iRotation;
uniform float iVariant;
uniform float iWarpX;
uniform float iWarpY;
uniform float iOrbitScale;
uniform float iTrapBias;
uniform float iSceneSeed;
uniform int   iMaxIter;

in  vec2 v_uv;
out vec4 fragColor;

vec3 palette(float t) {
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 0.9, 0.7);
    vec3 d = mix(vec3(0.03, 0.12, 0.28), vec3(0.11, 0.24, 0.43), iVariant);
    return a + b * cos(6.28318 * (c * t + d));
}

float hash(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 19.19);
    return fract(p.x * p.y);
}

void main() {
    vec2 uv = v_uv * vec2(iResolution.x / iResolution.y, 1.0);
    uv += vec2(iWarpX, iWarpY) * 0.12;

    // Camera rotation
    float c = cos(iRotation);
    float s = sin(iRotation);
    uv = vec2(c * uv.x - s * uv.y, s * uv.x + c * uv.y);

    vec2 dc = (uv * iOrbitScale) / iZoom;     // this pixel's offset from the centre
    vec2 z = vec2(0.0);
    float orbit = 1e9;
    float trap = 1e9;
    int i;
    float m2 = 0.0;

    if (iPerturb == 0) {
        // Shallow: float32 still resolves neighbouring pixels.
        vec2 cplx = iCenter + dc;
        for (i = 0; i < iMaxIter; i++) {
            z = vec2(z.x * z.x - z.y * z.y, 2.0 * z.x * z.y) + cplx;
            m2 = dot(z, z);
            orbit = min(orbit, abs(length(z) - 0.5));
            trap = min(trap, abs(z.x) + abs(z.y) + iTrapBias * 0.02);
            if (m2 > 256.0) {
                break;
            }
        }
    } else {
        // Deep: centre + dc no longer fits float32's mantissa (0.9.2 drew
        // blocks up to 54 px wide for the last third of every voyage, audit
        // 2026-11-26 P2-15).  Perturbation: the pixel iterates only its
        // offset dz from the centre's float64 reference orbit, z = Z_m + dz;
        // dz and dc keep their own exponent, so depth costs no precision.
        // Rebasing (dz = z, m = 0) when the pixel nears zero or the
        // reference runs out keeps it exact.
        vec2 dz = vec2(0.0);
        vec2 zm = vec2(0.0);    // Z_m, carried over: one fetch per iteration
        int m = 0;
        for (i = 0; i < iMaxIter; i++) {
            vec2 w = 2.0 * zm + dz;
            dz = vec2(w.x * dz.x - w.y * dz.y, w.x * dz.y + w.y * dz.x) + dc;
            m++;
            zm = texelFetch(iRef, ivec2(m, 0), 0).xy;
            z = zm + dz;
            m2 = dot(z, z);
            orbit = min(orbit, abs(length(z) - 0.5));
            trap = min(trap, abs(z.x) + abs(z.y) + iTrapBias * 0.02);
            if (m2 > 256.0) {
                break;
            }
            if (m2 < dot(dz, dz) || m >= iRefLen) {
                dz = z;
                zm = vec2(0.0);
                m = 0;
            }
        }
    }

    vec3 col;
    if (i < iMaxIter) {
        // Escaped points: smooth iterations + orbit trap detail
        float smooth_i = float(i) - log2(log2(m2));
        float t = smooth_i / float(iMaxIter);
        float trap_mod = exp(-(11.0 + iTrapBias * 2.0) * orbit);
        float hue = t + iPalShift + iBass * 0.06 + trap_mod * (0.15 + iTrapBias * 0.08);
        hue += 0.08 * sin((z.x + z.y) * (0.55 + iSceneSeed * 0.3) + iVariant * 9.0);
        col = palette(hue);
        col += palette(hue + 0.23 + iSceneSeed * 0.17) * trap_mod * (0.30 + iTreble * 0.35);
    } else {
        // Inside set: never black; render dark nebula texture with subtle life.
        float n = hash(floor((uv + vec2(3.0, 1.7)) * (96.0 + iTrapBias * 48.0) + iPalShift * 30.0 + iSceneSeed * 90.0));
        float swirl = 0.5 + 0.5 * sin(uv.x * (20.0 + iVariant * 10.0) + uv.y * (17.0 + iSceneSeed * 6.0) + iPalShift * 10.0);
        float glow = exp(-5.0 * trap);
        vec3 deep = vec3(0.015, 0.012, 0.028);
        vec3 neb = vec3(0.06, 0.035, 0.11);
        col = mix(deep, neb, n * 0.45 + swirl * 0.35);
        col += vec3(0.08, 0.05, 0.14) * glow * (0.45 + iMid * 0.4 + iTrapBias * 0.05);
    }

    // Beat flash (small)
    col += iBeat * 0.06 * vec3(0.6, 0.4, 1.0);

    // Filmic tone map + gamma
    col = col / (col + 0.7);
    col = pow(clamp(col, 0.0, 1.0), vec3(0.4545));

    fragColor = vec4(col, 1.0);
}
"""

_TARGETS = [
    (-0.7269, 0.1889),
    (-0.5251993, 0.5260),
    (-0.74543, 0.11301),
    (-1.2561, 0.3820),
    (0.2806, 0.5338),
    (-0.8614678, 0.2325938),
]


class FractalZoom(BaseEffect):
    NAME = 'Fractal Zoom'
    AUTHOR = 'unicorn-viz'
    TAGS = ['retro', 'psychedelic', 'chill', 'groovy']
    # Motion is CPU-integrated: a speed change leaves self.time alone.
    SPEED_TIME_BIAS = 1.0
    SPEED_TIME_SCALE = 0.0
    PING_PONG_FRIENDS = [
        'Kaleidoscope',
        'Psychedelic',
        'Unicorn Tears',
        'Copper Bars',
        'Hexy Stars',
        'Plasma',
        'Wormhole',
        'Audio Sine',
        'Tunnel',
        'Tron Grid',
        'Hacker Terminal',
    ]

    def _init(self) -> None:
        self.parameters = {'speed': float(self.config.get('speed', 1.0)), 'max_iter': 220}
        self._prog = self._make_program(_VERT, _FRAG)
        self._vao, self._vbo = self._fullscreen_quad()
        self._choose_next_target(initial=True)

        self._bass = 0.0
        self._mid = 0.0
        self._treble = 0.0
        self._beat = 0.0
        self._beat_zoom = 1.0

        # Long-run drift target to avoid repetitive framing.
        self._drift_x = 0.0
        self._drift_y = 0.0
        self._retarget_t = 0.0
        self._retarget_interval = float(self.rng.uniform(6.0, 11.0))

        self._ref = np.zeros((_REF_SIZE, 2), dtype='f4')
        self._ref_len = 1
        self._ref_tex = self.ctx.texture((_REF_SIZE, 1), 2, dtype='f4')
        self._ref_tex.filter = moderngl.NEAREST, moderngl.NEAREST
        self._build_reference()

    def _build_reference(self) -> None:
        """Pick the shader path and, when deep, upload the centre's orbit.

        The plain float32 loop is kept while a pixel step is at least
        ``_PERTURB_ULPS`` float32 spacings at the centre, so the shallow part
        of a voyage costs what it always did.  Deeper, the centre is iterated
        in float64 here -- at most 255 complex steps of plain Python per frame
        (tens of microseconds), stopping once it escapes -- for the shader's
        perturbation path.
        """
        c = complex(self._cx + self._drift_x / max(self._zoom, 1.0),
                    self._cy + self._drift_y / max(self._zoom, 1.0))
        self._center = (c.real, c.imag)
        step = 2.0 * self._orbit_scale / (max(self._zoom, 1e-6) * max(self.height, 1))
        ulp = float(np.spacing(np.float32(max(abs(c.real), abs(c.imag)))))
        self._perturb = step < _PERTURB_ULPS * ulp
        if not self._perturb:
            return
        ref = self._ref
        z = 0j
        n = 0
        for n in range(1, _REF_SIZE):
            z = z * z + c
            ref[n, 0] = z.real
            ref[n, 1] = z.imag
            if z.real * z.real + z.imag * z.imag > 256.0:
                break
        self._ref_len = n
        self._ref_tex.write(ref.tobytes())

    def _choose_next_target(self, initial: bool = False) -> None:
        self._zoom = float(self.rng.uniform(0.50, 0.96))
        next_idx = int(self.rng.integers(0, len(_TARGETS)))
        if not initial and next_idx == getattr(self, '_target_idx', next_idx):
            next_idx = (next_idx + 1) % len(_TARGETS)
        self._target_idx = next_idx
        base_x, base_y = _TARGETS[self._target_idx]
        scene_span = 0.004 if self._zoom > 0.8 else 0.018
        self._cx = base_x + float(self.rng.uniform(-scene_span, scene_span))
        self._cy = base_y + float(self.rng.uniform(-scene_span, scene_span))
        self._rotation = float(self.rng.uniform(-math.pi, math.pi))
        self._pal_shift = float(self.rng.uniform(0.0, 1.0))
        self._variant = float(self.rng.uniform(0.0, 1.0))
        self._zoom_ceiling = float(self.rng.uniform(8.0e5, 3.2e6))
        self._warp_x = float(self.rng.uniform(-0.14, 0.14))
        self._warp_y = float(self.rng.uniform(-0.14, 0.14))
        self._orbit_scale = float(self.rng.uniform(0.90, 1.14))
        self._trap_bias = float(self.rng.uniform(0.0, 1.0))
        self._scene_seed = float(self.rng.uniform(0.0, 1.0))
        self._target_drift_x = float(self.rng.uniform(-0.018, 0.018))
        self._target_drift_y = float(self.rng.uniform(-0.018, 0.018))
        self._drift_x = 0.0
        self._drift_y = 0.0

    def update(self, dt: float, audio: AudioData) -> None:
        super().update(dt, audio)
        self._bass = audio.bass_n
        self._mid = audio.mid_n
        self._treble = audio.treble_n

        if audio.beat > 0.5:
            self._beat = 1.0
            self._beat_zoom = 2.2
        self._beat = max(0.0, self._beat - dt * 4.0)
        self._beat_zoom = max(1.0, self._beat_zoom - dt * 2.8)

        speed = float(self.parameters['speed'])
        zoom_rate = 0.12 * speed * self._beat_zoom
        self._zoom *= math.exp(dt * zoom_rate)
        self._rotation += dt * (0.08 + self._bass * 0.06) * speed
        self._pal_shift = (self._pal_shift + dt * (0.032 + self._mid * 0.04) * speed) % 1.0
        self._scene_seed = (self._scene_seed + dt * 0.013 * speed) % 1.0

        # Retarget drift every few seconds.
        self._retarget_t += dt
        if self._retarget_t >= self._retarget_interval:
            self._retarget_t = 0.0
            self._retarget_interval = float(self.rng.uniform(6.0, 11.0))
            drift_span = 0.024 if self._zoom < 140.0 else 0.010
            self._target_drift_x = float(self.rng.uniform(-drift_span, drift_span))
            self._target_drift_y = float(self.rng.uniform(-drift_span, drift_span))

        blend = min(1.0, dt * 0.35)
        self._drift_x += (self._target_drift_x - self._drift_x) * blend
        self._drift_y += (self._target_drift_y - self._drift_y) * blend
        drift_mag = math.hypot(self._drift_x, self._drift_y)
        max_drift = 0.032 if self._zoom < 120.0 else 0.014
        if drift_mag > max_drift:
            scale = max_drift / max(drift_mag, 1e-6)
            self._drift_x *= scale
            self._drift_y *= scale

        # Reset well before precision trouble to avoid black traps.
        if self._zoom > self._zoom_ceiling:
            self._choose_next_target()
        self._build_reference()

    def render(self) -> None:
        self._prog['iResolution'].value = (float(self.width), float(self.height))
        self._ref_tex.use(location=0)
        self._prog['iRef'].value = 0
        self._prog['iRefLen'].value = int(self._ref_len)
        self._prog['iCenter'].value = (float(self._center[0]), float(self._center[1]))
        self._prog['iPerturb'].value = int(self._perturb)
        self._prog['iZoom'].value = float(self._zoom)
        self._prog['iPalShift'].value = float(self._pal_shift)
        self._prog['iBass'].value = float(self._bass)
        self._prog['iMid'].value = float(self._mid)
        self._prog['iTreble'].value = float(self._treble)
        self._prog['iBeat'].value = float(self._beat)
        self._prog['iRotation'].value = float(self._rotation)
        self._prog['iVariant'].value = float(self._variant)
        self._prog['iWarpX'].value = float(self._warp_x)
        self._prog['iWarpY'].value = float(self._warp_y)
        self._prog['iOrbitScale'].value = float(self._orbit_scale)
        self._prog['iTrapBias'].value = float(self._trap_bias)
        self._prog['iSceneSeed'].value = float(self._scene_seed)
        self._prog['iMaxIter'].value = int(self.parameters['max_iter'] + self._bass * 26.0)
        self._vao.render(moderngl.TRIANGLE_STRIP)

    def destroy(self) -> None:
        self._vao.release()
        self._vbo.release()
        self._prog.release()
        self._ref_tex.release()
