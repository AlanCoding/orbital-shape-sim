# Multi-craft scoop designs: release, collection and rendezvous

Shared design requirements and comparison assumptions:

- **Mothership altitude: at least 200 km throughout the cycle.** For a split
  mothership, this applies to each massive half, not just their center of mass.
- **Mostly circular mothership orbit, with continuous reboost preferred.**
  Allow orbital droop from exchanges, provided thrust restores a repeating
  cycle. A prescribed circular orbit is only a preliminary approximation.
- **Intermittent, detached collection near an 85 km perigee.** This is the
  common collection-altitude target for the examples, not a fixed optimum for
  every future scoop. Report collection speed relative to the atmosphere.
- **Spacecraft masses and collection drag impulse come from the scoop design.**
  These are inputs from `atmo-scoops`; neither collector mass nor the
  mothership-to-collector mass ratio is universally fixed across concepts.
- **Launch/catch acceleration and added spool acceleration are limited to
  0.1 g (0.980665 m/s²).** The rotovator spool limit applies at each end; it
  does not by itself bound the separate centripetal and tidal loads.
- **Tethers can pull, but cannot push.** Slack or free inward motion may be
  allowed if modeled explicitly. Any compression must come from a separate
  structure, such as the direct design's initial separation pole.
- **Capture must match the moving catcher and provide time for servicing.**
  A position-only intercept is insufficient. Where braking is needed, it takes
  a finite stroke with spacecraft clearance and cable travel accounted for.
  A matched tether-tip catch can instead retain the tip's motion for servicing.
- **The complete cycle must repeat under physical forces.** Final verification
  includes tidal gravity, freely moving spacecraft, momentum exchange and the
  changing center of mass at attachment/release, plus propulsion and reset.
  Energy losses and reboost requirements belong in the payoff calculation.
- **Propellant depletion is deferred in the orbital calculations.** Masses are
  held constant between modeled attachment/release events; continuous changes
  from gas collection and processing also need the later mass-flow model.

These are the common design targets. The numerical seeds below meet different
subsets; their stated model limits identify what remains to be closed.

**Selected path to v2: direct push and catch with two collectors and module
exchange.** The [direct v2 plan](direct_v2_plan.md) breaks out permanent
mothership equipment, fast-return compressor cores and longer-residence tank,
battery and thermal hardware. Tanks and batteries travel together in a combined
service unit: half an orbit on the mothership, then onto the other collector.
The initial inventory is two cores and three service units; independent swap
schedules are introduced only if a calculated bottleneck requires them.
All radiators and solar panels stay on the mothership; this direction has no folding.
The comparisons below retain their original numerical assumptions.

The v2 scoop designs split the job between a collector and a mothership.
The collector takes the atmospheric pass. The mothership carries the heavy
power and propulsion equipment and stays on an orbit that is mostly circular.
After collection, the two have to meet again, transfer material, and set up
the next pass. We need that exchange to cost little enough that collecting
the gas is still worthwhile.

This page compares three ways to do that: **direct push and catch**, an
**equal-mass barbell rotovator**, and a **tidal tether with orbital slippage
resonance**. All three release the collector for an intermittent atmospheric
pass and recover it afterward. The rotovator divides the mothership into two
halves and serves two collectors at opposite ends; the direct and slippage
examples below show one collector's exchange with its carrier.

