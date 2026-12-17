"""Constrained shooting for periodic, tension-only cable profiles.

Search results are candidates. Acceptance requires the independent adaptive
propagation and full Cartesian audit in profile_cycle / free_cycle.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from .free_cycle import change_masses
from .native_profile import library
from .physics import RE
from .profile_cycle import unpack
from .rotovator import endpoints


@dataclass
class Shot:
    equations: np.ndarray
    margins: np.ndarray
    cartesian_cm_return_error: np.ndarray
    catch_error: np.ndarray
    perigee: np.ndarray
    grid: np.ndarray
    penalty_weights: np.ndarray


def evaluate(
    inputs,
    coordinates,
    turns=2,
    step=0.5,
    samples_per_stroke=9,
    base_strokes=None,
    continuation=1.0,
):
    """Native RK4 shooting with smooth, pointwise inequality margins.

    Returns dimensionless equations and margins (positive means feasible).
    Tension carries a 1 kN numerical margin, acceleration a 0.2% margin, and
    the mother altitude a 100 m margin. These do not replace the final audit.
    """
    z = np.asarray(coordinates, dtype=float)
    count = len(z) - 9
    if count < 6 or samples_per_stroke < 2:
        raise ValueError("Insufficient profile knots or constraint samples")
    if not 0 < continuation <= 1:
        raise ValueError("Continuation fraction must be in (0, 1]")
    # Intermediate fractions are artificial search models, never valid results:
    # scale collector mass/impulse/thrust and the differential Earth gravity.
    inputs, pair, plan, nominal_force, drag = unpack(inputs, z, base_strokes)
    H, delta = plan.half_period_s, plan.capture_phase_s
    rows = np.array(
        [
            np.r_[
                s.start_s,
                s.duration_s,
                s.coefficients,
                np.zeros(8 - len(s.coefficients)),
            ]
            for s in plan.strokes
        ]
    )
    m, ms = inputs.mother_mass_kg / 2, inputs.scoop_mass_kg * continuation
    R = np.linalg.norm(pair[:2])
    r0, rd0, _ = plan.local_state(0)
    _, _, rp, vp = endpoints(pair, m, m, 2 * r0, 2 * rd0)
    parameters = np.array(
        [
            m,
            ms,
            nominal_force * continuation,
            drag,
            inputs.lift_to_drag,
            inputs.perigee_altitude_m,
            inputs.scale_height_m,
        ]
    )
    collector = np.empty(7)
    perigee = np.empty(5)
    if library().collector(
        np.r_[rp, vp], H + delta, parameters, step, collector, perigee
    ):
        raise ValueError(
            "Require one atmospheric minimum on the complete collector sortie"
        )
    state = np.zeros(22)
    state[:6] = pair
    state[20:] = r0, rd0
    catch = None
    angular_impulse = 0.0
    grids = []
    weights = []
    for row in rows:
        attached = row[0] >= delta - 1e-7
        if attached and catch is None:
            rm, vm, _, _ = endpoints(state[:6], m, m, 2 * state[20], 2 * state[21])
            catch = -collector[:4] - np.r_[rm, vm]
            state[:6] = change_masses(
                state[:6], (m, m), (m + ms, m), (2 * state[20], 2 * state[21])
            )
        state[14:20] = 0.0
        end = np.empty(22)
        grid = np.empty((samples_per_stroke, 5))
        status = library().gravity_flow_grid(
            state,
            np.ascontiguousarray(row),
            parameters,
            step,
            -1,
            int(attached),
            continuation,
            samples_per_stroke,
            end,
            grid,
        )
        if status:
            raise ValueError("Mother trajectory crossed the integration guard")
        state = end
        angular_impulse += end[18]
        grids.append(grid)
        weight = np.full(samples_per_stroke, row[1] * count / H)
        weight[[0, -1]] *= 0.5
        weights.append(weight)
    bare = change_masses(state[:6], (m + ms, m), (m, m), (2 * state[20], 2 * state[21]))
    cm_return = bare[:4] + pair[:4]
    equations = np.r_[
        cm_return[:2] / 1e5,
        cm_return[2] / 100,
        (collector[6] + angular_impulse)
        / (inputs.collection_impulse_Ns * continuation * R),
        bare[4] - pair[4] + 2 * np.pi * turns,
        (bare[5] - pair[5]) * 1000 / continuation,
        catch[:2] / 1e5,
        catch[2:] / 100,
        (np.linalg.norm(perigee[1:3]) - RE - inputs.perigee_altitude_m) / 1e5,
        collector[4] / (inputs.collection_impulse_Ns * continuation) - 1,
    ]
    grid = np.vstack(grids)
    margins = np.r_[
        (grid[:, 2] - 1000.0) / 1e6,
        0.998 * inputs.acceleration_limit_m_s2 - grid[:, 1],
        0.998 * inputs.acceleration_limit_m_s2 + grid[:, 1],
        (grid[:, 0] - inputs.mother_floor_m - 100.0) / 1e5,
        (H - delta - inputs.service_time_s) / 300,
    ]
    # A catch can split a spline interval arbitrarily close to a knot. Weight
    # that short interval by its duration, so it does not acquire a finite
    # penalty merely from having its own sample grid. Raw margins still gate
    # acceptance, including at the catch itself.
    penalty_weights = np.r_[np.tile(np.concatenate(weights), 4), 1.0]
    return Shot(equations, margins, cm_return, catch, perigee, grid, penalty_weights)


def solve(
    inputs,
    seed,
    turns=2,
    max_nfev=100,
    callback=None,
    step=2.0,
    workers=4,
    base_strokes=None,
    continuation=1.0,
    tolerance=1e-8,
    samples_per_stroke=9,
):
    """Sequential convex corrections of closure and pointwise cable limits.

    Linearize the *unclipped* physical margins. The inner problem then resolves
    which tension/acceleration limits are active as the proposed step changes.
    Differentiating an aggregate violation norm instead discards this curvature.
    Every step is checked against the nonlinear propagated trajectory, and the
    trust region shrinks when that prediction is poor. A successful fit is still
    only a candidate for the independent adaptive and Cartesian audits.

    max_nfev counts outer corrections, each of which needs numerical derivatives.
    """
    from scipy.optimize import OptimizeResult

    z = np.array(seed, dtype=float, copy=True)
    count = len(z) - 9
    lower = np.r_[
        [-20, -20, -20, -10, 0.500001, 0.11, -5, 0, 2],
        [-2.0 if base_strokes else 0.02] * count,
    ]
    upper = np.r_[
        [20, 20, 20, 10, 1.65, 0.998, 0, 10, 20],
        [2.0 if base_strokes else 10.0] * count,
    ]
    # Avoid a zero-duration capture split in the initial numerical Jacobian.
    joins = np.r_[np.arange(count) / count, [b["start"] for b in (base_strokes or [])]]
    if np.min(abs(joins - z[5])) < 1e-7:
        z[5] += 1e-4
    maximum_samples = samples_per_stroke * (count + max(1, len(base_strokes or [])))
    trust = 0.01
    evaluations = 0
    history = []

    def calculate(x):
        nonlocal evaluations
        evaluations += 1
        shot = evaluate(
            inputs, x, turns, step, samples_per_stroke, base_strokes, continuation
        )
        groups = shot.margins[:-1].reshape(4, -1)
        weights = shot.penalty_weights[:-1].reshape(4, -1)
        padding = ((0, 0), (0, maximum_samples - groups.shape[1]))
        margins = np.r_[
            np.pad(groups, padding, constant_values=1.0).ravel(), shot.margins[-1]
        ]
        weights = np.r_[np.pad(weights, padding).ravel(), shot.penalty_weights[-1]]
        return shot.equations, margins, np.sqrt(weights / samples_per_stroke)

    message = "Correction budget exhausted"
    with ThreadPoolExecutor(max_workers=workers) as executor:

        def derivatives(x):
            h = 1e-6
            probes = []
            for j in range(len(x)):
                plus, minus = x.copy(), x.copy()
                plus[j] += h
                minus[j] -= h
                probes.extend([plus, minus])

            def values(p):
                eq, margins, _ = calculate(p)
                return np.r_[eq, margins]

            samples = np.array(list(executor.map(values, probes)))
            return ((samples[::2] - samples[1::2]) / (2 * h)).T

        for iteration in range(max_nfev):
            eq, margins, weights = calculate(z)
            residual = np.r_[eq, weights * np.minimum(margins, 0.0)]
            value = residual @ residual
            record = {
                "iteration": iteration,
                "residual_norm": float(np.sqrt(value)),
                "equation_norm": float(np.linalg.norm(eq)),
                "minimum_scaled_margin": float(margins.min()),
                "continuation": continuation,
                "trust_radius": trust,
            }
            history.append(record)
            if callback is not None:
                callback(z.copy(), record)
            if np.sqrt(value) < tolerance:
                message = "Candidate closes and satisfies sampled margins; independent audit required"
                break
            jac = derivatives(z)
            je, jm = jac[:12], jac[12:]
            for attempt in range(10):

                def model(d, eq=eq, je=je, weights=weights, margins=margins, jm=jm):
                    return np.r_[
                        eq + je @ d, weights * np.minimum(margins + jm @ d, 0.0)
                    ]

                def model_jacobian(d, je=je, weights=weights, margins=margins, jm=jm):
                    return np.vstack(
                        [je, weights[:, None] * jm * (margins + jm @ d < 0)[:, None]]
                    )

                fit = least_squares(
                    model,
                    np.zeros(len(z)),
                    jac=model_jacobian,
                    bounds=(
                        np.maximum(-trust, lower - z),
                        np.minimum(trust, upper - z),
                    ),
                    max_nfev=100,
                    ftol=1e-12,
                    xtol=1e-12,
                    gtol=1e-11,
                )
                proposed = z + fit.x
                try:
                    e, m, w = calculate(proposed)
                    actual = np.linalg.norm(np.r_[e, w * np.minimum(m, 0.0)]) ** 2
                except ValueError:
                    actual = np.inf
                # Correct nonlinear curvature with the same Jacobian before
                # shrinking the trust region. This allows useful motion along
                # the closed-cycle family instead of rejecting every long step.
                for correction in range(3):
                    if not np.isfinite(actual) or actual < tolerance**2:
                        break

                    def correction_model(d, e=e, je=je, w=w, m=m, jm=jm):
                        return np.r_[e + je @ d, w * np.minimum(m + jm @ d, 0.0)]

                    def correction_jacobian(d, je=je, w=w, m=m, jm=jm):
                        return np.vstack(
                            [je, w[:, None] * jm * (m + jm @ d < 0)[:, None]]
                        )

                    offset = proposed - z
                    correction_lower = np.maximum.reduce(
                        [
                            -trust - offset,
                            np.full(len(z), -trust / 2),
                            lower - proposed,
                        ]
                    )
                    correction_upper = np.minimum.reduce(
                        [
                            trust - offset,
                            np.full(len(z), trust / 2),
                            upper - proposed,
                        ]
                    )
                    if np.any(correction_lower >= correction_upper):
                        break
                    corrected = least_squares(
                        correction_model,
                        np.clip(np.zeros(len(z)), correction_lower, correction_upper),
                        jac=correction_jacobian,
                        bounds=(correction_lower - 1e-14, correction_upper + 1e-14),
                        max_nfev=60,
                        ftol=1e-10,
                        xtol=1e-10,
                        gtol=1e-10,
                    )
                    candidate = proposed + corrected.x
                    try:
                        e2, m2, w2 = calculate(candidate)
                        improved = (
                            np.linalg.norm(np.r_[e2, w2 * np.minimum(m2, 0.0)]) ** 2
                        )
                    except ValueError:
                        break
                    if improved >= actual:
                        break
                    proposed, actual = candidate, improved
                    e, m, w = e2, m2, w2
                predicted = fit.fun @ fit.fun
                ratio = (value - actual) / max(value - predicted, 1e-20)
                if ratio > 0.05 and actual < value - max(value * 1e-12, 1e-24):
                    z = proposed
                    if ratio > 0.8:
                        trust = min(0.05, trust * 1.5)
                    elif ratio < 0.25:
                        trust *= 0.5
                    break
                trust *= 0.4
            else:
                message = "No improving nonlinear correction within the trust region"
                break
    eq, margins, weights = calculate(z)
    residual = np.r_[eq, weights * np.minimum(margins, 0.0)]
    return OptimizeResult(
        x=z,
        fun=residual,
        success=np.linalg.norm(residual) < tolerance,
        message=message,
        nfev=evaluations,
        nit=len(history),
        history=history,
        continuation=continuation,
    )
