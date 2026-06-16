"""Vectorized simplified gravity (guide section 6 — "Believable Approximation").

This is a *restricted* N-body model, the classic approach for galaxy-collision toys:

  * Galaxy centers (a handful) attract each other with full softened pairwise gravity.
  * Stars are massless test particles that feel gravity only from the galaxy centers,
    never from each other. This is O(N * G) with G small, fully vectorized in numpy,
    and naturally produces tidal tails and bridges during collisions.

Integration is semi-implicit (symplectic) Euler with gravitational softening, which keeps
orbits stable and prevents the "fly-apart" failure mode (guide section 19).
"""

from __future__ import annotations

import numpy as np

from .. import config


def _accel_from_centers(pos: np.ndarray, gpos: np.ndarray, gmass: np.ndarray,
                        gstrength: float, softening2: float) -> np.ndarray:
    """Acceleration on each point in ``pos`` from every galaxy center.

    pos:    (N, 2)   gpos: (G, 2)   gmass: (G,)
    Returns (N, 2).
    """
    if pos.shape[0] == 0 or gpos.shape[0] == 0:
        return np.zeros_like(pos)
    # d[i, j] = gpos[j] - pos[i]      -> (N, G, 2)
    d = gpos[None, :, :] - pos[:, None, :]
    dist2 = np.einsum("ngk,ngk->ng", d, d) + softening2          # (N, G)
    dist = np.sqrt(dist2)
    inv = config.G_CONST * gstrength * gmass[None, :] / (dist2 * dist)
    # a = sum_j inv[i,j] * d[i,j]
    return np.einsum("ng,ngk->nk", inv, d)


def _dynamical_friction(gpos, gvel, gmass):
    """Drag the *tangential* relative motion of overlapping centers, shedding the orbit's
    angular momentum so grazing/orbiting encounters circularize and spiral in to a merge.

    Damping only the tangential component (not the radial one) is the key choice: a
    head-on infall has no tangential relative velocity, so friction leaves it untouched and
    it merges naturally, while an orbiting pair loses angular momentum and decays over a few
    passes. Strength grows with overlap (gaussian in separation) and the perturber's mass,
    normalized by the dragged center's own mass so light companions sink into heavy hosts.
    """
    G = gpos.shape[0]
    acc = np.zeros_like(gpos)
    rng2 = 2.0 * config.FRICTION_RANGE ** 2
    for i in range(G):
        for j in range(G):
            if i == j:
                continue
            d = gpos[j] - gpos[i]
            r2 = float(d @ d)
            overlap = np.exp(-r2 / rng2)
            if overlap < 1e-4:
                continue
            r = np.sqrt(r2) + 1e-9
            rhat = d / r
            relv = gvel[i] - gvel[j]
            vtan = relv - (relv @ rhat) * rhat            # tangential component only
            acc[i] -= config.DYN_FRICTION * overlap * (gmass[j] / gmass[i]) * vtan
    return acc


def step_centers(gpos, gvel, gmass, dt, gstrength):
    """Advance galaxy centers under mutual softened gravity (symplectic Euler)."""
    G = gpos.shape[0]
    if G == 0:
        return
    if G > 1:
        soft2 = config.CENTER_SOFTENING ** 2
        acc = _accel_from_centers(gpos, gpos, gmass, gstrength, soft2)
        # remove self-interaction: a center should not pull on itself. With softening the
        # self term contributes G*m/eps^3 * 0 = 0 because d=0, so it's already zero.
        if config.DYN_FRICTION > 0.0:
            acc = acc + _dynamical_friction(gpos, gvel, gmass)
        gvel += acc * dt
    gpos += gvel * dt


def step_stars(pos, vel, gpos, gmass, dt, gstrength):
    """Advance star particles in the field of the galaxy centers (symplectic Euler)."""
    if pos.shape[0] == 0:
        return
    soft2 = config.SOFTENING ** 2
    acc = _accel_from_centers(pos, gpos, gmass, gstrength, soft2)
    vel += acc * dt
    pos += vel * dt


def step(sim, dt: float):
    """Advance the whole simulation by ``dt`` abstract seconds."""
    gstrength = sim.gravity_strength
    # Centers first (their new positions drive the star field this frame).
    step_centers(sim.gpos, sim.gvel, sim.gmass, dt, gstrength)
    step_stars(sim.pos, sim.vel, sim.gpos, sim.gmass, dt, gstrength)
    # keep Galaxy objects' bulk position in sync for UI / picking / save
    for i, gx in enumerate(sim.galaxies):
        gx.position = (float(sim.gpos[i, 0]), float(sim.gpos[i, 1]))
        gx.velocity = (float(sim.gvel[i, 0]), float(sim.gvel[i, 1]))
