# A closed ideal two-collector cycle with two reel controls

See the [short comparison](designs.md) and [numerical study](rotovator_study.md)
for the subsequent freely moving, exact-gravity refinement. This page preserves
the first-stage ideal solution; the later candidates are separately rejected for required
compression during reset.

14 December 2026. **The proposed inner/outer split works in the requested
idealization.** The new calculation closes release, continuous atmospheric
flight, position-and-velocity-matched capture, tip service/reset, and the next
release. Two collectors alternate at opposite orbital longitudes. A half-orbit
cell suffices; a full-orbit replay and a separately integrated second collector
verify that symmetry.

This is a **prescribed circular midpoint, torque-free rotor** model. It omits
tidal torque and finite-mass midpoint recoil. It is deliberately simpler than
the earlier freely coupled barbell experiment. It is not a finite-mass,
continuous-thruster verification or a hardware design. Unlike the earlier
rejected examples, this controller does not require a cable to push in its own
ideal dynamics, and it does not correct velocity by an impact at capture.

Implementation: [`reel_control.py`](../../src/scoop_dance/reel_control.py).
Inputs: [`reel_cycle.json`](../../configs/scoop_dance/reel_cycle.json).
Results: [`summary.json`](../../results/scoop_dance/reel_cycle/summary.json),
[`branches.json`](../../results/scoop_dance/reel_cycle/branches.json),
[`trajectory.npz`](../../results/scoop_dance/reel_cycle/trajectory.npz).

## The two controls

Let `r` be **one endpoint's distance from the barbell midpoint**, so the full
diameter is `D = 2r`. For the torque-free rotor,

\[
h=r^2\dot\phi=\text{constant},\qquad
\phi(t)-\phi_0=h\int_0^t\frac{dt'}{r(t')^2}.
\]

The two continuous shooting coordinates are:

1. **Contracted hold radius** `r_hold`, controlling accumulated angle.
2. **Intercept radius** `r_catch`, controlling final diameter.

The orbital problem supplies the target relative position `q`, relative
velocity `w`, and intercept epoch. Therefore:

\[
r_c=|q|,\quad
\dot r_c=\frac{q\cdot w}{|q|},\quad
\phi_c=\operatorname{atan2}(q_y,q_x).
\]

The inner equations are unwrapped angle error and diameter error:

\[
F_1=\phi(\delta)-\phi_{\mathrm{target},k}=0,\qquad
F_2=2r_c-2|q|=0.
\]

The system is triangular. The diameter equation directly fixes `r_c`; a
bracketed root in `r_hold` then fixes angle. Phase also depends on intercept
radius, so the controls are not perfectly uncoupled, but there is independent
control authority. At the saved solution the dimensional Jacobian is
approximately

\[
\frac{\partial(F_1,F_2)}{\partial(r_h,r_c)}=
\begin{pmatrix}
8.7094\times10^{-5}&1.4414\times10^{-5}\\
0&2
\end{pmatrix}.
\]

The first row is radians per metre; the second is metres per metre. Its nonzero
determinant is checked numerically. There are no extra freely optimized reel
times, prescribed spin acceleration, or transverse cable forces.

For retrograde spin the target angle includes an integer winding:

\[
\Delta\phi_k=-\operatorname{mod}(\phi_0-\arg q,2\pi)-2\pi k.
\]

The implementation enumerates `k = 0, 1, 2, 3`. A test also exercises a target
whose first branch has no root but whose next full-turn branch does. Failure of
one winding is not interpreted as failure of reel control.

## A specific acceleration-limited spool action

Each half-orbit uses **contract → hold → extend to capture → return to release
radius**. Each moving stroke is a quintic joining specified positions and
velocities with zero acceleration at both ends. Adjacent strokes match position,
velocity and acceleration. Capture's radial speed comes from the incoming
orbit; the reset starts at that same speed.

Stroke duration is derived from the requested limits, not added as a third
control coordinate. The code lengthens a stroke until:

\[
|\ddot r|\le 0.1g_0=0.980665\ \mathrm{m/s^2},
\qquad
a_T=\frac{h^2}{r^3}-\ddot r\ge0.
\]

The first bound is the **added spool acceleration of each endpoint**. The full
line obeys `|D_ddot| <= 1.96133 m/s²`. It is not a limit on centripetal load or
total cable load. The second condition prevents a commanded payout or reel-in
braking stroke from secretly requiring compression. Exact polynomial extrema
check the acceleration bound; refined minima check the tension sign. A small
positive tension allowance avoids depending on a numerically marginal slack
transition. This is a reproducible smooth controller, not a time-optimal one.

