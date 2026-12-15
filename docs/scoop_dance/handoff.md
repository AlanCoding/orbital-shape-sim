# Codex handoff: end-to-end numerical orbital scoop / mothership simulator

> Historical source brief, integrated on 14 December 2026. Current work and
> reproduction commands are in [README.md](README.md). Later owner directions
> take precedence: focus on the rotovator; split total mothership mass equally
> between its two ends; allow service at a tip; use adjacent atmo-scoops masses
> and collection impulses as inputs; permit continuous thrust and orbital droop;
> freeze mass changes for now. The source's suggestions to commit and its staged
> approval gates are not current authorization. The original exploratory code
> now lives in `scripts/scoop_dance_legacy/`, with portable local imports.

**Status:** implementation specification, **not** a claim that all three designs already close physically.  
**Repository:** https://github.com/AlanCoding/orbital-shape-sim, start from the `devel` branch.  
**Research scope:** planar Earth-orbit mechanics of a 500-tonne atmospheric scoop and a massive-but-finite mothership.  
**Core requirement:** finish the **entire operating cycle** for three architectures, including physically simulated mechanical interactions, not only instantaneous release/rendezvous boundary-value solutions.

## 0. Mission and what counts as success

Build one reusable, documented and tested simulator that can run, optimize, compare, and animate:

1. **Direct close-contact toss/catch:** low circular mothership near 200 km; scoop with 85 km perigee; nominal 1:1 cycle; bounded-acceleration compressive pusher for departure and capture.
2. **Low-altitude rotovator:** low circular mothership; rotating tether with a physically modeled grapple/end mass or an explicitly modeled mechanically equivalent rotor; controlled spin/reeling; scoop released from a moving tip, makes one atmospheric pass, and is recaptured at the moving tip; full reset for next 1:1 cycle.
3. **High circular resonant mothership:** e.g. 2:3, 3:4, 4:5 mothership:scoop revolution ratios; gravity-gradient-oriented lower tether tip; scoop makes multiple atmospheric passes before tip capture; finite tension, reel/capture, mating, subsequent release, and reboost budget.

A **verified result** requires propagation of each dynamic subsystem, all hybrid-mode transitions, all force/acceleration constraints, and a repeatable Poincaré state, **not** merely matching an idealized position and velocity at one time. If a case cannot be closed, report the best residual, controlling constraint, and explored design space; **do not manufacture a success**. A numerical optimizer not finding a solution is not a theorem of impossibility.

### Binding baseline assumptions

| Parameter | Baseline | Notes |
|---|---:|---|
| Earth mean radius | 6,378,137 m | Spherical Earth in initial model |
| Earth gravitational parameter | 3.986004418e14 m³/s² | Two-body central gravity at first |
| Scoop initial mass | 500,000 kg | Optionally add gas collection and unloading |
| Scoop minimum desired altitude | 85,000 m | A hard trajectory constraint; tolerance separately reported |
| Mothership minimum altitude | 200,000 m | **At all times**, not merely nominal orbit |
| Scoop integrated atmosphere drag | ~12 m/s per pass | Calibration target, not a magical impulse in final model |
| Aerodynamic lift/drag | configurable, nominal `-1 <= CL/CD <= +1` | In-plane lift; atmosphere-relative velocity |
| Maximum commanded acceleration | 0.1 g0 = 0.980665 m/s² **on each spacecraft / payload** | Apply to pushes, reeling, capture, rotor path loads as appropriate |
| Mass ratio | Parameter sweep; e.g. 10, 100, 1000 | Massive-mothership **limit** useful for initialization, not a complete momentum budget |
| Nominal circular mother period | ~88.5 min at 200 km | Reference; finite-mass forces perturb it |
| Target periodicity | 1:1 for 1 and 2; p:q for 3 | Measure orbit count using actual event sections |
| Propulsion | Zero for internal maneuvers | Separate external stationkeeping/reboost, explicitly tracked |
| Numerical dimensions | 2D inertial X–Y | Earth at origin; SI units internally |

The 200-km circular mothership is a **mathematical limiting baseline**. A *finite-mass*, physically coupled mothership nominally at exactly 200 km has no safety margin against recoil or atmospheric drag. Permit a small altitude margin (e.g., 210 km) in fully dynamic cases, and let optimization choose altitude above 200 km. Never silently pin the mothership to its original circle while labeling a finite-mass result physically closed.

