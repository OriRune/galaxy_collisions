# 2D Galaxy Physics Simulator — Development Guide

## 1. Project Vision

Create a calm, beautiful, open-ended 2D desktop sandbox where users procedurally generate galaxies, adjust simple parameters, and watch them spin, drift, interact, and collide over time.

The program should feel more like a meditative visual toy than a technical astronomy tool. Physical realism is useful only when it improves the believability of the visuals. The main success condition is visual beauty: glowing stars, elegant motion, readable galaxy structures, and satisfying galaxy interactions.

## 2. Product Identity

### Working Description

A minimalist particle-glow galaxy sandbox for desktop. Users can create one or more galaxies, choose presets, adjust simple sliders, drag galaxies into position, set motion, and watch the simulation unfold.

### Intended Feeling

- Calm
- Meditative
- Visually beautiful
- Easy to understand
- Open-ended
- Procedural and replayable
- More artistic than scientific

### Not a Priority

This is not intended to be a highly accurate astrophysics simulator. It does not need to model full N-body gravity, star formation, gas dynamics, dust lanes, true dark matter behavior, or realistic galaxy evolution.

## 3. Core Design Pillars

### 1. Beauty First

Every system should support the visual experience. It is better for the simulation to look smooth, graceful, and galaxy-like than to be physically accurate but visually noisy or slow.

### 2. Simple Controls

The user should be able to create a good-looking simulation quickly using presets, sliders, and random generation. The interface should avoid intimidating scientific controls.

### 3. Believable Approximation

Motion should feel plausible. Galaxies should rotate, drift, pull on each other, distort slightly, and merge in visually pleasing ways, but simplified gravitational fields are acceptable.

### 4. Procedural Replayability

Galaxies should be generated from seeds so users can recreate, modify, and save favorites.

### 5. Ordinary Computer Performance

The program should run on normal desktop/laptop hardware. Performance matters more than physical fidelity.

## 4. Target User

The target user is someone who enjoys:

- Space visuals
- Procedural generation
- Relaxing simulation toys
- Screensaver-like visual experiences
- Watching complex systems evolve
- Creating and observing rather than winning or solving

The user should not need astronomy knowledge to enjoy the program.

## 5. Platform and Technical Direction

### Target Platform

Desktop app.

### Initial Language

Python.

### Rendering Direction

Because the program is particle-heavy and visual quality is central, the renderer should eventually use GPU acceleration if possible. A simple CPU-rendered prototype may be acceptable first, but the project should be structured so rendering can be upgraded later.

### Recommended Prototype Path

Start with a Python desktop prototype using a straightforward graphics library. Once the simulation model and controls feel good, move toward a GPU-based renderer for higher particle counts and better glow effects.

Possible implementation layers:

1. **Prototype Layer**
   - Python
   - Simple window/render loop
   - Basic particles
   - Sliders or keyboard controls
   - 1,000–10,000 particles

2. **Visual Upgrade Layer**
   - GPU point rendering
   - Bloom/glow
   - Trails
   - Better camera controls
   - 10,000–50,000+ particles if performance allows

3. **Polish Layer**
   - Preset browser
   - Save/load galaxy templates
   - Improved UI
   - Auto-camera
   - Scenario randomizer

## 6. Simulation Philosophy

### Physics Style

Use simplified/approximate physics rather than true all-particles-attract-all-particles gravity.

The simulation should prioritize:

- Smooth motion
- Stable galaxy structures
- Beautiful orbital patterns
- Good performance
- Dramatic but readable galaxy interactions

### Core Simplification

Instead of every star attracting every other star, each galaxy can be represented by a central mass field, optional central black hole, and a set of star particles influenced by:

- Their own initial orbital velocity
- The galaxy’s central gravitational field
- Other galaxies’ simplified gravity fields
- Optional damping/stabilization forces
- User-controlled simulation speed

### Star Behavior

Stars should:

- Render as glowing points
- Pass through each other
- Not collide
- Not merge
- Not create gas, dust, or star-forming regions
- Move according to simplified gravitational forces

### Galaxy Behavior

Galaxies should:

- Have a position
- Have a velocity
- Have a rotation direction
- Have a radius/scale
- Have a mass
- Have a type
- Own a collection of stars
- Optionally contain a central black hole

