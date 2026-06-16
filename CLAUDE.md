# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies (Python 3.9+ required)
pip install -r requirements.txt

# Run the app
python main.py

# Run headless smoke tests (no window needed)
python -m galaxy_sim.tests

# Optional: GPU backend (off by default)
pip install moderngl
# then set RENDER_BACKEND = "gpu" in galaxy_sim/config.py
```

## Architecture

### Data flow overview

`App` (main.py) owns the main loop and orchestrates four subsystems:
- `Simulation` — owns all state and the flat numpy star arrays
- `Camera` — world ↔ screen coordinate transform
- `Renderer` — HDR compositing pipeline → pygame Surface
- `UI` — panels, widgets, HUD

Each frame: `sim.update(dt)` → `camera.update(sim, dt)` → `renderer.render(sim, camera, dt)` → blit + UI draw.

### Simulation and the flat array design

`Simulation` (`core/simulation.py`) holds every star across *all* galaxies in a single set of flat numpy arrays (`pos`, `vel`, `brightness`, `size`, `color`, `galaxy_id`, `flash`). Galaxy centers have their own parallel arrays (`gpos`, `gvel`, `gmass`). Each `Galaxy` object stores `star_start`/`star_end` slice indices into those flat arrays.

When galaxies are added, removed, or regenerated, `_rebuild()` calls `generators.generate()` for each galaxy and concatenates results into fresh flat arrays. This is the only time Python loops over galaxies; all physics and rendering iterate over the flat arrays.

### Physics model (restricted N-body)

`core/physics.py` uses a *restricted* N-body approach:
- Galaxy **centers** attract each other with full softened pairwise gravity + optional dynamical friction (`step_centers`).
- **Stars** are massless test particles that feel gravity only from galaxy centers — never from each other (`step_stars`). This is O(N × G) and fully vectorized.

Integration is symplectic (velocity-verlet-ish) Euler. Gravitational softening (`SOFTENING`, `CENTER_SOFTENING`) prevents fly-apart. Dynamical friction damps only the *tangential* relative velocity between overlapping centers so grazing orbits spiral inward to a merge while head-on infall is unaffected.

### Collision and merge effects

`core/effects.py` runs after each physics step. It checks for center-pair proximity (`MERGE_RADIUS`) and relative speed (`MERGE_REL_SPEED`). When both thresholds are met, cores coalesce (momentum-conserving center average, stars re-attributed to the survivor) and a starburst `flash` array is lit for nearby stars. The `flash` term is added to `brightness` in the renderer and decays each frame.

### Rendering pipeline

`render/renderer.py` (numpy default) runs at reduced internal resolution (`RENDER_SCALE × viewport`):
1. Star positions projected to pixel coordinates via `Camera`.
2. Stars additively splatted into a float HDR trail buffer — small disk stars use a single pixel, large cores use a soft 5-tap kernel (`_splat`).
3. Trails: the buffer is multiplied by `trail_fade` each frame (persistence = motion blur).
4. Bloom: downsample → separable box blur → upsample (`_upsample_to` uses correct nearest-neighbor to avoid ghost offsets) → add back scaled by `BLOOM_STRENGTH`.
5. ACES filmic tone-map via precomputed uint8 LUT → `pygame.Surface`.

`render/gpu_renderer.py` is an opt-in moderngl point-sprite path; `make_renderer()` in main.py falls back to numpy if moderngl is missing.

### UI dirty flag

UI panels are *not* rebuilt every frame. `App.ui_dirty` is set to `True` whenever state changes (mode switch, selection, slider move, etc.), and `UI.build()` is called once at the start of the next frame. This keeps panel rebuilding off the hot path.

### Configuration

`galaxy_sim/config.py` is the single place for all tunables: window size, palette, render constants, performance tiers, physics constants (G, softening, friction), collision thresholds, capture paths, and default galaxy parameters. Adjust visual or physics feel here rather than hunting through rendering or physics code.

### Persistence

- **Presets** (`presets.py`): individual galaxy parameter sets saved as JSON in `presets/`.
- **Scenes** (`scene_io.py`): whole-scene snapshots (all galaxy configs + settings) saved as JSON in `scenes/`. Note: scenes store *configurations* and regenerate stars on load — they do not store mid-simulation particle positions. That is what `Simulation.snapshot()` / `.restore()` (used for undo and rewind history) does — it copies flat arrays verbatim.
- **Captures**: screenshots and recorded frame sequences go to `captures/` (set by `CAPTURE_DIR_NAME`).

### Modes

`App` has four modes (`single`, `collision`, `builder`, `random`). In `single` mode the scene always mirrors the draft galaxy exactly — any draft parameter change calls `sync_single()` which clears and re-adds one galaxy. In `collision`/`builder` mode the scene persists independently of the draft. `random` mode calls into `scenarios.py` to generate procedural scenes.
