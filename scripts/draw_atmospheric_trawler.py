"""Original atmospheric-trawler schematic; all geometry authored here.

Run with a Python environment containing matplotlib:
    MPLCONFIGDIR=/tmp/mplconfig python scripts/draw_atmospheric_trawler.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
from matplotlib.path import Path as MplPath


OUT = Path(__file__).resolve().parents[1] / "docs/assets/trawler"
INK, MUTED = "#183347", "#60788a"
BLUE, GREEN, RED, GOLD = "#277da8", "#267c59", "#a83555", "#cf8a24"


def draw(detached=False):
    plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none"})
    fig, ax = plt.subplots(figsize=(16, 9))
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
    fig.patch.set_facecolor("#fbfcfe")
    ax.set(xlim=(0, 16), ylim=(1, 10), aspect="equal")
    ax.axis("off")

    def text(x, y, label, size=13, color=INK, weight="normal", **kw):
        return ax.text(x, y, label, fontsize=size, color=color, weight=weight,
                       va="center", **kw)

    def arrow(a, b, color=MUTED, lw=2, style="-|>", **kw):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=17,
                                    color=color, lw=lw, **kw))

    def box(x, y, w, h, face, edge, radius=.09, zorder=4):
        ax.add_patch(FancyBboxPatch(
            (x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}",
            facecolor=face, edgecolor=edge, lw=1.7, zorder=zorder,
        ))

    # Density increases gradually downward; there is no physical atmosphere edge.
    for y in np.linspace(1.1, 5.3, 85):
        alpha = .025 + .15 * (5.3 - y) / 4.2
        ax.add_patch(Rectangle((0, y), 16, .052, facecolor=BLUE,
                               edgecolor="none", alpha=alpha, zorder=0))
    title = "Mothership and detachable scoop" if detached else "Atmospheric trawler"
    text(.65, 9.42, title, 29, weight="bold")

    # Upper spacecraft, moving right; main arrays are free to remain deployed.
    mx, my = 10.0, 6.8
    ax.plot([7.15, 12.85], [my, my], color=BLUE, lw=5, zorder=3)
    for x in (7.15, 11.25):
        ax.add_patch(Rectangle((x, 6.3), 1.6, 1.25, facecolor="#d4e8f3",
                               edgecolor=BLUE, lw=1.6, zorder=4))
        for xx in np.linspace(x, x + 1.6, 6):
            ax.plot([xx, xx], [6.3, 7.55], color=BLUE, lw=.55, alpha=.6, zorder=5)
        for yy in (6.72, 7.14):
            ax.plot([x, x + 1.6], [yy, yy], color=BLUE, lw=.55, alpha=.6, zorder=5)
    box(9.1, 6.2, 1.8, 1.05, BLUE, BLUE)
    # Radiator panels lie above the main bus in this schematic projection.
    for x in (9.22, 10.08):
        box(x, 7.32, .69, .54, "#dcece4", GREEN, radius=.025)
        ax.plot([x + .345, x + .345], [7.25, 7.32], color=GREEN, lw=2)
    ax.add_patch(Circle((mx, 6.28), .25, facecolor="#fbfcfe",
                        edgecolor=BLUE, lw=2, zorder=7))
    ax.plot([9.85, 10.15], [6.16, 6.40], color=BLUE, lw=2, zorder=8)
    text(10, 8.23, "MOTHERSHIP", 15, BLUE, "bold", ha="center")
    arrow((11.4, 8.22), (13.5, 8.22), BLUE)
    text(12.5, 8.53, "Orbital motion", 11, BLUE, ha="center")
    ax.plot([9.0, 9.25], [6.12, 6.30], color=MUTED, lw=3, zorder=3)
    box(8.83, 5.97, .23, .30, "#60788a", MUTED, radius=.03)
    ax.add_patch(Polygon([[8.83, 6.00], [7.85, 5.76], [7.85, 6.25], [8.83, 6.24]],
                         facecolor=GOLD, alpha=.20, edgecolor="none", zorder=2))
    arrow((11.25, 5.92), (13.0, 5.92), GREEN)
    text(13.1, 5.92, "Thrust", 12, GREEN)

    text(.7, 7.9, "Main solar arrays + radiators", 16, BLUE, "bold")
    ax.plot([5.1, 6.2, 7.1], [7.65, 7.65, 7.25], color=BLUE, lw=1.2)
    text(5.2, 6.65, "Electric thruster", 13, MUTED)
    ax.plot([7.05, 7.5, 8.8], [6.65, 6.65, 6.14], color=MUTED, lw=1.1)

    # Loaded collector trails behind the upper spacecraft. One tether is shown;
    # its slant is schematic, not a solved equilibrium angle.
    anchor = np.array([10.0, 6.03])
    tip = np.array([8.1, 5.2]) if detached else np.array([5.0, 3.05])
    ax.plot([tip[0], anchor[0]], [tip[1], anchor[1]], color=GREEN, lw=3, zorder=2)
    if detached:
        # Open release fitting remains on the tether; the red craft is separate.
        ax.plot([tip[0], tip[0]], [tip[1], tip[1] - .15], color=GREEN, lw=3)
        for sign in (-1, 1):
            ax.plot(tip[0] + np.array([0, .23 * sign, .29 * sign]),
                    tip[1] - np.array([.15, .34, .57]), color=GOLD, lw=2.5,
                    solid_capstyle="round")
        text(6.15, 4.85, "Release claw", 13, GOLD, "bold")
        ax.plot([7.5, 7.75], [4.85, 4.85], color=GOLD, lw=1.1)
        text(10.0, 4.72, "Tether", 14, GREEN, "bold")
        ax.plot([9.8, 9.5, 9.05], [4.72, 4.72, 5.615], color=GREEN, lw=1.1)
        # A conceptual free-flight arc, not an integrated orbital trajectory.
        path = MplPath(
            [(3.6, 4.14), (3.9, 3.6), (4.3, 3.0), (5.0, 2.58),
             (7.0, 1.2), (9.8, 1.4), (13.4, 4.0)],
            [MplPath.MOVETO] + [MplPath.CURVE4] * 6,
        )
        ax.add_patch(FancyArrowPatch(path=path, arrowstyle="-|>",
                                     mutation_scale=20, lw=2.3, color=RED,
                                     linestyle=(0, (5, 4)), alpha=.75, zorder=1))
        text(9.1, 1.55, "Independent flight", 14, RED, "bold")
    else:
        offset = np.array([-.25, .46])
        arrow(tip + offset + [.4, .25], anchor + offset - [.6, .36],
              color=GREEN, lw=1.6, linestyle=(0, (4, 4)))
        text(5.5, 5.25, "Retrieval", 14, GREEN, "bold")
        text(10.0, 4.72, "Load-bearing tether", 14, GREEN, "bold")
        ax.plot([9.8, 9.1, 8.4], [4.72, 4.72, 5.08], color=GREEN, lw=1.1)

    # Lower craft: tank, compressor bank, then a forward-facing scoop (right).
    box(3.55, 2.27, 1.05, .60, "#f7e7ec", RED, radius=.25)
    box(4.65, 2.25, .90, .66, RED, RED)
    for x in (4.84, 5.08, 5.32):
        ax.add_patch(Circle((x, 2.58), .12, facecolor="#fbfcfe",
                            edgecolor=RED, lw=1, zorder=5))
    ax.plot([4.58, 4.68], [2.58, 2.58], color=RED, lw=4, zorder=5)
    ax.add_patch(Polygon([[5.55, 2.37], [6.5, 1.96], [6.5, 3.2], [5.55, 2.79]],
                         facecolor="#f6dfe6", edgecolor=RED, lw=2, zorder=4))
    ax.plot([6.5, 6.5], [1.96, 3.2], color=RED, lw=3, zorder=5)
    ax.plot([5, 5], [2.91, 3.05], color=RED, lw=3, zorder=5)
    # The disconnected v2 collector carries stored energy, without solar wings.
    if not detached:
        ax.add_patch(Rectangle((4.0, 3.15), .88, .23, facecolor="#d4e8f3",
                               edgecolor=BLUE, lw=1.2, zorder=4))
        ax.plot([4.5, 4.5], [2.9, 3.15], color=BLUE, lw=1.1)
        for x in (4.22, 4.44, 4.66):
            ax.plot([x, x], [3.15, 3.38], color=BLUE, lw=.6, zorder=5)
    text(5.3 if detached else 3.1, 3.72, "COLLECTOR", 15, RED, "bold")
    text(2.1, 2.65, "Tank", 12, RED)
    ax.plot([2.75, 3.55], [2.65, 2.57], color=RED, lw=1)
    text(4.9, 1.83, "Compressors", 11, RED, ha="center")
    if detached:
        text(10.3, 4.15, "Denser atmosphere", 15, BLUE, "bold")
    else:
        for y in (2.18, 2.58, 2.98):
            arrow((8.0, y), (6.66, y), RED, lw=1.7)
        text(8.3, 2.58, "Relative airflow", 13, RED)
        arrow((4.0, 1.45), (2.55, 1.45), RED)
        text(2.37, 1.45, "Drag", 12, RED, ha="right")
        text(11.25, 3.37, "Denser atmosphere", 15, BLUE, "bold")
    OUT.mkdir(parents=True, exist_ok=True)
    name = "detachable_scoop" if detached else "atmospheric_trawler"
    for ext in ("svg", "png"):
        path = OUT / f"{name}.{ext}"
        fig.savefig(path, dpi=180, metadata={"Title": title})
        if ext == "svg":
            path.write_text("\n".join(s.rstrip() for s in path.read_text().splitlines()) + "\n")
    plt.close(fig)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detached", action="store_true",
                        help="Draw the companion scoop-release illustration")
    draw(detached=parser.parse_args().detached)
