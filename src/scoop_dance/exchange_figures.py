"""Collector exchange illustrations: computed guided cycle and generic hardware."""

import json
from dataclasses import asdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import FancyArrowPatch, Rectangle

from .direct_cycle import Inputs, cycle_state, rotate, solve, summarize
from .physics import RE

BLUE = "#277da8"
RED = "#a83555"
GOLD = "#d98c18"
GREEN = "#267c59"
GRAY = "#64748b"
BACKGROUND = "#fbfcfe"


def save_stills(fig, out, name):
    for ext in ("png", "svg"):
        path = out / f"{name}.{ext}"
        fig.savefig(path, dpi=160)
        if ext == "svg":
            path.write_text(
                "\n".join(s.rstrip() for s in path.read_text().splitlines()) + "\n"
            )


def direct_figure(out, animate=True):
    c = Inputs()
    coordinates = solve(c)
    report, sol = summarize(c, coordinates)
    (out / "direct_metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    (out / "direct_solution.json").write_text(
        json.dumps({"inputs": asdict(c), "coordinates": coordinates.tolist()}, indent=2)
        + "\n"
    )
    T = sol.t[-1]
    tl, tc = coordinates[0] * 100, coordinates[2] * 100
    dock = T + tc
    launch = dock + c.service_time_s
    end = launch + tl
    times = np.linspace(0, end, 2401)
    states = np.array([cycle_state(c, coordinates, sol, t)[0] for t in times])
    altitude = (np.linalg.norm(states[:, :2], axis=1) - RE) / 1000
    slip = (
        c.radius
        * (np.unwrap(np.arctan2(states[:, 1], states[:, 0])) - c.rate * times)
        / 1000
    )
    local = (
        np.array(
            [rotate(y[:2], -c.rate * t) - [c.radius, 0] for t, y in zip(times, states)]
        )
        / 1000
    )
    fig = plt.figure(figsize=(12, 7), layout="constrained", facecolor=BACKGROUND)
    fig.get_layout_engine().set(rect=(0, 0.085, 1, 0.91))
    layout = fig.add_gridspec(2, 2, width_ratios=[1.3, 1])
    orbit = fig.add_subplot(layout[:, 0])
    history = fig.add_subplot(layout[0, 1])
    close = fig.add_subplot(layout[1, 1])
    for ax in (orbit, history, close):
        ax.set_facecolor(BACKGROUND)
        ax.grid(alpha=0.15)
    orbit.plot(slip, altitude, color=RED, alpha=0.55, lw=1.8)
    orbit.axhline(200, color=BLUE, ls="--", lw=1.2)
    orbit.axhspan(75, 90, color=GOLD, alpha=0.12)
    orbit.text(445, 87, "Atmospheric pass", ha="right", fontsize=9, color=GOLD)
    orbit.scatter([0], [200], marker="s", s=90, c=BLUE, zorder=6)
    orbit.annotate(
        "Mothership / dock\n200 km",
        (0, 200),
        (55, 222),
        arrowprops={"arrowstyle": "-", "color": BLUE},
        color=BLUE,
        fontsize=10,
    )
    for label, t in [
        (
            f"Perigee {report['perigee_altitude_m'] / 1000:.2f} km",
            report["perigee_time_s"],
        ),
        (
            f"Apogee {report['apogee_altitude_m'] / 1000:.2f} km",
            report["apogee_time_s"],
        ),
    ]:
        j = np.argmin(abs(times - t))
        orbit.scatter(slip[j], altitude[j], s=28, color=RED)
        orbit.annotate(
            label,
            (slip[j], altitude[j]),
            (0, 14 if "Apogee" in label else -22),
            textcoords="offset points",
            ha="center",
            fontsize=10,
            color=RED,
        )
    orbit.set(
        xlim=(-25, 495),
        ylim=(65, 345),
        xlabel="Along-track lead over mothership (km)",
        ylabel="Collector altitude (km)",
        title="The collector goes above the mothership before capture",
    )
    point = orbit.scatter([], [], s=65, color=RED, zorder=8)
    (trail,) = orbit.plot([], [], color=RED, lw=2.3)
    history.plot(times / 60, altitude, color=RED, lw=1.5)
    history.axhline(200, color=BLUE, ls="--", lw=1)
    for start, stop, color in [
        (T, dock, GREEN),
        (dock, launch, BLUE),
        (launch, end, GOLD),
    ]:
        history.axvspan(start / 60, stop / 60, color=color, alpha=0.12)
    cursor = history.axvline(0, color=GRAY, lw=1.3)
    history.set(
        xlim=(0, end / 60),
        ylim=(70, 335),
        xlabel="Time after release (min)",
        ylabel="Altitude (km)",
        title="Flight → capture → transfer → launch",
    )
    for start, stop, color, name in [
        (T, dock, GREEN, "Capture"),
        (launch, end, GOLD, "Launch"),
    ]:
        mask = (times >= start) & (times <= stop)
        close.plot(local[mask, 1], local[mask, 0], color=color, lw=2, label=name)
    close.scatter([0], [0], marker="s", s=110, color=BLUE, zorder=6, label="Dock")
    close.axhline(0, color=BLUE, ls=":", lw=0.8)
    close.set(
        xlim=(-2, 7),
        ylim=(-18, 15),
        xlabel="Along-track offset (km)",
        ylabel="Radial offset (km)",
        title="Exchange close-up · carrier rotating frame",
    )
    close.legend(loc="lower left", fontsize=8)
    (contact_line,) = close.plot([], [], lw=3, color=GREEN)
    contact_point = close.scatter([], [], s=60, color=RED, zorder=8)
    close_note = close.text(
        0.03,
        0.96,
        "",
        transform=close.transAxes,
        va="top",
        fontsize=9,
        bbox={"facecolor": BACKGROUND, "edgecolor": "none", "alpha": 0.9},
    )
    heading = fig.suptitle("", fontsize=15)
    fig.text(
        0.5,
        0.04,
        f"{report['events']['release']['relative_to_carrier_speed_m_s']:.2f} m/s at release  •  "
        f"{report['events']['catch']['relative_to_carrier_speed_m_s']:.2f} m/s entering capture  •  "
        f"{c.service_time_s / 60:g} min docked transfer",
        ha="center",
        fontsize=11,
    )
    fig.text(
        0.5,
        0.012,
        "Computed drag-loaded flight; prescribed carrier and guided strokes. Exchange phases slowed for visibility.",
        ha="center",
        fontsize=9,
        color=GRAY,
    )

    def update(t):
        y, stage = cycle_state(c, coordinates, sol, t)
        q = rotate(y[:2], -c.rate * t) - [c.radius, 0]
        lead = c.radius * np.arctan2(q[1], c.radius + q[0]) / 1000
        alt = (np.linalg.norm(y[:2]) - RE) / 1000
        point.set_offsets([[lead, alt]])
        j = np.searchsorted(times, t)
        trail.set_data(slip[:j], altitude[:j])
        cursor.set_xdata([t / 60, t / 60])
        visible = -18000 <= q[0] <= 15000 and -2000 <= q[1] <= 7000
        contact_point.set_offsets([[q[1] / 1000, q[0] / 1000]])
        contact_point.set_visible(visible)
        contact_line.set_data(
            [0, q[1] / 1000] if stage != "Free flight" else [],
            [0, q[0] / 1000] if stage != "Free flight" else [],
        )
        contact_line.set_color(GREEN if stage == "Capture stroke" else GOLD)
        if stage == "Free flight":
            detail = "Collector on free flight" if t > 1 else "Released from guide"
        elif stage == "Capture stroke":
            detail = (
                f"Capture engaged: braking toward dock\n{dock - t:.0f} s until docked"
            )
        elif stage == "Docked: transfer":
            detail = f"Latched at dock · relative speed = 0\nTransfer time remaining: {launch - t:.0f} s"
        else:
            detail = (
                f"Launch guide accelerating collector\n{end - t:.0f} s until release"
            )
        close_note.set_text(detail)
        heading.set_text(f"Direct push and catch · {stage}\nt = {t / 60:.2f} min")
        return point, trail, cursor, contact_point, contact_line, close_note, heading

    update(T + tc * 0.25)
    save_stills(fig, out, "direct")
    if animate:
        frames = np.r_[
            np.linspace(0, T, 150, endpoint=False),
            np.linspace(T, dock, 42, endpoint=False),
            np.linspace(dock, launch, 42, endpoint=False),
            np.linspace(launch, end, 42),
        ]
        animation = FuncAnimation(fig, update, frames=frames, interval=65)
        animation.save(out / "direct.gif", writer=PillowWriter(fps=15), dpi=100)
    plt.close(fig)
    return report


