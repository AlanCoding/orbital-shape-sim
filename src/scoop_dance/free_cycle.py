"""Freely moving, finite-mass two-collector rotovator shooting model.

The attached assembly's mass-weighted CM is a dynamic coordinate. Capture and
release only change its coordinate representation; endpoint positions and
velocities are continuous at a matched event. Each mother half supplies a fixed
continuous thrust magnitude along its own local prograde orbital tangent.
"""

from dataclasses import dataclass, replace
from itertools import pairwise

import numpy as np
from scipy.integrate import solve_ivp
from scipy.linalg import null_space, qr
from scipy.optimize import OptimizeResult, lsq_linear, root

from .physics import MU, RE, atmosphere, cross, gravity, normal, tether_tension
from .reel_control import ReelPlan, Stroke, transition_duration
from .rotovator import endpoints, pair_dynamics
from .tidal import ResetStroke


def change_masses(pair, old_masses, new_masses, line):
    """Change subsystem CM coordinates, preserving both physical endpoints."""
    rm, vm, rp, vp = endpoints(pair, *old_masses, *line[:2])
    mm, mp = new_masses
    return np.r_[
        (mm * rm + mp * rp) / (mm + mp), (mm * vm + mp * vp) / (mm + mp), pair[4:6]
    ]


def quadratic_strokes(start, duration, r0, v0, r1, v1):
    """Two bounded constant-acceleration pieces; no unrequested jerk limit."""
    D = r1 - r0 - (v0 + v1) * duration / 2
    dv = v1 - v0
    if abs(D) < 1e-7:
        return [
            Stroke(
                start,
                duration,
                np.array([r0, duration * v0, dv * duration / 2, 0.0, 0.0, 0.0]),
            )
        ]
    amplitude = (
        2 * abs(D) + np.sqrt(4 * D * D + duration * duration * dv * dv)
    ) / duration**2
    a = np.copysign(amplitude, D)
    t1 = (duration + dv / a) / 2
    t2 = duration - t1
    if min(t1, t2) <= 0:
        raise ValueError("Degenerate acceleration switch")
    rm = r0 + v0 * t1 + a * t1 * t1 / 2
    vm = v0 + a * t1
    return [
        Stroke(start, t1, np.array([r0, v0 * t1, a * t1 * t1 / 2, 0.0, 0.0, 0.0])),
        Stroke(
            start + t1, t2, np.array([rm, vm * t2, -a * t2 * t2 / 2, 0.0, 0.0, 0.0])
        ),
    ]


def reel_plan(
    r0, v0, omega, phi, rh, rc, vc, H, delta, limit, shaping=None, profile="smooth"
):
    """Same two radius controls; release radial speed is an orbital boundary datum."""
    h = r0 * r0 * omega
    t1 = (
        transition_duration(r0, v0, rh, 0.0, h, limit)
        if shaping is None
        else shaping[0] * H
    )
    t2 = (
        transition_duration(rh, 0.0, rc, vc, h, limit)
        if shaping is None
        else shaping[1] * H
    )
    if t1 + t2 > delta:
        raise ValueError("Reel transitions do not fit")
    strokes = (
        quadratic_strokes(0, t1, r0, v0, rh, 0.0)
        if profile == "bang_bang"
        else [Stroke.between(0, t1, r0, v0, rh, 0.0)]
    )
    if delta - t1 - t2 > 1e-8:
        strokes.append(Stroke.between(t1, delta - t1 - t2, rh, 0.0, rh, 0.0))
    strokes.extend(
        quadratic_strokes(delta - t2, t2, rh, 0.0, rc, vc)
        if profile == "bang_bang"
        else [Stroke.between(delta - t2, t2, rh, 0.0, rc, vc)]
    )
    strokes.append(Stroke.between(delta, H - delta, rc, vc, r0, v0))
    if shaping is not None:
        targets = [(-1, 2)]
        if len(shaping) == 8:
            if profile != "smooth":
                raise ValueError("Shaping requires smooth strokes")
            targets.extend([(-2, 4), (0, 6)])
        for index, offset in targets:
            stroke = strokes[index]
            coeff = np.r_[stroke.coefficients, 0.0, 0.0] + 1e5 * (
                shaping[offset] * np.array([0, 0, 0, 1, -3, 3, -1, 0])
                + shaping[offset + 1] * np.array([0, 0, 0, -1, 5, -9, 7, -2])
            )
            strokes[index] = ResetStroke(stroke.start_s, stroke.duration_s, coeff)
    if min(s.radius_minimum() for s in strokes) <= 1000:
        raise ValueError("Nonpositive radius")
    return ReelPlan(phi, h, H, delta, rh, rc, tuple(strokes))


@dataclass
class Cycle:
    inputs: object
    coordinates: np.ndarray
    plan: object
    segments: tuple
    initial: np.ndarray
    end_bare: np.ndarray
    catch_error: np.ndarray
    perigee_altitude_m: float
    perigee_time_s: float
    thrust_N: float
    residual: np.ndarray
    catch_sign: int = -1
    perigee_local_collector: int = 1
    perigee_state: object = None

    @property
    def half_period_s(self):
        return self.plan.half_period_s

    @property
    def capture_s(self):
        return self.plan.capture_phase_s


