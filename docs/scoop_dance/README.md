# V2 scoop orbits: equal-mass mothership barbell

**Current documents:** [multi-craft scoop designs and rendezvous](designs.md) and
[rotovator numerical study, metrics and animations](rotovator_study.md).
The selected next direction is recorded in the
[direct v2 equipment split and TODO](direct_v2_plan.md): two collector cores,
module exchange, and permanent mothership power, radiators and processing.
The current free-CM model closes a full periodic signed-force trajectory under
exact endpoint gravity and continuous thrust, but rejects it as a cable cycle
because reset requires compression. This page retains the earlier study.

**Update:** the owner's two-coordinate reel-control proposal now has a
[closed ideal two-collector cycle](reel_control.md), including matched capture
velocities, service/reset, integer winding alternatives and verified half-orbit
symmetry. It uses a prescribed circular midpoint and neglects tidal torque.
The earlier freely coupled finite-mass feasibility study below remains useful
context; its failures do not describe the new ideal controller.

14 December 2026, initial finite-mass study. **No verified complete finite-mass
rotovator operating cycle yet.** The two initial results are a physically
propagated two-scoop launch geometry and a separate repeating station-response
orbit with continuous thrust. They have not been joined into a capture/service/
relaunch cycle. A close numerical encounter alone is insufficient.

The supplied bundle has been integrated into the repository:

- [`src/scoop_dance/`](../../src/scoop_dance/) contains the active SI-unit model.
- [`configs/scoop_dance/`](../../configs/scoop_dance/) contains explicit inputs and saved trials.
- [`results/scoop_dance/`](../../results/scoop_dance/) contains JSON reports, NPZ trajectories, figures and an animation.
- [`handoff.md`](handoff.md) preserves the original brief with current overrides.
- [`scripts/scoop_dance_legacy/`](../../scripts/scoop_dance_legacy/) preserves the six earlier numerical seeds, with portable imports. They are not imported by the active model.

The adjacent `atmo-scoops` checkout was inspected but not modified. In particular,
its uncommitted design/publication work was preserved. The integrated ideal-stage
work was subsequently checkpointed at `175872a`, at the owner's request. Nothing
was pushed.

## The owner's updated architecture

Total mothership mass is split into **two equal massive endpoints**. The stated
300 km reference is the centre of mass of those two halves, not either endpoint.
Their individual altitudes oscillate as the barbell rotates. Each half carries
half the total continuous thrust, directed along its local orbital tangent.
This thrust allocation is an explicit modeling assumption, not a selected engine
installation. Service may occur at the massive tip; return to a central hub is
not required. A single attached scoop makes the loaded pair unequal. Two equal
scoops attached at opposite ends restore equal loaded masses.

The connecting line is massless and tension-only in the physical cable model.
No hub torque, transverse cable force, rigid compression beam or hidden attitude
motor is assumed. Spacecraft masses remain constant during each propagation;
collected gas transfer and propellant depletion are deferred. Scoops have no thrust.

Illustrative input, not finalized v2 hardware:

| Input | Value |
|---|---:|
| Total mothership mass, excluding scoops | 5,000 t (2 × 2,500 t) |
| Mass of each scoop | 500 t |
| Scalar collection drag impulse, per scoop per pass | 6.000 MN·s |
| Corresponding scalar drag Δv | 12 m/s |
| Mothership CM reference altitude | 300 km |
| Minimum altitude of **each** mothership half | 200 km |
| Actual atmospheric perigee target | 85 km |
| Non-gravitational acceleration limit | 0.980665 m/s² (0.1 g) |
| Reel speed / mechanical power screens | 300 m/s / 300 MW |
| Tip service allowance in single-return search | 300 s, assumed |

The 300 km starting altitude provides room for the lower barbell half. A CM at
200 km cannot support a long rotating barbell with both halves always above
200 km. The 300 MW limit and service time are replaceable screening assumptions,
not qualified hardware capabilities.

## Two scoops: a useful launch orbit

[`paired/summary.json`](../../results/scoop_dance/paired/summary.json) and
[`paired/trajectory.npz`](../../results/scoop_dance/paired/trajectory.npz)
record a tangential barbell release, one scoop from each end. A small root solve
chooses spin and CM velocity so the two ideal eccentricity vectors are opposite;
continuous atmospheric propagation then retargets the actual minima to 85 km.
The drag coefficient is calibrated to the specified impulse, not to a desired
return state.