The comparison is about the division of work between spacecraft and how they
rendezvous. Spacecraft masses and collection impulse are inputs from
`atmo-scoops`; the orbital work determines the encounters, acceleration
strokes, tether extents and reset. The numbers below retain their model
limits: a matched encounter alone does not establish a complete operating cycle.
Calculations and design history are in the [numerical study](rotovator_study.md).
An [earlier elliptic-dance design](#earlier-failed-design-the-elliptic-dance),
where both craft followed eccentric orbits, is preserved below for comparison.
[Related multi-craft designs](#existing-writings-on-multi-craft-scoops) are
collected at the end, including continuously tethered scoops.

![Three multi-craft scoop rendezvous arrangements, not to scale](../../results/scoop_dance/design_report/architectures.png)

## Collection speed: the compressor input

The intake sees the collector's speed **relative to the local atmosphere**.
That is different from both inertial orbital speed and catch/release speed.
Here are the speeds at the common **85 km collection perigee**:

| Concept | Atmosphere-relative speed at collection |
|---|---:|
| Direct push and catch | **7.456 km/s** |
| Rotovator, ideal stage | **7.557 km/s** |
| Tidal tether, 2:3 slippage | **8.170 km/s** |
| Tidal tether, 3:4 slippage — animated example | **7.944 km/s** |
| Tidal tether, 4:5 slippage | **7.819 km/s** |

These assume an equatorial prograde flight through wind-free, corotating air.
The direct and ideal-rotovator collector flights include collection drag;
the slippage values are vacuum predictions. The rotovator's complete tidal
operating cycle remains unresolved. These are freestream speeds, before any
inlet shock or compressor processing.
[Definitions and time profiles](rotovator_study.md#collection-speed-and-the-compressor-handoff).

## Catch and release speeds and tether length

For the rotovator, both speeds are relative to the local tether tip: the
collector leaves with its tip's velocity and meets the returning tip at the
same velocity. Direct push/catch gives speeds relative to the mothership CM,
at the end of launch and the start of braking. The tidal tether gives release
speed relative to the upper mothership and catch speed relative to the lower tip.

| Concept | Relative release speed | Catch speed | Representative tether extent |
|---|---:|---:|---:|
| Direct push and catch | **162.033 m/s** | **138.366 m/s** | **13.386 km** |
| Rotovator, ideal stage | **0 m/s** | **0 m/s** | **364.910 km** |
| Tidal tether, 2:3 slippage | **462.643 m/s** | **0 m/s** | **814.762 km** |
| Tidal tether, 3:4 slippage | **343.071 m/s** | **0 m/s** | **478.948 km** |
| Tidal tether, 4:5 slippage | **272.189 m/s** | **0 m/s** | **335.963 km** |

For direct push/catch, the representative extent follows from the **0.1 g**
acceleration limit: $L = v^2/(2a)$, with $a = 0.980665\ \mathrm{m/s^2}$.
Release needs **13.386 km** and catch needs **9.761 km**, so the table takes
the longer run, **13.386 km**. This is the constant-acceleration sizing
estimate; the existing animation uses a longer guided stroke.
For the rotovator, the representative extent is the maximum full end-to-end
barbell span; for slippage, it is the upper-to-lower support tether.
Spool travel and additional exchange hardware are detailed below.

The nonzero tidal-tether release speed is the difference from the **upper
mothership**, not a velocity kick at release. The collector leaves the lower
tip with the tip's velocity and returns with **zero catch-speed mismatch**.
The rotovator also matches its moving tip. For direct push/catch, the moving
guide matches the collector at latch, then brakes it to zero relative speed
at the dock; 138.366 m/s is not an impact speed.

## Tether lengths and spooling

There are two different lengths to budget: the long support/barbell tether,
and the cable travel used to accelerate or catch a collector. A powered spool
is part of that acceleration mechanism. A long support tether alone does not
specify the exchange cable, its travel, or its motor/generator.

| Concept | Main deployed tether or barbell span | Acceleration/capture travel | Accelerating cable and spool requirement |
|---|---|---|---|
| Direct push and catch | **13.386 km** representative accelerating cable at 0.1 g; no permanent support tether | At constant 0.1 g: **13.386 km launch; 9.761 km capture**. Existing animated guide strokes: **16.180 km launch; 11.843 km capture**. | Accelerating/capture cable and powered spool. The representative length uses the longer constant-acceleration stroke; pole length and detailed cable routing remain to be designed. |
| Rotovator, ideal stage | **205.359–364.910 km**, full end-to-end barbell span | **159.551 km** total span adjustment; **79.775 km per end** if reeled equally | The main barbell cable and powered spools perform acceleration and reset. No separate collector acceleration cable is modeled; servicing is at the tip. |
| Tidal tether, 2:3 slippage | **814.762 km**, upper mothership to lower tip | Catch braking **0** in the matched seed; release/reset stroke **not yet sized** | For the proposed cable-based correction of real collection losses, allow a tip accelerating cable and powered spool for release/reset, separately from the support tether. The matched catch needs no braking stroke. |
| Tidal tether, 3:4 slippage | **478.948 km**, upper mothership to lower tip | Catch braking **0** in the matched seed; release/reset stroke **not yet sized** | Same separate tip cable/spool allowance; the vacuum match does not size it. |
| Tidal tether, 4:5 slippage | **335.963 km**, upper mothership to lower tip | Catch braking **0** in the matched seed; release/reset stroke **not yet sized** | Same separate tip cable/spool allowance; the vacuum match does not size it. |

The rotovator's full span is **350.000 km at release** and **364.424 km at
catch**; the slightly larger 364.910 km maximum occurs during the motion.
These are end-to-end lengths, not lengths of each arm. The equal-reeling
79.775 km figure is each spool's share of the same span change, not another
cable to add on top.

For direct push/catch, the guide strokes establish a distance scale; they do
**not** demonstrate that a single cable can trace those paths or that the pole
must extend 16 km. For slippage, the matched catch needs zero braking. Collection drag must be
included when re-solving that match and the rest of the cycle. The additional
cable/spool is an allowance for release/reset and energy restoration, whose
stroke remains unsolved; it is not a claim that the catch needs braking. None of these deployed lengths includes drum reserve,
terminations, structural margins or a completed spool design.
[Numerical definitions and hardware limits](rotovator_study.md#catchrelease-and-cable-length-comparisons).

## The collector exchange: separation pole and spooled tether

A possible mechanical stroke starts with a telescoping pole to establish
separation, then hands the collector to a spooled tether. The force changes
direction at that handoff. During payout, tension brakes outward motion;
during reel-in, it accelerates inward motion.

![A compressive pole establishes separation, then a tether pays out under tension and reels inward](../../results/scoop_dance/concepts/pole_tether_stroke.gif)

This is a generic mechanism sketch, without a size or acceleration claim.
[Still image](../../results/scoop_dance/concepts/pole_tether_stroke.png) ·
[SVG](../../results/scoop_dance/concepts/pole_tether_stroke.svg).

For the catch, the spacecraft pass with clearance. The mothership initially
keeps its tether stowed, then deploys an open catcher toward the returning
collector's capture fitting. The catcher matches the fitting's motion and
closes around it. The spool then pays out under tension: the collector keeps
moving away while the inward pull brakes and bends its trajectory.

![An offset pass with a stowed tether, catcher deployment, claw capture and braking payout](../../results/scoop_dance/concepts/tether_catch.gif)

[Catch still image](../../results/scoop_dance/concepts/tether_catch.png) ·
[Catch SVG](../../results/scoop_dance/concepts/tether_catch.svg).
This local mechanism sketch follows the mothership, with illustrative sizes
and timing. It assumes guided catcher deployment and a matched latch, then
shows tension-only payout; it does not size catcher guidance or certify the
orbital cycle or 0.1 g hardware. Capture does not instantly stop the collector.
Retrieval, docking and servicing follow later.

## 1. Direct push and catch

The mothership accelerates a separate collector over a finite launch stroke.
The collector flies its atmospheric pass untethered and comes back to a moving
catcher on the mothership. The catcher brakes it over another finite stroke.
Then it stays **latched at the dock for five minutes** for transfer, before
the next launch begins.

![Direct exchange with atmospheric flight, capture stroke, docked transfer and relaunch](../../results/scoop_dance/concepts/direct.gif)

The big panel makes the slip visible. The collector gets as much as **456 km
ahead** of the mothership, climbs to a **313.83 km apogee**, and comes back down
to the catcher at **211.58 km**. The mothership stays at 200 km. Capture therefore
starts above the mothership, after the collector has gone through apogee.
The close-up shows the actual stroke and the time spent docked. Exchange phases
are slowed for visibility; the displayed clock gives physical time.
[Still image](../../results/scoop_dance/concepts/direct.png) ·
[SVG](../../results/scoop_dance/concepts/direct.svg).

This example includes **6.000 MN·s of collection drag on a 500-tonne collector**.
Catch and release have different velocities and occur at different positions:

| Quantity | Release: end of launch stroke | Catch: start of capture stroke |
|---|---:|---:|
| Collector altitude | 184.520 km | 211.577 km |
| Speed relative to mothership CM | **162.033 m/s** | **138.366 m/s** |
| Stroke length | 16.180 km | 11.843 km |
| Stroke duration | 201.12 s | 172.07 s |

At the dock, relative speed is zero. The flight takes **83.218 min**, and the
complete release-to-release sequence takes **94.438 min**, including transfer.
The next release is **24.178° farther around Earth** than one carrier orbit
would put it. The sequence repeats in the carrier frame at a new longitude.

The **drag-loaded flight and guided exchange are matched**. Peak required
collector contact acceleration is 0.822 m/s², including differential gravity.
The carrier is still prescribed circular, and the guide supplies a transverse
force as well as the force along its stroke. A freely reacting mothership and
a pole/tether mechanism that realizes those forces remain unsolved.
[Numerical details](rotovator_study.md#direct-push-and-catch).

## 2. Variable-length rotovator

Split the mothership into two equal masses joined by a cable. Each end releases
and catches a separate collector, which flies untethered during collection.
The barbell cable connects the mothership halves throughout. Changing its
length changes the rotation, allowing the catcher to meet the returning
collector with matching velocity. Servicing takes place at the tip.

![The ideal rotovator cycle: release, atmospheric pass, catch and reset](../../results/scoop_dance/reel_cycle/cycle.gif)

This is the **ideal geometry**, preserved as the starting point for the full
force calculation. The cable contracts to turn faster, then extends to meet
the collector. The animation closes that ideal cycle; it does not establish
that the freely moving, tidal version works.
[Still image](../../results/scoop_dance/reel_cycle/cycle.png) ·
[SVG](../../results/scoop_dance/reel_cycle/cycle.svg).

The reference masses are **two 2,500-tonne mothership halves and two 500-tonne
collectors**. That is 10:1 for total mothership mass to one collector, or 5:1 for
each half to its collector. Each atmospheric pass removes **6.000 MN·s** of
scalar impulse, equivalent to 12 m/s at this collector mass.

<!-- FREE_CYCLE_RESULTS -->
**The ideal rendezvous cycle closes; the full cable cycle remains unresolved.**
No accepted solution yet combines freely moving finite masses, tidal forces,
continuous thrust, the 0.1 g spool limit and a tension-only reset.
The [numerical study](rotovator_study.md#the-freely-moving-model) contains the
force audit, CM motion and rejected candidates. The animation and reference
metrics here describe the preserved ideal solution.
<!-- END_FREE_CYCLE_RESULTS -->

## 3. Tidal tether, orbital slippage resonance

A tidal tether hangs a catcher below the mothership. Release from the lower
tip, and the collector falls onto an ellipse with a shorter orbital period.
It gains a little on the mothership each turn. Choose the periods correctly,
and that slippage eventually brings it back to the tip with matching velocity.
The collector is detached during its atmospheric passes; the tether carries
the lower catcher. A continuously attached scoop would instead keep its
collector down in the atmosphere and transmit collection drag through the
tether. That is a related multi-craft arrangement, discussed in the references
below, with a different operating cycle.

![Orbital slippage: matched capture, one full orbit held at the tether tip, and release](../../results/scoop_dance/concepts/slippage.gif)

During free flight the mothership goes around **three times** while the
collector goes around **four**. The collector then meets the lower tip at
**0 m/s relative catch speed** and latches onto it. It stays attached for
**one full mothership orbit — 146.195 minutes** — before release again.

The green arc shows that complete attached orbit. On approach the right panel
zooms in on the catcher, then shows the collector held at the lower tip with an
attached-orbit counter. The free-flight leg takes **7.3098 h**; including the
held orbit, release-to-release time is **9.7463 h**. This remains a vacuum,
prescribed-carrier example; collection losses and finite-mass recoil are not
included.
[Still image](../../results/scoop_dance/concepts/slippage.png) ·
[SVG](../../results/scoop_dance/concepts/slippage.svg).

The **vacuum period and velocity matches** are solved. The table includes
one full carrier orbit held at the tip for each example:

| Carrier : collector free-flight revolutions | Carrier altitude | Tether length | Free flight to catch | Attached hold | Release-to-release time |
|---|---:|---:|---:|---:|---:|
| 2:3 | 4,354.391 km | 814.762 km | 6.1474 h | 184.422 min | 9.2211 h |
| 3:4 | 2,814.680 km | 478.948 km | 7.3098 h | 146.195 min | 9.7463 h |
| 4:5 | 2,090.100 km | 335.963 km | 8.6170 h | 129.256 min | 10.7713 h |

All three have an 85 km perigee and zero ideal tip-relative rendezvous speed.
These results use a prescribed carrier with negligible collector back-reaction.
Repeated collection losses, finite catcher mass, mechanical reset and reboost
have not yet been closed. [Numerical details](rotovator_study.md#tidal-tether-and-orbital-slippage-resonance).

## Earlier failed design: the elliptic dance

Before keeping the mothership mostly circular, we tried having **both the
mothership and collector follow an elliptical orbital cycle**. They would
come together during coast to exchange product tanks, batteries and thermal
modules. A pusher would start separation, then a spooled tether would prepare
their relative motion. Release the tether before collection, let the collector
take the deeper atmospheric pass, and intercept it again on the way out.
The mothership would follow its own higher-perigee ellipse throughout.

![Archived elliptic dance: both craft follow eccentric paths, with tether preparation, release, atmospheric collection and a later close encounter](../assets/elliptic_dance/paired_prepared_orbit.png)

[SVG](../assets/elliptic_dance/paired_prepared_orbit.svg) ·
[Figure provenance](../assets/elliptic_dance/README.md).

This recovered example uses **two 1,000-tonne craft** and an initial CM apogee
of **10,000 km**. The collector releases **29.4 minutes before perigee** at
**251 km separation**, with **115 m/s total relative speed**. It passes at
**83.906 km altitude**, while the mothership's perigee is **220 km**. They
approach again **101 minutes after collection**, near 9,974 km altitude,
but still miss by **1 km at 92 m/s**. That last point is an engagement target,
not a completed catch.

**Why this version was set aside:** it needed a **2 km pusher stroke** loading
each craft at **0.129 g**, already above our current 0.1 g target. The tether
grew to **262 km**, while the powered inward stroke used only about **11 km**.
The separate capture-payout calculation stopped outward line motion with the
craft still **22.8 km apart**; retrieval and docking remained to be solved.
There was no mothership thrust during the calculated arc, and no closed reset
for the next sortie. We had a calculated departure and return encounter,
not the service-to-service dance we needed.

The original [elliptic-dance write-up](../../../atmo-scoops/docs/publication/V2_TETHER_CONCEPTS.md#elliptic-dance-exchange-separate-pull-collect-retrieve)
and [numerical investigation](../../../atmo-scoops/investigations/v2_reel_capture/README.md#finite-pusher-payout-and-reel-preparation)
retain the calculations in the adjacent repo. This failed candidate does not
establish that every paired elliptical cycle is impossible; it records the
specific preparation and recovery problems that remained in this one.

## Existing writings on multi-craft scoops

These references separate the atmospheric collector from another orbital
body, either with a tether or through collection and delivery flights.
They include continuous collection, intermittent attached collection, and
free-flying delivery to a depot. The comparisons to our three designs are
our assessment; a shared arrangement does not imply the same solved cycle.

- **[ToughSF, 2017](https://toughsf.blogspot.com/2017/09/low-earth-orbit-atmospheric-scoops.html):** a continuous tethered “trawler,” with the scoop below the main spacecraft. [Assessment](#toughsf-a-continuously-tethered-trawler).
- **[Hein, Tziolas and Crowl, 2010](https://www.researchgate.net/publication/289429133_Project_Icarus_Architecture_development_for_atmospheric_helium_3_mining_of_the_outer_solar_system_gas_planets_for_space_exploration_and_power_generation):** Project Icarus considers both hanging and rotating tethered collectors for gas-planet mining. [Assessment](#project-icarus-hanging-and-rotating-collectors).
- **[PHARO, NIA project report, 2009](https://www.nianet.org/wp-content/uploads/2022/02/2009-NIA-annual-report.pdf#page=5):** a free-flying atmospheric collector raises its orbit to deliver gas to a separate depot. [Assessment](#pharo-a-collector-that-returns-to-a-depot).
- **[Pasca and Lorenzini, 1996](https://www.research.unipd.it/handle/11577/152304):** a tethered Mars dust collector on an elliptical orbit, with active tether control. [Assessment](#pasca-and-lorenzini-intermittent-collection-while-attached).

### ToughSF: a continuously tethered trawler

![Original atmospheric-trawler schematic with a higher mothership and a trailing lower collector, reeled up for tank transfer](../assets/trawler/atmospheric_trawler.png)

[SVG](../assets/trawler/atmospheric_trawler.svg) ·
[PNG](../assets/trawler/atmospheric_trawler.png).
This original illustration shows the **tank-retrieval variant** described in
the [“Trolling for Air” passage of *Space Transport and Engineering Methods*](https://en.wikibooks.org/wiki/Space_Transport_and_Engineering_Methods/Resource_Extraction#Scoop_Mining):
keep the main power and propulsion above, lower the scoop, pumps and tank,
then reel the collector up to unload or swap the tank. The collector trails
under drag; the illustrated angle and dimensions are schematic.
Matter Beam identifies this chapter as a resource in the ToughSF comments.
ToughSF's gas-transfer arrangement differs from the retrieved-tank version.

Matter Beam's *Low Earth Orbit Atmospheric Scoops* describes a lower scoop
funnel connected to a higher main spacecraft by tethers and gas-transfer
plumbing. The main body can spread its solar arrays outside the dense flow;
the funnel can be winched up to stop collection. The article identifies
pumping and added complexity as costs. This is the continuous attached
scoop/mothership arrangement: collection drag must be balanced while it
operates. [Source: “Trawler design” and “Diver design,” 11 September 2017](https://toughsf.blogspot.com/2017/09/low-earth-orbit-atmospheric-scoops.html).

**What it leaves open:** the trawler discussion does not size the tether or
solve its coupled orbital motion, pumping system, or tension control. The
article's separate elliptical “diver” proposal does not supply a mothership
recapture sequence.

**Where it fits here:** closest to the tidal-tether hardware arrangement,
but collection occurs while attached. Our concept (3) uses the tether as a
release and rendezvous structure, then lets the collector make independent
passes. This distinction changes both the drag load history and the need
for a catch.

### Project Icarus: hanging and rotating collectors

Hein, Tziolas and Crowl's *Architecture Development for Atmospheric Helium 3
Mining of the Outer Solar System Gas Planets for Space Exploration and Power
Generation* explicitly considers a spacecraft with a hanging scoop/processing
unit, reeled back in after collection. It also considers a rotating tether
whose attached scoop dips into the atmosphere at reduced relative speed.
The authors discard the hanging option on drag/propellant grounds and the
rotating option on collection-rate and dynamic-stress grounds within their
gas-planet mining study. [Source: IAC-10-D4.2.6, p. 6, “Alternative atmospheric segment concepts”](https://www.researchgate.net/publication/289429133_Project_Icarus_Architecture_development_for_atmospheric_helium_3_mining_of_the_outer_solar_system_gas_planets_for_space_exploration_and_power_generation).

**What it leaves open:** these are preliminary architecture assessments,
without a solved detachable-collector rendezvous or a variable-length,
0.1 g reset cycle. Their rejection does not establish that our Earth-orbit
cases fail under different masses, collection targets and propulsion inputs.

**Where it fits here:** the hanging option is a continuous attached relative
of (3). The rotating option is especially relevant to (2), but keeps the
scoop on the tether during collection. Our barbell releases separate
collectors and must subsequently recover them.

### PHARO: a collector that returns to a depot

The National Institute of Aerospace's 2009 project report describes PHARO
collecting on a low circular orbit, separating and liquefying the gas, and
using part of it for propulsion powered by beamed energy. Once full, the
collector raises its orbit and offloads to a separate propellant depot.
That makes it a multi-craft collection-and-delivery architecture even
without a connecting tether. [Source: NIA annual report, printed p. 3](https://www.nianet.org/wp-content/uploads/2022/02/2009-NIA-annual-report.pdf#page=5).

**What it leaves open:** this project summary provides a mission sequence,
not detailed docking trajectories, catch speeds or a mechanical exchange
stroke. The associated 2010 paper is
[Jones et al., *PHARO—Propellant Harvesting of Atmospheric Resources in Orbit*](https://doi.org/10.1109/AERO.2010.5447034);
the operating description here is based on the accessible NIA report.

**Where it fits here:** closest to (1) in separating collection from orbital
storage and meeting again for transfer. PHARO's collector propels itself
between collection and delivery orbits; our direct concept assigns the
launch/catch exchange to the mothership. Its collection phase is sustained
low-altitude flight rather than our brief perigee passes.

### Pasca and Lorenzini: intermittent collection while attached

*Optimization of a Low-Altitude Tethered Probe for Martian Atmospheric Dust
Collection* studies a collector attached to an orbiting carrier. The authors
report that an elliptical orbit reduces propellant consumption relative to
their earlier circular case. They optimize tether diameter and orbital
parameters subject to libration and tensile-safety constraints, including
active feedback control of tether motion.
[Source: authors' institutional abstract, 1996](https://www.research.unipd.it/handle/11577/152304).

**What it leaves open:** the accessible abstract concerns dust sampling,
not bulk gas production. It does not establish gas compression/storage
performance, a detached rendezvous, or our 0.1 g operating constraint;
the full paper was not available in the linked repository.

**Where it fits here:** this supplies an important fourth comparison:
collection can be intermittent while the collector remains attached.
It shares the carrier/collector tether with (3) and the atmospheric-pass
timing problem with all three concepts, but avoids free-flight recapture.
Its treatment of libration and tensile limits is directly relevant to the
coupled dynamics that our ideal rotovator geometry still needs to satisfy.