## 7. Initial Galaxy Types

The first release should support these galaxy types:

1. Spiral
2. Barred spiral
3. Elliptical
4. Irregular
5. Dwarf

### Launch Presets

Include simple presets such as:

- Classic Spiral
- Barred Spiral
- Soft Elliptical
- Small Dwarf Companion
- Chaotic Irregular
- Two-Galaxy Collision
- Random Encounter

Optional future real-galaxy-inspired presets:

- Milky Way-like spiral
- Andromeda-like spiral
- Large elliptical
- Dwarf satellite

These should be aesthetic inspirations rather than physically accurate models.

## 8. Procedural Galaxy Generation

Each galaxy should be generated from a seed. The same seed and parameters should recreate the same galaxy.

### Core User-Editable Parameters

Initial release parameters:

- Galaxy type
- Number of stars
- Galaxy radius
- Arm count
- Position
- Direction
- Velocity
- Rotation
- Mass
- Scale
- Random seed
- Optional central black hole toggle

### Parameters to Leave Out of Initial Release

These can be deferred:

- Core size
- Arm tightness
- Dust amount
- Detailed star color distribution
- Galaxy age
- Bar strength
- Star formation regions
- Gas dynamics
- Dark matter halos
- Color palette editor

### Spiral Galaxy Generator

A spiral galaxy should be generated with:

- A dense central core
- Multiple arms
- Stars distributed along curved arm paths
- Some random scatter so the arms feel organic
- Rotation direction inherited from the galaxy settings
- Optional slight brightness variation between stars

Key controls:

- Star count
- Radius
- Arm count
- Rotation speed
- Seed

### Barred Spiral Galaxy Generator

A barred spiral should include:

- A central elongated bar
- Spiral arms beginning near the ends of the bar
- A dense central region
- Similar controls to the spiral generator

For the first version, bar strength may be fixed rather than exposed as a user slider.

### Elliptical Galaxy Generator

An elliptical galaxy should include:

- Smooth oval distribution
- Dense core fading outward
- Less visible rotational structure than spirals
- Subtle random motion
- Soft, calm appearance

### Irregular Galaxy Generator

An irregular galaxy should include:

- Uneven star distribution
- Multiple clumps
- Asymmetric shape
- More chaotic initial velocities
- No clear spiral arms

### Dwarf Galaxy Generator

A dwarf galaxy should include:

- Smaller radius
- Lower star count
- Lower mass
- Softer and simpler structure
- Useful as a companion galaxy in collision scenarios

## 9. Rendering and Visual Style

### Overall Style

Minimalist particle glow.

The display should emphasize dark space, glowing points, smooth trails, and elegant motion. It should avoid clutter and heavy scientific overlays.

### Star Appearance

Stars should appear as:

- Glowing points
- Small particles
- Slight brightness variation
- Optional subtle size variation
- One main color or slight random color variation

### Visual Effects

Initial visual effects should include:

- Glow
- Bloom-like brightness accumulation
- Optional trails
- Optional motion blur
- Smooth fading
- Dark background

### Color

Initial release can use a single main star color with slight random variation. Palette customization can be deferred.

### Collision Visuals

For the first version, do not focus on advanced visual collision effects such as:

- Tidal streams
- Star bridges
- Distorted spiral arms
- Ejected stars
- Ring waves
- Bright merger cores

Some of these may emerge naturally from particle motion, but they do not need to be hand-authored for the MVP.

## 10. User Interaction

### Main User Flow

The user should be able to:

1. Open the program.
2. Choose a preset or create a random galaxy.
3. Adjust simple sliders.
4. Add one or more galaxies.
5. Drag galaxies into position.
6. Set direction and velocity.
7. Start the simulation.
8. Pause, resume, speed up, slow down, or reset.
9. Watch the galaxies spin and collide.

The user should be able to get to an interesting visual result within 30 seconds.

### Creation Methods

Initial release should support:

- Presets
- Sliders
- Random generation

Do not build a complex advanced editor at first.

### Direct Manipulation

Users should be able to:

- Drag galaxies before the simulation starts
- Move galaxies during the simulation
- Add galaxies during the simulation
- Delete or clear particles
- Change gravity strength
- Drop in black holes
- Change time speed

