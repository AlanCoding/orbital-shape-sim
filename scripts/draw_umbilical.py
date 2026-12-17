"""Scaled hypothetical umbilical bores and solid cores; no selected coolant."""

import json
from math import pi, sqrt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch

OUT = Path(__file__).resolve().parents[1] / "docs/assets/trawler"
INK, MUTED = "#183347", "#60788a"
BLUE, RED, GREEN, GOLD, PURPLE = "#277da8", "#a83555", "#267c59", "#cf8a24", "#7953a6"


def sizing():
    # User-selected generic nonboiling coolant, with constant density in both legs.
    flows = {
        "coolant_supply": {"mass_flow_kg_s": 15., "density_kg_m3": 1000., "velocity_m_s": 1.},
        "coolant_return": {"mass_flow_kg_s": 15., "density_kg_m3": 1000., "velocity_m_s": 1.},
        "product_gas": {"mass_flow_kg_s": 1., "density_kg_m3": 10., "velocity_m_s": 20.},
    }
    for row in flows.values():
        row["area_m2"] = row["mass_flow_kg_s"] / row["density_kg_m3"] / row["velocity_m_s"]
        row["diameter_mm"] = 1000 * sqrt(4 * row["area_m2"] / pi)
    # Two-wire DC circuit, explicit 100 km one-way run and 5% resistive loss.
    power = {"power_W": 1e6, "voltage_V": 20000., "length_m": 100000.,
             "loss_fraction": .05, "copper_resistivity_ohm_m": 1.72e-8}
    power["current_A"] = power["power_W"] / power["voltage_V"]
    power["area_each_m2"] = (2 * power["copper_resistivity_ohm_m"] * power["length_m"]
                             * power["current_A"]**2 / (power["loss_fraction"] * power["power_W"]))
    power["diameter_each_mm"] = 1000 * sqrt(4 * power["area_each_m2"] / pi)
    tether = {"assumed_design_tension_N": 100000., "assumed_working_stress_Pa": 5e8}
    tether["area_m2"] = tether["assumed_design_tension_N"] / tether["assumed_working_stress_Pa"]
    tether["diameter_mm"] = 1000 * sqrt(4 * tether["area_m2"] / pi)
    return {"flows": flows, "power": power, "tether": tether,
            "data_cable_assumed_diameter_mm": 3.,
            "coolant_area_per_leg_over_product": flows["coolant_supply"]["area_m2"] / flows["product_gas"]["area_m2"]}