## 1. Critical model-integrity issues

### 1.1 Two masses are sufficient only while two endpoints are actually attached

When the scoop is detached, a strictly massless, flexible tether with a massless free end has no inertial catcher. Therefore a **freely rotating unloaded rotovator** and a **gravity-gradient-hanging free tip** cannot be physically modeled as only the mothership point mass and free scoop point mass. Choose a consistent minimal remedy:

- **Preferred:** add a finite-mass grapple/tip assembly (`m_head`) as a third dynamic mass while the scoop flies free. The scoop and head can connect through a modeled compliant capture. Head + scoop can be treated as a composite endpoint after a completed latch, with impact dissipation and mass accounted for.
- **Alternative:** use a rotor with an explicit generalized angular inertia, hub motor, angular momentum storage/reaction and rigid/compressive support. This is **not** the same as a massless tension-only tether and must be labeled separately.

For architecture 3, give the lower tip a finite mass for hanging/unladen stability. The tip may be relatively light, but sweep its mass to assess real capture sensitivity. **Do not prescribe an arbitrary tip trajectory while claiming tension-only feasibility.**

### 1.2 Internal mechanisms cannot reboost a dissipative orbit indefinitely

An internal pusher/reel can transfer momentum and angular momentum between bodies and convert externally supplied electrical energy into orbital mechanical energy, but in a spherical central gravity field **cannot replace the net angular momentum lost to atmospheric drag** on the full isolated system. Strict cycle repeatability with drag generally requires an **explicit external torque/momentum source** (e.g., electrodynamic tether reboost or propulsion with an appropriately accounted propellant flow), and sufficient power/energy. Keep a **drag-free ideal periodic test**, a **dragged finite-horizon test**, and a **reboost-inclusive periodic test** separate. Report required `Delta E` and `Delta H` per cycle even if reboost device is not engineered.

The nominal 12 m/s may already include drag associated with intake and processing; don't double-count incoming gas momentum. If collecting gas, the mass intake and momentum flux must be configurable and explicitly reconciled with the 12 m/s calibration.

### 1.3 Reference results are seeds, not proofs

Earlier exploratory Python models generated approximate orbital targets:

- A 200-km circular mother and 85-km scoop perigee have a drag-free equal-period scoop apogee of **315 km**. With ~12 m/s perigee drag, first-order initial scoop apogee is **about 350–360 km**. Close-position rendezvous velocity remained around **130–140 m/s**, depending on lift. Those models treated mechanical endpoint maneuvers idealistically.
- A *prescribed-tip* low-altitude rotovator model found a ~**69–74 km** moving arm with a zero-relative-velocity orbit match. The tip's time-varying rotation was **commanded kinematically**, so this is **not** a demonstrated tension-only solution.
- Drag-free high-circular resonant geometry has exact zero-speed fixed radial-tip matching at certain tether lengths (hundreds of kilometers for 2:3 and 3:4). **Multiple 12 m/s passes break energy and phase matching.**

Reproduce these as **regression/debugging seeds**; let real constrained numerical integration disprove them if necessary.

## 2. Existing code: inspect and reuse appropriately

The `devel` branch already contains:

- `src/tether_length_control/physics.py`: two finite endpoint masses in a central gravity field, explicit center-of-mass motion, inertia, gravity-gradient torque, variable length law. A useful **physics reference**.
- `src/tether_length_control/controllers.py`: length-feedback laws.
- `src/rigid_barbell/`: nonlinear rotating endpoint / orbit-attitude coupling reference.
- `src/aerocycler/`: a **separate Earth–Moon CR3BP project**; useful solver/event/continuation patterns, **not the Earth-atmospheric scoop engine**.
- Existing `tests/`, `docs/`, Python package config with `numpy`, `scipy`, `matplotlib`, `pillow`.

Do not import a kinematic `length_law(t)` as though it automatically obeys a motor-force limit or prevents slack. Reuse the existing center-of-mass/torque formulas only after making the acceleration and work accounting explicit.

The accompanying `exploratory_rotovator/` scripts are optional legacy experiments, provided to reproduce previous claims. `rotovator_spincontrol.py` prescribes a tip angle function; `rotovator_tension_dynamics.py` assumes a massive fixed-center orbit and models a passive, fixed-length tip. Neither constitutes full mission closure. Their hardcoded `/mnt/data` import paths should be removed if ported. Test and independently derive any formula imported from them.

