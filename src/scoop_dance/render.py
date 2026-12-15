"""Figures and animations drawn only from propagated trajectory arrays."""

from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

from .physics import RE


def rotovator_figures(report, arrays, out, animate=False):
    out = Path(out)
    r = arrays["positions_m"] / 1000
    t = arrays["time_s"] / 60
    labels = ["Mothership half A", "Mothership half B / catcher", "Scoop"]
    colors = ["#277da8", "#ec9b2c", "#a83555"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 9), layout="constrained")
    ax = axes[0, 0]
    ax.add_patch(plt.Circle((0, 0), RE / 1000, color="#e0e9f0"))
    for i in range(3):
        ax.plot(r[:, i, 0], r[:, i, 1], color=colors[i], label=labels[i], lw=1.3)
    ax.scatter(r[0, :, 0], r[0, :, 1], c=colors, s=20)
    ax.set(
        aspect="equal",
        xlabel="Inertial x (km)",
        ylabel="Inertial y (km)",
        title="Release to attempted encounter",
    )
    ax.legend(fontsize=8)
    ax = axes[0, 1]
    for i in range(3):
        ax.plot(t, arrays["altitude_m"][:, i] / 1000, label=labels[i], color=colors[i])
    ax.axhline(
        report["inputs"]["mother_floor_m"] / 1000,
        color="gray",
        ls="--",
        label="Mothership floor",
    )
    ax.set(xlabel="Time (min)", ylabel="Altitude (km)")
    ax = axes[1, 0]
    ax.plot(t, arrays["tension_N"] / 1e6, color="#277da8")
    ax.axhline(0, color="gray", ls="--")
    ax.set(
        xlabel="Time (min)",
        ylabel="Required signed tension (MN)",
        title="Below zero means cable solution is invalid",
    )
    ax = axes[1, 1]
    ax.plot(t, arrays["length_m"] / 1000, label="Full barbell length")
    ax.plot(
        t, np.linalg.norm(r[:, 2] - r[:, 1], axis=1), label="Scoop–catcher distance"
    )
    ax.set(xlabel="Time (min)", ylabel="Distance (km)")
    ax.legend()
    fig.suptitle(
        f"Equal-mass mothership barbell · {report['status']}\n"
        f"Encounter miss {report['encounter_position_error_m']:.2f} m; "
        f"speed mismatch {report['encounter_speed_error_m_s']:.4f} m/s"
    )
    for ext in ("png", "svg"):
        fig.savefig(out / f"trajectory.{ext}", dpi=160)
    plt.close(fig)
    if not animate:
        return
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), layout="constrained")
    axes[0].add_patch(plt.Circle((0, 0), RE / 1000, color="#e0e9f0"))
    for i in range(3):
        axes[0].plot(r[:, i, 0], r[:, i, 1], color=colors[i], alpha=0.3)
    extent = np.abs(r).max() * 1.05
    axes[0].set(
        xlim=(-extent, extent),
        ylim=(-extent, extent),
        aspect="equal",
        xlabel="x (km)",
        ylabel="y (km)",
    )
    # Inertial axes translated with the two-half centre of mass, not rotating.
    rel = r - r[:, :2].mean(axis=1)[:, None, :]
    extent2 = np.abs(rel).max() * 1.08
    axes[1].set(
        xlim=(-extent2, extent2),
        ylim=(-extent2, extent2),
        aspect="equal",
        xlabel="CM-relative x (km)",
        ylabel="CM-relative y (km)",
    )
    points = [ax.scatter(np.zeros(3), np.zeros(3), s=35, c=colors) for ax in axes]
    lines = [ax.plot([], [], color="gray")[0] for ax in axes]
    title = fig.suptitle("")
    indexes = np.linspace(0, len(t) - 1, 120).astype(int)

    def update(k):
        j = indexes[k]
        for points_i, line, data in zip(points, lines, [r, rel]):
            points_i.set_offsets(data[j])
            line.set_data(data[j, :2, 0], data[j, :2, 1])
        title.set_text(
            f"{report['status']} · t={t[j]:.1f} min\n"
            "Line is a constrained trial; negative tension is rejected"
        )
        return *points, *lines, title

    animation = FuncAnimation(fig, update, frames=len(indexes), interval=60)
    animation.save(out / "trajectory.gif", writer=PillowWriter(fps=16), dpi=95)
    plt.close(fig)