Painting stars/dust is not needed because dust is excluded from the initial design.

## 11. Controls

### Basic Simulation Controls

Required:

- Play
- Pause
- Reset
- Fast-forward
- Slow motion
- Step frame-by-frame

Deferred:

- Rewind
- Full timeline scrubbing

### Time

Simulation time should be abstract, not displayed as real years.

The user should be able to choose between slower majestic motion and faster visual payoff.

### Camera

Required:

- Pan
- Zoom
- Auto-camera option

Optional later:

- Cinematic mode
- Saved camera paths
- UI-free viewing mode

### Measurements and Overlays

Initial release should include only basic labels or measurements.

Possible basic overlays:

- Star count
- Simulation speed
- Galaxy count
- Selected galaxy type
- FPS/performance indicator
- Gravity strength

Avoid scientific views such as density maps, velocity maps, mass maps, and age maps in the first release.

## 12. Main Program Modes

### Include in First Version

#### 1. Single Galaxy Mode

Purpose: Generate one galaxy and watch it rotate.

Features:

- Choose galaxy type
- Adjust basic parameters
- Randomize seed
- Start/pause/reset
- Zoom and pan

#### 2. Collision Mode

Purpose: Create two or more galaxies and watch interactions.

Features:

- Place galaxies
- Set velocity vectors
- Set mass/scale/type
- Start/pause/reset
- Change simulation speed

#### 3. Basic Galaxy Builder

Purpose: Customize galaxies through simple sliders and save favorite presets.

Features:

- Type selector
- Star count
- Radius
- Arm count where applicable
- Mass
- Scale
- Rotation
- Seed
- Save preset

#### 4. Random Scenario Mode

Purpose: Generate interesting galaxy arrangements quickly.

Features:

- Random one-galaxy scene
- Random two-galaxy collision
- Random multi-galaxy scene
- Reroll button

### Defer Until Later

- Cinematic mode
- Educational mode
- Export images
- Export videos
- Scientific visualization modes

## 13. MVP Definition

The MVP should prove that the core experience is beautiful, simple, and satisfying.

### MVP Features

Required:

- Desktop Python app
- 2D particle rendering
- Minimalist glowing stars
- Spiral galaxy generator
- Elliptical galaxy generator
- At least one irregular or dwarf generator
- Seed-based procedural generation
- Ability to create one or two galaxies
- Basic simplified gravity model
- Stars pass through each other
- Optional central black hole toggle
- Basic UI controls
- Sliders for core parameters
- Drag-to-position galaxies
- Velocity/direction control
- Play/pause/reset
- Speed controls
- Zoom and pan
- Auto-camera
- Basic labels/measurements
- Save favorite galaxy presets

### MVP Exclusions

Do not include in the first version:

- True N-body gravity
- Gas clouds
- Dust clouds
- Star formation
- Dark matter simulation
- Realistic astrophysical time scale
- Rewind
- Timeline scrubbing
- Video export
- Image export
- Cinematic no-UI mode
- Scientific view modes
- Full color palette editor
- Complex educational overlays
- 3D mode

### MVP Wow Moment

Within 30 seconds, the user should be able to watch glowing galaxies spin and collide in a visually pleasing way.

### MVP Success Criteria

The MVP is successful if:

- It looks beautiful even with one galaxy.
- It runs smoothly on an ordinary computer.
- The controls are understandable without instructions.
- Two-galaxy collisions feel satisfying to watch.
- Procedural galaxies have enough variation to invite rerolling.
- The user wants to leave the simulation running just to watch it.

## 14. Suggested Development Milestones

### Milestone 1: Render Loop and Particles

Goal: Display a field of glowing particles.

Tasks:

- Create desktop window
- Implement render loop
- Draw particles
- Add dark background
- Add basic glow or simulated glow
- Add FPS display
- Test particle count limits

Acceptance criteria:

- Program opens reliably.
- Particles render smoothly.
- The visual foundation already feels pleasant.

### Milestone 2: Single Galaxy Generator

Goal: Generate a stable rotating spiral galaxy.

Tasks:

- Implement galaxy data structure
- Implement seeded random generation
- Generate spiral arms
- Assign initial velocities
- Add simple central gravity
- Tune rotation so the galaxy holds together visually

Acceptance criteria:

- A spiral galaxy appears centered.
- It rotates smoothly.
- It remains visually coherent for a satisfying amount of time.

### Milestone 3: Camera Controls

Goal: Let the user view the simulation comfortably.

Tasks:

- Add pan
- Add zoom
- Add reset camera
- Add optional auto-camera

Acceptance criteria:

- User can inspect the galaxy at different scales.
- Auto-camera keeps the main action visible.

### Milestone 4: Basic UI Controls

Goal: Let users create and adjust galaxies.

Tasks:

- Add galaxy type selector
- Add star count slider
- Add radius slider
- Add arm count slider
- Add mass slider
- Add rotation control
- Add seed field/randomize button
- Add play/pause/reset
- Add speed controls

Acceptance criteria:

- User can create a new galaxy without editing code.
- Controls are simple and understandable.

### Milestone 5: Multiple Galaxy Support

Goal: Support collisions and interactions.

Tasks:

- Allow multiple galaxies in one scene
- Add position controls
- Add velocity vectors
- Allow dragging galaxies before simulation
- Apply simplified gravity between galaxy centers and particles
- Add scenario reset

Acceptance criteria:

- User can create two galaxies.
- User can set them on a collision course.
- The interaction looks visually interesting.

### Milestone 6: Additional Galaxy Types

Goal: Add visual variety.

Tasks:

- Add elliptical generator
- Add barred spiral generator
- Add dwarf generator
- Add irregular generator
- Add presets for each type

Acceptance criteria:

- Each galaxy type is visually distinct.
- Presets produce attractive results quickly.

### Milestone 7: Save Favorite Presets

Goal: Let users keep generated galaxies.

Tasks:

- Save galaxy parameters and seed
- Load saved presets
- Name presets
- Store presets in a simple local file

Acceptance criteria:

- User can save and reload a favorite galaxy.
- The same seed recreates the same result.

### Milestone 8: Visual Polish

Goal: Make the simulator feel beautiful and cohesive.

Tasks:

- Improve glow
- Add optional trails
- Add smoother motion
- Tune color/brightness
- Improve UI layout
- Add calm default settings
- Add random scenario button

Acceptance criteria:

- The program feels pleasant and polished.
- Random scenarios often produce attractive results.
- The user can enjoy the simulation passively.

## 15. Proposed Data Model

### Galaxy

```text
Galaxy
- id
- name
- type
- seed
- position
- velocity
- rotation_direction
- rotation_speed
- mass
- radius
- scale
- star_count
- arm_count
- has_black_hole
- black_hole_mass
- particles
```

### Star Particle

```text
StarParticle
- position
- velocity
- brightness
- size
- color_variation
- parent_galaxy_id
```

### Simulation

```text
Simulation
- galaxies
- particles
- gravity_strength
- time_scale
- is_paused
- camera
- selected_galaxy
- render_settings
```

### Preset

```text
GalaxyPreset
- preset_name
- galaxy_type
- seed
- star_count
- radius
- arm_count
- mass
- scale
- rotation_speed
- has_black_hole
```

## 16. Suggested UI Layout

### Main Screen

The screen should be mostly simulation view, with controls kept compact.

Suggested layout:

- Large central simulation viewport
- Left panel for galaxy creation
- Right or bottom panel for selected galaxy settings
- Top bar for play/pause/reset/speed
- Minimal overlay for FPS, star count, and selected object

### Important UI Principles

- Keep controls visually quiet.
- Use plain-language labels.
- Prefer sliders and buttons over numeric fields.
- Hide advanced options unless needed.
- Make randomization easy.
- Make reset easy.
- Make the default scene attractive.

## 17. Preset Examples

### Classic Spiral

- Type: Spiral
- Star count: Medium
- Radius: Medium-large
- Arm count: 3 or 4
- Rotation: Moderate
- Black hole: Optional off by default

### Barred Spiral

- Type: Barred spiral
- Star count: Medium-high
- Radius: Medium-large
- Arm count: 2
- Rotation: Moderate
- Black hole: Optional

### Soft Elliptical

- Type: Elliptical
- Star count: Medium
- Radius: Medium
- Rotation: Slow
- Black hole: Optional

### Dwarf Companion

- Type: Dwarf
- Star count: Low
- Radius: Small
- Mass: Low
- Rotation: Slow