def advance_cell(
    inputs,
    plan,
    initial,
    force,
    reference_drag,
    catch_sign=-1,
    rtol=2e-9,
    max_step=40.0,
    strict=False,
):
    """Advance actual states through one cell, without orbital/attitude resets."""
    m = inputs.mother_mass_kg / 2
    bare = (m, m)
    loaded = (
        (m + inputs.scoop_mass_kg, m)
        if catch_sign == -1
        else (m, m + inputs.scoop_mass_kg)
    )
    delta = plan.capture_phase_s
    rc, rate, _ = plan.local_state(delta)
    state = initial.copy()
    segments = []
    perigees = []
    catch_error = None
    for stroke in plan.strokes:
        attached = stroke.start_s >= delta - 1e-7
        masses = loaded if attached else bare
        if attached and catch_error is None:
            rm, vm, rp, vp = endpoints(state[:6], *bare, 2 * rc, 2 * rate)
            target = np.r_[rm, vm] if catch_sign == -1 else np.r_[rp, vp]
            catch_error = state[10:14] - target
            if strict and (
                np.linalg.norm(catch_error[:2]) > 0.01
                or np.linalg.norm(catch_error[2:]) > 1e-5
            ):
                raise ValueError(f"Unmatched catch: {catch_error}")
            state[:6] = change_masses(state[:6], bare, loaded, (2 * rc, 2 * rate))

        def rhs(t, y, stroke=stroke, masses=masses, attached=attached):
            r, rd, rdd = stroke.at_fraction((t - stroke.start_s) / stroke.duration_s)
            # Reject deep-atmosphere trials before a stiff drag transient.
            if np.linalg.norm(y[6:8]) < RE + 60000 or (
                not attached and np.linalg.norm(y[10:12]) < RE + 60000
            ):
                raise ValueError("Atmospheric guard crossed")
            rm, _, rp, _ = endpoints(y[:6], *masses, 2 * r, 2 * rd)
            if min(np.linalg.norm(rm), np.linalg.norm(rp)) < RE + 60000:
                raise ValueError("Mothership crossed the atmospheric guard")
            derivative, T, power, torque = pair_dynamics(
                y[:6], *masses, (2 * r, 2 * rd, 2 * rdd), force
            )
            da, dragA = atmosphere(
                y[6:8],
                y[8:10],
                reference_drag,
                inputs.lift_to_drag,
                inputs.perigee_altitude_m,
                inputs.scale_height_m,
            )
            Fa = inputs.scoop_mass_kg * da
            if attached:
                db = np.zeros(4)
                dragB = 0.0
                Pb = Lb = 0.0
            else:
                ab, dragB = atmosphere(
                    y[10:12],
                    y[12:14],
                    reference_drag,
                    inputs.lift_to_drag,
                    inputs.perigee_altitude_m,
                    inputs.scale_height_m,
                )
                Fb = inputs.scoop_mass_kg * ab
                db = np.r_[y[12:14], gravity(y[10:12]) + ab]
                Pb = np.dot(Fb, y[12:14])
                Lb = cross(y[10:12], Fb)
            return np.r_[
                derivative,
                y[8:10],
                gravity(y[6:8]) + da,
                db,
                inputs.scoop_mass_kg * (dragA + dragB),
                np.dot(Fa, y[8:10]) + Pb,
                cross(y[6:8], Fa) + Lb,
                power,
                torque,
                -T * 2 * rd,
            ]

        def peri(t, y):
            return np.dot(y[10:12], y[12:14])

        peri.direction = 1

        def peri_launched(t, y):
            return np.dot(y[6:8], y[8:10])

        peri_launched.direction = 1

        def ground(t, y, attached=attached):
            return (
                min(
                    np.linalg.norm(y[6:8]),
                    np.inf if attached else np.linalg.norm(y[10:12]),
                )
                - RE
                - 30000.0
            )

        ground.terminal = True
        ground.direction = -1
        end = stroke.start_s + stroke.duration_s
        sol = solve_ivp(
            rhs,
            (stroke.start_s, end),
            state,
            method="DOP853",
            rtol=rtol,
            atol=rtol * 0.001,
            max_step=max_step,
            dense_output=True,
            events=(ground, peri_launched)
            if attached
            else (ground, peri_launched, peri),
        )
        if not sol.success or sol.t[-1] < end - 1e-6:
            raise ValueError("Non-completing atmospheric trajectory")
        for time, event in zip(sol.t_events[1], sol.y_events[1]):
            normalized = event.copy()
            normalized[10:14] = event[6:10]
            perigees.append((time, normalized))
        if not attached:
            perigees.extend(zip(sol.t_events[2], sol.y_events[2]))
        segments.append(sol)
        state = sol.y[:, -1].copy()
    if len(perigees) != 1 or catch_error is None:
        raise ValueError("Require exactly one atmospheric minimum per half cycle")
    r0, v0, _ = plan.local_state(0.0)
    end_bare = change_masses(state[:6], loaded, bare, (2 * r0, 2 * v0))
    return tuple(segments), end_bare, catch_error, perigees[0]


