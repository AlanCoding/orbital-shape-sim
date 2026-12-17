# Hypothetical collector–mothership umbilical

![Scaled fluid bores and solid cores](umbilical.png)

[SVG](umbilical.svg) · [PNG](umbilical.png) · [Inputs and calculations](umbilical_sizing.json)

This is the requested generic **nonboiling liquid** coolant illustration.
Supply and return each carry 15 kg of coolant per kilogram of new product.
Density is assumed constant at 1,000 kg/m³ in both coolant directions; flow speed
is 1 m/s. Product is compressed gas at an assumed density of 10 kg/m³ and speed
of 20 m/s. No particular coolant, temperatures or pressure are selected.
These are sizing assumptions, not values from the earlier LN₂-mixing case.

For 1 kg/s of new product, coolant supply and return are each 15 kg/s.
Using A = mass flow / (density × velocity), each coolant bore is 0.015 m²
(138.20 mm diameter); the product bore is 0.005 m² (79.79 mm diameter).
The cross-sectional area ratio is **3:3:1**, despite the mass-flow ratio of
15:15:1. Density and velocity explain the difference. Both coolant legs
together use six times the product flow area. Increasing all fluid throughputs
by a factor k, with densities and speeds unchanged, multiplies diameters by √k.

The illustration uses one geometric scale for fluid bores, electrical conductor
cores, structural core and the assumed 3 mm data-cable envelope. The spaces
between them are for legibility, not an optimized bundle packing. Pipe walls,
thermal insulation, electrical insulation/shields, spacers, protective jackets
and abrasion/debris protection require additional area and are not sized here.
Endpoint hardware also needs manifolds, isolation/check/relief valves,
instrumentation, strain relief and disconnects; those are not continuous cores.

Power uses a hypothetical 1 MW, 20 kV two-wire DC circuit over 100 km one way,
with 5% of transmitted power allowed as resistive loss. At 50 A and copper
resistivity 1.72e-8 Ω m, each conductor requires 172 mm² (14.80 mm diameter):
A = 2 ρ L I² / (0.05 P). The two conductors supply the electrical outgoing and
return paths; the structural tether is not used as the electrical return.
This resistance calculation does not qualify cable temperature, high-voltage
insulation, connectors or heat rejection. Copper resistivity reference:
[NASA power-conductor table](https://ntrs.nasa.gov/api/citations/19840009618/downloads/19840009618.pdf#page=103).

The structural core uses an **assumed** design tension of 100 kN and an
**assumed** allowable working stress of 500 MPa: A = F/σ = 200 mm², giving
15.96 mm equivalent solid diameter. It is not a braided-rope outside diameter
or a complete tether sizing: self-weight/gravity-gradient loads, distributed
drag, fluid inventory, transients and terminal loads have not been calculated.

The two coolant directions contain separate circulating inventory. At these
speeds and throughputs, a 100 km run would contain 1,500 tonnes of coolant in
each leg, plus 5 tonnes of product gas. That large inventory is a consequence
of the selected slow coolant speed; faster flow trades area/inventory against
pressure loss and pumping. No longitudinal pressure-loss solution is implied.

The 15:1 ratio alone does not close a heat balance. Actual coolant heat capacity,
allowable temperature rise, pressure, heat exchangers, heat leaks and radiator
performance must establish how much heat the assumed liquid loop can transport.

Regenerate with:

```sh
MPLCONFIGDIR=/tmp/scoop-mpl /home/arominge/repos/atmo-scoops/.venv/bin/python scripts/draw_umbilical.py
```
