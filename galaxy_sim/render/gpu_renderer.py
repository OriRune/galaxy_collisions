"""Experimental GPU render backend (moderngl point sprites).

EXPERIMENTAL / opt-in. Set ``config.RENDER_BACKEND = "gpu"`` and ``pip install moderngl``.
If moderngl is missing or a GL context can't be created, the app falls back to the numpy
renderer automatically (see ``main.make_renderer``).

Design: a *standalone* (offscreen) moderngl context renders the star field into HDR
framebuffers — additive soft point sprites, a persistence buffer for trails, a small bloom,
and an ACES tone-map — then reads the result back into a pygame ``Surface`` matching the
numpy renderer's contract (``render(...) -> Surface`` blitted at the viewport). The readback
costs a few ms, but the heavy per-star splat and bloom run on the GPU, so this scales to far
higher star counts than the CPU path. Same public interface as ``render.renderer.Renderer``.
"""

from __future__ import annotations

import numpy as np
import pygame

from .. import config

# --- GLSL -------------------------------------------------------------------
_POINT_VS = """
#version 330
in vec2 in_pos;
in float in_bright;
in float in_size;
in vec3 in_color;
uniform vec2 u_center;
uniform float u_zoom;
uniform vec2 u_vp;          // viewport (vw, vh) in window pixels
uniform float u_psize;
uniform float u_psize_max;
out vec3 v_color;
out float v_bright;
void main() {
    vec2 d = in_pos - u_center;
    // matches the numpy projection: fbo covers the viewport, origin at its center
    vec2 clip = vec2(d.x * u_zoom * 2.0 / u_vp.x, d.y * u_zoom * 2.0 / u_vp.y);
    gl_Position = vec4(clip, 0.0, 1.0);
    gl_PointSize = clamp(u_psize * (0.6 + in_size), 1.0, u_psize_max);
    v_color = in_color;
    v_bright = in_bright;
}
"""

_POINT_FS = """
#version 330
in vec3 v_color;
in float v_bright;
out vec4 f_color;
void main() {
    vec2 q = gl_PointCoord - vec2(0.5);
    float d2 = dot(q, q) * 4.0;        // 0 at center -> 1 at edge
    float a = exp(-d2 * 3.0);          // soft gaussian falloff
    f_color = vec4(v_color * (v_bright * a), a);
}
"""

_QUAD_VS = """
#version 330
in vec2 in_vert;
out vec2 uv;
void main() {
    uv = in_vert * 0.5 + 0.5;
    gl_Position = vec4(in_vert, 0.0, 1.0);
}
"""

_FADE_FS = """
#version 330
in vec2 uv;
uniform sampler2D tex;
uniform float u_fade;
out vec4 f_color;
void main() { f_color = texture(tex, uv) * u_fade; }
"""

_BLUR_FS = """
#version 330
in vec2 uv;
uniform sampler2D tex;
uniform vec2 u_dir;        // texel step along blur axis
out vec4 f_color;
void main() {
    // 9-tap gaussian
    float w[5] = float[](0.227, 0.194, 0.121, 0.054, 0.016);
    vec4 c = texture(tex, uv) * w[0];
    for (int i = 1; i < 5; ++i) {
        c += texture(tex, uv + u_dir * float(i)) * w[i];
        c += texture(tex, uv - u_dir * float(i)) * w[i];
    }
    f_color = c;
}
"""

_COMPOSITE_FS = """
#version 330
in vec2 uv;
uniform sampler2D tex_acc;
uniform sampler2D tex_bloom;
uniform sampler2D tex_bg;
uniform float u_bloom;
uniform float u_exposure;
out vec4 f_color;
vec3 aces(vec3 x) {
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}
void main() {
    vec3 hdr = texture(tex_acc, uv).rgb
             + texture(tex_bloom, uv).rgb * u_bloom
             + texture(tex_bg, uv).rgb;
    vec3 mapped = aces(hdr * u_exposure);
    f_color = vec4(pow(mapped, vec3(1.0 / 2.2)), 1.0);
}
"""