### Chaotic Irregular

- Type: Irregular
- Star count: Medium
- Radius: Medium
- Rotation: Mixed/chaotic
- Mass: Medium-low

### Two-Galaxy Collision

- Two galaxies placed apart
- Velocity vectors aimed toward each other
- Slower majestic speed by default
- Auto-camera enabled

## 18. Performance Targets

Because the target is ordinary computers, performance should be tested early.

### Initial Particle Targets

Use performance tiers:

- Low: 1,000–5,000 stars
- Medium: 5,000–20,000 stars
- High: 20,000–50,000 stars
- Experimental: 50,000+

The exact particle target should be determined through prototype testing.

### Performance Priorities

1. Maintain smooth frame rate.
2. Preserve visual beauty.
3. Keep interactions responsive.
4. Increase particle count only when performance allows.
5. Avoid expensive true N-body calculations.

## 19. Risks and Mitigations

### Risk: Python Rendering May Be Too Slow

Mitigation:

- Start with simple particle counts.
- Keep simulation and rendering modular.
- Move rendering to GPU acceleration if needed.
- Use approximate gravity.
- Offer particle count presets.

### Risk: Galaxies Fly Apart Too Quickly

Mitigation:

- Tune initial orbital velocities.
- Use softened gravity.
- Add stabilizing forces if needed.
- Prioritize pleasing motion over strict realism.

### Risk: UI Becomes Too Technical

Mitigation:

- Use presets first.
- Keep sliders simple.
- Hide advanced settings.
- Use plain labels like “Size,” “Stars,” and “Spin” instead of overly technical terms.

### Risk: Collisions Look Underwhelming

Mitigation:

- Tune velocity presets.
- Use auto-camera.
- Add trails/glow.
- Slow time during close interaction.
- Use curated collision presets.

### Risk: Visuals Feel Flat

Mitigation:

- Improve glow and brightness falloff.
- Add slight star variation.
- Use density-based brightness.
- Add trails or motion blur.
- Tune background contrast.

## 20. Future Feature Backlog

Potential future additions:

- Save/load full simulations
- Export screenshots
- Export video/GIF
- More galaxy presets
- Real galaxy-inspired presets
- Multiple rendering styles
- Gas/dust visualization
- Star formation visualization
- Stronger black hole visuals
- Accretion disk visuals
- Gravitational-lensing-inspired visual effects
- Galaxy collision timeline presets
- Auto-generated cinematic camera paths
- Music or audio-reactive visuals
- Screensaver mode
- Web gallery for sharing seeds/scenarios
- Educational annotations
- Scientific view modes
- 3D version

## 21. Open Decisions

These items remain undecided and should be resolved during development:

1. Final program name.
2. Exact Python graphics/rendering library.
3. Target particle count for ordinary computers.
4. Whether to include barred spiral in the MVP or first post-MVP update.
5. How detailed the black hole toggle should be.
6. How much direct editing should be allowed during active simulation.
7. Whether saved presets should include only galaxy parameters or full scenario setups.
8. Whether the UI should be built into the rendering window or use a separate desktop GUI layer.
9. Whether collisions should use purely emergent behavior or additional visual exaggeration.
10. Whether the first public version should include random scenario mode.

## 22. Recommended Initial Build Order

Build in this order:

1. Basic particle renderer
2. Single stable spiral galaxy
3. Camera zoom/pan
4. Play/pause/reset/speed controls
5. Simple UI sliders
6. Seeded generation
7. Two-galaxy collision
8. Elliptical/dwarf/irregular generators
9. Save/load galaxy presets
10. Visual polish

This order keeps the project focused on proving the most important experience first: generating a beautiful galaxy and watching it move.

## 23. Final Working Vision

A relaxing 2D desktop galaxy sandbox made in Python, focused on minimalist glowing particle visuals and approachable controls. Users can create spiral, barred spiral, elliptical, irregular, and dwarf galaxies from presets, sliders, or random seeds, then watch them rotate, drift, and collide. The simulation uses simplified gravitational fields rather than full physical accuracy, prioritizing performance and beauty on ordinary computers. The first version should deliver a strong visual experience quickly: within 30 seconds, users should be able to generate galaxies, set them in motion, and enjoy watching them spin or collide.
