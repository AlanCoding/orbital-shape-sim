"""Draw the planned two-core / three-service-unit exchange; no orbit simulation.

MPLCONFIGDIR=/tmp/mplconfig python scripts/draw_direct_v2_exchange.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle


INK = "#183347"
MUTED = "#536c7c"
BLUE = "#2879a2"
COLORS = {"U0": "#007f7c", "U1": "#ad590c", "U2": "#7953a6"}
FILLS = {"U0": "#e1f3ef", "U1": "#fff0d9", "U2": "#efe8f7"}
OUT = Path(__file__).resolve().parents[1] / "docs/assets/direct_v2"


def draw():
    plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none"})
    fig, ax = plt.subplots(figsize=(16, 12))
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
    ax.set(xlim=(0, 16), ylim=(0, 12), aspect="equal")
    ax.axis("off")
    fig.patch.set_facecolor("#fafcfd")

    def text(x, y, value, size=12, color=INK, weight="normal", **kwargs):
        return ax.text(x, y, value, fontsize=size, color=color, weight=weight,
                       va="center", **kwargs)

    def box(x, y, w, h, fill="white", edge="#d5e1e7", lw=1.3, radius=.14):
        ax.add_patch(FancyBboxPatch(
            (x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}",
            facecolor=fill, edgecolor=edge, linewidth=lw,
        ))

    def arrow(start, end, color=MUTED, lw=1.5, style="-|>", zorder=2):
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle=style,
                                    mutation_scale=13, color=color,
                                    linewidth=lw, zorder=zorder))

    def unit(x, y, label, w=2.35, h=.92, compact=False):
        color = COLORS[label]
        box(x, y, w, h, FILLS[label], color, lw=1.6, radius=.12)
        text(x + .13, y + h / 2, label, 14 if compact else 16,
             color, "bold")
        # Tank and battery are always drawn together inside the same frame.
        tx, ty = x + (.65 if compact else .72), y + h / 2
        box(tx, ty - .18, .28, .36, "white", color, radius=.10)
        ax.add_patch(Rectangle((tx + .41, ty - .14), .24, .28,
                               facecolor="white", edgecolor=color, linewidth=1.2))
        ax.add_patch(Rectangle((tx + .48, ty + .14), .09, .035,
                               facecolor=color, edgecolor=color))
        ax.plot([tx + .46, tx + .59], [ty, ty], color=color, lw=1.1)
        ax.plot([tx + .525, tx + .525], [ty - .065, ty + .065], color=color, lw=1.1)
        if not compact:
            text(x + 1.55, ty, "Tanks +\nbatteries", 10, color, linespacing=1.25)

    def core(x, y, name):
        box(x, y, 2.18, .92, "#e9f2f8", BLUE, lw=1.6)
        for dx in (.3, .52, .74):
            ax.add_patch(Circle((x + dx, y + .46), .19,
                                 facecolor="white", edgecolor=BLUE, lw=1.1))
            ax.plot([x + dx, x + dx], [y + .29, y + .63], color=BLUE, lw=1)
        text(x + .98, y + .6, f"Core {name}", 14, BLUE, "bold")
        text(x + .98, y + .29, "Compressors", 10, BLUE)

    text(.6, 11.48, "Two compressor cores. Three service units.", 27, weight="bold")
    text(.6, 10.98, "Swap tanks and batteries together every half orbit; send the compressor core back out.",
         14, MUTED)

    text(.6, 10.34, "ONE SNAPSHOT", 11, BLUE, "bold")
    text(2.03, 10.34, "Immediately after collector A's exchange at epoch 0", 12, MUTED)
    box(.6, 7.24, 6.7, 2.76)
    text(.85, 9.65, "Two collectors assigned to flight", 14, weight="bold")
    core(.92, 8.47, "A")
    ax.plot([3.10, 3.38], [8.93, 8.93], color=INK, lw=3)
    unit(3.38, 8.47, "U0")
    text(6.45, 8.93, "A", 14, BLUE, "bold", ha="center")
    core(.92, 7.38, "B")
    ax.plot([3.10, 3.38], [7.84, 7.84], color=INK, lw=3)
    unit(3.38, 7.38, "U2")
    text(6.45, 7.84, "B", 14, BLUE, "bold", ha="center")

    box(7.58, 7.24, 7.82, 2.76, "#edf3f6")
    text(7.85, 9.65, "Mothership: one unit being restored", 14, weight="bold")
    unit(7.88, 8.39, "U1")
    arrow((10.42, 8.86), (10.94, 8.86), COLORS["U1"])
    text(11.08, 9.08, "Drain tanks + recharge batteries", 12, weight="bold")
    text(11.08, 8.67, "Cool / replenish thermal inventory", 11, MUTED)
    text(7.88, 7.9, "U1 arrived on A. At the next exchange it leaves on B.", 12, COLORS["U1"])
    text(7.88, 7.51, "Panels, radiators and gas-processing plant stay here. No folding.", 10, MUTED)

    text(.6, 6.72, "THE REPEATING EXCHANGE", 11, BLUE, "bold")
    text(.6, 6.32, "Each column shows assignments just after a swap. H = half a mothership orbit.", 12, MUTED)
    xs = [3.28 + i * 1.84 for i in range(7)]
    ys = {"A": 4.85, "B": 3.65, "Station": 2.45}
    for lane, y in ys.items():
        box(.6, y - .45, 14.8, .9, "#edf3f6" if lane == "Station" else "#f0f5f8",
            edge="none")
        text(.83, y + .12, "Mothership" if lane == "Station" else f"Core {lane}", 13,
             INK if lane == "Station" else BLUE, "bold")
        text(.83, y - .17, "Service for H" if lane == "Station" else "Unit carried", 10, MUTED)

    assigned, station = {"A": "U1", "B": "U2"}, "U0"
    states = []
    for n in range(7):
        arriving = "AB"[n % 2]
        assigned[arriving], station = station, assigned[arriving]
        states.append({**assigned, "Station": station})
        x = xs[n]
        text(x, 5.79, "0" if n == 0 else ("H" if n == 1 else f"{n}H"), 15,
             weight="bold", ha="center")
        text(x, 5.44, f"{arriving} swaps", 10, MUTED, ha="center")
    # Follow one physical unit; the full assignment of all three stays visible.
    path = [(x, ys[next(k for k, v in state.items() if v == "U1")])
            for x, state in zip(xs, states)]
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        arrow((x0 + .79, y0), (x1 - .79, y1), COLORS["U1"], lw=2)
    for x, state in zip(xs, states):
        for lane, label in state.items():
            unit(x - .78, ys[lane] - .33, label, w=1.56, h=.66, compact=True)

    text(.78, 1.68, "Follow U1", 12, COLORS["U1"], "bold")
    text(2.06, 1.68, "A returns it → mothership for H → B carries it → mothership for H → A carries it",
         12, MUTED)
    text(.78, 1.13, "One shared frame and swap schedule. Tanks, batteries and thermal inventory stay together.",
         13, weight="bold")
    text(.78, .73, "The complete assignment repeats at 6H. Three working units; no extra spare is included.",
         11, MUTED)
    text(.78, .34, "Planned operating sequence, not a solved orbit. Finite pit stops are budgeted within the cadence; split units only for a demonstrated bottleneck.",
         10, MUTED)

    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("svg", "png"):
        fig.savefig(OUT / f"service_unit_exchange.{ext}", dpi=170,
                    metadata={"Title": "Direct v2: two compressor cores and three service units"})
    svg = OUT / "service_unit_exchange.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


if __name__ == "__main__":
    draw()