| Calculated quantity | Result |
|---|---:|
| Full barbell length | 140 km (70 km per side of CM) |
| Initial inertial spin | −0.002479104 rad/s |
| CM tangential speed above circular reference | 0.6974 m/s |
| Vacuum release-orbit perigee / apogee | 85.158 / 525.468 km |
| Actual perigees after continuous drag | 85.000 km each |
| Actual perigee longitude separation | 180.000° |
| Perigee times after release | 21.950 / 68.862 min |
| Time between passes | 46.912 min |
| Half nominal mothership period | 45.260 min |
| Minimum mothership-half altitude | 230.178 km |
| Required line tension, flight leg | 0.841–2.038 MN |
| Peak tether acceleration on a mothership half | 0.8152 m/s² |
| Total continuous thrust | 2.138 kN |

![Two-scoop launch and free flights](../../results/scoop_dance/paired/paired.png)

The unladen barbell in this seed remains taut and below the acceleration limit.
This is a useful **release and atmospheric-flight seed**, not a double catch.
At one nominal mothership period the two tip-relative misses are **58.3 km and
127.3 km**, with speed mismatches **495 and 338 m/s**. These are errors at the
specified end epoch, not optimized closest approaches. No grapple, velocity
reset or artificial docking has been applied. Preparation of this initial loaded
state, two captures, module exchange and the next launch still need a coupled
boundary-value solve.

Opposite *barbell ends*, opposite *perigee directions*, half-period timing, and
opposite *transfer-load longitudes* are distinct conditions. The launch root
establishes the second, with the first as its geometry. It does not automatically
establish the last two.

## Does continuous thrust work better with two scoops?

Yes, **equal opposing transfer loads cancel the leading eccentricity forcing**.
For a small tangential velocity change on a circular reference,

\[
\Delta\mathbf e \simeq 2\frac{\Delta v_t}{v_c}\hat{\mathbf r}.
\]

Two identical losses at longitudes separated by π give opposite vectors.
Uniform tangential thrust has zero first-order eccentricity forcing integrated
over a circular orbit. One localized loss per orbit therefore survives that
average; two symmetric losses cancel. Unequal impulses, imperfect phasing,
radial loads, and nonlinear effects leave residual eccentricity.

The independent [`fleet.py`](../../src/scoop_dance/fleet.py) screen integrates a
point station under constant thrust and smooth finite-duration transfer loads.
Loads are localized in orbital longitude, with a von Mises width of 0.08 rad
(roughly 69 s at the reference angular speed). They represent the **net completed
transfer**, not the scoop's atmospheric interaction acting directly on the
station. Effective station impulse is `J × r_perigee/r_station`, matching the
leading angular momentum budget. This screen cannot prove that the barbell can
deliver those forces.

| Result after 12 revolutions | One scoop | Two opposite scoops |
|---|---:|---:|
| Continuous thrust, circular reference | 1.069 kN | 2.138 kN |
| Final eccentricity from circular initial state | 0.003591 | 2.93 × 10⁻⁷ |
| Minimum altitude from circular initial state | 275.873 km | 299.489 km |

A second root solve adjusts initial radial/tangential speed and constant thrust
to return the station's radius and both velocity components after one revolution.
For two scoops it closes, then remains bounded for 12 revolutions:

- Initial radial speed **−0.418295 m/s**; tangential offset **+0.0000371 m/s**.
- Constant thrust **2,138.332875 N**.
- Altitude **299.791–300.209 km**, about ±209 m.
- Maximum osculating eccentricity **0.0001594**, despite the repeating orbit.
- One-revolution radius residual approximately **10⁻⁷ m**, velocity residuals
  approximately **10⁻¹⁰ m/s** in this smooth reduced model. These small numerical
  residuals are not physical targeting accuracy.

The one-scoop search does not close inside its ±11.6 m/s initial-velocity search
box; its remaining radial-velocity residual is 2.31 m/s. This does **not** prove
that every single-scoop thrust strategy fails. Thrust steering, a different load
schedule, or another orbit could alter the conclusion. It does show why a simple
constant-thrust, near-circular one-load schedule is problematic.

![One versus two encounter loads](../../results/scoop_dance/fleet/fleet.png)

## Why the exact single-scoop return is rejected

The encounter solver uses full nonlinear endpoint gravity and finite masses.
It solves the two position errors, two velocity errors, actual perigee and
integrated collection impulse. Variables are arm length, initial spin, phase,
flight time, drag normalization and two smooth reel coefficients. The spin is
an integrated state. It is never a commanded angular trajectory.

During searching, a signed length constraint can continue through negative
tension. This is a mathematical continuation only. The physical audit rejects
those candidates, and [`cable.py`](../../src/scoop_dance/cable.py) independently
replays them with a unilateral elastic line that genuinely goes slack.

The saved [`rejected_encounter.json`](../../configs/scoop_dance/rejected_encounter.json)
has a very close encounter after 81.278 min:

