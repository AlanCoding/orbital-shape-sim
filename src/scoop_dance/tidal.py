"""Exact central-gravity refinement of the circular-reference reel cycle.

The geometric midpoint remains prescribed. Differential gravity is integrated,
not linearized. The common acceleration needed to enforce that midpoint is
reported explicitly; this is not a constant-thrust/free-midpoint solution.
"""

from dataclasses import dataclass, replace

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import root

from .physics import MU, RE, atmosphere, cross, gravity, normal
from .reel_control import (
    Stroke,
    circle,
    endpoint,
    fleet_state,
    fly,
    make_plan,
    verify_second_collector,
)


@dataclass(frozen=True)
class ResetStroke(Stroke):
    """Quintic reset plus b*s³*(1-s)³, preserving all six boundary data."""

    def at_fraction(self, s):
        c = self.coefficients
        return tuple(
            np.polynomial.polynomial.polyval(s, np.polynomial.polynomial.polyder(c, k))
            / self.duration_s**k
            for k in range(3)
        )

    def acceleration_peak(self):
        roots = np.polynomial.polynomial.polyroots(
            np.polynomial.polynomial.polyder(self.coefficients, 3)
        )
        points = [0.0, 1.0] + [
            z.real for z in roots if abs(z.imag) < 1e-9 and 0 < z.real < 1
        ]
        return float(max(abs(self.at_fraction(s)[2]) for s in points))

    def radius_minimum(self):
        roots = np.polynomial.polynomial.polyroots(
            np.polynomial.polynomial.polyder(self.coefficients)
        )
        points = [0.0, 1.0] + [
            z.real for z in roots if abs(z.imag) < 1e-9 and 0 < z.real < 1
        ]
        return float(min(self.at_fraction(s)[0] for s in points))


@dataclass
class TidalRotor:
    plan: object
    segments: tuple

    def angle_state(self, t):
        if t < -1e-8 or t > self.segments[-1].t[-1] + 1e-8:
            raise ValueError("Angle requested outside propagated interval")
        for segment in self.segments:
            if t <= segment.t[-1] + 1e-9:
                return segment.sol(t)
        return self.segments[-1].sol(t)

    def state(self, t):
        r, rate, acc = self.plan.local_state(t % self.plan.half_period_s)
        phi, omega = self.angle_state(t)
        return np.array([r, rate, acc, phi, omega])


