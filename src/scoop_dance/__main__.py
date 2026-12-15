"""Reproduce orbit shooting, physical audits, and the fleet phasing study."""

import argparse
import json
import platform
from dataclasses import asdict
from pathlib import Path

import numpy as np
import scipy

from .cable import replay
from .fleet import study
from .paired import paired_study
from .physics import resonance
from .reel_control import endpoint, fly, solve_inner, solve_outer, summarize
from .render import fleet_figure, paired_figure, reel_cycle_figures, rotovator_figures
from .rotovator import (
    Inputs,
    Shot,
    TrajectoryViolation,
    constrained_search,
    diagnostics,
    loaded_reset,
    propagate,
    search,
)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=[
            "simulate",
            "optimize",
            "constrain",
            "fleet",
            "resonance",
            "cable",
            "paired",
            "reel-cycle",
            "tidal-cycle",
            "free-cycle",
        ],
    )
    parser.add_argument(
        "--config", type=Path, default=Path("configs/scoop_dance/rotovator.json")
    )
    parser.add_argument(
        "--out", type=Path, default=Path("results/scoop_dance/rotovator")
    )
    parser.add_argument("--max-nfev", type=int, default=150)
    parser.add_argument("--animate", action="store_true")
    args = parser.parse_args()
    if args.action in ("reel-cycle", "tidal-cycle", "free-cycle"):
        name = args.action.replace("-", "_")
        if args.config == Path("configs/scoop_dance/rotovator.json"):
            args.config = Path(f"configs/scoop_dance/{name}.json")
        if args.out == Path("results/scoop_dance/rotovator"):
            args.out = Path(f"results/scoop_dance/{name}")
    args.out.mkdir(parents=True, exist_ok=True)
    config = json.loads(args.config.read_text())
    inputs = Inputs(**config["inputs"])
    metadata = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "config": str(args.config),
        "equal_mass_halves": True,
    }
    write_json(args.out / "config.json", config)
    write_json(args.out / "metadata.json", metadata)
    if args.action == "free-cycle":
        from .free_cycle import refine_orbit, shoot
        from .free_cycle import summarize as summarize_free
        from .render import free_cycle_figures

        cycle, solver = refine_orbit(
            inputs,
            config["coordinates"],
            config.get("turns", 2),
            config.get("profile", "smooth"),
        )
        report, arrays = summarize_free(cycle)
        report["solver"] = solver
        report["inputs"] = asdict(inputs)
        convergence = []
        for tolerance, step in [
            (2e-9, 60.0),
            (2e-10, 30.0),
            (2e-12, 10.0),
            (1e-12, 5.0),
        ]:
            case = shoot(
                inputs,
                cycle.coordinates,
                config.get("turns", 2),
                rtol=tolerance,
                max_step=step,
                tension_target=None,
                profile=config.get("profile", "smooth"),
            )
            convergence.append(
                {
                    "rtol": tolerance,
                    "max_step_s": step,
                    "catch_position_error_m": float(
                        np.linalg.norm(case.catch_error[:2])
                    ),
                    "catch_velocity_error_m_s": float(
                        np.linalg.norm(case.catch_error[2:])
                    ),
                    "shooting_residual_norm": float(np.linalg.norm(case.residual)),
                }
            )
        report["fixed_control_convergence"] = convergence
        write_json(args.out / "summary.json", report)
        write_json(args.out / "solution.json", {"inputs": asdict(inputs), **solver})
        np.savez_compressed(args.out / "trajectory.npz", **arrays)
        free_cycle_figures(report, arrays, args.out, args.animate)
        print(
            json.dumps(
                {
                    k: report[k]
                    for k in (
                        "status",
                        "continuous_total_thrust_N",
                        "minimum_tension_N",
                        "peak_spool_acceleration_m_s2",
                        "full_cycle_position_error_m",
                    )
                },
                indent=2,
            )
        )
        return
    if args.action == "tidal-cycle":
        from .render import tidal_cycle_figures
        from .tidal import audit, candidate, integrate_rotor, refine

        reports = []
        selected = None
        for branch in config["branches"]:
            flight, rotor, solver = refine(
                inputs,
                branch["seed"],
                strengths=config.get("strengths", [1.0]),
                turns=branch["turns"],
            )
            rotor = integrate_rotor(
                inputs,
                rotor.plan,
                flight.initial_spin_rad_s,
                rtol=2e-12,
                max_step=7.5,
                cells=3,
            )
            report, arrays = audit(flight, rotor, solver)
            report["full_rotations_per_half_orbit"] = branch["turns"]
            reports.append(report)
            if branch["turns"] == config["selected_turns"]:
                selected = (flight, rotor, report, arrays)
        flight, rotor, report, arrays = selected
        # Fixed coordinates, independent numerical precision; no re-fitting.
        convergence = []
        for tolerance, step in [(2e-9, 60), (2e-10, 30), (2e-11, 15), (2e-12, 7.5)]:
            f, p, _ = candidate(
                inputs,
                report["solver"]["coordinates"],
                rtol=tolerance,
                max_step=step,
                turns=config["selected_turns"],
            )
            p = integrate_rotor(
                inputs,
                p.plan,
                f.initial_spin_rad_s,
                rtol=tolerance,
                max_step=step,
                cells=3,
            )
            error = f.sol.y[:4, -1] - endpoint(inputs, p, f.flight_s)
            convergence.append(
                {
                    "rtol": tolerance,
                    "max_step_s": step,
                    "catch_position_error_m": float(np.linalg.norm(error[:2])),
                    "catch_velocity_error_m_s": float(np.linalg.norm(error[2:])),
                }
            )
        report["fixed_control_convergence"] = convergence
        write_json(args.out / "branches.json", reports)
        write_json(args.out / "summary.json", report)
        write_json(
            args.out / "solution.json",
            {
                "inputs": asdict(inputs),
                "coordinates": report["solver"]["coordinates"],
                "turns": config["selected_turns"],
            },
        )
        np.savez_compressed(args.out / "trajectory.npz", **arrays)
        tidal_cycle_figures(report, arrays, args.out, args.animate)
        print(
            json.dumps(
                {
                    k: report[k]
                    for k in (
                        "status",
                        "circular_reference_cycle_closed",
                        "minimum_tension_N",
                        "peak_support_force_N",
                        "events",
                    )
                },
                indent=2,
            )
        )
        return
    if args.action == "reel-cycle":
        flight, outer = solve_outer(
            inputs,
            config["release_radius_m"],
            config.get("outer_seed"),
        )
        branches = []
        selected = None
        for turns in config.get("extra_turns", [0, 1, 2, 3]):
            try:
                plan, _ = solve_inner(
                    flight.release_radius_m,
                    flight.initial_spin_rad_s,
                    flight.initial_angle_rad,
                    flight.capture_phase_s,
                    flight.half_period_s,
                    flight.target_position_m,
                    flight.target_velocity_m_s,
                    inputs.acceleration_limit_m_s2,
                    extra_turns=turns,
                )
                report, arrays = summarize(flight, plan, turns, outer)
                branches.append(report)
                if report["idealized_cycle_closed"] and turns == config.get(
                    "selected_extra_turns", 0
                ):
                    selected = (plan, report, arrays)
            except ValueError as error:
                branches.append(
                    {
                        "extra_turns": turns,
                        "idealized_cycle_closed": False,
                        "reason": str(error),
                    }
                )
        write_json(args.out / "branches.json", branches)
        if selected is None:
            raise RuntimeError(
                "Requested winding branch did not close; see branches.json"
            )
        plan, report, arrays = selected
        convergence = []
        for tolerance, step in [
            (2e-9, 60.0),
            (2e-10, 30.0),
            (2e-11, 15.0),
            (2e-12, 7.5),
        ]:
            check = fly(
                inputs,
                flight.release_radius_m,
                flight.initial_spin_rad_s,
                flight.initial_angle_rad,
                flight.capture_phase_s,
                flight.reference_drag_m_s2,
                rtol=tolerance,
                max_step=step,
            )
            error = check.sol.y[:4, -1] - endpoint(inputs, plan, flight.flight_s)
            convergence.append(
                {
                    "rtol": tolerance,
                    "max_step_s": step,
                    "catch_position_error_m": float(np.linalg.norm(error[:2])),
                    "catch_velocity_error_m_s": float(np.linalg.norm(error[2:])),
                    "perigee_altitude_m": check.perigee_altitude_m,
                    "collection_impulse_Ns": float(check.sol.y[4, -1]),
                }
            )
        report["fixed_control_convergence"] = convergence
        report["inputs"] = asdict(inputs)
        write_json(args.out / "summary.json", report)
        write_json(
            args.out / "solution.json",
            {
                "inputs": asdict(inputs),
                "release_radius_m": flight.release_radius_m,
                "outer_coordinates": outer["coordinates"],
                "hold_radius_m": plan.hold_radius_m,
                "intercept_radius_m": plan.intercept_radius_m,
            },
        )
        np.savez_compressed(args.out / "trajectory.npz", **arrays)
        reel_cycle_figures(report, arrays, branches, args.out, args.animate)
        print(json.dumps(report, indent=2))
        return
    if args.action == "paired":
        report, arrays = paired_study(inputs, arm_m=config.get("paired_arm_m", 70000.0))
        write_json(args.out / "summary.json", report)
        np.savez_compressed(args.out / "trajectory.npz", **arrays)
        paired_figure(report, arrays, args.out)
        print(json.dumps(report, indent=2))
        return
    if args.action == "fleet":
        rows, trajectories = study(
            inputs.mother_mass_kg,
            inputs.center_altitude_m,
            inputs.collection_impulse_Ns,
            inputs.perigee_altitude_m,
        )
        write_json(args.out / "summary.json", rows)
        for name, data in trajectories.items():
            np.savez_compressed(args.out / f"{name}.npz", **data)
        fleet_figure(trajectories, args.out)
        print(json.dumps(rows, indent=2))
        return
    if args.action == "resonance":
        rows = [
            dict(
                mother_turns=p,
                scoop_turns=q,
                status="IDEALIZED_ONLY",
                **resonance(p, q, inputs.perigee_altitude_m),
            )
            for p, q in [(2, 3), (3, 4), (4, 5)]
        ]
        write_json(args.out / "summary.json", rows)
        print(json.dumps(rows, indent=2))
        return
    if args.action == "cable":
        rows = []
        for stiffness in (1000.0, 5000.0, 25000.0):
            report, arrays = replay(inputs, Shot(**config["shot"]), stiffness=stiffness)
            np.savez_compressed(args.out / f"cable_{stiffness:g}.npz", **arrays)
            rows.append(report)
        write_json(args.out / "summary.json", rows)
        print(json.dumps(rows, indent=2))
        return
    if args.action == "optimize":
        records = search(
            inputs, seeds=config.get("search_seeds"), max_nfev=args.max_nfev
        )
        write_json(args.out / "search.json", records)
        shot = Shot(**records[0]["shot"])
    elif args.action == "constrain":
        record = constrained_search(
            inputs, Shot(**config["shot"]), max_nfev=args.max_nfev
        )
        write_json(args.out / "search.json", record)
        inputs, shot = Inputs(**record["inputs"]), Shot(**record["shot"])
    else:
        shot = Shot(**config["shot"])
    convergence = []
    for rtol, step in [(2e-9, 40.0), (2e-10, 20.0), (2e-11, 10.0)]:
        try:
            sol, times, states = propagate(
                inputs, shot, rtol=rtol, max_step=step, samples=1601
            )
        except TrajectoryViolation as error:
            write_json(
                args.out / "summary.json",
                {"status": "CONSTRAINT_VIOLATION", "reason": str(error)},
            )
            return
        except RuntimeError as error:
            write_json(
                args.out / "summary.json",
                {"status": "NUMERICAL_FAILURE", "reason": str(error)},
            )
            raise
        report, arrays = diagnostics(inputs, shot, sol, times, states)
        convergence.append(
            dict(
                rtol=rtol,
                max_step_s=step,
                **{
                    k: report[k]
                    for k in [
                        "encounter_position_error_m",
                        "encounter_speed_error_m_s",
                        "peak_tension_N",
                        "mother_min_altitude_m",
                        "energy_accounting_error_J",
                        "angular_momentum_accounting_error_kg_m2_s",
                    ]
                },
            )
        )
    report["convergence"] = convergence
    report["service_policy"] = "At the massive mothership half / tether tip"
    if report["encounter_closed"]:
        try:
            reset, reset_arrays = loaded_reset(inputs, shot, sol)
            report["loaded_reset"] = reset
            np.savez_compressed(args.out / "conditional_reset.npz", **reset_arrays)
        except ValueError as error:
            report["loaded_reset"] = {"unavailable": str(error)}
    write_json(args.out / "summary.json", report)
    write_json(
        args.out / "solution.json", {"inputs": asdict(inputs), "shot": asdict(shot)}
    )
    np.savez_compressed(args.out / "trajectory.npz", **arrays)
    rotovator_figures(report, arrays, args.out, args.animate)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