## The outer solve and why capture velocity matters

Matching angle and diameter alone does not match velocity. Tangential capture
matching additionally requires

\[
q\times w=h.
\]

That equation belongs to the outer orbital solve. Radial velocity is already a
boundary condition of the reel stroke. A regression test deliberately changes
incoming tangential velocity by 10 m/s: the inner position solution remains
unchanged and the 10 m/s error remains visible. No hidden capture correction is
being applied.

The example chooses a 400 km midpoint orbit and a 175 km initial endpoint
radius. Those are illustrative outer geometry choices, not an optimized size.
It solves four unknowns: initial spin, release angle, catch time within the
half-cell, and atmospheric-load normalization. Its four equations impose:

- Actual continuous-atmosphere perigee at 85 km.
- Integrated scalar drag impulse of 6 MN·s per 500 t collector.
- Tangential velocity matching at capture.
- Return of rotor orientation after the subsequent loaded service/reset arc.

The last equation uses the integral over the reset stroke. Once the inner phase
condition is satisfied, adding a whole turn before capture does not change this
outer condition. That separation makes the winding search inexpensive. The
outer solve used 21 function evaluations including the tighter refinement in
the saved run.

The atmospheric model is the existing rotating-air exponential profile. The
final result uses numerical integration through the pass, **not a perigee
impulse**. A roughly impulsive preliminary orbit was used only to find a seed.
Mothership mass remains 5,000 t split into two equal bare halves; each collector
is 500 t, with frozen inventory. The initial collector flight is launched from
the exact endpoint position and velocity.

## The closed example

| Quantity | Calculated result |
|---|---:|
| Midpoint reference altitude | 400 km |
| Initial full barbell diameter | 350.000 km |
| Contracted full diameter | **205.359 km** |
| Full diameter at capture | **364.424 km** |
| Maximum full diameter, including turnaround | 364.910 km |
| Initial inertial spin | −0.001161658 rad/s |
| Full rotor turns per half orbit | **1 retrograde turn** |
| Half-orbit / alternating-launch interval | **46.2802 min** |
| Each collector's atmospheric flight | **83.3436 min** |
| Matched radial speed at capture | −9.478 m/s (inward) |
| Tip service and reset time | **9.2168 min** |
| Minimum mothership-half altitude | **243.246 km** |
| Actual atmospheric perigee | 85.000 km, each collector |
| Collection impulse | 6.000 MN·s, each collector |
| Peak added spool acceleration, each end | **0.95705 m/s² = 0.0976 g** |
| Minimum required inward cable acceleration | +0.000706 m/s² |
| Peak total inward cable acceleration | **1.20173 m/s² = 0.1225 g** |

The selected orbit arrives with a small inward relative radial velocity. The
extension therefore turns around slightly before capture, and ends at the
correct inward speed. Its maximum diameter is 486 m larger than the capture
diameter. This avoids substituting a zero-rate endpoint that would have missed
the incoming velocity.

![The two-control half-cell](../../results/scoop_dance/reel_cycle/controller.png)

The first half-cell's schedule is:

| Time after collector A release | Action |
|---|---|
| 0–11.0865 min | Contract from 350.000 to 205.359 km full diameter |
| 11.0865–25.1935 min | Hold the contracted diameter |
| 25.1935–37.0634 min | Extend, turn around slightly, match the arriving collector |
| 37.0634 min | Catch collector B, which launched in the preceding half-cell |
| 37.0634–46.2802 min | Tip service and reset to 350.000 km |
| 46.2802 min | Release B from the opposite end; repeat the same control law |

The rotor is smaller than its release size for much of the cell; the constant
hold itself occupies 14.107 minutes. The turnaround and reset are included in
the phase integral. They are not omitted time or free angular corrections.

## Why half an orbit really suffices here

Write the mother orbital period as `T = 2H`. Collector A releases from the
positive tip at epoch zero. Collector B releases from the negative tip at `H`.
Each flight lasts `H + delta`, so B from the preceding cell is caught at
`delta`, before the next release. A is caught at `H + delta` in the next cell.

After each cell the midpoint has moved by 180° and the rotor has completed an
integer number of full turns. Hence a **180° rotation plus exchange of the two
mothership halves and the two collectors** maps the state onto the next cell.
The same lengths, radial speeds, spin, flight ages and attached/free modes recur.
This is staggered operation, not two simultaneous launches from opposite ends.

