# Galaxia — 2D Galaxy Physics Sandbox

A calm, beautiful desktop toy for procedurally generating glowing galaxies and watching
them spin, drift, and collide. Built in Python with `pygame` + `numpy`, following the
[development guide](2d_galaxy_physics_simulator_development_guide.md).

The goal is visual beauty and relaxing, open-ended play — not astrophysical accuracy.
Stars are glowing particles that pass through each other and move under a **simplified,
softened gravity field** (a "restricted N-body" model), which keeps motion smooth and
produces lovely tidal tails during collisions.

## Install & run

```bash
pip install -r requirements.txt
python main.py
```

Requires Python 3.9+. On first launch you'll see a spinning classic spiral.

## What it does

- **5 galaxy types:** spiral, barred spiral, elliptical, irregular, dwarf
- **Seeded procedural generation** — the same seed + parameters always recreate the same galaxy
- **Four modes** (top bar): **Single**, **Collision**, **Builder**, **Random**
- **Simplified gravity** between galaxy centers and stars, tuned for pleasing motion
- **Collisions that merge:** close, slow cores coalesce (momentum-conserving) with a
  starburst flash, and tangential **dynamical friction** lets orbiting pairs spiral in
- **Rewind / scrub** recent history (`←` / `→`) and **screenshot / record** the view (PNG)
- **Glow / bloom / trails** renderer (numpy HDR accumulation buffer + Reinhard tone-map)
- **Camera** pan, zoom, reset, and smooth auto-camera
- **Save / load** favorite galaxies as JSON presets (in `presets/`) and whole scenes
  (all galaxies + settings) as JSON scenes (in `scenes/`)
- **Built-in presets:** Classic Spiral, Barred Spiral, Soft Elliptical, Dwarf Companion,
  Chaotic Irregular
- **Random scenarios:** one galaxy, a two-galaxy collision, or a small cluster — with reroll
  and a **seed field** to reproduce a specific scene
- **Live performance tier** selector, **continuous speed & gravity** sliders, and **undo**

## Controls

| Input | Action |
|-------|--------|
| `Space` | play / pause |
| `N` | step one frame (while paused) |
| `R` | reset / regenerate current scene |
| `1` / `2` / `3` / `4` | switch mode (Single / Collision / Builder / Random) |
| `←` / `→` | rewind / scrub through recent history (pauses; play resumes) |
| `P` | save a screenshot (PNG in `captures/`) |
| `O` | start / stop recording frames (to `captures/rec_…/`) |
| `Ctrl`+`Z` | undo (delete, reroll, mode switch, scene load) |
| `Ctrl`+`S` | save the current scene |
| `A` | toggle auto-camera |
| `T` | toggle star trails |
| `H` | toggle the help line |
| `0` | reset camera |
| mouse wheel | zoom (or scroll the left panel when hovering it) |
| right-drag | pan |
| left-drag a galaxy | move it |
| `Shift` + left-drag | set its velocity vector (drag from center) |
| `[` / `]` | gravity strength down / up |
| top bar `-` / `+` | slower / faster simulation |

Click a galaxy to select it; the right panel lets you adjust its mass, scale, spin, and
black hole, save it as a preset, or delete it. Use the left panel's Type dropdown, sliders,
and **Randomize** to design new galaxies, then **Add galaxy** (Collision/Builder modes).

## Tuning for your computer

Performance scales with star count. Defaults target the **Medium** tier (~9,000 stars).
Pick a tier live from the top-bar **Tier** dropdown, or reduce the **Stars** slider. Most
visual knobs (glow strength, trail length, exposure, internal render scale, palette, physics
softening) live in `galaxy_sim/config.py`.

### Experimental GPU backend

There's an optional GPU render path (moderngl point sprites) for much higher star counts.
It's **off by default**; the numpy renderer is the supported default. To try it:

```bash
pip install moderngl
```

then set `RENDER_BACKEND = "gpu"` in `galaxy_sim/config.py`. If moderngl isn't installed or
a GL context can't be created, the app prints a notice and falls back to numpy automatically.

## Project layout

```
main.py                  app: window, main loop, input, mode glue
galaxy_sim/
  config.py              window, palette, performance tiers, physics tunables
  presets.py             built-in presets + JSON save/load
  scene_io.py            whole-scene save/load (all galaxies + settings)
  scenarios.py           random single / collision / cluster scenes
  core/
    galaxy.py            Galaxy data model
    generators.py        seeded star generators per galaxy type
    simulation.py        flat numpy star arrays + galaxy centers; snapshot/restore
    physics.py           vectorized softened-gravity integration + dynamical friction
    effects.py           collision starburst flashes + core merging
  render/
    camera.py            world<->screen, pan/zoom/auto-camera
    renderer.py          glow / bloom / trails HDR pipeline (numpy, default)
    gpu_renderer.py      experimental moderngl point-sprite backend (opt-in)
  ui/
    widgets.py           Slider / Button / Toggle / Dropdown / Label / TextInput
    panels.py            top bar, creation panel, selected-galaxy panel
    hud.py               minimal stats overlay
  tests.py               headless smoke tests
```

## Tests

Headless (no window needed):

```bash
python -m galaxy_sim.tests
```

Checks seed reproducibility, generator output, physics stability (galaxies stay bound),
camera round-trip, and preset save/load.