## 3. Shared physics engine

### 3.1 Coordinates and states

Use SI units and an Earth-centered inertial 2D frame. For every dynamic endpoint `i`, track `r_i=(x,y)`, `v_i=(vx,vy)`, `mass_i`. Additional state as applicable:

- Reel line length `ell`, line rate `ell_dot`, optional effective motor/drum inertia.
- Tether state: slack / taut / failed / detached; compression-strut contact / extended / released.
- Hook/grapple mass and velocity (when free).
- Motor energy supplied/recovered, thermal dissipation, capture energy loss, aero work, reboost impulse/energy.
- Collected gas mass, optional payload transfer and changed masses.
- Rotor angular position/velocity if using a rigid/hub-rotor model (with explicit inertia and torque).

Central gravity: `g_i = -mu*r_i/|r_i|^3`. For the two connected spacecraft, if `u=(r_s-r_m)/|r_s-r_m|`, tether tension `F_T >= 0` gives **scoop** acceleration `-F_T*u/m_s` and **mother** `+F_T*u/m_m`. Compression-pusher force `F_P >= 0` gives equal-and-opposite accelerations `+F_P*u/m_s` and `-F_P*u/m_m`. Keep sign conventions and action/reaction tests explicit. Only treat `m_m -> infinity` as a seed-producing approximation.

### 3.2 Analytical coast versus simulated dynamics

- **Free gravitational coasts**: analytic Kepler/universal-variable `f,g` propagator, including a numerically robust nearly circular limit. Cross-check against `solve_ivp(DOP853)` at random orbital elements.
- **Atmospheric segments**: numerical ODE (not an impulse for final verification). Atmospheric-relative velocity is `v_rel = v_sc - Omega_earth x r_sc`; compute drag `-0.5*rho*Cd*A*|v_rel|*v_rel/m`, and controlled in-plane lift perpendicular to `v_rel` with bounded `CL/CD`. Atmospheric exponential density is initially acceptable, calibrated to nominal integrated ~12 m/s, but density/scale height and lift schedule must be parameterized.
- **Mechanically coupled segments**: integrate all participating endpoint masses simultaneously. Include full non-linear gravitational acceleration at each endpoint; do **not** linearize gravity-gradient across 50–800 km tethers in the final model.
- **External reboost**: model as a separately enabled, explicitly budgeted acceleration/torque; never use to conceal a non-closing internal maneuver.

### 3.3 Non-penetrating, tension-only, finite-rate tether

Let `d=|r2-r1|`, `u=(r2-r1)/d`, `w=v2-v1`. A massless cable of available length `ell` is **slack** when `d < ell`, with `T=0`; in tension it satisfies `d=ell` and `T>=0`. It must never push. Include a robust event transition between slack and taut; remove tension if the contact Lagrange multiplier would be negative.

For an exactly taut cable with prescribed physically realizable `ell(t)` and known non-tether accelerations `a2_free-a1_free`, the required tension follows from the radial constraint:

`T = reduced_mass * [ dot(u, a2_free-a1_free) + (|w|² - dot(u,w)²)/d - ell_ddot ]`.

Use this relationship to **calculate/check** tension; it is not license to command any arbitrary `ell_ddot`. If `T < 0`, go slack. Apply limits to tension, endpoint acceleration, reel speed, reel acceleration, and motor power. For more general controlled pulls, integrate the reel command/line length as state. One may use compliant unilateral spring/damper regularization for finite-stroke capture, with tests showing convergence as stiffness changes.

**Never prescribe both tension and exact length acceleration independently.** They are linked by a constraint. Numerical events must have finite, documented transition rules, not untracked instantaneous velocity resets.

Reel power at taut line is `P_mech = -T*ell_dot` **delivered to the moving spacecraft system** under the above sign convention. Negative means regeneration during payout; positive means the motor feeds energy in during pull-in. Account for efficiencies and separate electrical input from mechanical redistribution.

### 3.4 Pusher, docking, release, capture, collisions