| Quantity | Calculated result |
|---|---:|
| Initial half-length / maximum full length | 117.528 / 303.488 km |
| Position / velocity residual | 0.0000103 m / 3.8 × 10⁻⁹ m/s |
| Atmospheric minimum / drag impulse | 85.000 km / 6.000 MN·s |
| Minimum mothership-half altitude | **155.336 km: fails 200 km floor** |
| Minimum required tension | **−0.333 MN: requires compression** |
| Peak positive tension / reel power | 1.807 MN / 114.911 MW |
| Nominal service time remaining | 554.495 s |

Even a conditional loaded continuation at the matched endpoint does not reset:
after that remaining time the CM radius is 1.78 km off, CM tangential velocity
is −2.12 m/s off, and rotor phase is −0.168 rad off. It also requires compression.
This conditional calculation assumes an exact matched capture; it does not
model a grapple or conceal an inelastic impact.

![Rejected encounter diagnostics](../../results/scoop_dance/rejected_encounter/trajectory.png)

[Time-resolved animation](../../results/scoop_dance/rejected_encounter/trajectory.gif)
shows the constrained trial, including its invalid intervals. Every frame comes
from the saved trajectory, with the rejection label visible.

In the actual unilateral-cable replay the line goes slack and retensions. For
stiffnesses 1,000 / 5,000 / 25,000 N/m at damping ratio 0.05, encounter misses
are **34.7 / 45.3 / 59.2 km** and peak accelerations are **5.26 / 11.34 / 23.77
m/s²**. This is a failed stiffness study, not evidence of convergence to a valid
rigid-cable solution. Retensioning dissipates tens of GJ. The cable begins
unstrained, so its initial load-up transient is retained and included in losses.

Seven unconstrained starts and two local constrained follow-ups are saved.
The constrained follow-ups allow CM altitude 240–550 km, half-length 20–180 km,
spin ±0.005 rad/s, lift/drag ±1, and reel coefficients ±0.7 times half-length.
The best returned follow-up still misses by **11.56 km and 7.41 m/s**, requires
compression, dips to 195.59 km, and misses the specified collection impulse.
It hits the maximum half-length and outward-lift bounds. This is
**NO FEASIBLE SOLUTION FOUND in the explored control family**, not a theorem
against an equal-mass rotovator. These are feasibility searches, not globally
optimized designs. No mass or throughput optimum is claimed.

## Energy and efficiency are separate constraints

For a nearly circular thrusting station, `dE/dH ≈ n_station`. At a low, fast
atmospheric pass the drag has a larger energy loss per angular momentum loss.
Replacing angular momentum by circular tangential thrust therefore leaves a
positive energy deficit. The rejected exact encounter illustrates the scale:
47.877 GJ atmospheric loss versus 44.886 GJ from circular torque replacement,
leaving **2.991 GJ** to be supplied by another modeled energy-transfer path.
This difference is not automatically heat or an inefficiency: electrical reel
work can supply orbital energy while conserving total angular momentum.
It must nevertheless appear in the electrical and mechanical budgets.

The same trial has **37.27 GJ gross reel motoring** and **65.67 GJ gross reel
recovery**, before reset. A negative net reel work is not free cycle energy;
the barbell has changed state. The reports retain gross flows, net work, aero
work/torque and thrust work/torque separately. Configurable motor/regeneration
efficiencies default to **1.0**, an ideal upper bound, not an engineering claim.
At 90% in both directions those gross flows alone would produce about **10.7 GJ
conversion heat**. Neither that loss nor the rejected orbit is acceptable as a
demonstration of the project's tight-margin design.

## Interface from atmo-scoops

The orbit engine has no imports from the adjacent repository and never chooses
a current hardware mass from its historical reports. JSON supplies:

```json
{
  "inputs": {
    "mother_mass_kg": 5000000.0,
    "scoop_mass_kg": 500000.0,
    "collection_impulse_Ns": 6000000.0,
    "center_altitude_m": 300000.0,
    "perigee_altitude_m": 85000.0
  }
}
```

`mother_mass_kg` means **both mothership halves combined, excluding all scoops**.
`scoop_mass_kg` is one scoop, including its frozen flight inventory.
`collection_impulse_Ns` is the integrated **scalar drag-force magnitude**, per
scoop per atmospheric pass. It includes intake momentum if the upstream model
already included it. The engine does not add a second gas-momentum penalty.
It is not the magnitude of the net inertial impulse vector, nor a Δv in m/s.
Supply a source/version with the numbers; no new sizing inference is performed.

The continuous model uses rotating air, an exponential 7 km scale height and
an adjustable reference acceleration proportional to density × CdA/m. For a
shooting solve, its normalization is calibrated to the supplied impulse while
the actual perigee is solved simultaneously. This supplies a finite-duration
load shape, **not a prediction of collection, density, heat flux or hardware**.
The fixed-input replay does not recalibrate. A future upstream time-resolved
force history should replace this shape when available. Lift is an explicit
bounded ratio of drag, with positive sign outward for prograde flight.

