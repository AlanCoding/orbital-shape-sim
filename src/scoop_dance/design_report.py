"""Reproduce the metrics and diagram used by the overview and numerical study.

Run after generating the cycle reports. This reads archived results and
replays the ideal collector; it does not re-optimize or overwrite either model.
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .collection_metrics import collection_pass
from .physics import MU, RE, atmosphere, gravity, kepler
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
    ideal_summary = read("reel_cycle/summary.json")
    minimum_span = 2 * ideal_summary["hold_radius_m"]
    maximum_span = ideal_summary["maximum_full_diameter_m"]
    ideal["tether_geometry"] = {
        "status": "IDEAL_STAGE_ONLY",
        "minimum_deployed_full_span_m": minimum_span,
        "maximum_deployed_full_span_m": maximum_span,
        "release_full_span_m": 2 * ideal_summary["release_radius_m"],
        "catch_full_span_m": 2 * ideal_summary["intercept_radius_m"],
        "total_span_adjustment_m": maximum_span - minimum_span,
        "travel_per_end_if_shared_equally_m": (maximum_span - minimum_span) / 2,
        "accelerating_cable": "The actively reeled barbell cable itself",
        "spool_requirement": "Powered payout/reel-in; no separate collector acceleration cable modeled",
        "manufactured_cable_length_including_reserve_m": None,
    }
    profiles = {}
    ideal["collection"], profiles["rotovator_ideal"] = collection_pass(
        f.sol.sol, f.perigee_time_s, 0.0, f.flight_s
    )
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
        "release_relative_speed_m_s": float(dv),
        "catch_relative_speed_m_s": float(dv),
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
            release_catch_carrier_relative_speed_m_s=float(n * row["length_m"]),
            release_relative_speed_m_s=float(n * row["length_m"]),
            release_speed_reference="Upper mothership",
            catch_relative_speed_m_s=0.0,
            catch_speed_reference="Lower catcher tip",
            perigee_inertial_speed_m_s=float(np.sqrt(MU * (2 / rp - 1 / a))),
            lower_tip_support_acceleration_m_s2=float(MU / ra**2 - n * n * ra),
            repeat_time_s=row["mother_turns"] * row["mother_period_s"],
            attached_hold_time_s=row["mother_period_s"],
            release_to_release_time_s=(row["mother_turns"] + 1)
            * row["mother_period_s"],
            finite_mass_ratio=None,
            collection_impulse_Ns=0.0,
        )
        row["exchange_hardware"] = {
            "support_tether_deployed_length_m": row["length_m"],
            "vacuum_tip_velocity_correction_m_s": 0.0,
            "drag_loaded_accelerating_cable_length_m": None,
            "drag_loaded_spool_stroke_m": None,
            "spool_requirement": "For cable-based energy restoration, allow a tip release/reset accelerating cable and powered spool; not sized by this vacuum seed. Matched capture needs no braking stroke.",
            "manufactured_support_cable_length_including_reserve_m": None,
        }
        vp = row["perigee_inertial_speed_m_s"]

        def vacuum_state(t, vp=vp, rp=rp):
            r, v = kepler([rp, 0.0], [0.0, vp], t)
            return np.r_[r, v]

        key = f"slippage_{row['mother_turns']}_{row['scoop_turns']}"
        row["collection"], profiles[key] = collection_pass(
            vacuum_state, 0.0, -row["scoop_period_s"] / 2, row["scoop_period_s"] / 2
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
    direct_metrics = base / "concepts/direct_metrics.json"
    if direct_metrics.exists():
        result["direct_vacuum_seed"] = direct
        result["direct"] = read("concepts/direct_metrics.json")
        from .direct_cycle import Inputs as DirectInputs
        from .direct_cycle import flight as direct_flight

        config = read("concepts/direct_solution.json")
        _, sol, peri, _ = direct_flight(
            DirectInputs(**config["inputs"]), config["coordinates"]
        )
        result["direct"]["collection"], profiles["direct"] = collection_pass(
            sol.sol, peri[0], 0.0, sol.t[-1]
        )
        result["direct"]["exchange_hardware"] = {
            "permanent_support_tether_modeled": False,
            "launch_guide_travel_m": result["direct"]["events"]["release"][
                "stroke_length_m"
            ],
            "capture_guide_travel_m": result["direct"]["events"]["catch"][
                "stroke_length_m"
            ],
            "accelerating_cable_length_m": None,
            "spool_stroke_m": None,
            "initial_separation_pole_length_m": None,
            "spool_requirement": "Powered accelerating/capture cable spool for the proposed pole/tether exchange; guide travel is not a solved cable payout",
        }
    profile_summary = base / "profile_cycle/summary.json"
    if profile_summary.exists():
        result["profile_cycle"] = read("profile_cycle/summary.json")
        result["selected_rotovator"] = (
            "profile_cycle"
            if result["profile_cycle"]["verified_cycle"]
            else "unresolved"
        )
    out = base / "design_report"
    out.mkdir(exist_ok=True)
    (out / "collection_profiles.json").write_text(
        json.dumps(
            {
                "atmosphere": "Equatorial rigid corotation, no winds; inertial velocity minus atmospheric velocity",
                "reporting_ceiling_m": 100000.0,
                "status": {
                    "direct": "Drag-loaded flight; prescribed carrier and guides",
                    "rotovator_ideal": "Drag-loaded collector flight; ideal rotor stage, not a verified full tidal cycle",
                    "slippage": "Vacuum geometric seeds; collection drag not included",
                },
                "profiles": profiles,
            },
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
    (out / "metrics.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), layout="constrained")
    for ax, title in zip(
        axes,
        [
            "1. Direct push and catch",
            "2. Equal-mass rotovator",
            "3. Tidal tether\nOrbital slippage resonance",
        ],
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
    axes[0].text(0, -0.1, "Guided stroke + drag\nprescribed carrier", ha="center")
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
    fig.suptitle("Multi-craft scoop rendezvous · schematic, not to scale")
    for ext in ["png", "svg"]:
        fig.savefig(out / f"architectures.{ext}", dpi=160)
        if ext == "svg":
            path = out / "architectures.svg"
            path.write_text(
                "\n".join(line.rstrip() for line in path.read_text().splitlines())
                + "\n"
            )
    plt.close(fig)
    return result


if __name__ == "__main__":
    build()