def shoot(
    inputs, x, turns=1, rtol=2e-9, max_step=40.0, tension_target=0.02, profile="smooth"
):
    """Sixteen coordinates / sixteen periodic, catch and atmosphere equations.

    [vr/100, dvt/100, omega*1000, phi, r0/1e5, rh/1e5, rc/1e5,
     rc_rate/100, H/3000, catch/H, log10(drag), thrust/2000,
     B_position_offset/1e5 (2), B_velocity_offset/100 (2)].
    The initial unladen-pair CM radius fixes the otherwise free orbital scale.
    """
    x = np.asarray(x)
    if len(x) not in (16, 17, 21, 25) or not np.all(np.isfinite(x)):
        raise ValueError("Require 16, 17, 21, or 25 finite shooting coordinates")
    vr, dvt, w, phi, r0, rh, rc, rate, H, fraction, logdrag, force = x[:12]
    vr, dvt, w = vr * 100, dvt * 100, w * 0.001
    r0, rh, rc, rate, H, force = (
        r0 * 1e5,
        rh * 1e5,
        rc * 1e5,
        rate * 100,
        H * 3000,
        force * 2000,
    )
    if not (
        1000 < min(r0, rh, rc)
        and max(r0, rh, rc) < 1e6
        and 1500 < H < 5000
        and 0.1 < fraction < 0.97
        and abs(w) < 0.02
        and -8 < logdrag < 1
        and abs(force) < 1e6
    ):
        raise ValueError("Outside shooting domain")
    delta = fraction * H
    release_rate = x[16] * 100 if len(x) >= 17 else 0.0
    plan = reel_plan(
        r0,
        release_rate,
        w,
        phi,
        rh,
        rc,
        rate,
        H,
        delta,
        inputs.acceleration_limit_m_s2,
        x[17:] if len(x) >= 21 else None,
        profile,
    )
    reference_drag = 10**logdrag
    R = RE + inputs.center_altitude_m
    pair = np.array([R, 0.0, vr, np.sqrt(MU / R) + dvt, phi, w])
    m = inputs.mother_mass_kg / 2
    bare = (m, m)
    loaded = (m + inputs.scoop_mass_kg, m)
    _, _, ap, av = endpoints(pair, *bare, 2 * r0, 2 * release_rate)
    b = np.r_[pair[:2] + 1e5 * x[12:14], pair[2:4] + 100 * x[14:16]]
    # [pair6, free A4, free B4, J, aeroE, aeroH, thrustE, thrustH, reelE]
    initial = np.r_[pair, ap, av, b, np.zeros(6)]
    segments, end_bare, catch_error, (perigee_t, perigee_y) = advance_cell(
        inputs, plan, initial, force, reference_drag, rtol=rtol, max_step=max_step
    )
    state = segments[-1].y[:, -1]
    altitude = float(np.linalg.norm(perigee_y[10:12]) - RE)
    residual = np.r_[
        (end_bare[:2] + initial[:2]) / 1e5,
        (end_bare[2] + initial[2]) / 100,
        # With matched catches and the other periodic coordinates, zero net
        # external angular impulse is equivalent to tangential-velocity return.
        # This form resolves the small continuous thrust without subtracting
        # two large orbital velocities. Full Cartesian velocity closure is
        # independently audited after shooting.
        (state[16] + state[18]) / max(inputs.collection_impulse_Ns * R, 1.0),
        end_bare[4] - phi + 2 * np.pi * turns,
        (end_bare[5] - w) * 1000,
        (state[6:8] + b[:2]) / 1e5,
        (state[8:10] + b[2:]) / 100,
        catch_error[:2] / 1e5,
        catch_error[2:] / 100,
        (altitude - inputs.perigee_altitude_m) / 1e5,
        (state[14] - inputs.collection_impulse_Ns)
        / max(inputs.collection_impulse_Ns, 1.0),
    ]
    result = Cycle(
        inputs,
        x,
        plan,
        tuple(segments),
        initial,
        end_bare,
        catch_error,
        altitude,
        float(perigee_t),
        force,
        residual,
    )
    event = next(s for s in segments if s.t[0] <= perigee_t <= s.t[-1]).sol(perigee_t)
    result.perigee_local_collector = (
        0 if np.linalg.norm(event[6:10] - perigee_y[10:14]) < 0.001 else 1
    )
    result.perigee_state = perigee_y[10:14].copy()
    if len(x) == 17 and tension_target is not None:
        values = []
        for stroke, sol in zip(plan.strokes, segments):
            masses = loaded if stroke.start_s >= delta - 1e-7 else bare
            for s in np.linspace(0, 1, 41):
                t = stroke.start_s + s * stroke.duration_s
                r, rd, rdd = stroke.at_fraction(s)
                T = pair_dynamics(
                    sol.sol(t)[:6], *masses, (2 * r, 2 * rd, 2 * rdd), force
                )[1]
                values.append(T / m)
        result.residual = np.r_[residual, min(values) - tension_target]
    return result


def ideal_seed(inputs, flight, plan):
    """Use the saved first-stage trajectory, including the in-flight collector."""
    R = RE + inputs.center_altitude_m
    v = np.array([0.0, np.sqrt(MU / R)])
    b = -flight.sol.sol(flight.half_period_s)[:4]
    _, rate, _ = plan.local_state(flight.capture_phase_s)
    return np.r_[
        0.0,
        0.0,
        flight.initial_spin_rad_s * 1000,
        flight.initial_angle_rad,
        flight.release_radius_m / 1e5,
        plan.hold_radius_m / 1e5,
        plan.intercept_radius_m / 1e5,
        rate / 100,
        flight.half_period_s / 3000,
        flight.capture_phase_s / flight.half_period_s,
        np.log10(flight.reference_drag_m_s2),
        -2 * flight.sol.y[6, -1] / (R * inputs.period) / 2000,
        (b[:2] - np.array([R, 0.0])) / 1e5,
        (b[2:] - v) / 100,
    ]


def solve(inputs, seed, turns=1, maxfev=600):
    def residual(x):
        try:
            return shoot(inputs, x, turns).residual
        except ValueError:
            return np.full(len(seed), 1e3)

    fit = root(residual, seed, tol=1e-8, options={"eps": 1e-10, "maxfev": maxfev})
    return fit


def refine_orbit(inputs, seed, turns=2, profile="smooth"):
    """Re-solve all orbital conditions at fixed selected waveform parameters."""
    seed = np.asarray(seed, dtype=float)
    extra = seed[16:]

    def residual(v):
        return shoot(
            inputs,
            np.r_[v, extra],
            turns,
            rtol=2e-12,
            max_step=10.0,
            tension_target=None,
            profile=profile,
        ).residual

    fit = root(residual, seed[:16], tol=1e-9, options={"eps": 1e-10, "maxfev": 250})
    x = np.r_[fit.x, extra]
    cycle = shoot(
        inputs,
        x,
        turns,
        rtol=2e-12,
        max_step=10.0,
        tension_target=None,
        profile=profile,
    )
    if np.linalg.norm(cycle.residual) > 1e-8:
        raise RuntimeError(f"Orbital shooting failed: {cycle.residual}")
    return cycle, {
        "coordinates": x.tolist(),
        "residual": cycle.residual.tolist(),
        "evaluations": fit.nfev,
        "message": str(fit.message),
        "profile": profile,
        "turns": turns,
    }