def fleet_figure(trajectories, out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for count, color in [(1, "#a83555"), (2, "#277da8")]:
        data = trajectories[f"{count}_circular"]
        axes[0].plot(
            data["theta_rad"] / (2 * np.pi),
            data["eccentricity"],
            label=f"{count} scoop{'s' if count > 1 else ''}",
            color=color,
        )
    data = trajectories["2_tuned"]
    mask = data["theta_rad"] <= 2 * np.pi
    axes[1].plot(
        data["time_s"][mask] / 60, data["altitude_m"][mask] / 1000, color="#277da8"
    )
    axes[0].set(
        xlabel="Station revolutions",
        ylabel="Osculating eccentricity",
        title="Initially circular, constant thrust",
    )
    axes[0].legend()
    axes[1].set(
        xlabel="Time (min)",
        ylabel="Station altitude (km)",
        title="Two scoops: repeating station-response solution",
    )
    fig.suptitle("Finite encounter-load model · does not verify barbell transfers")
    for ext in ("png", "svg"):
        fig.savefig(Path(out) / f"fleet.{ext}", dpi=160)
    plt.close(fig)


def paired_figure(report, arrays, out):
    r = arrays["positions_m"] / 1000
    t = arrays["time_s"] / 60
    colors = ["#277da8", "#66a5c4", "#a83555", "#ec9b2c"]
    labels = ["Mother A", "Mother B", "Scoop A", "Scoop B"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), layout="constrained")
    for i in range(4):
        axes[0].plot(r[:, i, 0], r[:, i, 1], color=colors[i], label=labels[i])
        axes[1].plot(
            t,
            np.linalg.norm(r[:, i], axis=1) - RE / 1000,
            color=colors[i],
            label=labels[i],
        )
    axes[0].add_patch(plt.Circle((0, 0), RE / 1000, color="#e0e9f0"))
    axes[0].set(aspect="equal", xlabel="Inertial x (km)", ylabel="Inertial y (km)")
    axes[0].legend(fontsize=8)
    axes[1].axhline(200, color="gray", ls="--")
    axes[1].axhline(85, color="gray", ls=":")
    axes[1].set(xlabel="Time (min)", ylabel="Altitude (km)")
    fig.suptitle(
        "Two equal mothership halves, two released scoops\n"
        "Opposite atmospheric perigees; capture and reset remain unsolved"
    )
    for ext in ("png", "svg"):
        fig.savefig(Path(out) / f"paired.{ext}", dpi=160)
    plt.close(fig)


