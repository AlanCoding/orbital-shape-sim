"""Source-generated overview figures with explicit physical model limits."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.ticker import MaxNLocator

from .physics import MU, RE, kepler, resonance

BLUE = "#277da8"
RED = "#a83555"
GOLD = "#ec9b2c"


def slippage_state(time, row):
    """Vacuum flight, matched capture, one full carrier orbit held at the tip.

    The carrier and radial tether remain prescribed. During the hold the tip
    supplies the outward support acceleration; no catch impulse is inserted.
    Rows contain inertial (x, y, vx, vy) for carrier, catcher, and collector.
    """
    R, tipR = row["mother_radius_m"], row["apogee_radius_m"]
    n = np.sqrt(MU / R**3)
    u = np.array([np.cos(n * time), np.sin(n * time)])
    tangent = np.array([-u[1], u[0]])
    carrier = np.r_[R * u, n * R * tangent]
    tip = np.r_[tipR * u, n * tipR * tangent]
    capture = row["mother_turns"] * row["mother_period_s"]
    if time < capture:
        r, v = kepler([tipR, 0.0], [0.0, n * tipR], time)
        collector = np.r_[r, v]
    else:
        collector = tip.copy()
    return np.array([carrier, tip, collector])


def geometry(kind, samples=801):
    if kind != "slippage":
        raise ValueError("The direct concept uses direct_cycle's finite-stroke model")
    row = {"mother_turns": 3, "scoop_turns": 4, **resonance(3, 4)}
    capture = row["mother_turns"] * row["mother_period_s"]
    end = capture + row["mother_period_s"]
    times = np.unique(np.r_[np.linspace(0, end, samples), capture])
    states = np.array([slippage_state(t, row) for t in times])
    n = 2 * np.pi / row["mother_period_s"]
    u = np.column_stack([np.cos(n * times), np.sin(n * times)])
    relative = states[:, 2, :2] - states[:, 1, :2]
    local = np.column_stack(
        [
            np.sum(relative * u, axis=1),
            np.sum(relative * np.column_stack([-u[:, 1], u[:, 0]]), axis=1),
        ]
    )
    return times, states, local, row


def figure(kind, out, animate=True):
    t, states, local, row = geometry(kind)
    mother, tip, collector = [states[:, j, :2] / 1000 for j in range(3)]
    local = local / 1000
    P = row["mother_period_s"]
    capture, end = row["mother_turns"] * P, (row["mother_turns"] + 1) * P
    free = t <= capture
    held = t >= capture
    span = row["length_m"] / 1000
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5.6), layout="constrained")
    fig.get_layout_engine().set(rect=(0, 0.085, 1, 0.91))
    fig.set_facecolor("#fbfcfe")
    ax, ax2 = axes
    for panel in axes:
        panel.set_facecolor("#fbfcfe")
    ax.add_patch(plt.Circle((0, 0), RE / 1000, color="#e0e9f0"))
    ax.add_patch(
        plt.Circle((0, 0), (RE + 85000) / 1000, fill=False, color=GOLD, ls=":", lw=1)
    )
    ax.text(0, 0, "Earth", ha="center", va="center", color="#52677a", fontsize=14)
    ax.plot(
        mother[:, 0],
        mother[:, 1],
        color=BLUE,
        lw=1.2,
        alpha=0.5,
        label="Mothership orbit",
    )
    ax.plot(
        collector[free, 0],
        collector[free, 1],
        color=RED,
        lw=1.2,
        alpha=0.6,
        label="Collector: free flight",
    )
    ax.plot(
        tip[held, 0],
        tip[held, 1],
        color="#267c59",
        ls=":",
        lw=1.4,
        alpha=0.7,
        label="Collector: held at tip",
    )
    extent = np.abs(mother).max() * 1.09
    ax.set(
        xlim=(-extent, extent),
        ylim=(-extent, extent),
        aspect="equal",
        xlabel="x (km)",
        ylabel="y (km)",
    )
    ax.legend(loc="upper left", fontsize=8)
    points = ax.scatter(
        np.zeros(3), np.zeros(3), s=[65, 40, 32], c=[BLUE, BLUE, RED], zorder=6
    )
    latch = ax.scatter(
        [], [], s=100, facecolors="none", edgecolors="#267c59", lw=2, zorder=7
    )
    (line,) = ax.plot([], [], color=BLUE, lw=2, zorder=5)
    (hold_arc,) = ax.plot([], [], color="#267c59", lw=2.3)
    (free_path,) = ax2.plot(
        local[free, 0], local[free, 1], color=RED, lw=1.4, alpha=0.65
    )
    ax2.scatter([0], [0], color=BLUE, s=90, facecolors="none", lw=2, zorder=7)
    moving = ax2.scatter([], [], color=RED, s=35, zorder=8)
    upper = ax2.scatter([span], [0], marker="s", color=BLUE, s=85, zorder=7)
    (held_line,) = ax2.plot([0, span], [0, 0], color="#267c59", lw=3)
    tip_label = ax2.text(0, 0, "", color="#267c59", ha="center", fontsize=10)
    mother_label = ax2.text(span, 0, "", color=BLUE, ha="center", fontsize=10)
    ax2.set(
        aspect="equal",
        xlabel="Radial separation from catcher (km)",
        ylabel="Along-track separation (km)",
    )
    ax2.margins(0.12)
    free_xlim, free_ylim = ax2.get_xlim(), ax2.get_ylim()
    ax2.xaxis.set_major_locator(MaxNLocator(5))
    heading = fig.suptitle("", fontsize=15)
    info = ax2.text(
        0.02,
        0.98,
        "",
        ha="left",
        va="top",
        transform=ax2.transAxes,
        fontsize=10,
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.95},
    )
    fig.text(
        0.5,
        0.045,
        "Catch at 0 m/s relative to the tip → hold for one full carrier orbit → release",
        ha="center",
        fontsize=10,
    )
    fig.text(
        0.5,
        0.01,
        "Vacuum example · prescribed carrier; collection drag and finite-mass recoil are not modeled",
        ha="center",
        fontsize=8,
        color="#52677a",
    )

    def update(time):
        yy = slippage_state(time, row)
        position = yy[:, :2] / 1000
        n = 2 * np.pi / P
        u = np.array([np.cos(n * time), np.sin(n * time)])
        separation = position[2] - position[1]
        q = np.array([separation @ u, separation @ np.array([-u[1], u[0]])])
        attached = time >= capture
        approaching = not attached and time >= capture - 0.05 * P
        points.set_offsets(position)
        line.set_data(position[:2, 0], position[:2, 1])
        line.set_color("#267c59" if attached else BLUE)
        latch.set_offsets(position[2:3])
        latch.set_visible(attached and time < end - 1e-6)
        moving.set_offsets([q])
        free_path.set_visible(not attached)
        upper.set_visible(attached or approaching)
        held_line.set_visible(attached or approaching)
        held_line.set_color("#267c59" if attached else BLUE)
        if attached:
            fraction = min(1.0, (time - capture) / P)
            angles = np.linspace(n * capture, n * time, 160)
            hold_arc.set_data(
                row["apogee_radius_m"] / 1000 * np.cos(angles),
                row["apogee_radius_m"] / 1000 * np.sin(angles),
            )
            ax2.set(xlim=(-0.3 * span, 1.3 * span), ylim=(-0.65 * span, 0.65 * span))
            tip_label.set_position((0, -0.15 * span))
            tip_label.set_text(
                "Collector latched\nto lower catcher"
                if fraction < 1
                else "Release again"
            )
            mother_label.set_position((span, -0.15 * span))
            mother_label.set_text("Upper\nmothership")
            stage = "Captured · held at tether tip" if fraction < 1 else "Release again"
            heading.set_text(f"Tidal tether · orbital slippage resonance\n{stage}")
            ax2.set_title("Attached-phase close-up · axes zoomed")
            info.set_text(
                f"t = {time / 3600:.3f} h\nHeld orbit: {fraction:.2f} / 1.00\n"
                f"Time held: {(time - capture) / 60:.1f} / {P / 60:.1f} min\nTip-relative speed: 0 m/s"
            )
        elif approaching:
            ax2.set(xlim=(-0.3 * span, 1.3 * span), ylim=(-0.65 * span, 0.65 * span))
            hold_arc.set_data([], [])
            tip_label.set_position((0, -0.15 * span))
            tip_label.set_text("Lower catcher")
            mother_label.set_position((span, -0.15 * span))
            mother_label.set_text("Upper\nmothership")
            heading.set_text(
                "Tidal tether · orbital slippage resonance\nApproaching matched capture"
            )
            ax2.set_title("Capture approach · axes zoomed")
            speed = np.linalg.norm(yy[2, 2:] - yy[1, 2:])
            info.set_text(
                f"t = {time / 3600:.3f} h\nCapture in {(capture - time) / 60:.2f} min\n"
                f"Speed difference to tip: {speed:.1f} m/s"
            )
        else:
            ax2.set(xlim=free_xlim, ylim=free_ylim)
            hold_arc.set_data([], [])
            tip_label.set_text("")
            mother_label.set_text("")
            heading.set_text(
                "Tidal tether · orbital slippage resonance\nFree flight toward matched capture"
            )
            ax2.set_title("Collector position relative to lower catcher")
            info.set_text(
                f"t = {time / 3600:.3f} h\nMothership: {time / P:.2f} / 3 orbits\n"
                f"Collector: {time / row['scoop_period_s']:.2f} / 4 mean orbits"
            )
        return (
            points,
            line,
            moving,
            latch,
            hold_arc,
            free_path,
            upper,
            held_line,
            heading,
            info,
        )

    update(capture + P / 4)
    for ext in ("png", "svg"):
        path = out / f"{kind}.{ext}"
        fig.savefig(path, dpi=160)
        if ext == "svg":
            path.write_text(
                "\n".join(line.rstrip() for line in path.read_text().splitlines())
                + "\n"
            )
    if animate:
        frames = np.r_[
            np.linspace(0, capture - 0.05 * P, 160, endpoint=False),
            np.linspace(capture - 0.05 * P, capture, 30, endpoint=False),
            np.full(12, capture),
            np.linspace(capture, end, 121),
            np.full(8, end),
        ]
        animation = FuncAnimation(fig, update, frames=frames, interval=60)
        animation.save(out / f"{kind}.gif", writer=PillowWriter(fps=16), dpi=95)
    plt.close(fig)


def build(
    out=Path("results/scoop_dance/concepts"),
    animate=True,
    kinds=("direct", "slippage", "stroke", "catch"),
):
    from .catch_figure import catch_figure
    from .exchange_figures import direct_figure, stroke_figure

    out.mkdir(parents=True, exist_ok=True)
    if "direct" in kinds:
        direct_figure(out, animate)
    if "slippage" in kinds:
        figure("slippage", out, animate)
    if "stroke" in kinds:
        stroke_figure(out, animate)
    if "catch" in kinds:
        catch_figure(out, animate)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--kind", choices=["all", "direct", "slippage", "stroke", "catch"], default="all"
    )
    parser.add_argument("--no-animate", action="store_true")
    args = parser.parse_args()
    build(
        animate=not args.no_animate,
        kinds=("direct", "slippage", "stroke", "catch") if args.kind == "all" else (args.kind,),
    )
