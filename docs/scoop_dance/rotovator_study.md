# Rotovator numerical study and design history

15 December 2026. Detailed numerical record. The ideal model is preserved at commit `175872a`; the freely moving, compression-requiring candidate is checkpointed at `873b4f4`.

The [multi-craft scoop designs and rendezvous overview](designs.md) is the entry point. This
document retains the rotovator calculations, assumptions and failed approaches.
The fixed-midpoint tidal calculation below is a historical detour, not the
physical model of the freely moving mothership requested by the owner.

Our problem here is to send a collector into the atmosphere, get the material we want, and bring the collector back without spending away the benefit. The collector needs an eccentric orbit. Most of the expensive machinery would prefer to stay on something close to a circle. There has to be a mechanical exchange between the two.

The original animation closes the ideal geometry. The new calculation also
finds a repeating trajectory when the CM is allowed to move and each mother
half thrusts continuously. Catch and release change which masses are attached;
they do not teleport or kick a spacecraft.

But that is not enough. The reset still asks the cable to push. **The free-motion
equations and periodic trajectory are solved; an accepted tension-only operating
cycle is not.** The cable would go slack where the plotted candidate requires
compression. This distinction applies to every performance figure in the current
candidate tables below.

![The three architectures, schematically](../../results/scoop_dance/design_report/architectures.png)

## What has actually been solved

| Design or calculation | Result | What remains |
|---|---|---|
| Direct push/catch, prescribed circular carrier | Drag-loaded atmospheric flight, matched finite guide strokes, 300 s docked service and relaunch | Finite carrier recoil/reboost; hardware that supplies the required two-axis guide force |
| Equal-mass rotovator, simultaneous two-collector launch | Opposite perigees, continuous atmospheric passes, taut free-flight barbell | Both catches and the repeating service cycle |
| Variable-length rotovator, ideal stage | Complete repeating two-collector geometry; zero relative catch velocity; bounded spool acceleration | Tidal forces, freely reacting midpoint and propulsion closure |
| Variable-length rotovator, historical fixed-midpoint tidal stage | Exact endpoint gravity; periodic position, velocity and spin | Rejected: compression and artificial circular support |
| Variable-length rotovator, current free-CM stage | Freely moving finite masses, continuous thrust, two matched catches, full periodic replay, independent Newtonian verification | Rejected: reset requires compression; no accepted 0.1 g cable cycle found |
| High circular carrier, 2:3 / 3:4 / 4:5 resonance | Vacuum period and lower-tip velocity matches | Finite catcher mass, repeated atmospheric losses, capture/reset and reboost |
| Two opposed encounter loads on a point station | Periodic small droop with continuous thrust | This station response has not been coupled to the rotovator |

Missing hardware metrics below mean **not modeled**, rather than zero. None of the designs has a verified complete finite-mass operating cycle with the intended continuous propulsion.

## The mass ratio, explicitly

The numerical rotovator examples use **5,000 tonnes of mothership**, divided into two equal **2,500-tonne halves**, plus **two 500-tonne collectors**. These are example inputs, not a mass estimate for finished hardware from `atmo-scoops`.

| Ratio | Value |
|---|---:|
| Whole mothership / one collector | **10:1** |
| One mothership half / its collector | **5:1** |
| Whole mothership / both collectors | **5:1** |
| Total mass including both collectors | 6,000 t |

An attached collector makes one end 3,000 t while the other end remains 2,500 t.
The geometric midpoint then differs from the CM of the attached assembly.
The current model accounts for that mass difference and lets both ends move.

The cross-repository interface is spacecraft masses and collection impulse. Here each collector loses **6.000 MN·s of scalar drag impulse per pass**, equivalent to 12 m/s at 500 t. Drag acts continuously in a rotating exponential atmosphere, with a 7 km scale height, calibrated to that impulse and an actual 85 km perigee. Lift/drag is zero for the main examples. The two collectors make two passes per carrier orbit. Propellant depletion, collected-gas mass growth, tether mass and spool inertia are deferred.

## Collection speed and the compressor handoff

For the compressor handoff, use speed relative to the incoming gas:

$$
v_{\rm air}(t)=\left|\mathbf v_{\rm collector}(t)
-\boldsymbol\Omega_\oplus\times\mathbf r_{\rm collector}(t)\right|.
$$

The current planar model assumes an equatorial prograde orbit, rigid atmospheric
corotation, and no wind. At the 85 km perigee, the gas moves at **471.299 m/s**
in the prograde direction. At that instant the velocity vectors are parallel,
so this subtracts directly from inertial speed. Away from perigee the code
subtracts the **vectors**, including the collector's radial motion. Different
inclinations or wind models require a corresponding atmospheric velocity vector.
These are freestream intake conditions; downstream inlet/shock/compressor
velocities are not calculated by the orbital model.

| Trajectory | Inertial speed at 85 km | Air-relative speed at 85 km | Air-relative range below 100 km | Time below 100 km |
|---|---:|---:|---:|---:|
| Direct guided exchange, drag included | 7,927.210 m/s | **7,455.910 m/s** | 7,430.951–7,457.070 m/s | 824.721 s |
| Rotovator ideal-stage collector, drag included | 8,027.896 m/s | **7,556.597 m/s** | 7,531.935–7,557.786 m/s | 531.428 s |
| Tidal tether 2:3, vacuum | 8,641.720 m/s | **8,170.421 m/s** | 8,152.988–8,170.421 m/s | 244.559 s |
| Tidal tether 3:4, vacuum | 8,415.398 m/s | **7,944.099 m/s** | 7,926.167–7,944.099 m/s | 291.753 s |
| Tidal tether 4:5, vacuum | 8,290.105 m/s | **7,818.806 m/s** | 7,800.587–7,818.806 m/s | 332.366 s |

The 85–100 km band is an explicit reporting convention. The drag model has no
hard cutoff there, and this table does not specify the intake-open schedule.
Perigee is a common reference point, rather than an assertion that it is the
maximum speed: the drag-loaded passes reach their speed maximum slightly before
perigee. Ranges use 501 uniformly spaced samples in the window plus the exact
perigee event.