def integrate_rotor(
    inputs, plan, omega0, strength=1.0, rtol=2e-10, max_step=30, cells=1
):
    """phi'' = transverse(g_plus-g_minus)/(2r) - 2 r'/r phi'."""
    state = [plan.initial_angle_rad, omega0]
    segments = []
    for index in range(cells * len(plan.strokes)):
        stroke = plan.strokes[index % len(plan.strokes)]
        offset = (index // len(plan.strokes)) * plan.half_period_s

        def rhs(t, y, stroke=stroke, offset=offset):
            r, rate, _ = stroke.at_fraction(
                (t - offset - stroke.start_s) / stroke.duration_s
            )
            u = np.array([np.cos(y[0]), np.sin(y[0])])
            center, _ = circle(inputs, t)
            dg = gravity(center + r * u) - gravity(center - r * u)
            return [
                y[1],
                strength * np.dot(normal(u), dg) / (2 * r) - 2 * rate / r * y[1],
            ]

        sol = solve_ivp(
            rhs,
            (offset + stroke.start_s, offset + stroke.start_s + stroke.duration_s),
            state,
            method="DOP853",
            rtol=rtol,
            atol=rtol * 1e-4,
            max_step=max_step,
            dense_output=True,
        )
        if not sol.success:
            raise ValueError(sol.message)
        segments.append(sol)
        state = sol.y[:, -1]
    return TidalRotor(plan, tuple(segments))


def candidate(inputs, x, strength=1.0, rtol=2e-9, max_step=50, turns=1):
    """Coordinates: spin[mrad/s], angle, catch/H, log10(drag), r0/1e5, rh/1e5."""
    omega, phi, fraction, logdrag, r0, rh = x[:6]
    r0, rh, omega = r0 * 1e5, rh * 1e5, omega * 1e-3
    if not (
        -0.02 < omega < 0
        and 0.1 < fraction < 0.98
        and -8 < logdrag < 1
        and 1e4 < rh < r0 < 1e6
    ):
        raise ValueError("Outside shooting domain")
    flight = fly(
        inputs,
        r0,
        omega,
        phi,
        fraction * inputs.period / 2,
        10**logdrag,
        rtol=rtol,
        max_step=max_step,
    )
    q, w = flight.target_position_m, flight.target_velocity_m_s
    rc = np.linalg.norm(q)
    plan = make_plan(
        r0,
        omega,
        phi,
        flight.capture_phase_s,
        flight.half_period_s,
        rh,
        rc,
        np.dot(q, w) / rc,
        inputs.acceleration_limit_m_s2,
    )
    if len(x) == 7:
        reset = plan.strokes[-1]
        coeff = np.r_[reset.coefficients, 0.0] + x[6] * 1e6 * np.array(
            [0, 0, 0, 1, -3, 3, -1]
        )
        reset = ResetStroke(reset.start_s, reset.duration_s, coeff)
        if reset.radius_minimum() <= 1e3:
            raise ValueError("Reset crosses zero radius")
        plan = replace(plan, strokes=(*plan.strokes[:-1], reset))
    rotor = integrate_rotor(inputs, plan, omega, strength, rtol, max_step)
    pc, wc = rotor.angle_state(flight.capture_phase_s)
    pe, we = rotor.angle_state(flight.half_period_s)
    angle = np.arctan2(q[1], q[0])
    angle_error = np.arctan2(np.sin(pc - angle), np.cos(pc - angle))
    residual = np.array(
        [
            (flight.perigee_altitude_m - inputs.perigee_altitude_m) / 1e5,
            (flight.sol.y[4, -1] - inputs.collection_impulse_Ns)
            / max(inputs.collection_impulse_Ns, 1),
            angle_error,
            (wc - cross(q, w) / rc**2) * 1000,
            pe - phi + turns * 2 * np.pi,
            (we - omega) * 1000 / max(strength, 0.001),
        ]
    )
    if len(x) == 7:
        tension = [
            forces(flight, rotor, t)[3]
            for t in np.linspace(flight.capture_phase_s, flight.half_period_s, 81)
        ]
        residual = np.r_[residual, min(tension) - 0.01]
    return flight, rotor, residual


def refine(inputs, seed, strengths=(0.05, 0.2, 0.5, 1.0), turns=1):
    history = []
    x = np.array(seed, dtype=float)
    for strength in strengths:

        def residual(v, strength=strength, size=x.size):
            try:
                return candidate(inputs, v, strength, turns=turns)[2]
            except ValueError:
                return np.full(size, 1e3)

        fit = root(residual, x, tol=1e-8)
        history.append(
            {
                "strength": strength,
                "coordinates": fit.x.tolist(),
                "residual": fit.fun.tolist(),
                "evaluations": fit.nfev,
            }
        )
        if np.linalg.norm(fit.fun) > 1e-6:
            raise RuntimeError(str(history))
        x = fit.x
    fit = root(lambda v: candidate(inputs, v, 1.0, 2e-11, 15, turns)[2], x, tol=1e-9)
    flight, rotor, residual = candidate(inputs, fit.x, 1.0, 2e-11, 15, turns)
    if np.linalg.norm(residual) > 1e-7:
        raise RuntimeError(f"Tidal refinement failed: {residual}")
    return (
        flight,
        rotor,
        {
            "coordinates": fit.x.tolist(),
            "residual": residual.tolist(),
            "history": history,
        },
    )


def forces(flight, rotor, t):
    """Exact endpoint loads, including the explicit midpoint constraint force.

    Engines apply the same acceleration to the two composite endpoints. Thus
    they contribute no relative transverse acceleration. Their force magnitudes
    are proportional to instantaneous endpoint masses, including a latched scoop.
    """
    c = flight.inputs
    r, _rate, acc, phi, omega = rotor.state(t)
    u = np.array([np.cos(phi), np.sin(phi)])
    center, _ = circle(c, t)
    gp, gm = gravity(center + r * u), gravity(center - r * u)
    inward = r * omega**2 + np.dot(u, gp - gm) / 2 - acc
    mp = mm = c.mother_mass_kg / 2
    cell = int(np.floor(t / flight.half_period_s))
    loaded = t % flight.half_period_s >= flight.capture_phase_s
    if loaded:
        if cell % 2:
            mp += c.scoop_mass_kg
        else:
            mm += c.scoop_mass_kg
    tension = 2 * inward * mp * mm / (mp + mm)
    common = gravity(center) - (gp + gm) / 2 - tension * (1 / mm - 1 / mp) * u / 2
    return tension, common, np.array([mp, mm]), inward


def verify_cartesian(
    flight, rotor, cells=2, rtol=2e-11, max_step=10, tension_only=False
):
    """Replay two Cartesian endpoints with gravity, cable force and support.

    No kinematic positions, angular acceleration, or velocity resets are applied.
    Each mass transition is at an already matched catch/release, hence no impact.
    """
    c = flight.inputs
    y = np.r_[endpoint(c, rotor, 0, 1), endpoint(c, rotor, 0, -1)]
    errors = []
    for cell in range(cells):
        for stroke in rotor.plan.strokes:
            start = cell * flight.half_period_s + stroke.start_s
            end = start + stroke.duration_s
            # Fix masses within this hybrid interval; endpoint evaluation at a
            # boundary must not accidentally select the next mode's masses.
            masses = forces(flight, rotor, (start + end) / 2)[2]

            def rhs(t, state, masses=masses, start=start, end=end):
                command_t = np.clip(t, start + 1e-7, end - 1e-7)
                tension, common, _, _ = forces(flight, rotor, command_t)
                if tension_only:
                    tension = max(0.0, tension)
                rp, vp, rm, vm = state[:2], state[2:4], state[4:6], state[6:8]
                u = (rp - rm) / np.linalg.norm(rp - rm)
                return np.r_[
                    vp,
                    gravity(rp) + common - tension / masses[0] * u,
                    vm,
                    gravity(rm) + common + tension / masses[1] * u,
                ]

            times = np.linspace(start, end, 41)
            sol = solve_ivp(
                rhs,
                (start, end),
                y,
                method="DOP853",
                rtol=rtol,
                atol=rtol * 0.001,
                max_step=max_step,
                t_eval=times,
            )
            if not sol.success:
                raise RuntimeError(sol.message)
            exact = np.array(
                [
                    np.r_[endpoint(c, rotor, t, 1), endpoint(c, rotor, t, -1)]
                    for t in times
                ]
            )
            errors.extend((sol.y.T - exact).reshape(-1, 4))
            y = sol.y[:, -1]
    errors = np.array(errors)
    return {
        "max_position_error_m": float(np.linalg.norm(errors[:, :2], axis=1).max()),
        "max_velocity_error_m_s": float(np.linalg.norm(errors[:, 2:], axis=1).max()),
        "tension_only": tension_only,
    }


def event_metrics(flight, rotor):
    """Speeds explicitly distinguish inertial, air-relative and tip-relative."""
    result = {}
    for label, t in (
        ("release", 0.0),
        ("perigee", flight.perigee_time_s),
        ("catch", flight.flight_s),
    ):
        y = flight.sol.sol(t)[:4]
        _cm, cv = circle(flight.inputs, t)
        air = y[2:] - 7.2921159e-5 * normal(y[:2])
        record = {
            "time_s": float(t),
            "altitude_m": float(np.linalg.norm(y[:2]) - RE),
            "inertial_speed_m_s": float(np.linalg.norm(y[2:])),
            "air_relative_speed_m_s": float(np.linalg.norm(air)),
            "midpoint_relative_speed_m_s": float(np.linalg.norm(y[2:] - cv)),
        }
        if label != "perigee":
            tip = endpoint(flight.inputs, rotor, t)
            record["tip_relative_speed_m_s"] = float(np.linalg.norm(y[2:] - tip[2:]))
            record["tip_position_error_m"] = float(np.linalg.norm(y[:2] - tip[:2]))
        result[label] = record
    return result


def audit(flight, rotor, solver, samples=2401):
    """Full-orbit forces, closure and external energy/angular-momentum budgets."""
    c, H = flight.inputs, flight.half_period_s
    times = np.unique(
        np.r_[
            np.linspace(0, 2 * H, samples),
            [j * H + s.start_s for j in range(2) for s in rotor.plan.strokes],
        ]
    )
    states = np.array([fleet_state(flight, rotor, t) for t in times])
    spin = np.array([rotor.state(t) for t in times])
    loads = [forces(flight, rotor, t) for t in times]
    tension = np.array([a[0] for a in loads])
    support = np.array([a[1] * sum(a[2]) for a in loads])
    inward = np.array([a[3] for a in loads])
    attached_acceleration = []
    for t, (T, common, masses, _) in zip(times, loads):
        if t % H >= flight.capture_phase_s:
            phi = rotor.state(t)[3]
            u = np.array([np.cos(phi), np.sin(phi)])
            sign = 1 if int(t // H) % 2 else -1
            mass = masses[0 if sign == 1 else 1]
            attached_acceleration.append(np.linalg.norm(common - sign * T / mass * u))
    free_t = np.linspace(0, flight.flight_s, 4001)
    free_y = flight.sol.sol(free_t).T
    aero_peak = max(
        np.linalg.norm(
            atmosphere(
                y[:2],
                y[2:4],
                flight.reference_drag_m_s2,
                c.lift_to_drag,
                c.perigee_altitude_m,
                c.scale_height_m,
            )[0]
        )
        for y in free_y
    )
    # Integrate every smooth mode independently with high-order quadrature.
    nodes, weights = np.polynomial.legendre.leggauss(80)
    budget = np.zeros(
        5
    )  # support work, support torque impulse, reel work, |F|dt, reverse tangential impulse
    for cell in range(2):
        for stroke in rotor.plan.strokes:
            ts = cell * H + stroke.start_s + (nodes + 1) * stroke.duration_s / 2
            values = []
            for t in ts:
                T, common, masses, _ = forces(flight, rotor, t)
                ends = np.array([endpoint(c, rotor, t, sign) for sign in (1, -1)])
                F = masses[:, None] * common
                tangent = circle(c, t)[1]
                tangent /= np.linalg.norm(tangent)
                values.append(
                    [
                        np.sum(F * ends[:, 2:]),
                        np.sum(cross(ends[:, :2], F)),
                        -2 * T * rotor.state(t)[1],
                        np.linalg.norm(F.sum(axis=0)),
                        max(0.0, -np.dot(F.sum(axis=0), tangent)),
                    ]
                )
            budget += stroke.duration_s / 2 * (weights @ np.array(values))
    masses = np.array([c.mother_mass_kg / 2] * 2 + [c.scoop_mass_kg] * 2)
    energies = np.sum(
        masses
        * (
            np.sum(states[:, :, 2:] ** 2, axis=2) / 2
            - MU / np.linalg.norm(states[:, :, :2], axis=2)
        ),
        axis=1,
    )
    momenta = np.sum(masses * cross(states[:, :, :2], states[:, :, 2:]), axis=1)
    dE, dL = energies[-1] - energies[0], momenta[-1] - momenta[0]
    events = event_metrics(flight, rotor)
    end = rotor.angle_state(H)
    symmetry = np.array(
        [
            fleet_state(flight, rotor, t + H)
            + fleet_state(flight, rotor, t)[[1, 0, 3, 2]]
            for t in np.linspace(0, H, 151, endpoint=False)
        ]
    )
    spool_peak = max(s.acceleration_peak() for s in rotor.plan.strokes)
    report = {
        "status": "CIRCULAR_REFERENCE_ONLY",
        "verified_finite_mass_cycle": False,
        "model": "exact differential central gravity; explicit variable midpoint-support force",
        "solver": solver,
        "events": events,
        "half_period_s": H,
        "flight_s": flight.flight_s,
        "capture_phase_s": flight.capture_phase_s,
        "service_and_reset_time_s": H - flight.capture_phase_s,
        "initial_spin_rad_s": flight.initial_spin_rad_s,
        "initial_angle_rad": flight.initial_angle_rad,
        "release_radius_m": flight.release_radius_m,
        "hold_radius_m": rotor.plan.hold_radius_m,
        "intercept_radius_m": rotor.plan.intercept_radius_m,
        "peak_spool_acceleration_each_end_m_s2": spool_peak,
        "minimum_tension_N": float(tension.min()),
        "peak_tension_N": float(tension.max()),
        "peak_centripetal_acceleration_m_s2": float(
            np.max(spin[:, 0] * spin[:, 4] ** 2)
        ),
        "peak_collector_attached_acceleration_m_s2": float(max(attached_acceleration)),
        "peak_collector_aerodynamic_acceleration_m_s2": float(aero_peak),
        "peak_support_force_N": float(np.linalg.norm(support, axis=1).max()),
        "mean_support_force_magnitude_N": float(budget[3] / (2 * H)),
        "reverse_tangential_support_impulse_Ns": float(budget[4]),
        "peak_reel_power_W": float(np.max(np.abs(-2 * tension * spin[:, 1]))),
        "peak_reel_rate_each_end_m_s": float(np.max(abs(spin[:, 1]))),
        "mother_min_altitude_m": float(
            np.linalg.norm(states[:, :2, :2], axis=2).min() - RE
        ),
        "maximum_full_diameter_m": float(2 * spin[:, 0].max()),
        "phase_change_per_half_orbit_rad": float(end[0] - flight.initial_angle_rad),
        "spin_return_error_rad_s": float(end[1] - flight.initial_spin_rad_s),
        "half_orbit_symmetry_position_error_m": float(
            np.linalg.norm(symmetry[:, :, :2], axis=2).max()
        ),
        "half_orbit_symmetry_velocity_error_m_s": float(
            np.linalg.norm(symmetry[:, :, 2:], axis=2).max()
        ),
        "collection_impulse_each_Ns": float(flight.sol.y[4, -1]),
        "perigee_altitude_m": flight.perigee_altitude_m,
        "support_work_J": float(budget[0]),
        "reel_work_J": float(budget[2]),
        "aerodynamic_work_J": float(2 * flight.sol.y[5, -1]),
        "support_angular_impulse_kg_m2_s": float(budget[1]),
        "aerodynamic_angular_impulse_kg_m2_s": float(2 * flight.sol.y[6, -1]),
        "energy_balance_error_J": float(
            dE - budget[0] - budget[2] - 2 * flight.sol.y[5, -1]
        ),
        "angular_momentum_balance_error_kg_m2_s": float(
            dL - budget[1] - 2 * flight.sol.y[6, -1]
        ),
        "equivalent_circular_torque_replacement_thrust_N": float(
            -2 * flight.sol.y[6, -1] / ((RE + c.center_altitude_m) * c.period)
        ),
        "extrema_sampling_points": len(times),
        "cartesian_replay": verify_cartesian(flight, rotor),
        "independent_second_collector": verify_second_collector(flight, rotor),
    }
    report["circular_reference_cycle_closed"] = bool(
        events["catch"]["tip_position_error_m"] < 0.01
        and events["catch"]["tip_relative_speed_m_s"] < 1e-5
        and report["half_orbit_symmetry_position_error_m"] < 0.01
        and report["half_orbit_symmetry_velocity_error_m_s"] < 1e-5
        and abs(report["spin_return_error_rad_s"]) < 1e-10
        and tension.min() >= 0
        and spool_peak <= c.acceleration_limit_m_s2 * (1 + 1e-8)
        and report["mother_min_altitude_m"] >= c.mother_floor_m
        and H - flight.capture_phase_s >= c.service_time_s
        and report["cartesian_replay"]["max_position_error_m"] < 0.01
        and report["cartesian_replay"]["max_velocity_error_m_s"] < 1e-5
        and report["independent_second_collector"]["catch_position_error_m"] < 0.01
        and report["independent_second_collector"]["catch_velocity_error_m_s"] < 1e-5
    )
    report["violations"] = []
    for name, value, bound, kind in (
        ("negative_tension_N", float(tension.min()), 0.0, "lower"),
        (
            "mother_altitude_m",
            report["mother_min_altitude_m"],
            c.mother_floor_m,
            "lower",
        ),
        ("spool_acceleration_m_s2", spool_peak, c.acceleration_limit_m_s2, "upper"),
        ("service_time_s", H - flight.capture_phase_s, c.service_time_s, "lower"),
    ):
        if (kind == "lower" and value < bound - 1e-7) or (
            kind == "upper" and value > bound + 1e-7
        ):
            report["violations"].append(
                {"constraint": name, "value": float(value), "limit": float(bound)}
            )
    if report["violations"]:
        report["status"] = "CONSTRAINT_VIOLATION"
    report["power_screen_exceeded"] = report["peak_reel_power_W"] > c.reel_power_limit_W
    report["speed_screen_exceeded"] = (
        report["peak_reel_rate_each_end_m_s"] > c.reel_speed_limit_m_s
    )
    return report, {
        "time_s": times,
        "body_states": states,
        "rotor_states": spin,
        "altitude_m": np.linalg.norm(states[:, :, :2], axis=2) - RE,
        "tension_N": tension,
        "tension_acceleration_m_s2": inward,
        "support_force_N": support,
    }