A massless **compressive** element is a different actuator from a tension-only cable. During its stroke, it exerts nonnegative compression with maximum endpoint acceleration of 0.1g. State its reach, contact geometry, controlled force and power. Closing at 130 m/s cannot be canceled at zero separation by decree: begin finite braking earlier, detect contact and hard-penetration failures, and simulate the entire stop. A compliant contact/grapple model should account for finite relative velocity and energy dissipated.

Unlatching at a shared moving tip should be kinematically continuous, with no teleport or instantaneous orbital impulse. Capture of a small head and a 500-tonne scoop changes the attached endpoint's momentum/spin; resolve mass and momentum conservation through the event (or a finite compliant grapple process). Report capture impulse/heat when applicable.

### 3.5 Monitoring and constraints

At every integration step and every event, track:

- Individual body altitudes; every minimum over the cycle; Earth intersection and prescribed lower-altitude limit.
- Separation, `ell`, angle, angular rate, radial closure rate `dot(d)`, transverse velocity, inertial and endpoint-relative velocities.
- Force, acceleration on each mass, reel speed/power/work, peak compression/tension, centripetal acceleration, gravity gradient.
- Osculating `a`, `e`, perigee, apogee and argument of periapsis of each free-flying body.
- Scoop gas passes, aerodynamic integrated drag and lift, peak dynamic pressure, rough heating flux `~rho*|v_rel|^3`.
- Angular momentum about Earth, orbital mechanical energy, motor work, aero work, reboost work/torque, capture dissipation.

For unforced central-gravity motion, **energy and Earth-centered total angular momentum must be conserved** numerically. Total linear momentum is *not* conserved due to Earth's external gravity; do not use it as a global invariant. During thrust/reel events, internal force vectors must cancel in the total force balance, while accounting for external gravity.

## 4. Architecture-specific hybrid event sequences

### A. Direct close-contact (nominal 1:1)

1. Start physically attached with a massive but finite mother in low circular orbit (nominal 200 km, margin parameterized).
2. Finite, 0.1g-bounded **compression push** over a tunable stroke; record equal and opposite accelerations and momentum exchange. The scoop separates on an 85-km-perigee target trajectory; no instantaneous toss.
3. Free coast using analytic Kepler until atmosphere begins. Integrate atmospheric drag and optional lift through perigee and until negligible; return to analytic Kepler when appropriate.
4. **Before** the nominal zero-distance rendezvous, model the physical engagement/braking geometry. Integrate the full braking stroke, ensuring positive separation/no penetration, 0.1g endpoint acceleration, energy dissipation or regeneration, and mother recoil.
5. Model docking, gas transfer (at least a finite configurable duration), and arrival at the next release state.
6. Shoot for a one-mothership-revolution repeat, after including any explicit external reboost as a separate accounting action. Minimize push/catch machinery reach with constraints, not just position error at a mathematical point.

Regression seed: circular 200 km mother, 85 km scoop periapsis, approx 350–360 km initial scoop apogee with 12 m/s drag, ≳130 m/s close-return velocity. **Do not assume that those ideal impulsive endpoints remain exact after finite braking.**

### B. Rotovator candidate (nominal 1:1)

1. Mother near low circular orbit and a **finite-mass catcher/head** (or a dynamically equivalent explicit rotor) connected via a massless flexible tether with tension-only constraint. Include optional counterweight, reel inertia, motor torque and structural spin storage if the alternative rigid model is used.
2. Simulate **unladen rotor** motion dynamically. Gravity gradient plus reeling may change angle/speed; do not prescribe `phi(t)` or `omega(t)` except as an explicitly labelled **kinematic-only seed**, and never secretly apply perpendicular force from a cable.
3. Simulate pickup/release: scoop is initially attached to moving tip, unloads the head, and begins independent ballistic/aerodynamic flight with the exact instantaneous tip state. Model recoil/spin response of remaining rotor.
4. While scoop flies, integrate mother + head and any reel length changes, maintaining a nonnegative tether tension or allowing slack and its consequences.
5. At next encounter model finite-aperture grapple, incoming position and velocity relative to **moving head**, capture transient, masses combining, spin change, line tension and any energy losses.
6. Integrate **real reeling** of the 500-tonne scoop toward hub (or alternative cargo transfer at a remote tip), gas unloading, and return/rephasing of rotor for next release. Ensure enough time in the orbit to do so and every force is feasible.
7. Optimize over arm length (~30–110 km initially), head mass, starting spin/phase, reel profile, capture strategy, altitude margin, aero lift control, and external energy/reboost. Report when controlled rotation is unreachable with a tension-only cable.