The second collector was separately integrated from its actual later endpoint
release, without generating its trajectory by reflecting the first. It reaches
its own moving tip with position and velocity residuals below 1 micrometre and
1 micrometre/s respectively. Its perigee direction differs by **180.000°**, and
its perigee epoch differs by **2,776.812136 s**, the half period. The atmospheric
field's rotational symmetry is an assumption of this first-pass example.

![Both collectors over one full orbit](../../results/scoop_dance/reel_cycle/cycle.png)

[Full-cycle animation](../../results/scoop_dance/reel_cycle/cycle.gif) shows both
moving tips, both independent flights and the attached service intervals.

## Winding alternatives

All four saved winding branches close the same ideal orbital boundary states:

| Extra inner turns `k` | Turns per half orbit | Contracted full diameter | Peak inward cable acceleration |
|---:|---:|---:|---:|
| **0** | **1** | **205.359 km** | **0.1225 g** |
| 1 | 2 | 120.281 km | 0.5933 g |
| 2 | 3 | 89.552 km | 1.4376 g |
| 3 | 4 | 73.183 km | 2.6342 g |

Every branch respects the **added spool** limit of 0.1 g. More turns require a
smaller contracted radius, so the centripetal load rises steeply. The first
branch is selected because it closes with the least contraction and lowest
rotational load among these branches. No global optimum is claimed.

The integer refers to the repeating half-cell. A collector flies for more than
one cell, so adding one turn per cell adds two turns along its release-to-catch
rotor history: one in the complete cell and one in the partial cell containing
its catch. Winding counts are kept unwrapped throughout the solve.

## Verification and scope

The radial controller was replayed independently by integrating Cartesian
position and velocity under the computed inward force. It was not verified by
merely substituting its prescribed radius and angle back into a drawing. This
replay conserves spin angular momentum and matches the intended trajectory.

The atmospheric orbit was also replayed at progressively tighter tolerances
without changing either control coordinate or the outer solution:

| Relative tolerance / maximum step | Catch position residual | Catch velocity residual |
|---|---:|---:|
| 2 × 10⁻⁹ / 60 s | 1.79 × 10⁻⁷ m | 2.23 × 10⁻¹⁰ m/s |
| 2 × 10⁻¹⁰ / 30 s | 4.75 × 10⁻⁸ m | 6.39 × 10⁻¹¹ m/s |
| 2 × 10⁻¹¹ / 15 s | 1.03 × 10⁻⁸ m | 1.12 × 10⁻¹¹ m/s |
| 2 × 10⁻¹² / 7.5 s | 3.95 × 10⁻⁹ m | 9.67 × 10⁻¹² m/s |

These are deterministic solver residuals, not achievable physical targeting
precision. Full-period closure is checked using the accumulated rotor phase;
the final endpoint is not snapped to the initial state. Tests deliberately
perturb spin to ensure that a failed periodicity check remains visible.

The result is labeled `IDEALIZED_ONLY`, with `idealized_cycle_closed: true` and
`verified_finite_mass_cycle: false`. The omitted midpoint recoil, real tidal
torque, loaded-end mass asymmetry response, cable mass and hardware are not
claimed to be negligible. The midpoint orbit and absence of tidal torque are
part of the requested ideal boundary model. The earlier finite-mass module
remains separate for later continuation into that model.

The periodic state does not imply free momentum or energy recovery. Per full
orbit the two atmospheric passages lose **96.284 GJ** and **7.760 × 10¹³ kg·m²/s**
of angular momentum. A circular-reference torque-replacement estimate is
**2.061 kN total average thrust**, but thrust direction, duty history and
finite-mass orbit restoration have not been solved in this ideal midpoint
model. The ideal reel's sampled peak mechanical power is approximately
**844 MW**. These are recorded outputs, not additional feasibility gates in this
first pass. No conversion efficiency or propellant-loss model is added.

## Reproduce

From the repository root, with its Python dependencies available:

```bash
PYTHONPATH=src MPLCONFIGDIR=/tmp/mplconfig python -m scoop_dance reel-cycle --animate
PYTHONPATH=src python -m pytest -q tests/test_scoop_reel_control.py
```

The command runs the outer root, searches the requested integer branches,
checks the selected complete cycle, runs independent force and second-collector
verification, saves fixed-control convergence, and generates the figures and
animation from numeric trajectories. It accepts the usual `--config` and
`--out` arguments. The configuration retains masses and scalar impulse as the
interface to `atmo-scoops`; that adjacent checkout is not modified.