def constrained_residual(inputs, x, turns=2):
    """Orbital equalities plus tension, spool and clearance inequalities.

    These constraints shape only the reel trajectory. They introduce no forces
    beyond the internal cable and the two fixed-magnitude engines.
    """
    cycle = shoot(inputs, x, turns, rtol=2e-10, max_step=30, tension_target=None)
    m = inputs.mother_mass_kg / 2
    extra = []
    for stroke, sol in zip(cycle.plan.strokes, cycle.segments):
        masses = (
            (m + inputs.scoop_mass_kg, m)
            if stroke.start_s >= cycle.capture_s - 1e-7
            else (m, m)
        )
        loads = []
        altitudes = []
        accelerations = []
        for z in np.linspace(0, 1, 41):
            y = sol.sol(stroke.start_s + z * stroke.duration_s)
            r, rd, rdd = stroke.at_fraction(z)
            loads.append(
                pair_dynamics(y[:6], *masses, (2 * r, 2 * rd, 2 * rdd), cycle.thrust_N)[
                    1
                ]
                / m
            )
            rm, _, rp, _ = endpoints(y[:6], *masses, 2 * r, 2 * rd)
            altitudes.extend([np.linalg.norm(rm) - RE, np.linalg.norm(rp) - RE])
            accelerations.append(abs(rdd) * 2 * max(masses) / sum(masses))
        # Keep each inequality separately: collapsing several equally active
        # tension minima to one nonsmooth max gives a misleading FD direction.
        extra.extend(np.maximum(0, 0.02 - np.array(loads)))
        extra.extend(
            np.maximum(
                0, np.array(accelerations) - 0.97 * inputs.acceleration_limit_m_s2
            )
        )
        extra.extend(
            np.maximum(0, (inputs.mother_floor_m + 2000 - np.array(altitudes)) / 1e5)
        )
    return np.r_[
        cycle.residual,
        extra,
        max(0, (inputs.service_time_s - (cycle.half_period_s - cycle.capture_s)) / 300),
    ]


def optimize(inputs, seed, turns=2, max_iterations=120, callback=None):
    """Improve pointwise force constraints while re-closing every orbit.

    Take a bounded step in the orbital-equality Jacobian's null space, then
    re-solve a pivoted set of sixteen coordinates. The pivoting avoids tying
    the continuation to a single release-speed branch near a fold. Every
    accepted iterate is a closed orbital shot, not an equality/force compromise.
    """
    x = np.asarray(seed, dtype=float).copy()
    if len(x) not in (21, 25):
        raise ValueError("Refinement needs 21 or 25 coordinates")
    scales = np.array(
        [
            0.01,
            0.01,
            0.05,
            0.05,
            0.05,
            0.05,
            0.05,
            0.1,
            0.002,
            0.01,
            0.02,
            0.01,
            0.05,
            0.05,
            0.05,
            0.05,
            0.1,
            0.01,
            0.01,
            0.5,
            0.5,
        ]
        + ([0.5] * 4 if len(x) == 25 else [])
    )
    history = []
    for _iteration in range(max_iterations):
        r = constrained_residual(inputs, x, turns)
        if np.linalg.norm(r[:16]) > 1e-5:
            raise ValueError("Constraint refinement requires a closed orbital seed")
        cost = np.linalg.norm(r[16:])
        history.append(
            {
                "coordinates": x.tolist(),
                "orbit_residual_norm": float(np.linalg.norm(r[:16])),
                "constraint_residual_norm": float(cost),
            }
        )
        if callback is not None:
            callback(x, r)
        if cost < 1e-7:
            break
        columns = []
        for j in range(len(x)):
            # A valid shot can sit next to a duration/altitude guard. Use a
            # smaller or backward difference there instead of losing the run.
            for step in (1e-4, -1e-4, 1e-5, -1e-5, 1e-6, -1e-6):
                trial = x.copy()
                trial[j] += step
                try:
                    shifted = constrained_residual(inputs, trial, turns)
                    if shifted.shape != r.shape:
                        continue
                    columns.append((shifted - r) / step)
                    break
                except ValueError:
                    continue
            else:
                return OptimizeResult(
                    x=x,
                    fun=r,
                    success=False,
                    history=history,
                    nit=len(history),
                    message="No valid finite-difference neighbor",
                )
        J = np.array(columns).T
        basis = null_space(J[:16] * scales)
        fit = lsq_linear((J[16:] * scales) @ basis, -r[16:], bounds=(-1, 1), tol=1e-12)
        direction = scales * (basis @ fit.x)
        dependent = qr(J[:16] * scales, pivoting=True)[2][:16]
        accepted = False
        for alpha in (1.0, 0.5, 0.25, 0.125, 0.0625, 0.015625):
            predicted = x + alpha * direction

            def equations(v, predicted=predicted, dependent=dependent):
                trial = predicted.copy()
                trial[dependent] = v
                try:
                    return shoot(
                        inputs,
                        trial,
                        turns,
                        rtol=2e-10,
                        max_step=30,
                        tension_target=None,
                    ).residual
                except ValueError:
                    return np.full(16, 1000.0)

            projected = root(
                equations,
                predicted[dependent],
                tol=1e-8,
                options={"eps": 1e-10, "maxfev": 80},
            )
            if np.linalg.norm(projected.fun) > 1e-6:
                continue
            trial = predicted.copy()
            trial[dependent] = projected.x
            try:
                trial_residual = constrained_residual(inputs, trial, turns)
            except ValueError:
                continue
            if np.linalg.norm(trial_residual[16:]) < cost * (1 - 1e-5):
                x = trial
                accepted = True
                break
        if not accepted:
            scales *= 0.5
            if max(scales) < 1e-4:
                break
    final = constrained_residual(inputs, x, turns)
    return OptimizeResult(
        x=x,
        fun=final,
        success=bool(
            np.linalg.norm(final[:16]) < 1e-7 and np.linalg.norm(final[16:]) < 1e-7
        ),
        history=history,
        nit=len(history),
    )


