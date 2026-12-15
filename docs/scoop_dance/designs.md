# Atmospheric scoops: three orbital concepts

Our goal is to send a collector through the atmosphere, recover it, and repeat.
Most of the machinery stays in a higher orbit. The three concepts differ in how
they give the collector its departure velocity and take it back afterwards.

This is the short results overview. Calculations, assumptions, checks and design
history are in the [numerical study](rotovator_study.md).

![Three orbital concepts, not to scale](../../results/scoop_dance/design_report/architectures.png)

## 1. Direct push and catch

A mechanical pusher gives the collector a velocity difference from a low
circular mothership. The collector returns after one orbit, and a catcher must
remove that difference over a finite distance.

The **vacuum rendezvous geometry** is solved. At a 200 km carrier altitude, an
85 km collector perigee gives a 315 km apogee and an 88.494-minute common period.
The departure/return velocity difference is **136.091 m/s**. A constant 0.1 g
straight-line acceleration estimate requires **138.77 s and 9.44 km of stroke**.

This is not yet a complete mechanical operating cycle. The stroke estimate
ignores orbital curvature during contact, and the quoted orbit includes no
collection drag. [Numerical details](rotovator_study.md#direct-push-and-catch).

## 2. Variable-length rotovator

Split the mothership into two equal masses joined by a cable. Each end releases
and catches a collector. Changing cable length changes the rotation, allowing
the catcher to meet the returning collector with matching velocity. Servicing
takes place at the tip.

The reference masses are **two 2,500-tonne mothership halves and two 500-tonne
collectors**. That is 10:1 for total mothership mass to one collector, or 5:1 for
each half to its collector. Each atmospheric pass removes **6.000 MN·s** of
scalar impulse, equivalent to 12 m/s at this collector mass.

<!-- FREE_CYCLE_RESULTS -->
**No accepted cable cycle yet.** The freely moving finite-mass calculation
includes tidal forces and continuous thrust. It closes the catches and repeats
after a full orbit, but the resulting reset needs the cable to push. The
0.1 g spool limit and a tension-only reset have not both been satisfied by a
closed cycle in the control families searched. This is an unresolved design,
not a demonstration that rotovators cannot work.

The [numerical study](rotovator_study.md#the-freely-moving-model) contains the
force audit, catch/release metrics, CM motion and updated animation. These are
diagnostics of the rejected candidate, not performance claims for a working
collector system.
<!-- END_FREE_CYCLE_RESULTS -->

## 3. Higher resonant carrier

A high circular carrier suspends a lower catcher on a radial tether. The
collector makes several orbits while the carrier makes fewer, then returns to
the lower tip with matching velocity.

The **vacuum period and velocity matches** are solved:

| Carrier : collector revolutions | Carrier altitude | Tether length | Rendezvous repeat time | Release/catch inertial speed |
|---|---:|---:|---:|---:|
| 2:3 | 4,354.391 km | 814.762 km | 6.1474 h | 5,631.573 m/s |
| 3:4 | 2,814.680 km | 478.948 km | 7.3098 h | 6,241.759 m/s |
| 4:5 | 2,090.100 km | 335.963 km | 8.6170 h | 6,588.573 m/s |

All three have an 85 km perigee and zero ideal tip-relative rendezvous speed.
These results use a prescribed carrier with negligible collector back-reaction.
Repeated collection losses, finite catcher mass, mechanical reset and reboost
have not yet been closed. [Numerical details](rotovator_study.md#the-higher-resonant-carriers).

The direct and resonant results are geometric starting points. Their missing
mechanical or propulsion requirements are uncalculated, rather than zero.
