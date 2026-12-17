"""Offset capture mechanism sketch, independent of the orbital cycle solver."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle
from scipy.integrate import solve_ivp

from .exchange_figures import BACKGROUND, BLUE, GOLD, GRAY, GREEN, RED, save_stills


def capture_motion():
    """Illustrative local relative motion in arbitrary units.

    Deployment is prescribed guidance, with position and velocity matching at
    latch. Afterwards the only relative acceleration is an inward tensile
    force, ramped on smoothly. The 10:1 mass ratio includes carrier recoil in
    relative acceleration; it is illustrative, not the selected v2 inventory.
    Stop during payout, before radial turnaround. No docking is implied.
    Gravity gradients, catcher mass, tether elasticity and orbital motion are
    outside this mechanism illustration.
    """
    intercept = np.array([1.2, 2.2])
    incoming = np.array([1.4, 0.0])

    def rhs(t, state):
        q, v = state[:2], state[2:]
        ramp = np.clip(t / 0.6, 0, 1)
        ramp = ramp * ramp * (3 - 2 * ramp)
        return np.r_[v, -0.45 * 1.1 * ramp * q / np.linalg.norm(q)]

    def turnaround(t, state):
        return state[:2] @ state[2:] / np.linalg.norm(state[:2]) - 0.08

    turnaround.terminal = True
    turnaround.direction = -1
    sol = solve_ivp(
        rhs, (0, 25), np.r_[intercept, incoming], events=turnaround,
        dense_output=True, max_step=0.025, rtol=1e-9, atol=1e-11,
    )
    if not len(sol.t_events[0]):
        raise ValueError("Illustrative payout did not reach the expected endpoint")
    return intercept, incoming, sol


def catch_figure(out, animate=True):
    intercept, incoming, sol = capture_motion()
    end = sol.t[-1]
    fig = plt.figure(figsize=(12, 6.4), facecolor=BACKGROUND)
    ax = fig.add_axes((0.035, 0.23, 0.93, 0.57))
    ax.set(xlim=(-5.3, 7.5), ylim=(-1.7, 3.6), aspect="equal")
    ax.set_facecolor(BACKGROUND)
    ax.axis("off")
    fig.text(0.5, 0.955, "Catching a passing collector", ha="center", fontsize=21)
    heading = fig.text(0.5, 0.891, "", ha="center", fontsize=14, color=GRAY)

    # The reference frame follows the carrier. Both vehicles orbit together;
    # the passing motion shown here is their relative motion.
    ax.add_patch(FancyBboxPatch(
        (-0.65, -1.06), 1.3, 0.94, boxstyle="round,pad=0.02,rounding_size=0.1",
        facecolor=BLUE, edgecolor=BLUE, alpha=0.95, zorder=5,
    ))
    for side in (-1, 1):
        ax.add_patch(Rectangle((side * 1.15 - 0.36, -0.92), 0.72, 0.62,
                               facecolor=BLUE, alpha=0.25, edgecolor=BLUE))
        ax.plot([side * 0.63, side * 0.85], [-0.6, -0.6], color=BLUE, lw=3)
    ax.add_patch(Circle((0, -0.39), 0.26, facecolor=BACKGROUND,
                        edgecolor=BLUE, lw=2, zorder=8))
    spoke, = ax.plot([], [], color=BLUE, lw=2, zorder=9)
    ax.plot([0, 0], [-0.13, 0], color=BLUE, lw=3)
    ax.text(0, -1.5, "Mothership + spool", ha="center", color=BLUE, fontsize=12)

    ax.plot([-5.0, 7.0], [2.2, 2.2], color=RED, alpha=0.17, ls="--", lw=1.2)
    ax.text(-4.9, 2.67, "Incoming collector", color=RED, fontsize=11)
    ax.annotate("", (-2.7, 2.57), (-4.0, 2.57),
                arrowprops={"arrowstyle": "->", "color": RED, "lw": 1.5})
    gap, = ax.plot([-0.9, -0.9], [0.12, 1.97], color=GRAY, lw=1, alpha=0.5)
    gap_note = ax.text(-1.12, 1.0, "Clearance", rotation=90,
                       va="center", ha="center", fontsize=9, color=GRAY)

    cable, = ax.plot([], [], lw=2.5, color=GOLD, zorder=4)
    trail, = ax.plot([], [], lw=2, color=RED, alpha=0.55, zorder=3)
    body = FancyBboxPatch((0, 0), 0.82, 0.32,
                          boxstyle="round,pad=0.02,rounding_size=0.08",
                          facecolor=RED, edgecolor=RED, zorder=8)
    ax.add_patch(body)
    collar = Rectangle((0, 0), 0.1, 0.30, color=RED, zorder=9)
    ax.add_patch(collar)
    neck, = ax.plot([], [], lw=3, color=RED, zorder=8)
    claw_top, = ax.plot([], [], lw=3, color=GOLD, zorder=10,
                        solid_capstyle="round")
    claw_bottom, = ax.plot([], [], lw=3, color=GOLD, zorder=10,
                           solid_capstyle="round")
    claw_back, = ax.plot([], [], lw=3, color=GOLD, zorder=10)
    claw_note = ax.text(0, 0, "", fontsize=10, ha="center", color=GOLD)
    tension = FancyArrowPatch((0, 0), (1, 0), color=GREEN, lw=2,
                              mutation_scale=17, zorder=11)
    ax.add_patch(tension)
    tension_note = ax.text(0, 0, "Tension", fontsize=10, color=GREEN)
    velocity = FancyArrowPatch((0, 0), (1, 0), color=GRAY, lw=1.8,
                               mutation_scale=14, zorder=10)
    ax.add_patch(velocity)
    motion_note = ax.text(0, 0, "", fontsize=9, color=GRAY)
    payout_note = ax.text(0.68, -0.08, "", fontsize=10, color=GREEN)

    stage_labels = []
    for j, name in enumerate(("1  Stowed", "2  Deploy", "3  Catch", "4  Pay out")):
        stage_labels.append(fig.text(
            0.15 + j * 0.235, 0.19, name, ha="center", fontsize=11,
            bbox={"boxstyle": "round,pad=0.5", "facecolor": "#edf1f5",
                  "edgecolor": "none"},
        ))
    explanation = fig.text(0.5, 0.112, "", ha="center", fontsize=11)
    fig.text(0.5, 0.055, "View following the mothership · sizes and timing are illustrative",
             ha="center", color=GRAY, fontsize=9)
    fig.text(0.5, 0.025, "Local capture sketch, not an orbital solution · retrieval and docking follow later",
             ha="center", color=GRAY, fontsize=9)

    def update(frame):
        if frame < 20:
            phase = 0
            t = -4 + frame / 20
            head = np.zeros(2)
            title = "Tether stowed; collector approaches on an offset path"
            message = "The spacecraft pass clear of each other. The catcher is still at the mothership."
        elif frame < 95:
            phase = 1
            u = (frame - 20) / 75
            t = -3 + 3 * u
            # Hermite guidance reaches the capture fitting with matched velocity.
            head = (-2 * u**3 + 3 * u**2) * intercept + (u**3 - u**2) * 3 * incoming
            title = "Deploy the catcher and feed out its tether"
            message = "The open claw moves out to meet the collector's capture fitting."
        elif frame < 112:
            phase = 2
            t = 0.0
            head = intercept.copy()
            title = "Claw closes around the capture fitting"
            message = "Catcher and fitting meet with matched motion. The collector is still moving past."
        else:
            phase = 3
            t = end * min((frame - 112) / 94, 1)
            head = sol.sol(t)[:2]
            title = "Pay out under tension to brake the captured collector"
            message = "Separation keeps increasing; inward tension slows and bends the passing trajectory."

        q = intercept + incoming * t if phase < 3 else head
        v = incoming if phase < 3 else sol.sol(t)[2:]
        closure = np.clip((frame - 95) / 12, 0, 1)
        jaw = 0.34 * (1 - closure) + 0.17 * closure
        color = GREEN if phase >= 3 else GOLD
        # The open claw receives a narrow collar on the rear of the collector.
        claw_top.set_data(head[0] + np.array([-0.27, -0.05, 0.16]),
                          head[1] + np.array([0.12, jaw, jaw]))
        claw_bottom.set_data(head[0] + np.array([-0.27, -0.05, 0.16]),
                             head[1] - np.array([0.12, jaw, jaw]))
        claw_back.set_data([head[0] - 0.27] * 2, head[1] + np.array([-0.12, 0.12]))
        for part in (claw_top, claw_bottom, claw_back):
            part.set_color(color)
        if phase == 0:
            cable.set_data([], [])
        else:
            cable.set_data([0, head[0] - 0.27], [0, head[1]])
        cable.set_color(color)
        cable.set_linestyle("-" if phase >= 3 else (0, (3, 2)))
        body.set_bounds(q[0] + 0.15, q[1] - 0.16, 0.82, 0.32)
        collar.set_xy((q[0] - 0.05, q[1] - 0.15))
        neck.set_data([q[0], q[0] + 0.2], [q[1], q[1]])
        claw_note.set_position((head[0] - 0.3, head[1] + 0.58))
        claw_note.set_color(color)
        claw_note.set_text("Claw" if phase < 2 else "Latched" if closure == 1 else "Closing")
        gap.set_visible(phase == 0)
        gap_note.set_visible(phase == 0)
        uhat = head / max(np.linalg.norm(head), 1e-9)
        arrow_start = head - 0.38 * uhat
        tension.set_positions(arrow_start, arrow_start - 0.9 * uhat)
        tension.set_visible(phase == 3 and t > 0.1)
        tension_note.set_position(arrow_start - 0.65 * uhat + [0.1, -0.23])
        tension_note.set_visible(phase == 3 and t > 0.1)
        velocity.set_positions(q + [0.5, 0.45], q + [0.5, 0.45] + 0.8 * v)
        velocity.set_visible(phase >= 2)
        motion_note.set_position(q + [0.85, 0.8])
        motion_note.set_text("Still moving" if phase >= 2 else "")
        payout_note.set_text("Spool pays out" if phase == 3 else "")
        theta = np.linalg.norm(head) * 8
        spoke.set_data([-0.21 * np.cos(theta), 0.21 * np.cos(theta)],
                        -0.39 + np.array([-0.21, 0.21]) * np.sin(theta))
        if phase == 3:
            path = sol.sol(np.linspace(0, t, 100))[:2]
            trail.set_data(np.r_[-5, intercept[0], path[0]],
                           np.r_[2.2, intercept[1], path[1]])
        else:
            trail.set_data([-5, q[0]], [2.2, q[1]])
        for j, label in enumerate(stage_labels):
            label.set_color("white" if j == phase else GRAY)
            label.get_bbox_patch().set_facecolor(color if j == phase else "#edf1f5")
        heading.set_text(title)
        explanation.set_text(message)

    update(161)
    save_stills(fig, out, "tether_catch")
    if animate:
        frames = np.r_[np.arange(207), np.full(20, 206)]
        animation = FuncAnimation(fig, update, frames=frames, interval=67)
        animation.save(out / "tether_catch.gif", writer=PillowWriter(fps=15), dpi=100)
    plt.close(fig)