def sample(cycle, samples=801):
    """Physical endpoint/collector states; no prescribed midpoint anywhere."""
    c = cycle.inputs
    times = np.unique(
        np.r_[
            np.linspace(0, cycle.half_period_s, samples),
            [s.start_s for s in cycle.plan.strokes],
        ]
    )
    states = []
    tension = []
    spool = []
    length = []
    cm = []
    reel_power = []
    accels = []
    reel_rates = []
    m = c.mother_mass_kg / 2
    for t in times:
        index = next(
            (i for i, s in enumerate(cycle.segments) if t < s.t[-1] - 1e-8),
            len(cycle.segments) - 1,
        )
        s = cycle.segments[index]
        stroke = cycle.plan.strokes[index]
        y = s.sol(t)
        r, rd, rdd = stroke.at_fraction((t - stroke.start_s) / stroke.duration_s)
        attached = stroke.start_s >= cycle.capture_s - 1e-7
        masses = (
            (
                (m + c.scoop_mass_kg, m)
                if cycle.catch_sign == -1
                else (m, m + c.scoop_mass_kg)
            )
            if attached
            else (m, m)
        )
        rm, vm, rp, vp = endpoints(y[:6], *masses, 2 * r, 2 * rd)
        b = (
            (np.r_[rm, vm] if cycle.catch_sign == -1 else np.r_[rp, vp])
            if attached
            else y[10:14]
        )
        states.append(np.array([np.r_[rp, vp], np.r_[rm, vm], y[6:10], b]))
        _, T, _, _ = pair_dynamics(
            y[:6], *masses, (2 * r, 2 * rd, 2 * rdd), cycle.thrust_N
        )
        tension.append(T)
        length.append(2 * r)
        cm.append(y[:4])
        reel_power.append(-T * 2 * rd)
        spool.append(2 * abs(rdd) * max(masses) / sum(masses))
        accels.append(abs(T) / min(masses))
        reel_rates.append(2 * abs(rd) * max(masses) / sum(masses))
    body = np.array(states)
    return {
        "time_s": times,
        "body_states": body,
        "tension_N": np.array(tension),
        "spool_acceleration_m_s2": np.array(spool),
        "length_m": np.array(length),
        "attached_cm_states": np.array(cm),
        "reel_power_W": np.array(reel_power),
        "mother_tether_acceleration_m_s2": np.array(accels),
        "endpoint_reel_speed_m_s": np.array(reel_rates),
    }


def replay(cycle, cells=2, rtol=2e-12, max_step=10.0, strict=True):
    """Continue the actual full state across cells; never impose half symmetry."""
    c = cycle.inputs
    state = cycle.initial.copy()
    m = c.mother_mass_kg / 2
    r0, v0, _ = cycle.plan.local_state(0.0)
    result = []
    for cell in range(cells):
        sign = -1 if cell % 2 == 0 else 1
        parts, end_bare, catch, (pt, py) = advance_cell(
            c,
            cycle.plan,
            state,
            cycle.thrust_N,
            10 ** cycle.coordinates[10],
            sign,
            rtol,
            max_step,
            strict,
        )
        current = replace(
            cycle,
            initial=state.copy(),
            segments=parts,
            end_bare=end_bare,
            catch_error=catch,
            catch_sign=sign,
            perigee_time_s=float(pt),
            perigee_altitude_m=float(np.linalg.norm(py[10:12]) - RE),
            perigee_state=py[10:14].copy(),
            perigee_local_collector=0
            if np.linalg.norm(
                next(s for s in parts if s.t[0] <= pt <= s.t[-1]).sol(pt)[6:10]
                - py[10:14]
            )
            < 0.001
            else 1,
        )
        result.append(current)
        last = parts[-1].y[:, -1]
        rm, vm, rp, vp = endpoints(end_bare, m, m, 2 * r0, 2 * v0)
        departed = np.r_[rm, vm] if sign == -1 else np.r_[rp, vp]
        state = np.r_[end_bare, departed, last[6:10], last[14:]]
    return result