def draw():
    r = sizing()
    plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none"})
    fig, ax = plt.subplots(figsize=(16, 10))
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
    fig.patch.set_facecolor("#fbfcfe")
    ax.set(xlim=(0, 16), ylim=(0, 10), aspect="equal")
    ax.axis("off")

    def text(x, y, value, size=13, color=INK, weight="normal", **kw):
        ax.text(x, y, value, fontsize=size, color=color, weight=weight, va="center", **kw)

    # One common scale for all fluid bores, conductor cores, tether, and data cable.
    scale = .024

    def circle(x, y, diameter_mm, color, fill):
        ax.add_patch(Circle((x, y), diameter_mm * scale / 2,
                            facecolor=fill, edgecolor=color, lw=1.8))

    text(.65, 9.43, "Collector–mothership umbilical", 28, weight="bold")
    text(.7, 8.87, "Cross-section · bores and cores to scale", 14, MUTED)

    for key, x, color, fill, title, direction in (
        ("coolant_supply", 2.8, BLUE, "#dfedf6", "Coolant supply", "Mothership → collector"),
        ("coolant_return", 7.15, RED, "#f5e3e9", "Coolant return", "Collector → mothership"),
    ):
        diameter = r["flows"][key]["diameter_mm"]
        circle(x, 6.1, diameter, color, fill)
        text(x, 8.15, title, 18, color, "bold", ha="center")
        text(x, 6.56, "15 kg/s", 19, color, "bold", ha="center")
        text(x, 6.06, f"Ø {diameter:.0f} mm", 16, color, ha="center")
        text(x, 5.43, direction, 11, color, ha="center")
    text(4.98, 4.06, "Same nonboiling liquid · same flow area", 13, MUTED, ha="center")

    diameter = r["flows"]["product_gas"]["diameter_mm"]
    circle(4.98, 2.62, diameter, GREEN, "#e1efe6")
    text(4.98, 2.91, "1 kg/s", 15, GREEN, "bold", ha="center")
    text(4.98, 2.42, f"Ø {diameter:.0f} mm", 13, GREEN, ha="center")
    text(4.98, 1.32, "Product gas", 15, GREEN, "bold", ha="center")
    text(4.98, .97, "Collector → mothership", 10, GREEN, ha="center")

    pd = r["power"]["diameter_each_mm"]
    for x, symbol in ((1.85, "+"), (2.38, "−")):
        circle(x, 2.65, pd, GOLD, "#f6d39a")
        text(x, 2.65, symbol, 10, INK, ha="center")
    text(2.1, 3.35, "Power pair", 14, GOLD, "bold", ha="center")
    text(2.1, 1.98, f"2 × Ø {pd:.1f} mm", 11, GOLD, ha="center")
    text(2.1, 1.62, "Copper cores", 10, MUTED, ha="center")

    td = r["tether"]["diameter_mm"]
    circle(7.25, 2.65, td, INK, "#a8bac4")
    text(7.25, 3.35, "Structural tether", 13, INK, "bold", ha="center")
    text(7.25, 1.98, f"Ø {td:.1f} mm", 11, INK, ha="center")
    circle(9.0, 2.65, r["data_cable_assumed_diameter_mm"], PURPLE, "#d7c8e9")
    text(9.0, 3.35, "Data", 13, PURPLE, "bold", ha="center")
    ax.plot([9.0, 9.0], [3.08, 2.75], color=PURPLE, lw=1)
    text(9.0, 1.98, "Ø 3 mm", 11, PURPLE, ha="center")

    ax.add_patch(FancyBboxPatch((10.25, 1.18), 5.1, 7.72,
                                boxstyle="round,pad=0,rounding_size=.12",
                                facecolor="#edf3f6", edgecolor="none"))
    text(10.55, 8.45, "Illustrative sizing basis", 17, weight="bold")
    text(10.55, 7.81, "Coolant — each direction", 13, BLUE, "bold")
    text(10.55, 7.38, "15 kg/s · 1,000 kg/m³ · 1 m/s", 12)
    text(10.55, 6.79, "Compressed product gas", 13, GREEN, "bold")
    text(10.55, 6.36, "1 kg/s · 10 kg/m³ · 20 m/s", 12)
    text(10.55, 5.73, "Flow area: 3 : 3 : 1", 18, weight="bold")
    text(10.55, 5.30, "Supply : return : product", 12, MUTED)
    text(10.55, 4.68, "Power", 13, GOLD, "bold")
    text(10.55, 4.26, "1 MW · 20 kV DC · 100 km run", 12)
    text(10.55, 3.88, "Two conductors · 5% resistive loss", 11, MUTED)
    text(10.55, 3.27, "Structural core", 13, weight="bold")
    text(10.55, 2.85, "100 kN load · 500 MPa working stress", 11)
    text(10.55, 2.24, "Additional layers", 13, weight="bold")
    text(10.55, 1.76, "Pipe walls, insulation, shielding,\nspacers and protective sleeve", 11, MUTED,
         linespacing=1.45)
    text(.7, .40, "A = mass flow / (density × speed)     ·     Pipe walls and insulation not sized; spacing illustrative",
         11, MUTED)

    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("svg", "png"):
        p = OUT / f"umbilical.{ext}"
        fig.savefig(p, dpi=180, metadata={"Title": "Hypothetical collector–mothership umbilical"})
        if ext == "svg":
            p.write_text("\n".join(line.rstrip() for line in p.read_text().splitlines()) + "\n")
    (OUT / "umbilical_sizing.json").write_text(json.dumps(r, indent=2) + "\n")
    plt.close(fig)


if __name__ == "__main__":
    draw()
