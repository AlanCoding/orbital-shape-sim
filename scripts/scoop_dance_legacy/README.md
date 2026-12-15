# Historical rotovator seeds

These six exploratory scripts came from the supplied `orbital_scoop_codex_bundle`.
The source brief is preserved in [the handoff](../../docs/scoop_dance/handoff.md).
The current implementation is described in the
[scoop orbit study](../../docs/scoop_dance/README.md).

The legacy scripts retain their original kilometre-based calculations and
fixed 200 km circular centre. Their local imports now work when invoked directly
by path; the old `/mnt/data` path injection was removed. Two-dimensional cross
products use explicit scalar expressions for NumPy 2.x.

From the repository root: `python scripts/scoop_dance_legacy/rotovator_cycle_check.py`.

These are **kinematic or fixed-centre seeds**, not verified tension-only cycles.
Prescribed spin acceleration needs a transverse force a flexible cable cannot
supply. They do not implement the owner's later clarification that the mothership
consists of two equal massive barbell ends. Do not import them into the active
SI-unit engine.