The previous **prescribed-spin** ~69–74 km, exact-kinematic-match solutions are **reference seeds only**. They are *not* to be reported as feasible until steps 2–6 close dynamically. Apply a preliminary minimum free-tip altitude screen (e.g. >=120 km) and separately integrate drag/heating of any tip crossing low atmosphere if it has non-negligible area/mass.

### C. Resonant high circular mother and hanging catcher

1. Parameterize `p:q` as **p mothership revolutions during q scoop revolutions** (2:3, 3:4, 4:5, etc.). Interpret resonance by actual elapsed phases and events, not merely integer loop labels.
2. Use the **drag-free** analytical gravity-gradient tether / zero-tip-velocity resonance geometry to initialize the model. Mother circular altitude and lower tether tip length are solved, not hardcoded.
3. Include finite mass of lower catcher/head, finite mother mass and an actual tension-only tether. Integrate libration (including unladen dynamics) and optional bounded reel feedback.
4. Release scoop from the moving lower tip. Count q atmospheric passes, each with continuous drag and optional lift. Model accumulated changes to energy, phase, apsidal orientation and mass.
5. At intended phase, dynamically intercept the head/tip; assess relative position and velocity, allowable tension and finite-duration capture. **Do not assert zero-speed capture simply because the drag-free period ratio was exact.**
6. Reel/mate/unload/restore released state, including time for the connected portion, and compute external reboost requirement. The next release should be from an actually attained tip state.
7. If constraints cannot all be met, report best tradeoff: phasing mismatch, maximum cable length, head mass, aero control required, integrated motor power, and ability to capture without expendable propulsion.

Useful drag-free reference equations, `r_p=R_E+85km`, `r_a=r_m-L`, `x=r_a/r_p`:

`(1+x)^2 = 4*(p/q)^2*x^3`,  
`T_s/T_m = p/q`,  
`v_tip = sqrt(mu/r_m^3)*r_a`,  
`v_s,apo = sqrt(2*mu*r_p/[r_a*(r_p+r_a)])`.

These give a **benchmark**, not post-drag closure.

## 5. Cycle closure, optimization and reporting

### 5.1 Define a true cycle map

Shoot on a Poincaré section such as mother crossing a specified argument at the release event. After `p` mother and `q` scoop revolution counts, compare the **entire relevant state**: mother & scoop position/velocity in the co-rotating section; tip/head/rotor phase and velocity; reel length and line rate; latched/unlatched mode; motor/energy state; and payload mass under a documented frozen-mass or throughput convention. Relative geometry alone is insufficient.

For the drag-free constrained experiment, demand full periodicity. With atmospheric drag, demand full periodicity **only after explicitly including external momentum recovery**; otherwise report net orbital energy/angular-momentum deficit and a *nonrepeatable* operating-cycle map. Handle changes in collected gas mass as a second-order throughput simulation, rather than mistakenly demanding identical endpoint masses after a successful harvest.

### 5.2 Search parameters

Optimize at minimum over mother circular radius/perigee, scoop target periapsis, push timing/direction/length/force history, atmosphere lift profile, line maximum length, reel command, head mass/inertia, rotor spin angle/rate, grapple phase, resonance p:q, optional reboost, and multi-cycle safety margin. Begin with normalized/scaled variables and shooting/continuation; move to constrained collocation/direct transcription if bang-bang control or hybrid event optimization becomes numerically unstable. Avoid gratuitously optimizing every variable simultaneously at the first pass.

### 5.3 Compare using *multiple* metrics

Primary Pareto quantities:

- Collected gas (kg/day) and deliveries/day; distinguish **scoop perigee passes** from mother rendezvous events.
- Distance between actual grapple surfaces at contact; max tether length; max compressive pole stroke; max dynamic clearance and tip altitude.
- **Tip-relative** capture speed, radial closure and transverse components, peak capture impulse; minimum safe docking aperture.
- Peak line tension, pusher load, endpoint acceleration, reel speed, peak mechanical/electrical power, motor work/recovery, heat rejected.
- Cable/rod mass estimated from allowable stress, safety factor and material density, clearly marked as screening approximations.
- External reboost `Delta E` and `Delta H` per delivered kg.
- Sensitivity to ±1%, ±10% drag and lift uncertainty, initial-state errors, and finite head mass.