The rotovator row corresponds to the preserved ideal-stage animation. Its free
collector uses full central gravity and collection drag, even though the rotor
model is idealized. For comparison, the **rejected free-CM candidate** has
**7,554.529 m/s air-relative** and **8,025.829 m/s inertial** at perigee, for either
collector. That diagnostic is not a replacement for a working tension-only
cycle. Slippage rows omit collection drag, so they are starting conditions for
compressor studies, not a closed repeating collection operation. In those vacuum
seeds each atmospheric pass has the same speed profile.

The machine-readable [central metrics](../../results/scoop_dance/design_report/metrics.json)
now include a `collection` block for each main trajectory. The companion
[collection profiles](../../results/scoop_dance/design_report/collection_profiles.json)
contain time relative to perigee, altitude, atmosphere-relative speed and inertial
speed, in seconds, metres and m/s. The generator is `collection_metrics.py`,
called by `direct_cycle.summarize` and `design_report.build`; the figures and
existing orbit solutions do not need to be refitted for this report.

## Catch/release and cable-length comparisons

The overview now keeps three separate comparisons together:
[collection speeds](designs.md#collection-speed-the-compressor-input),
[catch/release speeds and tether length](designs.md#catch-and-release-speeds-and-tether-length), and
[tether lengths and spooling](designs.md#tether-lengths-and-spooling).
The overview uses release speed relative to the direct carrier CM, local
rotovator tip, or upper tidal-tether mothership. Its **catch speed** is the
collector's mismatch against the receiving tip for the rotovator and tidal
tether: **0 m/s** in their matched ideal cases. For direct push/catch it gives
the speed to be removed over the guide's braking stroke, relative to the
mothership CM. The prose above the table defines these reference frames.
The ideal rotovator releases at **0 m/s relative to its tip**. Its
203.290 m/s release speed relative to the barbell midpoint is a rotation
diagnostic, not a release-speed mismatch at the attachment.

For a radially hanging tidal tether of length $L$ rotating at carrier rate
$n$, the release-speed difference from the **upper mothership** is $nL$:
462.643, 343.071 or 272.189 m/s for 2:3, 3:4 or 4:5. This is not a release
kick and is not the catch speed. The collector inherits the lower tip's
velocity at release, and returns with that tip's velocity at capture.
Collection losses are still absent from these vacuum examples.

For the ideal rotovator, the saved half-span is 102.680 km when contracted;
the maximum full span is 364.910 km. The change in deployed full span is
159.551 km. If both ends reel equally, each handles 79.775 km of cable travel.
This is the main barbell cable's adjustment, not a separate accelerating cable
or a manufacturing-length estimate. The full release and catch spans are
350.000 km and 364.424 km. These values belong to the preserved ideal model,
not to the rejected free-CM trajectory or an accepted full tidal cycle.
The overview's single representative tether extent uses the maximum full
span, **364.910 km**, rather than a half-arm or spool travel.

The direct concept's representative tether extent follows from constant
acceleration at the specified **0.1 g** limit. With
$a = 0.980665\ \mathrm{m/s^2}$ and $L = v^2/(2a)$, the carrier-relative
release speed of 162.032591 m/s requires **13.386 km** of acceleration travel;
the catch speed of 138.365806 m/s requires **9.761 km** of braking travel.
The overview uses the longer run, **13.386 km**, as the representative cable
extent. These are straight-line constant-relative-acceleration estimates,
without a tidal correction or a finite-mass carrier response.

The existing animated direct example instead specifies 16.180 km launch and
11.843 km capture **guide travel**. Its longer strokes and transverse guide
forces belong to that particular trajectory. The representative 0.1 g sizing
does not replace those simulated paths or specify the short separation pole,
cable routing, or drum reserve.

For tidal slippage, the 814.762 / 478.948 / 335.963 km lengths are the long
**support tethers**. A cable-based restoration of real collection losses needs a release/reset
acceleration cable and powered spool, or a separately solved way to perform
that work with the main tether. The matched catch itself needs no braking
stroke. The current vacuum
solution does not size either option. The overview explicitly carries that
extra exchange-hardware allowance rather than treating it as zero because
the vacuum catch velocity matches. Drum reserve, terminations, structural
margins, spool geometry and motor/generator sizing remain separate work.

The central metrics expose these distinctions under `ideal.tether_geometry`,
`direct.exchange_hardware`, and each resonance's `exchange_hardware` block.
Uncalculated hardware lengths are JSON `null`, not zero.

## The freely moving model

The earlier circular-midpoint constraint was inappropriate for this problem.
It supplied whatever extra force was needed to draw that circle. That changed
the physics, particularly while only one collector was attached. The current
model has no such support force. A 400 km initial mother-CM altitude sets the
orbital scale at the starting instant; it does not prescribe the subsequent orbit.

There are three useful centers, and they should not be confused:

- The **CM of the two mother halves** is their geometric midpoint because their
  permanent masses are equal. It moves throughout the calculation.
- The **CM of the attached assembly** includes a collector only while attached.
  Its coordinate changes at catch or release because the membership changes.
- The **CM of all four spacecraft** always includes both collectors. Its position
  and velocity remain continuous through every matched catch and release.

Changing the assembly CM is a coordinate transformation. Each physical endpoint
keeps its position and velocity. A released collector inherits the tip velocity;
a returning collector must already match the tip's position and velocity before
it can latch. There is no capture impulse hidden in the reset.

### Equations and control

Let the attached endpoint masses be \(m_-\) and \(m_+\), their CM be
\(\mathbf R\), and the full cable length be \(L\). The unit vector
\(\mathbf u\) points from the negative end to the positive end. Then

\[
\mathbf r_- = \mathbf R-\frac{m_+}{M}L\mathbf u,\qquad
\mathbf r_+ = \mathbf R+\frac{m_-}{M}L\mathbf u,\qquad M=m_-+m_+.
\]

Each engine has the same fixed thrust magnitude \(F/2\), directed along its
own local prograde orbital tangent. It continues thrusting when its collector
is attached. Define the acceleration before applying cable force as

\[
\mathbf a^0_\pm=-\mu\frac{\mathbf r_\pm}{|\mathbf r_\pm|^3}
+\frac{\mathbf F_\pm}{m_\pm},\qquad
\Delta\mathbf a^0=\mathbf a^0_+-\mathbf a^0_-.
\]

The integrated equations are

\[
\ddot{\mathbf R}=\frac{m_-\mathbf a^0_-+m_+\mathbf a^0_+}{M},\qquad
\dot\omega=\frac{\mathbf u_\perp\cdot\Delta\mathbf a^0}{L}
-2\frac{\dot L}{L}\omega,
\]

\[
T=\frac{m_-m_+}{M}
\left(\mathbf u\cdot\Delta\mathbf a^0+L\omega^2-\ddot L\right).
\]

This includes the exact difference between the two central-gravity vectors,
both in rotation and in the force needed to reel. It does not use a linear
tidal approximation. Negative \(T\) is allowed while finding a mathematical
root, then rejected by the cable acceptance check. It represents a pushing
constraint, not a realizable cable force.

The freely flying collectors have their own Cartesian equations, central
gravity and continuous atmospheric drag. The model remains planar, with a
spherical Earth. J2, other bodies, cable elasticity and navigation errors are
outside this first pass.

The ideal solution remains the starting point. The existing gravity-gradient
continuation supplied winding-branch seeds; the free solve then removed the
midpoint constraint and re-solved all orbital conditions. The base solve has
16 coordinates: initial mother-CM velocity, initial rotor angle and spin,
release/hold/catch radii, catch reel speed, half-period and catch phase,
atmospheric calibration, total thrust, and the returning collector's initial
four-component state. The two original radius controls remain part of that
outer solve. Thrust magnitude is solved from the net angular-momentum balance,
not prescribed by the circular-orbit estimate.

For constraint refinement, release reel speed, stroke durations and smooth
shape coefficients can also vary. The coefficients preserve endpoint length,
speed and acceleration. `free_cycle.optimize` takes steps along the closed-orbit
solution family and re-solves the orbital equations after each step. It checks
pointwise tension, spool acceleration, mother clearance and service time.
This is a local search, not a global proof of feasibility or infeasibility.

The spool bound applies to the larger of the two endpoint accelerations caused
by changing length:
\(\max(m_-,m_+) |\ddot L|/M\leq0.980665\ \mathrm{m/s^2}\).
It includes the unequal attached mass. It does not limit centripetal acceleration
or the total cable load to 0.1 g.

### Current periodic candidate — rejected as a cable cycle

![Freely moving periodic candidate; the red line requires compression](../../results/scoop_dance/free_cycle/cycle.gif)

Both panels use the propagated full orbit. The right panel subtracts the moving
mother-only CM for visibility; it does not pin that CM in the dynamics. The
black cross in the left panel is the CM of all four bodies. A red line marks
the portions that a cable cannot perform.

| Quantity | Freely moving signed-force candidate |
|---|---:|
| Full repeat period | 92.5378 min |
| Time between corresponding collector events | 46.2689 min |
| Collector flight time | 84.1620 min |
| Attached service/reset time | 8.3758 min |
| Continuous thrust, each mother half | 1.030812 kN |
| Full release / contracted / catch diameter | 276.159 / 121.926 / 369.997 km |
| Maximum full diameter | 392.967 km |
| Initial inertial spin | −0.001455259 rad/s |
| Rotor turns per half-cycle | 2 retrograde |
| Mother-only CM altitude range | 399.116–402.614 km |
| Whole-system CM altitude range | 394.603–397.620 km |
| Minimum altitude of either mother half | 206.069 km |
| Peak endpoint spool acceleration | 0.980665 m/s² = 0.100000 g |
| Peak endpoint reel speed | 262.05 m/s |
| Minimum / maximum signed line force | **−1.605 / +14.411 MN** |
| Peak mother-half cable acceleration | 5.7646 m/s² |
| Peak attached-collector non-gravitational acceleration | 0.73083 m/s² |
| Peak free-collector aerodynamic acceleration | 0.03717 m/s² |
| Peak absolute mechanical reel power | 1,870.80 MW |

The cable compression is a physical failure, not a rounding error. The spool
maximum is equal to the requested bound to numerical precision. The existing
300 MW power screen is also exceeded; hardware feasibility is not established.

| Collector event | Altitude | Speed relative to rotating air | Tip-relative speed |
| --- | ---: | ---: | ---: |
| Release | 420.633 km | 7,148.113 m/s | 0 by release condition |
| Atmospheric perigee | 85.000 km | 7,554.529 m/s | Not attached |
| Catch | 237.903 km | 7,357.977 m/s | < 10⁻⁶ m/s numerically |

The two collectors have the same event metrics, separated by half a cycle and
180° in longitude. For example, their perigees occur at 84.3407° and 264.3407°.
That symmetry is verified by continuing the actual state through the second
half. It is not imposed by rotating an animation frame or restoring a saved
state. The trajectory has a repeating radial excursion rather than secular
eccentricity growth, conditional on the signed force being available.

![Reel motion, signed force, spool acceleration and both CM tracks](../../results/scoop_dance/free_cycle/controller.png)

### Energy, momentum and verification

Over one full cycle, atmosphere removes **96.2594 GJ**, the engines add
**87.7671 GJ**, and the reel adds **8.49233 GJ net**. The engines replace the
**7.75979 × 10¹³ kg·m²/s** of angular momentum removed by the atmosphere.
Internal reeling cannot replace that external angular momentum.

The small net reel work hides a large exchange: **1,743.40 GJ of motoring** and
**1,734.91 GJ of recovery** per cycle. These numbers use ideal motor and recovery
efficiencies of 1.0, with no arbitrary loss allowance. If each conversion were
99% efficient, this same diagnostic trajectory would incur about **34.96 GJ of
additional loss per cycle**. That is why a modest net-work figure cannot stand
in for a regeneration and power-system design. None of these energy figures
rescues the compression failure.

The saved solution is re-integrated through two half-cycles without restoring
position, velocity or attitude. A second implementation integrates all four
Cartesian bodies directly from Newton's equations and computes the line force
from their instantaneous relative motion. It also performs no state resets.

| Check | Saved free-CM candidate |
|---|---:|
| Full-period maximum spacecraft position mismatch | < 1 micrometre |
| Full-period maximum velocity mismatch | < 10⁻⁸ m/s |
| Independent Cartesian/reduced position agreement | < 10 micrometres |
| Independent cable-length agreement | < 1 micrometre |
| Full-orbit energy-accounting residual | < 2 J |
| Full-orbit angular-momentum-accounting residual | < 2,000 kg·m²/s |
| Scalar collection impulse, both passes | 12.000000 MN·s |
| Cable acceptance | **Rejected** |

Those small discrepancies establish numerical consistency of the signed-force
model. They are not proposed capture tolerances or evidence of a working cable.
The test suite specifically prevents a periodic shot from being reported as a
valid cable cycle when its tension is negative.

The local searches included one- and two-turn branches, a nonzero reel speed at
release, longer and shorter contraction/extension strokes, and shape changes
to all three moving strokes. A constant-acceleration profile was also tried.
No accepted cable cycle was obtained. Even a diagnostic relaxation to 1.5 m/s²
did not establish one; that relaxation is not used in the saved reference case.
Selected reproducible failed shots are in
[free_cycle/search_records.json](../../results/scoop_dance/free_cycle/search_records.json).
The remaining task is to find a tension-compatible reset and re-close the orbit,
or establish which design parameter must change. The present search does not
show that the whole architecture is impossible.

## Finding a reset that a cable can actually perform

The checkpoint is useful because it closes the orbital bookkeeping. It is not
permission to use a cable as a strut. Changing the reset changes the spin at the
next release, which changes the collector orbit, which changes the next catch.
We have to solve that whole loop again.

The expanded controller adds a periodic cubic-spline correction to the saved
ideal length program. Its radius, radius rate and radius acceleration agree
across the cycle boundary. The extra freedom acts throughout the flight and
reset, rather than trying to fix a late force violation with one extra reset
coefficient. A separate winding count permits another complete rotation.

The search preserves the physical rules from the free-CM model: exact endpoint
gravity, conservative mass changes, equal continuous engine thrust, a matched
catch and a repeating orbital state. A trial can have a negative signed line
force during optimization, but it cannot be accepted with one. The optimizer
checks tension and spool acceleration at each sampled point separately. A
small trust region keeps its proposed correction close enough that the full
propagated trajectory can confirm or reject it.

A continuation starts from the ideal program and gradually introduces the
collector back-reaction and differential gravity. Its intermediate force is

\[
\mathbf g_{\lambda,\pm}=(1-\lambda)\mathbf g(\mathbf R)
+\lambda\mathbf g(\mathbf r_\pm).
\]

Collector masses, their impulse budgets and total thrust are also multiplied
by \(\lambda\), keeping the collection velocity loss unchanged. This is a
numerical route to a starting point. **Only \(\lambda=1\) is the requested
physical model.** No intermediate continuation case is a design result.

The expanded search has not yet produced an accepted physical cycle. Extra
rotations, finer control timing, a reset with a genuine slack interval, and
separate engine thrust levels have all been explored. Those trials do not
establish that the problem is impossible. They establish that the current
search has not solved it. A small closure error and a positive cable force
must occur in the **same full-gravity trajectory** before it belongs in the
results overview.

The saved [continuation checkpoint](../../configs/scoop_dance/profile_search_checkpoint.json)
keeps one useful starting point for further work. It uses 85% of the
differential gravity and collector loading. Its JSON includes a replay at
full strength, which fails both catch closure and tension. This checkpoint
must not be mistaken for a solution obtained by making a small final
numerical adjustment.

### What allowing slack would mean

Payout and the distance between the spacecraft become different quantities.
If \(L_c\) is cable payout and \(d=|\mathbf r_+-\mathbf r_-|\), a massless
cable must satisfy

\[
L_c-d\ge0,\qquad T\ge0,\qquad T(L_c-d)=0.
\]

When the cable is slack, each end follows gravity and its own engine, with
**zero cable force**. Winding the drum does not push an endpoint onto the
commanded curve. The spool command still obeys the 0.1 g limit; natural
spacecraft separation can accelerate independently of that command.

For a lossless return to tension, payout must meet the actual separation with
matching separation rate. Otherwise an impact, damping loss or separate
catcher would have to be included. The experimental slack integrator is checked
against two independent Kepler trajectories. Clipping a negative tension value
in a plot, while retaining the old prescribed motion, is not a slack model.

## Historical first stage: the ideal rotovator cycle

The control idea is fairly simple. Contract the barbell, spend most of the available time at the smaller radius, then extend to meet the returning collector. Contraction makes it rotate faster. The contracted radius sets the angle, and the final radius sets the intercept diameter. The incoming radial velocity is also matched; the collector is not stopped by an impact at the end.

The outer solve picks the orbit and the timing. The inner solve has the two requested controls: hold radius and intercept radius. There are discrete alternatives with an additional full rotation. Smooth strokes keep the added spool acceleration below 0.1 g at **each end**. This is a spool limit, not a ceiling on all centripetal loads.

![Original closed ideal cycle; no tidal torque](../../results/scoop_dance/reel_cycle/cycle.gif)

Blue points are the two mothership halves; red and orange are the collectors. This animation is retained exactly as the ideal-stage result. Its midpoint follows a prescribed 400 km circular orbit, and its rotor conserves angular momentum about that midpoint. The freely flying collectors do use full central gravity and continuous drag.

| Quantity | Ideal cycle | Tidal candidate, 2 rotations per half orbit |
|---|---:|---:|
| Midpoint reference altitude | 400 km | 400 km, externally enforced |
| Full orbital period | 92.5604 min | 92.5604 min |
| Time between corresponding collector events | 46.2802 min | 46.2802 min |
| Collector flight time | 83.3436 min | 84.0709 min |
| Tip service and reset time | 9.2168 min | 8.4895 min |
| Full diameter at release | 350.000 km | 283.804 km |
| Full diameter while contracted | 205.359 km | 122.869 km |
| Full diameter at catch | 364.424 km | 367.109 km |
| Maximum full diameter during cycle | 364.910 km | 388.892 km |
| Initial inertial spin rate | −0.00116166 rad/s | −0.00138228 rad/s |
| Rotations per half orbit | 1 retrograde | 2 retrograde |
| Minimum altitude of either mother half | 243.246 km | 205.644 km |
| Peak added spool acceleration, each end | 0.95705 m/s² = 0.09759 g | 0.980665 m/s² = 0.10000 g |
| Peak radial reel speed, each end | 213.56 m/s | 260.04 m/s |
| Peak centripetal acceleration, either mother end | 1.1691 m/s² | 5.7044 m/s² |
| Peak absolute mechanical reel power | 844.0 MW, ideal proxy | 1,902.4 MW, signed-force candidate |
| Atmosphere energy loss per full orbit | 96.284 GJ | 96.267 GJ |
| Mean circular torque-replacement thrust budget | 2.0614 kN | 2.0614 kN |
| Tension-only periodic cycle in its stated model | Yes, with tides omitted | **No** |

The maximum diameter is larger than the catch diameter because the returning collector already has an inward radial velocity. The reel turns around before the catch. Matching that velocity avoids an instantaneous stop.

The 300 MW power screen retained in the original configuration is exceeded by both examples. These are geometry/control studies, not qualified spool designs. Electrical conversion losses are not inserted as an arbitrary efficiency allowance; gross hardware sizing and regeneration remain necessary work.

![Ideal radius, phase and force controls](../../results/scoop_dance/reel_cycle/controller.png)

### Catch and release speeds

“Catch velocity” needs a reference frame. An 8 km/s spacecraft can be caught gently if the catcher has the same velocity. The relevant impact speed is the difference between their velocity vectors.

| Event and measurement | Ideal cycle | Tidal signed-force candidate |
|---|---:|---:|
| Release altitude | 494.101 km | 422.592 km |
| Release speed relative to rotating air | 7,062.478 m/s | 7,146.437 m/s |
| Release speed relative to midpoint | 203.290 m/s | 196.149 m/s |
| Release speed relative to attached tip | 0 | 0 |
| Perigee altitude | 85.000 km | 85.000 km |
| Perigee inertial speed | 8,027.896 m/s | 8,026.469 m/s |
| Perigee air-relative speed | 7,556.597 m/s | 7,555.169 m/s |
| Catch altitude | 285.569 km | 237.076 km |
| Catch speed relative to rotating air | 7,301.541 m/s | 7,359.653 m/s |
| Catch speed relative to midpoint | 195.474 m/s | 261.323 m/s |
| Numerical tip-relative catch speed | < 10⁻⁶ m/s | < 10⁻⁶ m/s |
| Numerical tip-position mismatch | < 1 mm | < 1 mm |
| Peak aerodynamic acceleration of free collector | 0.03740 m/s² = 0.00381 g | 0.03724 m/s² = 0.00380 g |

Those tiny catch errors measure numerical closure of the model. They say nothing about navigation tolerances, disturbances, capture hardware or the rejected candidate's ability to fly.

The collector is detached during the most aggressive contraction. Its acceleration should not be confused with the peak acceleration of a mothership half. While attached during service/reset, the ideal model's radial-load proxy peaks at **0.2837 m/s²**. Reconstructing the force needed to trace that same drawn path under full gravity gives **0.4325 m/s²**, including force components the torque-free model never supplied. The tidal signed-force candidate gives a peak attached-collector non-gravitational acceleration of **0.7207 m/s²**, including its explicit midpoint-support force. This is conditional on permitting the otherwise unacceptable compression.

Ordinary gravitational acceleration is excluded from these load figures. A freely falling collector does not experience an 8–9 m/s² structural load just because Earth bends its trajectory.

### More rotations

The ideal controller has several winding branches. These retain the same free collector orbit and service time.

| Full rotations per half orbit | Contracted full diameter | Peak required inward rotor acceleration |
|---:|---:|---:|
| 1 | 205.359 km | 1.202 m/s² |
| 2 | 120.281 km | 5.818 m/s² |
| 3 | 89.552 km | 14.098 m/s² |
| 4 | 73.183 km | 25.833 m/s² |

All four satisfy the added spool-acceleration limit in the ideal model. An extra turn is therefore a useful phase option, but it is not free: centripetal load rises rapidly.

![Winding alternatives](../../results/scoop_dance/reel_cycle/winding_branches.png)

## Historical detour: tides with a fixed midpoint

There is a precise omission in the original animation. The two massive ends are hundreds of kilometers apart, so Earth pulls them in different directions and with different strengths. That difference changes both the rotation and the radial force needed to keep the line at its commanded length.

The refinement evaluates

\[
\mathbf g_\pm=-\mu\frac{\mathbf R\pm r\mathbf u}{|\mathbf R\pm r\mathbf u|^3},
\qquad
\ddot\phi=\frac{\mathbf u_\perp\cdot(\mathbf g_+-\mathbf g_-)}{2r}
-2\frac{\dot r}{r}\dot\phi.
\]

Here \(r\) is half the full cable length and \(\mathbf R\) is the geometric midpoint. This uses the exact two endpoint gravity vectors, rather than a first-order gravity-gradient approximation. There is no commanded transverse cable force and no angular-speed reset at an event.

The required signed line force is

\[
T=2\frac{m_+m_-}{m_++m_-}
\left[r\dot\phi^2+\tfrac12\mathbf u\cdot(\mathbf g_+-\mathbf g_-)-\ddot r\right].
\]

Negative \(T\) requires compression. The integrator may continue through it to expose a mathematical candidate, but the acceptance check rejects it as a cable solution.

Keeping the ideal controls unchanged shifts the **first scheduled catch angle by 104.5°** and changes the spin rate by about **31%** over the first half orbit. So in this particular design, treating tides as a small adjustment would be misleading.

The second stage re-solves release radius, initial spin, initial angle, flight timing, atmospheric calibration and contracted radius. Catch radius and radial velocity come from the collector trajectory. It requires the original perigee and collection impulse, matched catch angle and tangential velocity, an integer phase return, **and a spin-rate return**. The last condition prevents a nominally successful catch from drifting on the next cycle.

Continuation from 5% to 100% of the tidal torque finds the following periodic candidates. All are rejected after the force audit.

| Rotations per half orbit | Release / contracted / catch full diameter | Minimum signed line force | Peak tensile force | Peak midpoint-support force |
|---:|---|---:|---:|---:|
| 1 | 272.925 / 204.803 / 358.578 km | **−1.929 MN** | 3.809 MN | 451.2 kN |
| 2 | 283.804 / 122.869 / 367.109 km | **−1.325 MN** | 14.654 MN | 389.1 kN |
| 3 | 282.903 / 91.019 / 366.372 km | **−1.368 MN** | 34.987 MN | 391.1 kN |

The negative force occurs during reset. The cable would have to push outward to brake the inward motion on the prescribed schedule. An additional smooth reset-shape coordinate was also tried; it did not close all the boundary conditions while removing compression. Local retargeting attempts at 450, 500 and 600 km did not converge. These are recorded search failures, not evidence that every possible tidal rotovator is impossible.

![Tidal loads and the explicit cost of a circular midpoint](../../results/scoop_dance/tidal_cycle/forces.png)

The support force is a second, separate issue. The refinement still prescribes the midpoint circle, but now calculates exactly what force would be needed to enforce it. Each composite endpoint receives the same support acceleration, with its instantaneous loaded mass included. This creates no relative transverse forcing. It does **not** describe the proposed constant-thrust engines.

For the two-rotation candidate, support force magnitude averages **61.69 kN** and peaks at **389.15 kN**. It also includes reverse tangential forcing. The much smaller **2.06 kN** figure is only the average thrust needed to replace lost angular momentum at the circular reference radius. It cannot be substituted for this varying support force without changing the trajectory.

Over one orbit the candidate's support does **88.913 GJ** of work, the reel does **7.355 GJ** net work, and atmosphere removes **96.267 GJ**. The support also replaces the **7.760 × 10¹³ kg·m²/s** of angular momentum lost to atmosphere. An internal reel alone cannot replace that angular momentum.

![Tidal periodic geometry, explicitly rejected as a cable solution](../../results/scoop_dance/tidal_cycle/cycle.gif)

This animation includes exact differential gravity and the signed constraint force. Its warning is intentional. A rigid mechanism able to push could trace this candidate with the calculated external support, but a cable cannot.

“Exact gravity” here means the spherical-Earth central field evaluated at each point mass. This stage does not include J2, lunar/solar perturbations, flexible-tether modes or a freely reacting midpoint. It is a controlled refinement of the first-stage geometry, not a completed flight design.

## Earlier rotovator results

These remain useful because they expose different failure modes. The earlier freely moving barbell model already included exact endpoint gravity and finite-mass response; it was the later simplified cycle animation that omitted tidal torque.

| Trial | Tip-relative error at final epoch | Peak free-collector aerodynamic acceleration | Result |
| --- | --- | ---: | --- |
| Simultaneous paired launch, collector A | 58.3 km; 495.4 m/s | 0.03121 m/s² | Flight seed, no catch |
| Simultaneous paired launch, collector B | 127.3 km; 337.9 m/s | 0.03121 m/s² | Flight seed, no catch |
| Single-collector matched encounter | < 1 mm; < 10⁻⁶ m/s | 0.03225 m/s² | Compression and low-altitude violation |
| Constrained single-collector search | 11.56 km; 7.41 m/s | 0.04758 m/s² | Not closed; wrong perigee/impulse |

The paired launch uses a 140 km barbell and a 300 km midpoint reference. Its two actual perigees are 85 km and 180° apart, but occur 46.912 minutes apart rather than the 45.260-minute nominal half period. Mother-half altitude stays above 230.178 km and tensile force ranges from 0.841 to 2.038 MN. Its maximum mother-half tether acceleration is 0.8152 m/s². Those useful launch properties do not solve the catches.

![Simultaneous paired launch and free-flight seed](../../results/scoop_dance/paired/paired.png)

The matched single encounter uses a 235.057 km initial full barbell and a 81.278-minute flight. It drops a mother half to 155.336 km and requires 0.333 MN of compression. Its peak mechanical reel power is 114.91 MW. The constrained search improves some loads but misses the catch and reaches only a 96.357 km atmospheric minimum. These failures should not be described as completed cycles.

![Earlier matched encounter, rejected for force and altitude violations](../../results/scoop_dance/rejected_encounter/trajectory.gif)

## Direct push and catch

The direct example now includes finite launch and capture strokes, collection
drag, and time at the dock. It repeats relative to a prescribed 200 km circular
carrier. It does not yet close a freely moving finite-mass carrier or establish
that a pole and cable alone can supply the computed guide reactions.

![Computed collector flight, finite capture, transfer and launch](../../results/scoop_dance/concepts/direct.gif)

### The flight has to come back to a moving catcher

Use a straight guide in the carrier's rotating radial/along-track frame. Its
launch displacement is $\mathbf q=\tfrac12 a_g t^2\mathbf u_l$, and its
capture displacement is $\mathbf q=\tfrac12 a_g(t_c-t)^2\mathbf u_c$.
Here $a_g=0.8$ m/s², and the two guide directions are solved independently.
Both strokes meet the dock with zero relative velocity. The collector stays
there for an assumed 300 seconds before launch begins again.

The six shooting coordinates are launch duration and direction, capture
duration and direction, free-flight duration, and atmospheric drag calibration.
The six conditions are the four Cartesian position/velocity matches at the
moving catcher's entry point, an 85 km perigee, and 6 MN·s of scalar drag impulse.
The collector follows exact spherical-Earth gravity and continuous drag in the
rotating atmosphere during free flight. There is no collection impulse applied
as a hidden velocity jump. Atmospheric force during the high-altitude guided
strokes is neglected.

The matched encounter applies no latch impulse: the catcher must already have
the collector's position and velocity. Braking then takes the full capture
stroke. The animation uses the propagated flight and the specified guide paths;
it does not move the collector directly onto the mothership at rendezvous.

| Quantity | Release: end of launch | Catch: beginning of braking |
|---|---:|---:|
| Collector altitude | 184.520 km | 211.577 km |
| Speed relative to mothership CM | **162.033 m/s** | **138.366 m/s** |
| Relative velocity, carrier radial component | −159.516 m/s | −137.512 m/s |
| Relative velocity, carrier along-track component | +28.449 m/s | −15.345 m/s |
| Speed along the rotating guide | 160.897 m/s | 137.654 m/s |
| Guide stroke length | 16.180 km | 11.843 km |
| Guide stroke duration | 201.122 s | 172.068 s |
| Peak required non-gravitational contact acceleration | 0.821598 m/s² | 0.816025 m/s² |
| Peak transverse guide acceleration | 0.361805 m/s² | 0.315562 m/s² |

"Relative to mothership" compares inertial velocity vectors at the same time.
The rotating guide speed is a different quantity because the guide endpoint is
kilometres from the carrier. At the dock, both relative speeds are zero.
The two encounter speeds cannot be obtained just by subtracting the 12 m/s
scalar collection loss: their positions and velocity directions also differ.

The collector passes perigee at **18.367 min**, climbs above the mothership,
reaches its **313.831 km apogee at 62.371 min**, and starts capture on the
inward leg at **83.218 min**. The catcher is then at **211.577 km**, above the
200 km carrier. Its maximum along-track lead is **456.000 km**. The animation
plots altitude against that lead so neither the high apogee nor the slip is
lost at the scale of the Earth.

Capture, service and launch extend the operational period to **94.438 min**,
compared with the carrier's **88.494 min** orbital period. The next launch is
advanced by **24.178° modulo one orbit**. This is a repeating exchange in the
carrier frame, with a different Earth longitude on each repetition. It is not
an inertially closed, one-carrier-orbit trajectory.

### What the guide has to supply

For carrier rate $n$ and local position $\mathbf r=(R,0)+\mathbf q$, the
required non-gravitational acceleration, expressed in that rotating frame, is

$$
\mathbf a_{\rm guide}=\ddot{\mathbf q}
+2n\hat{\mathbf z}\times\dot{\mathbf q}
-n^2\mathbf r-\mathbf g(\mathbf r).
$$

This includes the full gravity difference and the lateral force needed to
follow the rotating guide. The resulting acceleration stays below 0.1 g for
both strokes. **A single axial pole or tether does not supply the transverse
component by itself.** A mechanism that produces this trajectory remains to be
designed; these are required collector loads, not a hardware qualification.
This example models one collector. Carrier recoil, fleet phasing, propulsion
closure, structural mass, motor conversion losses and collected-mass growth
are not modeled. The five-minute transfer time is an
input, not a throughput calculation.

The separate [pole-and-tether animation](../../results/scoop_dance/concepts/pole_tether_stroke.gif)
shows the intended force handoff without claiming to implement these guide
paths. Compression establishes separation. During payout the tether pulls
inward and slows outward motion; after reversal, reel-in accelerates inward
motion. Release ends the sketch. Its frame reset does not represent an orbital
return, and it carries no length, force or 0.1 g sizing claim.

### Numerical checks and the old vacuum seed

The saved [solution](../../results/scoop_dance/concepts/direct_solution.json)
and [metrics](../../results/scoop_dance/concepts/direct_metrics.json) reproduce
this example through `direct_cycle.solve` and `direct_cycle.summarize`.
Tightening the free-flight integration to a 3 s maximum step without refitting
leaves less than 1 micrometre of catch-position error and less than
$10^{-8}$ m/s of catch-velocity error. Tests also check the atmospheric
work/energy balance, the higher apogee before catch, continuity through all
contact boundaries, zero relative velocity throughout service, return to
the same local release state, and independent Cartesian Newtonian integration
of both contact strokes. The force maxima are densely sampled.

The earlier vacuum illustration had equal semimajor axes, an 85 km perigee,
a 315 km apogee, and an 88.494 min period. **Its release and catch relative speeds
were both 136.091 m/s** because it used the same encounter point after one
unperturbed orbit, zero collection loss and instantaneous exchange. That was a
valid vacuum seed, but it did not show capture, transfer or a finite launch.
Its 9.44 km constant-acceleration estimate is superseded by the guided-stroke
lengths above for the drag-loaded example. The old values remain identified as
`direct_vacuum_seed` in the central metrics file.

## Tidal tether and orbital slippage resonance

The other approach is to move the carrier higher and let the collector make several atmospheric passes before returning. A lower, radially hanging tip can match the collector's apogee velocity while the carrier and collector complete different integer numbers of revolutions.

These are exact vacuum geometric seeds with a prescribed carrier and negligible catcher/collector back-reaction. They do not yet include the 6 MN·s loss on each pass.

| Mother : collector revolutions | 2:3 | 3:4 | 4:5 |
|---|---:|---:|---:|
| Carrier altitude | 4,354.391 km | 2,814.680 km | 2,090.100 km |
| Collector apogee / lower-tip altitude | 3,539.629 km | 2,335.732 km | 1,754.137 km |
| Radial tether length | 814.762 km | 478.948 km | 335.963 km |
| Carrier period | 184.422 min | 146.195 min | 129.256 min |
| Collector period | 122.948 min | 109.646 min | 103.404 min |
| Free flight to catch | 6.1474 h | 7.3098 h | 8.6170 h |
| Attached hold: one carrier orbit | 184.422 min | 146.195 min | 129.256 min |
| Release-to-release including hold | 9.2211 h | 9.7463 h | 10.7713 h |
| Release speed relative to upper mothership | 462.643 m/s | 343.071 m/s | 272.189 m/s |
| Catch speed relative to lower tip | **0 m/s** | **0 m/s** | **0 m/s** |
| Perigee inertial speed, at 85 km | 8,641.720 m/s | 8,415.398 m/s | 8,290.105 m/s |
| Outward acceleration needed to hold lower tip | 0.85462 m/s² | 0.77849 m/s² | 0.68927 m/s² |

The animation continues beyond the matched vacuum encounter. The collector
latches at the lower tip and follows it for exactly one carrier orbital
period, then releases again. For the 3:4 example this is 7.3098 h in free
flight followed by 146.195 min attached, totaling 9.7463 h. The held collector
moves through a complete circle while retaining zero velocity relative to
the tip; the animation does not continue the free Kepler ellipse during
servicing. Position and velocity match at capture and release. The next
release has the original position and velocity after four carrier orbits.
This prescribed-carrier hold assumes servicing at the tip and no mass change.

The lower-tip acceleration is \(\mu/r_a^2-n_m^2r_a\), the difference between local gravity and the acceleration of the prescribed rotating tip. It is not a capture deceleration. Once released, the vacuum collector has zero non-gravitational acceleration. A finite catcher mass, tether tension, reel profile, atmosphere, servicing loads and propulsion budget still need to be solved together. The table therefore has no finite mothership-to-collector mass ratio or validated motor power.

## Why two collectors still help

The original expectation about eccentricity was sound at first order. Equal tangential losses at opposite orbital longitudes produce opposite eccentricity-vector changes. For a nearly circular orbit,

\[
\Delta\mathbf e\simeq 2\frac{\Delta v_t}{v_c}\hat{\mathbf r}.
\]

The two vectors cancel when the impulses and phasing match. Uniform tangential thrust has zero first-order eccentricity forcing averaged around a circle. One concentrated loss per orbit survives that averaging; two opposing losses can cancel.

A separate point-station calculation demonstrates this: two distributed encounter pulses plus **2.138 kN** of continuous thrust produce a repeating orbit ranging from **299.791 to 300.209 km**. The one-pulse case does not close under the same class of constant-thrust control and accumulates eccentricity. This calculation supports the symmetry argument. It does not include the barbell's tidal torque, cable loads or asymmetric attached mass.

![Continuous thrust with one and two encounter loads](../../results/scoop_dance/fleet/fleet.png)

The current free-CM calculation above now couples those motions, endpoint
gravity and continuous engines. It verifies the opposing-event symmetry for a
periodic signed-force trajectory. A tension-compatible reset is still needed
before that result becomes a realizable cable cycle.

## Reproduction and numerical checks

The central numbers and architecture diagram are regenerated from source and saved trajectories by `scoop_dance.design_report`. The machine-readable collection is [design_report/metrics.json](../../results/scoop_dance/design_report/metrics.json). The current model's inputs, refined coordinates, full trajectory, force audit and fixed-control convergence are under [free_cycle](../../results/scoop_dance/free_cycle/). The historical stages remain under [reel_cycle](../../results/scoop_dance/reel_cycle/) and [tidal_cycle](../../results/scoop_dance/tidal_cycle/).

From the repository root, with NumPy, SciPy, Matplotlib and Pillow installed:

```sh
PYTHONPATH=src python -m scoop_dance reel-cycle --animate
PYTHONPATH=src python -m scoop_dance tidal-cycle --animate
PYTHONPATH=src python -m scoop_dance free-cycle --animate
PYTHONPATH=src python -m scoop_dance.design_report
PYTHONPATH=src python -m scoop_dance.concept_figures
PYTHONPATH=src python -m pytest -q tests
```

The expanded periodic-profile search has its own entry point. It needs `g++`
for an optional, cached RK4 shooting accelerator. Final verification uses the
independent adaptive Python propagator and Cartesian force replay:

```sh
PYTHONPATH=src python -m scoop_dance.profile_run search --out results/scoop_dance/profile_search
PYTHONPATH=src python -m scoop_dance.profile_run search --config configs/scoop_dance/profile_search_checkpoint.json --out results/scoop_dance/profile_search
PYTHONPATH=src python -m scoop_dance.profile_run verify --config path/to/full_strength_candidate.json --out results/scoop_dance/profile_cycle --animate
```

The first two commands are alternative starting points, not instructions to
run both. Search stops with an explicit failure if a continuation stage does
not converge; it does not relabel that stage as a working design. The verifier
rejects reduced-gravity checkpoints. The overview illustrations can be
regenerated independently with `scoop_dance.concept_figures`; their GIFs show
the stated vacuum geometry and retain that qualification in the frame.

The free-CM CLI re-solves the cached orbital seed, then audits the actual full
cycle and writes its acceptance status. It does not silently optimize away
inequality failures. For further local control search, use
`free_cycle.optimize(inputs, coordinates, turns=...)` with a saved 21- or
25-coordinate shaped seed; then use `refine_orbit` and `summarize` for the tight
full-cycle audit. The saved two-turn case is a rejected diagnostic, not an
optimized design. The historical tidal configuration separately caches its
continuation seeds; its 0.05 → 0.2 → 0.5 → 1.0 history remains recorded.

Verification includes the historical zero-tide limit, exact endpoint Newton
equations, conservative mass-coordinate changes, independent Cartesian
propagation, both collectors, unsnapped half-orbit symmetry, spin return, and
energy/angular-momentum accounting. Fixed-control replays tighten integration
tolerances without re-fitting the trajectory. The free model refines local
tension minima; its polynomial spool-acceleration extrema are calculated
analytically. Other reported peaks and altitude ranges are sampled and rounded
accordingly. Small numerical closure errors are not engineering tolerances.

Earlier derivations remain in [the initial study](README.md), [the ideal controller notes](reel_control.md), and [the original handoff](handoff.md). This document is the numerical record; the [brief overview](designs.md) is the final-results entry point.

Writing references requested by the owner: [Slider Straw, a Lunar Sling Concept](https://alanse.medium.com/slider-straw-a-lunar-sling-concept-f7e454117258), [Polar Aerocycler Concept](https://alanse.medium.com/polar-aerocycler-concept-25dd33eb8ab2), and [Polar Aerocycler Teaser](https://alanse.medium.com/polar-aerocycler-teaser-99d9f0e0816a). Their exploratory, quantitative style informed this draft; the calculations here come from this repository, not from those posts.
