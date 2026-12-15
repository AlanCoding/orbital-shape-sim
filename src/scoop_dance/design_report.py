"""Reproduce the metrics and diagram used by the overview and numerical study.

Run after `python -m scoop_dance free-cycle`. This reads archived results and
replays the ideal collector; it does not re-optimize or overwrite either model.
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .physics import MU, RE, atmosphere, gravity
from .reel_control import circle, fly, solve_inner
from .rotovator import Inputs
from .tidal import event_metrics, integrate_rotor


def build(root=Path(".")):
    base = root / "results/scoop_dance"

    def read(name):
        return json.loads((base / name).read_text())

    s = read("reel_cycle/solution.json")
    c = Inputs(**s["inputs"])
    w, phi, fraction, logdrag = s["outer_coordinates"]
    f = fly(
        c,
        s["release_radius_m"],
        w * 0.001,
        phi,
        fraction * c.period / 2,
        10**logdrag,
        rtol=2e-11,
        max_step=15,
    )
    plan, _ = solve_inner(
        f.release_radius_m,
        f.initial_spin_rad_s,
        phi,
        f.capture_phase_s,
        f.half_period_s,
        f.target_position_m,
        f.target_velocity_m_s,
        c.acceleration_limit_m_s2,
    )
    ideal = {"events": event_metrics(f, plan)}
    tidal_replay = integrate_rotor(c, plan, f.initial_spin_rad_s, cells=3)
    ideal["unretuned_tides"] = {
        "first_catch_angle_change_deg": float(
            np.degrees(
                tidal_replay.state(f.capture_phase_s)[3]
                - plan.state(f.capture_phase_s)[3]
            )
        ),
        "half_orbit_spin_change_rad_s": float(
            tidal_replay.state(f.half_period_s)[4] - f.initial_spin_rad_s
        ),
        "events": event_metrics(f, tidal_replay),
    }
    ts = np.linspace(0, f.flight_s, 4001)
    yy = f.sol.sol(ts).T
    ideal["peak_collector_aerodynamic_acceleration_m_s2"] = float(
        max(
            np.linalg.norm(
                atmosphere(
                    y[:2],
                    y[2:4],
                    f.reference_drag_m_s2,
                    c.lift_to_drag,
                    c.perigee_altitude_m,
                    c.scale_height_m,
                )[0]
            )
            for y in yy
        )
    )
    loads = []
    proxy = []
    for t in np.linspace(f.capture_phase_s, f.half_period_s, 1201):
        r, _rate, a, phi, w = plan.state(t)
        u = np.array([np.cos(phi), np.sin(phi)])
        R, _ = circle(c, t)
        # Collector B is attached to the negative end in this half-cell.
        qdd = (a - r * w * w) * u
        loads.append(np.linalg.norm(gravity(R) - qdd - gravity(R - r * u)))
        proxy.append(abs(r * w * w - a))
    ideal["attached_required_nongrav_with_full_gravity_m_s2"] = float(max(loads))
    ideal["attached_torque_free_radial_load_proxy_m_s2"] = float(max(proxy))
    # Direct-toss, vacuum equal-period seed: carrier and collector have same a.
    R = RE + 200000.0
    rp = RE + 85000.0
    a = R
    e = 1 - rp / a
    vc = np.sqrt(MU / R)
    vt = vc * np.sqrt(1 - e * e)
    vr = -vc * e
    dv = np.hypot(vr, vt - vc)
    direct = {
        "status": "VACUUM_GEOMETRY_ONLY",
        "carrier_altitude_m": 200000.0,
        "period_s": float(2 * np.pi * np.sqrt(R**3 / MU)),
        "perigee_altitude_m": 85000.0,
        "apogee_altitude_m": float(a * (1 + e) - RE),
        "release_inertial_speed_m_s": float(vc),
        "rendezvous_relative_speed_m_s": float(dv),
        "perigee_inertial_speed_m_s": float(np.sqrt(MU * (2 / rp - 1 / a))),
        "assumed_pusher_acceleration_m_s2": 0.980665,
        "constant_acceleration_time_estimate_s": float(dv / 0.980665),
        "constant_acceleration_stroke_estimate_m": float(dv**2 / (2 * 0.980665)),
        "collection_impulse_Ns": 0.0,
        "finite_mass_ratio": None,
    }
    resonances = read("resonance/summary.json")
    for row in resonances:
        R, ra = row["mother_radius_m"], row["apogee_radius_m"]
        a = (rp + ra) / 2
        n = np.sqrt(MU / R**3)
        row.update(
            release_catch_inertial_speed_m_s=float(n * ra),
            release_catch_tip_relative_speed_m_s=0.0,
            perigee_inertial_speed_m_s=float(np.sqrt(MU * (2 / rp - 1 / a))),
            lower_tip_support_acceleration_m_s2=float(MU / ra**2 - n * n * ra),
            repeat_time_s=row["mother_turns"] * row["mother_period_s"],
            finite_mass_ratio=None,
            collection_impulse_Ns=0.0,
        )
    earlier = {}
    for name in ["paired", "rejected_encounter", "constrained_attempt"]:
        arrays = np.load(base / name / "trajectory.npz")
        velocities = arrays["velocities_m_s"]
        collectors = range(2, 4) if name == "paired" else [2]
        earlier[name] = {
            "release_inertial_speeds_m_s": [
                float(np.linalg.norm(velocities[0, i])) for i in collectors
            ],
            "end_epoch_inertial_speeds_m_s": [
                float(np.linalg.norm(velocities[-1, i])) for i in collectors
            ],
            "peak_free_collector_nongrav_accelerations_m_s2": [
                float(arrays["acceleration_m_s2"][:, i].max()) for i in collectors
            ],
        }
    result = {
        "ideal": ideal,
        "tidal": read("tidal_cycle/summary.json"),
        "free_cycle": read("free_cycle/summary.json"),
        "direct": direct,
        "resonance": resonances,
        "earlier": earlier,
        "mass_ratios": {
            "total_mother_to_one_collector": 10.0,
            "half_mother_to_one_collector": 5.0,
            "total_mother_to_both_collectors": 5.0,
        },
    }
    out = base / "design_report"
    out.mkdir(exist_ok=True)
    (out / "metrics.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), layout="constrained")
    for ax, title in zip(
        axes, ["1. Direct pusher", "2. Equal-mass rotovator", "3. Resonant lower tip"]
    ):
        ax.set(xlim=(-2, 2), ylim=(-1.2, 2.2), aspect="equal", title=title)
        ax.axis("off")
        ax.add_patch(plt.Circle((0, -2.3), 2, color="#e0e9f0"))
        ax.text(0, -0.85, "Earth", ha="center", color="#52677a")
    axes[0].plot([-0.8, 0.1], [0.8, 0.8], lw=5, color="#277da8")
    axes[0].scatter([-0.8], [0.8], s=250, color="#277da8")
    axes[0].scatter([0.2], [0.8], s=60, color="#a83555")
    axes[0].annotate(
        "finite acceleration\nover a finite stroke",
        xy=(0, 0.8),
        xytext=(-1.8, 1.6),
        arrowprops={"arrowstyle": "->"},
    )
    axes[0].text(0, -0.1, "Vacuum seed only", ha="center")
    axes[1].plot([-1, 1], [0.2, 1.4], color="#667788", lw=2)
    axes[1].scatter([-1, 1], [0.2, 1.4], s=190, color="#277da8")
    axes[1].scatter([-0.85, 1.15], [0.3, 1.5], s=45, color="#a83555")
    axes[1].text(0, 1.85, "2 × 2,500 t mother halves", ha="center")
    axes[1].text(0, -0.1, "2 × 500 t collectors\nvariable cable length", ha="center")
    axes[2].plot([0, 0], [0.35, 1.6], color="#667788", lw=2)
    axes[2].scatter([0], [1.6], s=250, color="#277da8")
    axes[2].scatter([0], [0.35], s=60, color="#a83555")
    axes[2].annotate(
        "gravity-gradient\nlower catcher",
        xy=(0, 0.35),
        xytext=(0.4, 0.9),
        arrowprops={"arrowstyle": "->"},
    )
    axes[2].text(0, -0.1, "2:3, 3:4, 4:5\nmultiple collector orbits", ha="center")
    fig.suptitle("V2 orbital architectures · schematic, not to scale")
    for ext in ["png", "svg"]:
        fig.savefig(out / f"architectures.{ext}", dpi=160)
    plt.close(fig)
    return result


if __name__ == "__main__":
    build()
