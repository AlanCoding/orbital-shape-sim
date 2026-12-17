# Path to v2: direct catch, module exchange and a fast-return collector

**Selected direction: direct push and catch, initially with two collectors.**
The mothership keeps the power plant, radiators, propulsion and slow processing.
The expensive collection compressors go down, collect a batch, come back, and
go down again. Their next departure should not wait for that batch to finish
processing.

At receiving, detach a **single large service unit** carrying the tanks,
batteries and exchangeable thermal inventory. Attach an already restored unit
to the returning compressor core. Keep tanks and batteries together through
handling, station service and reassignment to the other collector.

**Baseline timing: one exchange every half mothership orbit, with each returned
service unit staying aboard for that half orbit.** Gas removal, battery charging
and thermal recovery run in parallel against the same next-exchange deadline.
Their different physical rates are capacity-sizing inputs, not separate swap
schedules. Split the unit or extend its residence only if a calculated bottleneck
requires it. This keeps the first payoff study a defined, finite problem.

**No folding in this architecture.** All radiator surfaces and solar panels
remain on the mothership in their operating configuration. The collector carries
the energy and heat capacity needed for its disconnected sortie; it has no
deployable arrays, radiator wings or cooler racks. Onboard valves, compressor
rotors and the mothership's exchange mechanisms still operate normally.

This is the planning baseline selected on 15 December 2026, not a new mass
estimate or closed cycle. The [design comparison](designs.md) retains the orbital
results and alternatives. Earlier paused v2 briefs in `atmo-scoops` are historical
context; this direct-design plan supplies the current direction for this work.

## First establish which v1 candidate changes pay for themselves

The starting architecture is [v1.0.3](../../../atmo-scoops/docs/V1_0_3.md).
The two proposals are already recorded in
[v1.0.4-candidate](../../../atmo-scoops/docs/V1_0_4_CANDIDATE.md): particle cooling
and one first-stage jet compressor. Investigate them separately before making
either a dependency of v2.

| Comparison | Change from the common baseline | What must earn its mass |
|---|---|---|
| Reference | Neither change | Reproduce a consistent collection, storage and payoff boundary |
| Particle cooling alone | Inject, recover and regenerate coolant particles; retain mechanical compression | Removed cooler/machinery mass versus particles, injection, separation, cleanup, storage, losses and recovery plant |
| Jet compression alone | Replace the first collection-compressor stage with one ejector stage; retain baseline cooling | Removed rotating machinery versus ejectors, motive-gas tanks, recompression, extra downstream flow and heat rejection |
| Both, after the independent tests | Combine the two proposals | Test their interaction, including particle tolerance and downstream cleanup; do not add the two standalone savings |

“Metal particle cooling” is the proposed function, not a settled material choice.
The current handoff lists refractory candidates including SiC, alumina and MgO.
Material choice, finite heat transfer, chemical exposure and recoverable particle
inventory belong in the first study. Jet-compressor entrainment and pressure
recovery require a component relation; a desired pressure ratio is not evidence
that the stage achieves it.

Use matched collection requirements and accounting boundaries for each comparison.
First isolate the change at common conditions, then allow each surviving design
to resize its affected hardware. Preserve v1.0.3's compressed-gas product metric;
older useful-liquid payoff numbers are a different comparison. Its accepted
architecture does not yet have a new converged coupled payoff. Establish the
baseline before claiming a candidate gain.

## Cut the collector into three equipment groups

The capture starts with an offset pass: deploy a tethered catcher, latch onto
the collector's fitting, and pay out under tension to brake it before retrieval
and the module exchange.

![Deploying a claw from a stowed tether to catch a passing collector, followed by braking payout](../../results/scoop_dance/concepts/tether_catch.gif)