def stroke_figure(out, animate=True):
    """Unscaled sequence, intentionally independent of any orbital solution.

    Force direction is explicit: pole compression pushes away; tether tension
    always pulls inward, first braking payout, then accelerating reel-in.
    The outgoing orbital trajectory after release is not depicted.
    """
    fig, ax = plt.subplots(
        figsize=(11, 4.8), layout="constrained", facecolor=BACKGROUND
    )
    fig.get_layout_engine().set(rect=(0, 0.16, 1, 0.88))
    ax.set(xlim=(-0.8, 4.2), ylim=(-1.1, 1.15), aspect="equal")
    ax.set_facecolor(BACKGROUND)
    ax.axis("off")
    ax.add_patch(Rectangle((-0.5, -0.45), 0.5, 0.9, color=BLUE, alpha=0.9))
    ax.text(-0.25, -0.7, "Carrier", ha="center", color=BLUE, fontsize=12)
    drum = plt.Circle((-0.18, 0.0), 0.15, color=BACKGROUND, ec=BLUE, lw=2, zorder=8)
    ax.add_patch(drum)
    (spoke,) = ax.plot([], [], color=BLUE, lw=2, zorder=9)
    rods = [
        ax.plot([], [], lw=w, color=GOLD, solid_capstyle="butt", zorder=4)[0]
        for w in [13, 10, 7]
    ]
    (cable,) = ax.plot([], [], color=GREEN, lw=2, zorder=5)
    collector = ax.scatter([], [], marker="s", s=210, color=RED, zorder=10)
    label = ax.text(0, 0.32, "Collector", ha="center", color=RED, fontsize=11)
    force = FancyArrowPatch((0, 0), (1, 0), mutation_scale=18, lw=2, color=GOLD)
    velocity = FancyArrowPatch((0, 0), (1, 0), mutation_scale=15, lw=1.8, color=GRAY)
    ax.add_patch(force)
    ax.add_patch(velocity)
    force_label = ax.text(1, -0.72, "", ha="center", fontsize=11)
    velocity_label = ax.text(1, 0.88, "", ha="center", color=GRAY, fontsize=10)
    heading = fig.suptitle("", fontsize=16)
    explanation = fig.text(0.5, 0.09, "", ha="center", fontsize=11)
    fig.text(
        0.5,
        0.025,
        "Mechanism schematic only · unscaled · no orbital closure or 0.1 g hardware sizing is implied",
        ha="center",
        fontsize=9,
        color=GRAY,
    )

    def update(frame):
        phase = min(int(frame // 48), 3)
        u = (frame % 48) / 47
        if phase == 0:
            x = 0.08 + 0.82 * u**2
            length = x
            title = "1. Telescoping pole establishes separation"
            message = "Compression pushes the collector away. The tether is slack."
            direction, color, ftext, speed = 1, GOLD, "Pole force: outward", 0.6 * u
            xx = np.linspace(0, x, 40)
            yy = -0.2 * np.sin(np.linspace(0, np.pi, 40))
        elif phase == 1:
            x = 0.9 + 3.2 * u - 1.6 * u**2
            length = 0.9 * (1 - min(1, 3 * u))
            title = "2. Tether pays out under tension"
            message = "The inward pull brakes the outward-moving collector. The pole retracts clear."
            direction, color, ftext, speed = -1, GREEN, "Tension: inward", 0.6 * (1 - u)
            xx, yy = [0, x], [0.0, 0.0]
        elif phase == 2:
            x = 2.5 - 1.6 * u**2
            length = 0
            title = "3. Reel in to accelerate inward"
            message = "The collector reverses direction. The tether keeps pulling toward the carrier."
            direction, color, ftext, speed = -1, GREEN, "Tension: inward", -0.6 * u
            xx, yy = [0, x], [0.0, 0.0]
        else:
            x = 0.9
            length = 0
            title = "4. Release into the orbital flight"
            message = (
                "The latch opens. The subsequent trajectory is outside this schematic."
            )
            direction, color, ftext, speed = (
                -1,
                GREEN,
                "Cable force: zero after release",
                -0.6,
            )
            xx, yy = [0, x * max(0, 1 - 3 * u)], [0.0, 0.0]
        for j, rod in enumerate(rods):
            rod.set_data([j * length / 3, (j + 1) * length / 3], [0, 0])
        cable.set_data(xx, yy)
        collector.set_offsets([[x, 0]])
        collector.set_alpha(1 if phase != 3 else 1 - u)
        label.set_position((x, 0.32))
        label.set_alpha(1 if phase != 3 else 1 - u)
        force.set_positions((x, -0.48), (x + 0.65 * direction, -0.48))
        force.set_color(color)
        force.set_visible(phase != 3)
        force_label.set_position((1.8, -0.78))
        force_label.set_text(ftext)
        force_label.set_color(color)
        velocity.set_positions((x, 0.62), (x + speed, 0.62))
        velocity.set_visible(abs(speed) > 0.015 and phase != 3)
        velocity_label.set_text(
            "Motion: outward"
            if speed > 0.015
            else "Motion: inward"
            if speed < -0.015
            else "Turning point"
        )
        velocity_label.set_position((x, 0.88))
        if phase == 3:
            velocity_label.set_text("Flight not drawn")
        theta = x * 10
        spoke.set_data(
            [-0.18 - 0.12 * np.cos(theta), -0.18 + 0.12 * np.cos(theta)],
            [-0.12 * np.sin(theta), 0.12 * np.sin(theta)],
        )
        heading.set_text(title)
        explanation.set_text(message)
        return (
            *rods,
            cable,
            collector,
            label,
            force,
            velocity,
            force_label,
            velocity_label,
            spoke,
            heading,
            explanation,
        )

    update(54)
    save_stills(fig, out, "pole_tether_stroke")
    if animate:
        animation = FuncAnimation(fig, update, frames=192, interval=70)
        animation.save(
            out / "pole_tether_stroke.gif", writer=PillowWriter(fps=14), dpi=100
        )
    plt.close(fig)