def verify_cartesian(cycle, cells, rtol=2e-12, max_step=7.5):
    """Independent Newtonian integration of four Cartesian body states.

    The cable multiplier follows actual relative acceleration, not a saved
    angular trajectory or midpoint force. No body's state is reset at events.
    """
    c = cycle.inputs
    m = c.mother_mass_kg / 2
    y = sample(cycle, 2)["body_states"][0].reshape(-1)
    errors = []
    catch_errors = []
    line_errors = []
    for k, cell in enumerate(cells):
        catcher = 1 if k % 2 == 0 else 0
        returning = 3 if k % 2 == 0 else 2
        for stroke, reduced in zip(cell.plan.strokes, cell.segments):
            attached = stroke.start_s >= cell.capture_s - 1e-7
            masses = np.array([m, m])
            masses[catcher] += c.scoop_mass_kg if attached else 0.0
            if attached:
                b = y.reshape(4, 4)
                catch_errors.append(b[returning] - b[catcher])

            def rhs(
                t,
                state,
                stroke=stroke,
                masses=masses,
                attached=attached,
                catcher=catcher,
                returning=returning,
            ):
                b = state.reshape(4, 4)
                free = np.array(
                    [
                        gravity(b[i, :2])
                        + cycle.thrust_N
                        / (2 * masses[i])
                        * normal(b[i, :2])
                        / np.linalg.norm(b[i, :2])
                        for i in range(2)
                    ]
                )
                d = b[0, :2] - b[1, :2]
                v = b[0, 2:] - b[1, 2:]
                _, _, rdd = stroke.at_fraction((t - stroke.start_s) / stroke.duration_s)
                T = tether_tension(
                    masses[1], masses[0], d, v, free[0] - free[1], 2 * rdd
                )
                u = d / np.linalg.norm(d)
                accelerations = [
                    free[0] - T * u / masses[0],
                    free[1] + T * u / masses[1],
                ]
                for i in [2, 3]:
                    if attached and i == returning:
                        accelerations.append(accelerations[catcher])
                    else:
                        aero, _ = atmosphere(
                            b[i, :2],
                            b[i, 2:],
                            10 ** cycle.coordinates[10],
                            c.lift_to_drag,
                            c.perigee_altitude_m,
                            c.scale_height_m,
                        )
                        accelerations.append(gravity(b[i, :2]) + aero)
                return np.column_stack([b[:, 2:], accelerations]).reshape(-1)

            start, end = stroke.start_s, stroke.start_s + stroke.duration_s
            ts = np.linspace(start, end, 41)
            direct = solve_ivp(
                rhs,
                (start, end),
                y,
                method="DOP853",
                rtol=rtol,
                atol=rtol * 0.001,
                max_step=max_step,
                t_eval=ts,
            )
            if not direct.success:
                raise RuntimeError(direct.message)
            for t, yy in zip(ts, direct.y.T):
                b = yy.reshape(4, 4)
                s = reduced.sol(t)
                r, rd, _ = stroke.at_fraction((t - start) / stroke.duration_s)
                mm, mp = (masses[1], masses[0])
                rm, vm, rp, vp = endpoints(s[:6], mm, mp, 2 * r, 2 * rd)
                ret = (
                    (np.r_[rm, vm] if catcher == 1 else np.r_[rp, vp])
                    if attached
                    else s[10:14]
                )
                exact = np.array([np.r_[rp, vp], np.r_[rm, vm], s[6:10], ret])
                if k % 2:
                    exact = exact[[0, 1, 3, 2]]
                errors.extend(b - exact)
                line_errors.append(abs(np.linalg.norm(b[0, :2] - b[1, :2]) - 2 * r))
            y = direct.y[:, -1]
    error = np.array(errors)
    ce = np.array(catch_errors)
    return {
        "max_position_difference_m": float(np.linalg.norm(error[:, :2], axis=1).max()),
        "max_velocity_difference_m_s": float(
            np.linalg.norm(error[:, 2:], axis=1).max()
        ),
        "max_line_constraint_error_m": float(max(line_errors)),
        "max_catch_position_error_m": float(np.linalg.norm(ce[:, :2], axis=1).max()),
        "max_catch_velocity_error_m_s": float(np.linalg.norm(ce[:, 2:], axis=1).max()),
        "no_state_resets": True,
    }