[PNG](../../results/scoop_dance/concepts/tether_catch.png) ·
[SVG](../../results/scoop_dance/concepts/tether_catch.svg) ·
[Mechanism description and tossing illustration](designs.md#the-collector-exchange-separation-pole-and-spooled-tether).
This is an illustrative local sequence, not a solved orbital capture trajectory
or a sized catcher mechanism. The collector remains in motion after latching;
retrieval and docking are later steps.

“Fast return” describes hardware that should fly again promptly. It does not
mean all of that hardware operates throughout the orbit. The collection
compressors still work mainly during the atmospheric pass.

| Group | Equipment assigned here | What happens between collection passes |
|---|---|---|
| **Permanent mothership** | Solar arrays, radiator surfaces, power distribution for station loads, station energy buffers, main propulsion and its feed system | Generate power, reject heat and restore orbital momentum while servicing and processing continue |
| **Permanent mothership** | Catch/braking and launch equipment, powered cable spools, separation pole, berths, manipulators, module racks and service manifolds | Catch and secure the collector, exchange modules, verify connections, and prepare release |
| **Permanent mothership** | Receiver-draining compressors, downstream gas processing and liquefaction, any required species separation, cryogenic storage and delivery equipment | Empty the returned unit by the next half-orbit exchange; track any continuing processing in paid station buffers and store liquid after it is produced |
| **Permanent mothership** | Battery chargers, thermal-module conditioning loops, and particle cooling/recovery/refill equipment if selected | Restore the combined service unit by the next half-orbit exchange |
| **Fast-return collector core** | Inlet, diffuser, flight structure, collection compressor stages and drives, pass-time gas paths, controls, navigation and capture fittings | Fly the next sortie after exchange and checkout; retain only the structure needed for flight and module loads |
| **Fast-return collector core** | Pass-time heat-transfer surfaces, local pumps/ducts, or particle injectors and separators if selected | Keep essential gas-side hardware with the core; cool it at the berth or make its slow thermal inventory exchangeable |
| **Combined service unit: half-orbit station residence** | Low-pressure collection receiver and auxiliary tank modules, including their isolation valves and local support | Arrive full; drain, condition and inspect within the common service window; leave with the same batteries on the other collector |
| **Combined service unit: half-orbit station residence** | Sortie batteries and associated module hardware | Arrive depleted; recharge and cool within the same window as the tanks, then leave with them |
| **Combined service unit: half-orbit station residence** | Thermal cartridges/coolant inventories, or hot particle containers and fresh particle supplies if selected | Include in the service unit; cool, recover/refill and return ready at the common exchange deadline |
| **Combined service unit: half-orbit station residence** | Motive-gas reservoir if jet compression is selected | Include in the service unit if selected; refill and condition within the same half-orbit window |

The first collection stages cannot simply move to the mothership: they have to
accept the inlet flow while the collector is detached. The split between
collection compression and station processing is a design variable. More
compression before storage might reduce receiver volume, but increases flying
machinery, battery draw and heat. Station processing starts from the actual
returned pressure and temperature, not a conveniently assumed inlet state.

A tank module is hardware plus its contents. Count its shell, insulation where
needed, fittings, restraints and handling structure even when empty. Likewise,
moving a cooler to the station deletes collector deployment hardware, but does
not delete the heat absorbed during the pass. Any retained hot compressor or
cooler metal that cannot recover within the pit stop becomes a departure limit.

## One exchange cadence, one service unit

Let \(H=P_m/2\), half the mothership orbital period. Collectors A and B
alternate visits every \(H\); each core repeats every \(2H\), including its
pit stop and launch/catch maneuvers. The service unit returned by A is restored
for B's next visit, and the unit returned by B is restored for A's next visit.
The core leaves promptly with a different, ready unit.

This nominal sequence needs **two compressor cores and three service units**:
two units assigned to the collectors and one on the mothership being restored.
That third unit is working inventory, not a reliability spare. The count follows
from one core-cycle of flight/service plus half an orbit of station residence
for each unit. Extra reserves are a separately labeled sensitivity.

![Two compressor cores and three combined tank-and-battery service units, showing their assignments at each half-orbit exchange and the path of unit U1 between collectors](../assets/direct_v2/service_unit_exchange.png)

[SVG](../assets/direct_v2/service_unit_exchange.svg) ·
[PNG](../assets/direct_v2/service_unit_exchange.png) ·
[Figure source](../../scripts/draw_direct_v2_exchange.py).
The upper panel is one snapshot; the lower panel follows the same three units
through time. Orange arrows trace U1. Tanks and batteries always move together.

| Exchange epoch | Arriving core | Returned service unit | Ready unit fitted for departure |
|---|---|---|---|
| 0 | A | U1 | U0, restored from the preceding B visit |
| H | B | U2 | U1, restored since epoch 0 |
| 2H | A | U0 | U2, restored since epoch H |
| 3H | B | U1 | U0, restored since epoch 2H |

Thus U1 flies on A, spends half an orbit with the mothership, then flies on B.
Its tanks and batteries follow the same route. Each unit returns to service
every \(3H\); the full labeled A/B and U0/U1/U2 assignment repeats after
\(6H\). A service unit can contain multiple vessels and battery packs without
turning them into independent scheduling pools.


## Size the plant to the common deadline

Hold this cadence and grouping fixed for the first comparison. Determine the
usable service window from \(H\) minus the actual disconnect, connect and
checkout occupancy. Size receiver-draining compression, charging and thermal
recovery to finish within that window, including shared power and radiator
loads. Do not add independent tank or battery residence-time variables to the
initial optimization.

| Operation | Baseline completion condition |
|---|---|
| Receiver draining and conditioning | Tank ready to accept the next sortie's batch before the complete unit leaves |
| Battery recharge and cooling | Required sortie energy and allowable temperature restored before that same departure |
| Thermal/particle regeneration | Required cold inventory and recovered/refilled material ready before that same departure |
| Motive-gas replenishment, if selected | Required mass, pressure and temperature restored before that same departure |
| Retained compressor-core checkout/recovery | Complete during the fast pit stop; slow service stays with the exchanged unit |
| Station gas processing and liquefaction | Keep up with successive batches; account for all gas still awaiting liquefaction |

Receiver turnaround need not wait for all its former contents to become liquid
**if** an intermediate station buffer accepts them. Charge that buffer's mass,
volume, pressure history and residence time. The baseline unit still leaves on
time with its own emptied tanks and recharged batteries. Compact cryogenic
storage only helps after finite processing; count cryocoolers, insulation,
boil-off management and transfer losses.

For scale, the saved direct seed has an **88.494-minute carrier period**,
so \(H\) is **44.247 minutes**. Its existing **94.438-minute core cycle** includes
an old five-minute service placeholder and is not the selected modular timetable.
Re-solve it for the two-core, half-orbit exchange cadence with the new masses
and finite pit stops. [Saved direct metrics](../../results/scoop_dance/design_report/metrics.json).

Report compressor utilization as actual compression time divided by elapsed
time for each installed core, plus fleet throughput per installed compressor
mass. This measures whether prompt core reuse earns a whole-system payoff.

## Inventory and payoff model to build

Track the two cores and three complete service units through the repeating
exchange sequence. Each unit has one location and one ready/not-ready state,
with internal gas pressure/temperature, species inventory, battery charge and
thermal states. Readiness requires all its service operations to finish; an
early-finishing battery waits with its tanks until the common swap.

Start the hardware ledger with **two cores, three tank/battery/thermal service
units, and one mothership plant**. Count each unit's dry hardware and contents
once, wherever it is located. Include its shared frame, interfaces and handling
hardware. Do not add separate battery or tank spares to this nominal count.

Station processing must at least keep up with the average returned load, but
average throughput alone does not size the tanks. Integrate the burst arrivals
and pressure-dependent outflow to find peak gas inventory. Include motive-gas
recirculation and any residual-gas recycling in machine throughput while keeping
them separate from **new atmosphere**. Track queues over enough cycles to show
they repeat rather than grow.

The system mass ledger includes the mothership, both collector cores, **every**
flying/processing/ready service unit, gas buffers, cryogenic tanks, exchange hardware,
station propulsion, all power/thermal plant and structural allowances. Report
dry hardware and startup working inventories separately. Moving equipment off
the collector is a flight-mass reduction; only deleting or resizing it reduces
total system mass.

Payoff uses net new delivered product after propulsion consumption, coolant or
motive-gas losses, residuals and processing/transfer losses. Exclude recycled
working fluid from production. Compare at the same product state, composition
and delivery orbit. Report the legacy dry-mass/net-product-rate metric alongside
a startup-inclusive result with processing delay and imported makeup charged;
do not compare v2 liquid delivery directly against v1.0.3 compressed-gas delivery
without accounting for the difference.

## TODO: the path to a v2 candidate

- [ ] **Freeze the comparison baseline.** Record the v1 architecture, numerical
  snapshot, collection history, hardware bill and product/delivery definition.
  Identify the missing coupled v1.0.3 result rather than relabel an older payoff.
- [ ] **Evaluate particle cooling independently.** Close energy, gas/solid
  momentum, separation, contamination, material loss and regeneration. Produce
  a complete added/removed mass budget and payoff comparison with uncertainty.
- [ ] **Evaluate one jet-compressor stage independently.** Include motive supply,
  pressure droop, operating map, downstream load, refill and cooling. Produce
  its own system payoff comparison even if particle cooling fails.
- [ ] **Test the combined option after those comparisons.** Retain neither,
  either or both according to benefit; carry uncertainty into the v2 comparison.
- [ ] **Draw the physical cut around the combined service unit.** Keep tanks,
  batteries and exchangeable thermal inventory together. Locate pressure
  boundaries, gas/coolant connections, electrical connectors, structural latches
  and handling access. Allocate every v1 component to permanent, fast-return,
  exchanged or removed; identify replacements. No folding hardware remains.
- [ ] **Measure or bound the pit-stop tasks.** Secure, depressurize/isolate as
  needed, disconnect, remove, install, reconnect, leak-check, cool retained metal,
  check balance and launch. State which tasks can overlap and which share a robot
  or berth. A five-minute service placeholder is not an achieved turnaround.
- [ ] **Size one batch-processing and regeneration plant to the half-orbit
  deadline.** Start from returned gas and hardware states. Size receiver draining,
  battery charging and thermal/particle recovery for the same service window.
  Include finite flow, power, heat transfer and any intermediate gas storage.
- [ ] **Replay the fixed two-core, three-unit exchange schedule.** Alternate A/B
  every half orbit and restore each whole unit for the other collector. Check
  shared resources, eclipses, product delivery and absence of accumulating backlog.
  Keep the tanks and batteries on the common schedule unless this calculation
  exposes a bottleneck.
- [ ] **Re-solve the direct orbital cycle.** Feed outbound and inbound masses,
  dimensions, CM/inertia and collection impulse from the hardware model into
  the orbital solver. Include finite carrier recoil, tides, continuous reboost,
  real tension/pole forces and the 0.1 g spool limit. Close both collectors'
  position, velocity and timing at their repeated encounters.
- [ ] **Calculate the first total-system payoff with this fixed architecture.**
  Include the sized station plant, two cores, three complete service units,
  processing buffers and exchange hardware. Compare with consistently evaluated
  v1 options before expanding the design space.
- [ ] **Only if a bottleneck appears, evaluate a targeted exception.** Identify
  the operation that misses its deadline, by how much and why. Compare resizing
  its station equipment against an extra whole unit or splitting only the
  affected subsystem. Record the mass/payoff effect and added operational
  complexity; retain common swaps unless the exception is needed.
- [ ] **Accept a v2 candidate only after a repeating system replay.** Require
  conserved species/mass, reconciled energy and impulse, ready service units at every
  departure, bounded queues, feasible mechanical loads, and an explicit net
  delivered-product payoff. Publish sensitivities to process times and missed
  service windows alongside the nominal result.

`atmo-scoops` owns component physics, gas processing, module inventories and
hardware mass estimates. `orbital-shape-sim` owns the direct orbital exchange
and fleet phasing. The handoff must include state-dependent masses and process
deadlines in addition to collection impulse. The schedule and payoff must use
the same version of that handoff.