def reel_cycle_figures(report, arrays, branches, out, animate=False):
    """A complete half-cell controller plus both collectors over a full orbit."""
    out = Path(out)
    t = arrays["time_s"] / 60
    H = report["half_period_s"] / 60
    capture = report["capture_phase_s"] / 60
    mask = t <= H + 1e-8
    rotor = arrays["rotor_states"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    axes[0, 0].plot(t[mask], 2 * rotor[mask, 0] / 1000, color="#277da8", lw=2)
    axes[0, 0].axvline(
        capture, color="#a83555", ls="--", label="Catch previous collector"
    )
    axes[0, 0].set(
        xlabel="Time in half-orbit cell (min)",
        ylabel="Full barbell diameter (km)",
        title="Contract → hold → extend → reset",
    )
    axes[0, 0].legend(fontsize=9)
    turns = -(rotor[:, 3] - rotor[0, 3]) / (2 * np.pi)
    axes[0, 1].plot(t[mask], turns[mask], label="Reeled rotor", color="#277da8")
    axes[0, 1].plot(
        t[mask],
        -report["initial_spin_rad_s"] * arrays["time_s"][mask] / (2 * np.pi),
        ls=":",
        color="gray",
        label="Initial spin, no radius change",
    )
    axes[0, 1].axvline(capture, color="#a83555", ls="--")
    axes[0, 1].set(
        xlabel="Time (min)",
        ylabel="Retrograde rotations since release",
        title="Angle follows angular momentum",
    )
    axes[0, 1].legend(fontsize=9)
    axes[1, 0].plot(
        t[mask],
        rotor[mask, 2] / 9.80665,
        color="#277da8",
        label="Added spool acceleration",
    )
    axes[1, 0].axhline(0.1, color="gray", ls="--")
    axes[1, 0].axhline(-0.1, color="gray", ls="--")
    axes[1, 0].set(
        xlabel="Time (min)",
        ylabel="Acceleration per endpoint (g)",
        title="Spool limit ±0.1 g; centripetal load is separate",
    )
    axes[1, 1].plot(
        t[mask], arrays["tension_acceleration_m_s2"][mask] / 9.80665, color="#a83555"
    )
    axes[1, 1].axhline(0, color="gray", ls="--")
    axes[1, 1].set(
        xlabel="Time (min)",
        ylabel="Required inward acceleration (g)",
        title="Cable remains in tension in the ideal model",
    )
    fig.suptitle(
        "Closed ideal two-collector cycle · fixed circular midpoint, no tidal torque"
    )
    for ext in ("png", "svg"):
        fig.savefig(out / f"controller.{ext}", dpi=160)
    plt.close(fig)

    bodies = arrays["body_states"][:, :, :2] / 1000
    colors = ["#277da8", "#66a5c4", "#a83555", "#ec9b2c"]
    labels = ["Mother A", "Mother B", "Collector A", "Collector B"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    axes[0].add_patch(plt.Circle((0, 0), RE / 1000, color="#e0e9f0"))
    for i in range(4):
        axes[0].plot(bodies[:, i, 0], bodies[:, i, 1], color=colors[i], label=labels[i])
        axes[1].plot(
            t, arrays["altitude_m"][:, i] / 1000, color=colors[i], label=labels[i]
        )
    axes[0].set(aspect="equal", xlabel="x (km)", ylabel="y (km)")
    axes[0].legend(fontsize=8)
    axes[1].axhline(85, color="gray", ls=":")
    axes[1].axhline(200, color="gray", ls="--")
    axes[1].set(xlabel="Time across full orbit (min)", ylabel="Altitude (km)")
    fig.suptitle(
        "Both captures and both releases · half-orbit symmetry checked by propagation"
    )
    for ext in ("png", "svg"):
        fig.savefig(out / f"cycle.{ext}", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    for branch in branches:
        if not branch.get("idealized_cycle_closed"):
            continue
        ax.scatter(
            branch["full_rotations_per_half_orbit"],
            2 * branch["hold_radius_m"] / 1000,
            color="#277da8",
        )
    ax.set(
        xlabel="Full rotations per half orbit",
        ylabel="Contracted full diameter (km)",
        title="Integer branches: more rotation requires more contraction",
    )
    fig.savefig(out / "winding_branches.png", dpi=160)
    plt.close(fig)
    if not animate:
        return

    fig, axes = plt.subplots(1, 2, figsize=(11, 5), layout="constrained")
    axes[0].add_patch(plt.Circle((0, 0), RE / 1000, color="#e0e9f0"))
    for i in range(4):
        axes[0].plot(bodies[:, i, 0], bodies[:, i, 1], color=colors[i], alpha=0.25)
    extent = np.abs(bodies).max() * 1.05
    axes[0].set(
        xlim=(-extent, extent),
        ylim=(-extent, extent),
        aspect="equal",
        xlabel="x (km)",
        ylabel="y (km)",
    )
    relative = bodies - bodies[:, :2].mean(axis=1)[:, None, :]
    reach = np.abs(relative).max() * 1.05
    axes[1].set(
        xlim=(-reach, reach),
        ylim=(-reach, reach),
        aspect="equal",
        xlabel="CM-relative x (km)",
        ylabel="CM-relative y (km)",
    )
    points = [
        ax.scatter(np.zeros(4), np.zeros(4), s=[60, 60, 22, 22], c=colors)
        for ax in axes
    ]
    lines = [ax.plot([], [], color="gray")[0] for ax in axes]
    heading = fig.suptitle("")
    indexes = np.linspace(0, len(t) - 1, 160).astype(int)

    def update(frame):
        j = indexes[frame]
        for point, line, data in zip(points, lines, [bodies, relative]):
            point.set_offsets(data[j])
            line.set_data(data[j, :2, 0], data[j, :2, 1])
        heading.set_text(
            f"Ideal periodic cycle · t={t[j]:.1f} min\nFixed midpoint orbit; no tidal torque"
        )
        return *points, *lines, heading

    animation = FuncAnimation(fig, update, frames=len(indexes), interval=60)
    animation.save(out / "cycle.gif", writer=PillowWriter(fps=16), dpi=95)
    plt.close(fig)