class GpuRenderer:
    def __init__(self, size):
        import moderngl                       # deferred: optional dependency
        self.mgl = moderngl
        self.ctx = moderngl.create_standalone_context()
        self.ctx.enable(moderngl.PROGRAM_POINT_SIZE)

        # Public knobs (mirror the numpy renderer so the App can treat them the same).
        self.trail_enabled = True
        self.trail_fade = config.TRAIL_FADE_DEFAULT
        self.bloom_strength = config.BLOOM_STRENGTH
        self.exposure = config.EXPOSURE
        self.point_gain = 1.05
        self.scale = config.RENDER_SCALE
        self.point_size = 2.6
        self.point_size_max = 9.0

        self._point_prog = self.ctx.program(vertex_shader=_POINT_VS, fragment_shader=_POINT_FS)
        self._fade_prog = self.ctx.program(vertex_shader=_QUAD_VS, fragment_shader=_FADE_FS)
        self._blur_prog = self.ctx.program(vertex_shader=_QUAD_VS, fragment_shader=_BLUR_FS)
        self._comp_prog = self.ctx.program(vertex_shader=_QUAD_VS, fragment_shader=_COMPOSITE_FS)

        quad = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        self._quad_vbo = self.ctx.buffer(quad.tobytes())
        # Cache one quad VAO per fullscreen program (avoid per-frame GL object churn).
        self._fade_vao = self.ctx.vertex_array(self._fade_prog, [(self._quad_vbo, "2f", "in_vert")])
        self._blur_vao = self.ctx.vertex_array(self._blur_prog, [(self._quad_vbo, "2f", "in_vert")])
        self._comp_vao = self.ctx.vertex_array(self._comp_prog, [(self._quad_vbo, "2f", "in_vert")])

        self._vbo = None
        self._vbo_floats = 0
        self._ping = 0
        self._alloc(size)

    # ------------------------------------------------------------------ alloc
    def _tex(self, w, h, comp=4, dtype="f2"):
        t = self.ctx.texture((w, h), comp, dtype=dtype)
        t.repeat_x = t.repeat_y = False
        t.filter = (self.mgl.LINEAR, self.mgl.LINEAR)
        return t

    def _alloc(self, size):
        self.w, self.h = max(1, int(size[0])), max(1, int(size[1]))
        self.rw = max(1, int(self.w * self.scale))
        self.rh = max(1, int(self.h * self.scale))
        bw, bh = max(1, self.rw // config.BLOOM_DOWNSCALE), max(1, self.rh // config.BLOOM_DOWNSCALE)

        self._acc = [self._tex(self.rw, self.rh), self._tex(self.rw, self.rh)]
        self._acc_fbo = [self.ctx.framebuffer(color_attachments=[t]) for t in self._acc]
        self._bloom_a = self._tex(bw, bh)
        self._bloom_b = self._tex(bw, bh)
        self._bloom_fbo_a = self.ctx.framebuffer(color_attachments=[self._bloom_a])
        self._bloom_fbo_b = self.ctx.framebuffer(color_attachments=[self._bloom_b])
        self._out_tex = self._tex(self.rw, self.rh, comp=3, dtype="f1")
        self._out_fbo = self.ctx.framebuffer(color_attachments=[self._out_tex])
        for fbo in (*self._acc_fbo, self._out_fbo):
            fbo.use(); fbo.clear(0.0, 0.0, 0.0, 0.0)

        self._bg_tex = self._build_background_texture()
        self._trial_render()

    def _build_background_texture(self):
        from .renderer import Renderer
        # Reuse the numpy background generator for visual parity, then upload it.
        tmp = Renderer.__new__(Renderer)
        tmp.w, tmp.h, tmp.rw, tmp.rh, tmp.scale = self.w, self.h, self.rw, self.rh, self.scale
        bg = Renderer._build_background(tmp)
        if bg is None:
            bg = np.zeros((self.rh, self.rw, 3), dtype="f4")
        return self._upload_rgb(bg.astype("f4"))

    def _upload_rgb(self, arr):
        t = self.ctx.texture((arr.shape[1], arr.shape[0]), 3, dtype="f4")
        t.write(np.ascontiguousarray(arr).tobytes())
        t.filter = (self.mgl.LINEAR, self.mgl.LINEAR)
        return t

    def resize(self, size):
        if int(size[0]) != self.w or int(size[1]) != self.h:
            self._alloc(size)

    def clear_trails(self):
        for fbo in self._acc_fbo:
            fbo.use(); fbo.clear(0.0, 0.0, 0.0, 0.0)

    # ------------------------------------------------------------------ render
    def _trial_render(self):
        """Exercise the quad passes once so shader/FBO errors surface in __init__
        (where the factory can catch them and fall back to numpy)."""
        self._out_fbo.use()
        self._out_fbo.clear(0.0, 0.0, 0.0, 1.0)
        self._comp_prog["tex_acc"] = 0
        self._comp_prog["tex_bloom"] = 1
        self._comp_prog["tex_bg"] = 2
        self._comp_prog["u_bloom"] = 0.0
        self._comp_prog["u_exposure"] = 1.0
        self._acc[0].use(0); self._bloom_a.use(1); self._bg_tex.use(2)
        self._comp_vao.render(self.mgl.TRIANGLE_STRIP)

    def _upload_points(self, sim):
        n = sim.star_count
        buf = np.empty((n, 7), dtype="f4")
        buf[:, 0:2] = sim.pos
        bright = sim.brightness.astype("f4")
        if sim.flash.shape[0] == n:
            bright = bright + sim.flash
        buf[:, 2] = bright * self.point_gain
        buf[:, 3] = sim.size
        buf[:, 4:7] = sim.color.astype("f4") * (1.0 / 255.0)
        data = buf.tobytes()
        if self._vbo is None or len(data) > self._vbo_floats:
            self._vbo = self.ctx.buffer(data, dynamic=True)
            self._vbo_floats = len(data)
            self._point_vao = self.ctx.vertex_array(
                self._point_prog,
                [(self._vbo, "2f 1f 1f 3f", "in_pos", "in_bright", "in_size", "in_color")])
        else:
            self._vbo.write(data)
        return n

    def render(self, sim, camera, dt: float = 0.016667) -> pygame.Surface:
        mgl = self.mgl
        prev = self._acc_fbo[self._ping]
        cur_i = 1 - self._ping
        cur = self._acc_fbo[cur_i]

        # --- accumulation buffer: faded history, then additive points on top ---
        cur.use()
        cur.clear(0.0, 0.0, 0.0, 0.0)
        fade = self.trail_fade if self.trail_enabled else 0.0
        if fade > 0.0:
            self.ctx.disable(mgl.BLEND)
            self._fade_prog["tex"] = 0
            self._fade_prog["u_fade"] = float(fade ** (dt * 60.0))
            self._acc[self._ping].use(0)
            self._fade_vao.render(mgl.TRIANGLE_STRIP)

        if sim.star_count > 0:
            n = self._upload_points(sim)
            self.ctx.enable(mgl.BLEND)
            self.ctx.blend_func = (mgl.ONE, mgl.ONE)        # additive
            self._point_prog["u_center"] = (float(camera.center[0]), float(camera.center[1]))
            self._point_prog["u_zoom"] = float(camera.zoom)
            self._point_prog["u_vp"] = (float(camera.vw), float(camera.vh))
            self._point_prog["u_psize"] = float(self.point_size)
            self._point_prog["u_psize_max"] = float(self.point_size_max)
            self._point_vao.render(mgl.POINTS, vertices=n)
            self.ctx.disable(mgl.BLEND)

        # --- bloom: downsample (linear) + separable gaussian ---
        self._bloom_fbo_a.use()
        self._bloom_fbo_a.clear(0.0, 0.0, 0.0, 0.0)
        self._fade_prog["tex"] = 0
        self._fade_prog["u_fade"] = 1.0
        self._acc[cur_i].use(0)
        self._fade_vao.render(mgl.TRIANGLE_STRIP)   # copy/downsample (linear filter)
        for _ in range(max(1, config.BLOOM_PASSES)):
            self._bloom_fbo_b.use()
            self._blur_prog["tex"] = 0
            self._blur_prog["u_dir"] = (1.0 / self._bloom_a.width, 0.0)
            self._bloom_a.use(0)
            self._blur_vao.render(mgl.TRIANGLE_STRIP)
            self._bloom_fbo_a.use()
            self._blur_prog["u_dir"] = (0.0, 1.0 / self._bloom_a.height)
            self._bloom_b.use(0)
            self._blur_vao.render(mgl.TRIANGLE_STRIP)

        # --- composite + ACES tone-map -> 8-bit output ---
        self._out_fbo.use()
        self._comp_prog["tex_acc"] = 0
        self._comp_prog["tex_bloom"] = 1
        self._comp_prog["tex_bg"] = 2
        self._comp_prog["u_bloom"] = float(self.bloom_strength)
        self._comp_prog["u_exposure"] = float(self.exposure)
        self._acc[cur_i].use(0)
        self._bloom_a.use(1)
        self._bg_tex.use(2)
        self._quad_vao(self._comp_prog).render(mgl.TRIANGLE_STRIP)

        # --- read back to a pygame Surface (GL origin is bottom-left -> flip) ---
        raw = self._out_fbo.read(components=3, dtype="f1")
        img = np.frombuffer(raw, dtype=np.uint8).reshape(self.rh, self.rw, 3)
        surf = pygame.image.frombuffer(np.ascontiguousarray(img[::-1]).tobytes(),
                                       (self.rw, self.rh), "RGB")
        if (self.rw, self.rh) != (self.w, self.h):
            surf = pygame.transform.smoothscale(surf, (self.w, self.h))

        self._ping = cur_i
        return surf