The earlier scalar `B = separation + v_rel²/(2 a_max)` is a **screening heuristic**, not a physical equivalence between a cable and compression hardware. Report its assumptions if plotted, and do not optimize it as the sole score.

### 5.4 Outcome states

Every scenario run must produce one of:

- `VERIFIED_CYCLE`: all modeled dynamics and physical constraints pass; explicit reboost as required; convergence checked.
- `IDEALIZED_ONLY`: orbital/kinematic endpoints close, but a physical actuator, catcher, or recovery phase is not verified.
- `CONSTRAINT_VIOLATION`: trajectory integrates but fails named hard constraints, with first violation time and magnitude.
- `NO_FEASIBLE_SOLUTION_FOUND`: documented search exhaustion/optimization failure, **not** a proof of nonexistence.
- `NUMERICAL_FAILURE`: integration/event/solver instability; never present as physical infeasibility.

## 6. Verification tests / acceptance gates

Implement `pytest` regression cases that verify:

1. An unconstrained two-body ellipse returns with conserved orbital energy, angular momentum and correct Kepler period (including near-circular `e -> 0`).
2. A zero-force, free-tip model cannot exert tether tension or alter a distant scoop's trajectory; a commanded but unsupported massless-tip track is rejected as a `KINEMATIC_SEED`.
3. Tether action/reaction forces cancel exactly; calculated tension **never goes negative**, and the cable cannot push.
4. Reel extension/contraction is continuous with bounded speed/acceleration and work accounting. A 0.1g, 500-tonne load cannot be halted from ~134 m/s within <<9 km without violation.
5. Collision/capture from closing high relative speed cannot use an infinite acceleration or zero-duration inelastic teleport; impact dissipation explicitly computed if chosen.
6. Tidal torque of a finite-mass two-endpoint tether matches full Cartesian gravity; an independently integrated Cartesian solution agrees with a reduced center-of-mass/angle formulation in appropriate limits.
7. Ideal 2:3 and 3:4 zero-speed resonant solutions reproduce the analytical `p:q` relations in drag-free two-body mode; after finite aero drag, their phase/apogee drift is nonzero unless compensated.
8. Halving/max-step/tightening integrator tolerances changes reported capture positions, relative speeds, peak loads and orbit phase by less than stated tolerances. Explicitly publish convergence table.
9. With drag and **no external torque**, the entire system must not magically regain its original angular momentum through an internal spool; energy bookkeeping reconciles motor, drag, impact and reboost.
10. When the dynamic catcher is unloaded in rotovator/resonant modes, it remains physically defined and propagates consistently. Deleting its mass or motor inertia must cause the code to reject the model rather than silently prescribe its path.

An illustrative research-level numerical closure target is `|Delta r| < 10 m` and `|Delta v| < 0.01 m/s` at endpoint encounter, plus at least two successively tightened integrations within these targets. **These are numerical acceptance targets, not evidence of atmospheric targeting robustness.** Engineering reliability under atmospheric uncertainty needs separate sensitivity studies and larger capture windows.

## 7. Software, interface, and visualization deliverables

Create a new package e.g. `src/scoop_dance/` inside the existing repo, organized as:

```
src/scoop_dance/
  constants.py
  states.py                 # dimensional states and actuator energy accounts
  kepler.py                 # analytic two-body propagator and cross-checks
  atmosphere.py             # rotating-air drag/lift, force + work integration
  forces.py                 # finite-mass gravity and internal action/reaction
  tether.py                 # taut/slack unilateral constraint; reel ODE/events
  contact.py                # compression pole, grapple compliance, latch
  events.py                 # event/action transitions, section mapping
  cycles.py                 # repeatable cycle shooting and diagnostics
  optimize.py               # continuation and constrained optimizers
  scenarios/{direct,rotovator,resonant}.py
  diagnostics.py
  render.py
  __main__.py
configs/scoop_dance/{direct,rotovator,resonant_2_3,resonant_3_4}.json

 tests/test_scoop_dance_*.py
 docs/scoop_dance/{architecture_comparison,assumptions,results}.md
```

CLI goals:

```
python -m scoop_dance simulate --scenario direct --config configs/scoop_dance/direct.json --out results/direct
python -m scoop_dance optimize --scenario rotovator --config configs/scoop_dance/rotovator.json --out results/rotovator
python -m scoop_dance compare --configs configs/scoop_dance/*.json --out results/comparison
pytest -q tests/test_scoop_dance_*.py
```

Do not build a giant GUI before the engine is correct. Save numeric arrays as NPZ/CSV, reproducible configuration JSON, solver metadata, and diagnostics. Generate publication-friendly figures and short animations for **all three architectures**, including:

- Full Earth-scale orbital geometry with release, atmospheric periapsis, capture and direction arrows.
- Zoomed mechanical sequence with moving tips, reel stroke, tether tension and contact/push phases (do not exaggerate zero-distance capture).
- Time series of separation, radial/transverse relative velocity, rotor angle/length, tension, pusher compression, mother/scoop altitude, power and cumulative orbital energy/angular-momentum changes.
- Cross-architecture table and Pareto plot with **verified/idealized/failed** labels and searchable configuration identifiers.

At minimum, include one **fully time-resolved** animation per architecture, even if it ends in a documented constraint violation. All plots/gifs must come directly from generated trajectory arrays, not manually scripted decorative motion.

## 8. Implementation order and stopping conditions

**Phase 1 — Common validated engine.** Analytical Kepler + DOP853 aero; event handling; finite-mass point bodies; force, energy and angular-momentum diagnostics; slack/taut cable and compressive contact. Ship tests and a drag-free benchmark before tuning any designs.

**Phase 2 — Architecture 1 closure.** Solve continuous 0.1g toss and physical braking. Produce a verified cycle with explicitly budgeted stationkeeping, or document the limiting mechanical requirement. No instant docking trick.

**Phase 3 — Architecture 2 feasibility gate (priority).** Introduce finite catcher inertia and tension-only dynamics, then optimize actual tip release, free flight, capture, reeling, unloading/relaunch. Compare with prescribed-tip kinematic seed. **This is the decision whether rotovator replaces the earlier nonrotating architecture 2.** If no closed trajectory is found, provide closest cases and active constraints rather than replacing it prematurely.

**Phase 4 — Architecture 3 resonance gate.** Reproduce ideal 2:3 / 3:4 zero-speed tether-tip result, turn on 3 or 4 atmospheric passes, quantify lost resonance, then optimize reel/lift/toss/catch and explicit reboost. Compare 4:5 and perhaps closer ratios.

**Phase 5 — Robustness and comparative report.** Add uncertainties, finite-mass sweeps, mass/force/power scaling, multi-cycle operation, and figures. Document infeasibility claims conservatively; report unresolved physics instead of guessing.

At each phase: commit code/tests/repro configuration and save numerical results; keep clear `ASSUMED`, `CALCULATED`, and `VALIDATED` distinctions. Prefer several reviewed Codex tasks/PRs to a single monolithic unattended change.

## 9. Academic and technical reading

- Levin, Pearson & Oldson, **Dynamics Simulation Model for Space Tethers** (NASA/CR-2006-214432): https://ntrs.nasa.gov/citations/20060051891
- Canfield et al., **Developing Capture Mechanisms and High-Fidelity Dynamic Models for the MXER Tether System** (NASA/CR-2007-215076): https://ntrs.nasa.gov/citations/20080002099
- Reference research repository: https://github.com/AlanCoding/orbital-shape-sim

These are engineering precedents, not flight-proven validation of a 500-tonne capture cycle.

## 10. Suggested initial Codex instruction

> Work in `AlanCoding/orbital-shape-sim`, branch from `devel`. Read `orbital_scoop_codex_handoff.md` in full. Your immediate task is Phase 1: implement the shared, physically consistent 2D finite-mass orbital/tether/contact engine and its unit tests. Keep free-flight Kepler propagation analytic and all connected/reel/capture phases numerical with explicit force/energy constraints. In particular, do not treat a kinematically prescribed rotovator tip as a verified tension-only solution. When Phase 1 is green, show a reproducible benchmark and proposed Phase 2 plan before moving to architecture implementations. The ultimate goal is fully validated end-to-end cycle simulations and a comparative report for all three architectures, with candid infeasibility reports where appropriate.

---

**Important:** The user's most recent spoken question was cut off after “is the”. This handoff addresses the complete-simulation and Codex-feasibility request; any additional unfinished question can be added as a separate decision gate.
