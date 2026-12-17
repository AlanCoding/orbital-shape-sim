"""Search or independently verify a periodic tension-only rotovator profile.

Examples (from the repository root)::

    PYTHONPATH=src python -m scoop_dance.profile_run search
    PYTHONPATH=src python -m scoop_dance.profile_run verify --config solution.json --animate

Only continuation=1 uses the requested physical masses and gravity. Saved
intermediate stages are search checkpoints, not accepted spacecraft designs.
"""

import argparse
import json
import platform
from dataclasses import asdict
from pathlib import Path

import numpy as np
import scipy

from .free_cycle import summarize
from .profile_cycle import propagate
from .profile_search import solve
from .render import free_cycle_figures
from .rotovator import Inputs


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def verify(config, out, animate=False):
    if config.get("continuation", 1.0) != 1.0:
        raise ValueError(
            "An intermediate continuation model is not a physical solution"
        )
    inputs = Inputs(**config["inputs"])
    cycle = propagate(
        inputs,
        config["coordinates"],
        config["turns"],
        base_strokes=config.get("base_strokes"),
    )
    report, arrays = summarize(cycle)
    report["inputs"] = asdict(cycle.inputs)
    report["control_family"] = "periodic C2 spline correction to saved ideal program"
    convergence = []
    for tolerance, step in [(2e-10, 30.0), (2e-12, 7.5), (1e-12, 3.0)]:
        check = propagate(
            inputs,
            config["coordinates"],
            config["turns"],
            rtol=tolerance,
            max_step=step,
            base_strokes=config.get("base_strokes"),
        )
        convergence.append(
            {
                "rtol": tolerance,
                "max_step_s": step,
                "catch_position_error_m": float(np.linalg.norm(check.catch_error[:2])),
                "catch_velocity_error_m_s": float(
                    np.linalg.norm(check.catch_error[2:])
                ),
                "shooting_residual_norm": float(np.linalg.norm(check.residual)),
            }
        )
    report["fixed_control_convergence"] = convergence
    out.mkdir(parents=True, exist_ok=True)
    write(out / "solution.json", config)
    write(out / "summary.json", report)
    write(
        out / "metadata.json",
        {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        },
    )
    np.savez_compressed(out / "trajectory.npz", **arrays)
    free_cycle_figures(report, arrays, out, animate)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["search", "verify"])
    parser.add_argument(
        "--config", type=Path, default=Path("configs/scoop_dance/profile_search.json")
    )
    parser.add_argument(
        "--out", type=Path, default=Path("results/scoop_dance/profile_cycle")
    )
    parser.add_argument("--max-iterations", type=int, default=200)
    parser.add_argument("--animate", action="store_true")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    args.out.mkdir(parents=True, exist_ok=True)
    if args.action == "search":
        inputs = Inputs(**config["inputs"])
        coordinates = np.array(config["coordinates"])
        stages = config.get("continuation_stages", [config.get("continuation", 1.0)])
        if not stages or stages[-1] != 1.0 or any(not 0 < f <= 1 for f in stages):
            raise ValueError("Continuation must end at full physical strength")
        for fraction in stages:

            def progress(z, record, fraction=fraction):
                print(json.dumps(record), flush=True)
                write(
                    args.out / "search_latest.json",
                    {
                        **config,
                        "coordinates": z.tolist(),
                        "continuation": fraction,
                        "search_status": record,
                        "verified_cycle": False,
                    },
                )

            fit = solve(
                inputs,
                coordinates,
                config["turns"],
                max_nfev=args.max_iterations,
                callback=progress,
                base_strokes=config.get("base_strokes"),
                continuation=fraction,
            )
            coordinates = fit.x
            stage = {
                **config,
                "coordinates": coordinates.tolist(),
                "continuation": fraction,
                "equation_and_margin_residual_norm": float(np.linalg.norm(fit.fun)),
                "solver_history": fit.history,
                "verified_cycle": False,
            }
            write(args.out / f"stage_{fraction:.3f}.json", stage)
            if not fit.success:
                raise RuntimeError(
                    f"Continuation did not close at {fraction}: {fit.message}"
                )
        # Resolve margins on a denser grid and reduce integration error before
        # the independent adaptive replay. Search success never bypasses it.
        fit = solve(
            inputs,
            coordinates,
            config["turns"],
            max_nfev=args.max_iterations,
            step=0.25,
            samples_per_stroke=33,
            tolerance=1e-10,
            base_strokes=config.get("base_strokes"),
        )
        if not fit.success:
            raise RuntimeError("Dense full-gravity refinement did not converge")
        config = {**config, "coordinates": fit.x.tolist(), "continuation": 1.0}
        config.pop("continuation_stages", None)
    report = verify(config, args.out, args.animate)
    print(
        json.dumps(
            {
                k: report[k]
                for k in [
                    "status",
                    "minimum_tension_N",
                    "peak_spool_acceleration_m_s2",
                    "full_cycle_position_error_m",
                ]
            },
            indent=2,
        )
    )
    if not report["verified_cycle"]:
        raise SystemExit(
            "Candidate failed the independent physical audit; see summary.json"
        )


if __name__ == "__main__":
    main()