def summarize(cycle, verify=True):
    """Full independent continuation, physical acceptance and transparent budgets."""
    c = cycle.inputs
    cells = replay(cycle, strict=True)
    halves = [sample(cell, 1201) for cell in cells]
    arrays = {}
    for key in halves[0]:
        a, b = halves[0][key], halves[1][key].copy()
        if key == "time_s":
            b += cycle.half_period_s
        if key == "body_states":
            b = b[:, [0, 1, 3, 2]]
        arrays[key] = np.concatenate([a, b[1:]], axis=0)
    body = arrays["body_states"]
    weights = np.array([c.mother_mass_kg / 2] * 2 + [c.scoop_mass_kg] * 2)
    arrays["total_cm_states"] = np.sum(body * weights[None, :, None], axis=1) / sum(
        weights
    )
    arrays["mother_cm_states"] = body[:, :2].mean(axis=1)
    arrays["altitude_m"] = np.linalg.norm(body[:, :, :2], axis=2) - RE
    energy = np.sum(
        weights
        * (
            np.sum(body[:, :, 2:] ** 2, axis=2) / 2
            - MU / np.linalg.norm(body[:, :, :2], axis=2)
        ),
        axis=1,
    )
    momentum = np.sum(weights * cross(body[:, :, :2], body[:, :, 2:]), axis=1)
    last = cells[-1].segments[-1].y[:, -1]
    accounting = last[14:] - cycle.initial[14:]
    errors = body[-1] - body[0]
    sym = (
        halves[1]["body_states"][:, [0, 1, 3, 2]]
        + halves[0]["body_states"][:, [1, 0, 3, 2]]
    )
    peaks = []
    minimum_tension = []
    gross_motor = 0.0
    gross_recovery = 0.0
    nodes, weights_gauss = np.polynomial.legendre.leggauss(32)
    from scipy.optimize import brentq, minimize_scalar

    for cell in cells:
        m = c.mother_mass_kg / 2
        for stroke, sol in zip(cell.plan.strokes, cell.segments):
            attached = stroke.start_s >= cell.capture_s - 1e-7
            masses = (
                (
                    (m + c.scoop_mass_kg, m)
                    if cell.catch_sign == -1
                    else (m, m + c.scoop_mass_kg)
                )
                if attached
                else (m, m)
            )
            peaks.append(stroke.acceleration_peak() * 2 * max(masses) / sum(masses))

            def tension_at(z, stroke=stroke, sol=sol, masses=masses):
                r, rd, rdd = stroke.at_fraction(z)
                return pair_dynamics(
                    sol.sol(stroke.start_s + z * stroke.duration_s)[:6],
                    *masses,
                    (2 * r, 2 * rd, 2 * rdd),
                    cycle.thrust_N,
                )[1]

            z = np.linspace(0, 1, 97)
            val = np.array([tension_at(s) for s in z])
            minimum_tension.append(float(val.min()))
            for j in range(1, 96):
                if val[j] <= val[j - 1] and val[j] <= val[j + 1]:
                    minimum_tension.append(
                        float(
                            minimize_scalar(
                                tension_at,
                                bounds=(z[j - 1], z[j + 1]),
                                method="bounded",
                            ).fun
                        )
                    )
            # Split at every reel-speed zero before integrating signed work.
            roots = np.polynomial.polynomial.polyroots(
                np.polynomial.polynomial.polyder(stroke.coefficients)
            )
            tension_zeros = [
                brentq(tension_at, z[j], z[j + 1])
                for j in range(len(z) - 1)
                if val[j] * val[j + 1] < 0
            ]
            cuts = sorted(
                [0.0, 1.0]
                + [z.real for z in roots if abs(z.imag) < 1e-9 and 0 < z.real < 1]
                + tension_zeros
            )
            for left, right in pairwise(cuts):
                fractions = left + (nodes + 1) * (right - left) / 2
                powers = np.array(
                    [-2 * tension_at(z) * stroke.at_fraction(z)[1] for z in fractions]
                )
                factor = stroke.duration_s * (right - left) / 2
                gross_motor += factor * np.dot(weights_gauss, np.maximum(powers, 0))
                gross_recovery += factor * np.dot(weights_gauss, np.maximum(-powers, 0))
    events = []
    peak_aero = 0.0
    peak_attached = 0.0
    for k, cell in enumerate(cells):
        label = "B" if k % 2 == 0 else "A"
        for name, t, yy in [
            ("release", 0.0, cell.initial[6:10]),
            (
                "catch",
                cell.capture_s,
                next(
                    segment.y[10:14, -1]
                    for segment in cell.segments
                    if abs(segment.t[-1] - cell.capture_s) < 1e-7
                ),
            ),
            (
                "perigee",
                cell.perigee_time_s,
                cell.perigee_state,
            ),
        ]:
            record = {
                "event": name,
                "collector": ("A" if k % 2 == 0 else "B")
                if name == "release"
                or (name == "perigee" and cell.perigee_local_collector == 0)
                else label,
                "time_s": float(k * cycle.half_period_s + t),
                "altitude_m": float(np.linalg.norm(yy[:2]) - RE),
                "inertial_speed_m_s": float(np.linalg.norm(yy[2:])),
                "air_relative_speed_m_s": float(
                    np.linalg.norm(yy[2:] - 7.2921159e-5 * normal(yy[:2]))
                ),
                "longitude_deg": float(np.degrees(np.arctan2(yy[1], yy[0]))),
            }
            if name == "catch":
                record["tip_position_error_m"] = float(
                    np.linalg.norm(cell.catch_error[:2])
                )
                record["tip_relative_speed_m_s"] = float(
                    np.linalg.norm(cell.catch_error[2:])
                )
            if name == "release":
                record["tip_relative_speed_m_s"] = 0.0
            events.append(record)
        for t, b in zip(halves[k]["time_s"], halves[k]["body_states"]):
            for i in [2, 3]:
                if i == 3 and t >= cell.capture_s:
                    # Composite endpoint non-gravitational acceleration.
                    index = 1 if cell.catch_sign == -1 else 0
                    T = float(np.interp(t, halves[k]["time_s"], halves[k]["tension_N"]))
                    u = (b[0, :2] - b[1, :2]) / np.linalg.norm(b[0, :2] - b[1, :2])
                    a = (
                        cycle.thrust_N
                        / 2
                        * normal(b[index, :2])
                        / np.linalg.norm(b[index, :2])
                        + (-1 if index == 0 else 1) * T * u
                    ) / (c.mother_mass_kg / 2 + c.scoop_mass_kg)
                    peak_attached = max(peak_attached, float(np.linalg.norm(a)))
                else:
                    aa, _ = atmosphere(
                        b[i, :2],
                        b[i, 2:],
                        10 ** cycle.coordinates[10],
                        c.lift_to_drag,
                        c.perigee_altitude_m,
                        c.scale_height_m,
                    )
                    peak_aero = max(peak_aero, float(np.linalg.norm(aa)))
    report = {
        "model": "free finite-mass endpoints, exact central gravity, constant per-engine prograde thrust",
        "fixed_midpoint": False,
        "half_period_s": cycle.half_period_s,
        "period_s": 2 * cycle.half_period_s,
        "capture_phase_s": cycle.capture_s,
        "flight_s": cycle.half_period_s + cycle.capture_s,
        "service_time_s": cycle.half_period_s - cycle.capture_s,
        "continuous_total_thrust_N": cycle.thrust_N,
        "continuous_thrust_per_mother_N": cycle.thrust_N / 2,
        "release_full_length_m": float(2 * cycle.plan.local_state(0)[0]),
        "hold_full_length_m": 2 * cycle.plan.hold_radius_m,
        "catch_full_length_m": 2 * cycle.plan.intercept_radius_m,
        "maximum_full_length_m": float(arrays["length_m"].max()),
        "peak_endpoint_reel_speed_m_s": float(arrays["endpoint_reel_speed_m_s"].max()),
        "initial_spin_rad_s": float(cycle.initial[5]),
        "rotations_per_half_cycle": float(
            (cycle.initial[4] - cycle.end_bare[4]) / (2 * np.pi)
        ),
        "minimum_tension_N": min(minimum_tension),
        "peak_tension_N": float(arrays["tension_N"].max()),
        "peak_spool_acceleration_m_s2": max(peaks),
        "mother_min_altitude_m": float(arrays["altitude_m"][:, :2].min()),
        "mother_only_cm_altitude_range_m": [
            float(np.linalg.norm(arrays["mother_cm_states"][:, :2], axis=1).min() - RE),
            float(np.linalg.norm(arrays["mother_cm_states"][:, :2], axis=1).max() - RE),
        ],
        "whole_system_cm_altitude_range_m": [
            float(np.linalg.norm(arrays["total_cm_states"][:, :2], axis=1).min() - RE),
            float(np.linalg.norm(arrays["total_cm_states"][:, :2], axis=1).max() - RE),
        ],
        "peak_collector_aerodynamic_acceleration_m_s2": peak_aero,
        "peak_attached_collector_nongrav_acceleration_m_s2": peak_attached,
        "peak_reel_power_W": float(np.abs(arrays["reel_power_W"]).max()),
        "gross_motor_energy_J": float(gross_motor),
        "gross_recovered_energy_J": float(gross_recovery),
        "electrical_reel_work_J": float(
            gross_motor / c.motor_efficiency
            - c.regeneration_efficiency * gross_recovery
        ),
        "reel_conversion_heat_J": float(
            gross_motor / c.motor_efficiency
            - c.regeneration_efficiency * gross_recovery
            - (gross_motor - gross_recovery)
        ),
        "peak_mother_tether_acceleration_m_s2": float(
            arrays["mother_tether_acceleration_m_s2"].max()
        ),
        "collection_impulse_per_orbit_Ns": float(accounting[0]),
        "aerodynamic_work_J": float(accounting[1]),
        "thrust_work_J": float(accounting[3]),
        "reel_work_J": float(accounting[5]),
        "aerodynamic_angular_impulse_kg_m2_s": float(accounting[2]),
        "thrust_angular_impulse_kg_m2_s": float(accounting[4]),
        "energy_balance_error_J": float(
            energy[-1] - energy[0] - accounting[1] - accounting[3] - accounting[5]
        ),
        "angular_momentum_balance_error_kg_m2_s": float(
            momentum[-1] - momentum[0] - accounting[2] - accounting[4]
        ),
        "full_cycle_position_error_m": float(
            np.linalg.norm(errors[:, :2], axis=1).max()
        ),
        "full_cycle_velocity_error_m_s": float(
            np.linalg.norm(errors[:, 2:], axis=1).max()
        ),
        "half_cycle_symmetry_position_error_m": float(
            np.linalg.norm(sym[:, :, :2], axis=2).max()
        ),
        "events": events,
        "perigee_altitudes_m": [cell.perigee_altitude_m for cell in cells],
        "shooting_residual": cycle.residual.tolist(),
    }
    report["cartesian_verification"] = (
        verify_cartesian(cycle, cells) if verify else None
    )
    report["power_screen_exceeded"] = report["peak_reel_power_W"] > c.reel_power_limit_W
    report["reel_speed_screen_exceeded"] = (
        report["peak_endpoint_reel_speed_m_s"] > c.reel_speed_limit_m_s
    )
    report["hardware_feasibility_validated"] = False
    report["verified_cycle"] = bool(
        report["full_cycle_position_error_m"] < 0.01
        and report["full_cycle_velocity_error_m_s"] < 1e-5
        and report["minimum_tension_N"] >= 0
        and report["peak_spool_acceleration_m_s2"] <= c.acceleration_limit_m_s2 + 1e-9
        and report["mother_min_altitude_m"] >= c.mother_floor_m
        and report["service_time_s"] >= c.service_time_s
        and cycle.thrust_N > 0
        and max(abs(v - c.perigee_altitude_m) for v in report["perigee_altitudes_m"])
        < 0.01
        and abs(accounting[0] - 2 * c.collection_impulse_Ns) < 1.0
        and verify
        and report["cartesian_verification"]["max_position_difference_m"] < 0.01
        and report["cartesian_verification"]["max_velocity_difference_m_s"] < 1e-5
        and report["cartesian_verification"]["max_line_constraint_error_m"] < 0.001
        and report["cartesian_verification"]["max_catch_position_error_m"] < 0.01
        and abs(report["energy_balance_error_J"])
        / max(abs(report["aerodynamic_work_J"]), 1.0)
        < 1e-8
        and abs(report["angular_momentum_balance_error_kg_m2_s"])
        / max(abs(report["aerodynamic_angular_impulse_kg_m2_s"]), 1.0)
        < 1e-8
    )
    report["status"] = (
        "VERIFIED_IDEAL_MECHANICS_CYCLE"
        if report["verified_cycle"]
        else "CONSTRAINT_VIOLATION"
    )
    report["periodic_shot_closed"] = bool(
        report["full_cycle_position_error_m"] < 0.01
        and report["full_cycle_velocity_error_m_s"] < 1e-5
    )
    report["constraint_failures"] = []
    for failed, reason in [
        (report["minimum_tension_N"] < 0, "Cable would need compression"),
        (
            report["peak_spool_acceleration_m_s2"] > c.acceleration_limit_m_s2 + 1e-9,
            "Spool acceleration exceeds limit",
        ),
        (
            report["mother_min_altitude_m"] < c.mother_floor_m,
            "Mother altitude below floor",
        ),
        (report["service_time_s"] < c.service_time_s, "Insufficient tip service time"),
        (cycle.thrust_N <= 0, "Nonpositive forward thrust"),
    ]:
        if failed:
            report["constraint_failures"].append(reason)
    return report, arrays