[`atmo_reference.json`](../../configs/scoop_dance/atmo_reference.json) also records
the adjacent publication's historical 1,000 t collector, assumed 9,744 t station,
and 6.979 MN·s load. That is a cross-repository interface example; transferring
those inputs from its high-orbit study to a low rotovator is a new assumption.
It is not a replacement for the finalized upstream masses/impulse.

## Reproduce and inspect

Use an environment with this repository's dependencies and pytest. During this
run the existing `../atmo-scoops/.venv/bin/python` supplied them; no environment
or packages in the adjacent repo were changed. With `python` pointing at such an
environment, run from the orbital-shape-sim root:

```bash
export PYTHONPATH=src
export MPLCONFIGDIR=/tmp/mplconfig
python -m scoop_dance paired --out results/scoop_dance/paired
python -m scoop_dance fleet --out results/scoop_dance/fleet
python -m scoop_dance simulate --config configs/scoop_dance/rejected_encounter.json --out results/scoop_dance/rejected_encounter --animate
python -m scoop_dance cable --config configs/scoop_dance/rejected_encounter.json --out results/scoop_dance/cable
python -m scoop_dance simulate --config configs/scoop_dance/constrained_attempt.json --out results/scoop_dance/constrained_attempt
python -m scoop_dance resonance --out results/scoop_dance/resonance
python -m pytest -q tests/test_scoop_dance.py
python -m pytest -q tests
```

Searches, rather than fixed-input reproduction:

```bash
python -m scoop_dance optimize --config configs/scoop_dance/rotovator.json --out /tmp/scoop_search --max-nfev 140
python -m scoop_dance optimize --config configs/scoop_dance/fast_search.json --out /tmp/scoop_fast_search --max-nfev 120
python -m scoop_dance constrain --config configs/scoop_dance/rejected_encounter.json --out /tmp/scoop_constrained --max-nfev 180
```

`simulate` saves three successively tighter integrations without retargeting.
The rejected exact encounter's convergence table is:

| Relative tolerance / maximum step | Position error (m) | Velocity error (m/s) | Peak tension (N) |
|---|---:|---:|---:|
| 2 × 10⁻⁹ / 40 s | 1.03846 × 10⁻⁵ | 3.85761 × 10⁻⁹ | 1,806,655.6461 |
| 2 × 10⁻¹⁰ / 20 s | 1.00361 × 10⁻⁵ | 3.67893 × 10⁻⁹ | 1,806,655.6461 |
| 2 × 10⁻¹¹ / 10 s | 1.03335 × 10⁻⁵ | 3.80680 × 10⁻⁹ | 1,806,655.6461 |

Energy accounting errors stay below 0.6 J and angular momentum accounting
errors below 400 kg·m²/s on this trial. Extrema and first violation times are
sampled, with the sampling explicitly retained in NPZ. Perigee events are
root-located. Numerical convergence does not rehabilitate an invalid force law.

Tests cover independent analytic versus numerical Kepler propagation including
circular orbits, reversibility, Cartesian versus reduced finite-mass tether
dynamics, work/torque conservation, unilateral cable/heat accounting, continuous
reel derivatives, impulse interfaces, opposite perigees and eccentricity
cancellation. **68 active tests passed**, including 15 scoop tests. Running
pytest without a `tests` path also collects the separately archived
`failed_ideas/moon_tidal_tether` suite; collection fails here because its `tskb`
package and PyYAML are not installed. That unrelated archive was not changed.

## Remaining design work

The next meaningful solve joins both scoop flights to actual captures and the
loaded barbell's next release. It needs independent encounter epochs, a more
expressive force-limited reel policy, service duration and full state closure.
The present two-parameter reel search does not establish controllability.
Adding a real rotor torque system would require its reaction inertia and power;
calling a pushing line a tether would not resolve the issue.

Finite-aperture grapple compliance, module handling, tether distributed mass,
thermal/structural limits, attitude, perturbations, solar-power availability,
atmospheric uncertainty and propellant/product mass changes remain outside this
reduced study. The direct pusher architecture is not implemented here; the
high-orbit 2:3, 3:4 and 4:5 radial-tip geometries are retained only as independently
tested drag-free analytical seeds. This prioritizes the owner's rotovator branch
without claiming to complete every architecture in the original handoff.

Relevant engineering precedents are NASA's
[Dynamics Simulation Model for Space Tethers](https://ntrs.nasa.gov/citations/20060051891)
and [MXER capture/dynamics development](https://ntrs.nasa.gov/citations/20080002099).
They motivate treating elastic dynamics and capture as real subsystems; they
do not validate the masses or operating cycle used here.
