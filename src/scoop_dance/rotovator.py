"""Equal-mass mothership barbell, detachable scoop, and continuous propulsion.

The reduced coordinates integrate full endpoint gravity exactly, while a smooth
reel profile supplies the length constraint. Its required signed force is audited:
a candidate requiring compression is rejected, never called a cable solution.
"""

from dataclasses import asdict, dataclass, replace

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import least_squares

from .physics import G0, MU, RE, atmosphere, cross, gravity, normal


class TrajectoryViolation(RuntimeError):
    """A propagated body crossed a physical integration guard."""


@dataclass(frozen=True)
class Inputs:
    # mother_mass is BOTH equal halves together, excluding the scoop.
    mother_mass_kg: float = 5_000_000.0
    scoop_mass_kg: float = 500_000.0
    collection_impulse_Ns: float = 6_000_000.0
    center_altitude_m: float = 300_000.0
    perigee_altitude_m: float = 85_000.0
    mother_floor_m: float = 200_000.0
    acceleration_limit_m_s2: float = 0.1 * G0
    reel_speed_limit_m_s: float = 300.0
    reel_power_limit_W: float = 300e6
    lift_to_drag: float = 0.0
    scale_height_m: float = 7_000.0
    # None chooses the circular-reference angular-momentum replacement budget.
    thrust_N: float | None = None
    service_time_s: float = 300.0
    motor_efficiency: float = 1.0
    regeneration_efficiency: float = 1.0

    def __post_init__(self):
        if not all(np.isfinite(v) for v in asdict(self).values() if v is not None):
            raise ValueError("Inputs must be finite")
        if (
            min(
                self.mother_mass_kg,
                self.scoop_mass_kg,
                self.scale_height_m,
                self.acceleration_limit_m_s2,
                self.reel_speed_limit_m_s,
                self.reel_power_limit_W,
                self.service_time_s,
            )
            <= 0
        ):
            raise ValueError("Masses and physical limits must be positive")
        if self.collection_impulse_Ns < 0 or (
            self.thrust_N is not None and self.thrust_N < 0
        ):
            raise ValueError("Impulse and forward thrust must be nonnegative")
        if abs(self.lift_to_drag) > 1:
            raise ValueError("This study bounds |lift/drag| <= 1")
        if (
            not 0 < self.motor_efficiency <= 1
            or not 0 <= self.regeneration_efficiency <= 1
        ):
            raise ValueError("Motor efficiency must be in (0,1]; regeneration in [0,1]")

    @property
    def period(self):
        return 2 * np.pi * np.sqrt((RE + self.center_altitude_m) ** 3 / MU)

    @property
    def force(self):
        if self.thrust_N is not None:
            return self.thrust_N
        return (
            self.collection_impulse_Ns
            / self.period
            * (RE + self.perigee_altitude_m)
            / (RE + self.center_altitude_m)
        )


@dataclass(frozen=True)
class Shot:
    arm_m: float = 70_000.0  # half of initial full barbell length
    spin_rad_s: float = -0.0014
    phase_rad: float = 3.93
    flight_s: float = 4_450.0
    reference_drag_m_s2: float = 0.03
    reel_a_m: float = 0.0  # deviations of FULL length
    reel_b_m: float = 0.0


def reel(t, duration, length, a=0.0, b=0.0):
    """C2 profile, zero rate/acceleration at both ends; no prescribed spin.

    ell = L + a*sin(pi*s)^4 + b*sin(pi*s)^4*sin(2*pi*s).
    """
    z = np.pi * t / duration
    s, c = np.sin(z), np.cos(z)
    f, fz, fzz = s**4, 4 * s**3 * c, 12 * s * s * c * c - 4 * s**4
    h, hz, hzz = np.sin(2 * z), 2 * np.cos(2 * z), -4 * np.sin(2 * z)
    return (
        length + a * f + b * f * h,
        (a * fz + b * (fz * h + f * hz)) * np.pi / duration,
        (a * fzz + b * (fzz * h + 2 * fz * hz + f * hzz)) * (np.pi / duration) ** 2,
    )


def endpoints(y, m1, m2, length, rate):
    u = np.array([np.cos(y[4]), np.sin(y[4])])
    relative = rate * u + length * y[5] * normal(u)
    f1, f2 = m1 / (m1 + m2), m2 / (m1 + m2)
    return (
        y[:2] - f2 * length * u,
        y[2:4] - f2 * relative,
        y[:2] + f1 * length * u,
        y[2:4] + f1 * relative,
    )


def pair_dynamics(y, m1, m2, line, force):
    length, rate, accel = line
    r1, v1, r2, v2 = endpoints(y, m1, m2, length, rate)
    u = (r2 - r1) / length
    # Fixed thrust force per mothership half, even when one carries the scoop.
    f1 = force / 2 * normal(r1) / np.linalg.norm(r1)
    f2 = force / 2 * normal(r2) / np.linalg.norm(r2)
    a1, a2 = gravity(r1) + f1 / m1, gravity(r2) + f2 / m2
    dg = a2 - a1
    omega_dot = np.dot(normal(u), dg) / length - 2 * rate * y[5] / length
    tension = m1 * m2 / (m1 + m2) * (np.dot(u, dg) + length * y[5] ** 2 - accel)
    derivative = np.r_[y[2:4], (m1 * a1 + m2 * a2) / (m1 + m2), y[5], omega_dot]
    power = np.dot(f1, v1) + np.dot(f2, v2)
    torque = cross(r1, f1) + cross(r2, f2)
    return derivative, tension, power, torque


def initial_state(inputs, shot):
    radius = RE + inputs.center_altitude_m
    pair = np.array(
        [radius, 0.0, 0.0, np.sqrt(MU / radius), shot.phase_rad, shot.spin_rad_s]
    )
    half = inputs.mother_mass_kg / 2
    _, _, rs, vs = endpoints(pair, half, half, 2 * shot.arm_m, 0.0)
    # [pair 6, free scoop 4, scalar drag impulse, aero work/torque,
    #  thrust work/torque, reel work]
    return np.r_[pair, rs, vs, np.zeros(6)]


def propagate(inputs, shot, *, rtol=2e-9, max_step=40.0, samples=801):
    if shot.arm_m <= 0 or shot.flight_s <= 0 or shot.reference_drag_m_s2 < 0:
        raise ValueError("Positive arm/flight and nonnegative drag required")
    # Positivity holds for the whole continuous profile, not just the samples.
    if 2 * shot.arm_m <= abs(shot.reel_a_m) + abs(shot.reel_b_m):
        raise ValueError("Reel coefficients could collapse the barbell")
    half = inputs.mother_mass_kg / 2

    def rhs(t, y):
        line = reel(t, shot.flight_s, 2 * shot.arm_m, shot.reel_a_m, shot.reel_b_m)
        dp, tension, power, torque = pair_dynamics(y, half, half, line, inputs.force)
        aero, drag = atmosphere(
            y[6:8],
            y[8:10],
            shot.reference_drag_m_s2,
            inputs.lift_to_drag,
            inputs.perigee_altitude_m,
            inputs.scale_height_m,
        )
        f = inputs.scoop_mass_kg * aero
        return np.r_[
            dp,
            y[8:10],
            gravity(y[6:8]) + aero,
            inputs.scoop_mass_kg * drag,
            np.dot(f, y[8:10]),
            cross(y[6:8], f),
            power,
            torque,
            -tension * line[1],
        ]

    def perigee(t, y):
        return np.dot(y[6:8], y[8:10])

    perigee.direction = 1

    def ground(t, y):
        r1, _, r2, _ = endpoints(
            y,
            half,
            half,
            *reel(t, shot.flight_s, 2 * shot.arm_m, shot.reel_a_m, shot.reel_b_m)[:2],
        )
        return (
            min(np.linalg.norm(r1), np.linalg.norm(r2), np.linalg.norm(y[6:8]))
            - RE
            - 30_000
        )

    ground.terminal = True
    ground.direction = -1
    sol = solve_ivp(
        rhs,
        (0.0, shot.flight_s),
        initial_state(inputs, shot),
        method="DOP853",
        rtol=rtol,
        atol=rtol * 1e-3,
        max_step=max_step,
        dense_output=True,
        events=(perigee, ground),
    )
    if not sol.success:
        raise RuntimeError(sol.message)
    if sol.t[-1] < shot.flight_s - 1e-6:
        raise TrajectoryViolation(
            f"Body reached 30 km altitude guard at {sol.t[-1]:.6f} s"
        )
    times = np.linspace(0, shot.flight_s, samples)
    return sol, times, sol.sol(times).T


def encounter_residual(inputs, shot):
    sol, _, _ = propagate(inputs, shot, samples=2, rtol=1e-8, max_step=70.0)
    final = sol.y[:, -1]
    half = inputs.mother_mass_kg / 2
    _, _, tip, tipv = endpoints(final, half, half, 2 * shot.arm_m, 0.0)
    if len(sol.y_events[0]) != 1:
        raise ValueError(
            "Require exactly one atmospheric perigee between release and return"
        )
    altitude = np.linalg.norm(sol.y_events[0][0, 6:8]) - RE
    return np.r_[
        (final[6:8] - tip) / 10_000.0,
        (final[8:10] - tipv) / 10.0,
        (altitude - inputs.perigee_altitude_m) / 10_000.0,
        (final[10] - inputs.collection_impulse_Ns)
        / max(inputs.collection_impulse_Ns, 1.0),
    ]


def search(inputs, seeds=None, max_nfev=150):
    """Multistart encounter shooting; signed-force continuation is audited later.

    Six equations, seven coordinates: least-squares chooses a nearby member.
    This is deliberately not presented as a global minimum or a periodic cycle.
    """
    lower = np.array([20.0, -5.0, 0.01, 0.55, -5.0, -0.7, -0.7])
    upper = np.array([180.0, 5.0, 2 * np.pi - 0.01, 1.15, 0.0, 0.7, 0.7])

    def unpack(x):
        return Shot(
            x[0] * 1000,
            x[1] * 0.001,
            x[2],
            x[3] * inputs.period,
            10 ** x[4] if inputs.collection_impulse_Ns else 0.0,
            x[5] * x[0] * 1000,
            x[6] * x[0] * 1000,
        )

    if seeds is None:
        seeds = [
            [75.0, -1.4, 3.93, 0.82, -1.5, 0.0, 0.0],
            [75.0, -1.2, 1.25, 0.92, -1.5, 0.0, 0.0],
            [90.0, -1.2, 2.73, 0.98, -1.5, 0.0, 0.0],
        ]
    scale = upper - lower
    records = []
    for seed in seeds:

        def fun(z):
            try:
                return encounter_residual(inputs, unpack(lower + scale * z))
            except (ValueError, RuntimeError, FloatingPointError):
                return np.full(6, 1e3)

        z = np.clip((np.asarray(seed) - lower) / scale, 1e-7, 1 - 1e-7)
        fit = least_squares(
            fun,
            z,
            bounds=(np.zeros(7), np.ones(7)),
            max_nfev=max_nfev,
            diff_step=2e-5,
            xtol=1e-9,
            ftol=1e-9,
            gtol=1e-9,
        )
        shot = unpack(lower + scale * fit.x)
        records.append(
            {
                "shot": asdict(shot),
                "residual_norm": float(np.linalg.norm(fit.fun)),
                "nfev": fit.nfev,
                "solver_message": fit.message,
            }
        )
    return sorted(records, key=lambda r: r["residual_norm"])


def constrained_search(inputs, shot, max_nfev=150):
    """Local constrained feasibility search including altitude and lift freedom.

    Hard constraints enter as nonnegative violation residuals on a time mesh.
    A zero objective satisfies both encounter equations and that mesh; an
    independent dense replay remains mandatory. Nonzero objectives are failures,
    not acceptable trades of capture accuracy for a shorter cable.
    """
    lower = np.array([20.0, -5.0, 0.01, 0.55, -5.0, -0.7, -0.7, 240.0, -1.0])
    upper = np.array([180.0, 5.0, 2 * np.pi - 0.01, 1.08, 0.0, 0.7, 0.7, 550.0, 1.0])
    scale = upper - lower
    x0 = np.array(
        [
            shot.arm_m / 1000,
            shot.spin_rad_s * 1000,
            shot.phase_rad,
            shot.flight_s / inputs.period,
            np.log10(max(shot.reference_drag_m_s2, 1e-5)),
            shot.reel_a_m / shot.arm_m,
            shot.reel_b_m / shot.arm_m,
            inputs.center_altitude_m / 1000,
            inputs.lift_to_drag,
        ]
    )

    def unpack(x):
        c = replace(inputs, center_altitude_m=x[7] * 1000, lift_to_drag=x[8])
        s = Shot(
            x[0] * 1000,
            x[1] * 0.001,
            x[2],
            x[3] * c.period,
            10 ** x[4] if c.collection_impulse_Ns else 0.0,
            x[5] * x[0] * 1000,
            x[6] * x[0] * 1000,
        )
        return c, s

    count = 81

    def fun(z):
        c, s = unpack(lower + scale * z)
        try:
            sol, t, y = propagate(c, s, samples=count, rtol=1e-8, max_step=70.0)
            if len(sol.y_events[0]) != 1:
                raise ValueError("Not one perigee")
            report, a = diagnostics(c, s, sol, t, y)
            half = c.mother_mass_kg / 2
            _, _, tip, vt = endpoints(y[-1], half, half, 2 * s.arm_m, 0.0)
            residual = np.r_[
                (y[-1, 6:8] - tip) / 10000,
                (y[-1, 8:10] - vt) / 10,
                (report["perigee_altitudes_m"][0] - c.perigee_altitude_m) / 10000,
                (y[-1, 10] - c.collection_impulse_Ns) / max(c.collection_impulse_Ns, 1),
            ]
            constraints = np.r_[
                np.minimum(a["tension_N"], 0) / half / 0.1,
                np.minimum(a["altitude_m"][:, :2].min(axis=1) - c.mother_floor_m, 0)
                / 10000,
                np.maximum(
                    a["acceleration_m_s2"].max(axis=1) - c.acceleration_limit_m_s2, 0
                )
                / 0.1,
                np.maximum(abs(a["line_rate_m_s"]) - c.reel_speed_limit_m_s, 0) / 100,
                np.maximum(
                    abs(a["tension_N"] * a["line_rate_m_s"]) - c.reel_power_limit_W, 0
                )
                / 1e8,
                max(s.flight_s + c.service_time_s - c.period, 0) / 100,
            ]
            return np.r_[residual, constraints]
        except (ValueError, RuntimeError, FloatingPointError):
            return np.full(6 + 5 * count + 1, 1e3)

    fit = least_squares(
        fun,
        np.clip((x0 - lower) / scale, 1e-7, 1 - 1e-7),
        bounds=(np.zeros(9), np.ones(9)),
        max_nfev=max_nfev,
        diff_step=2e-5,
        xtol=1e-9,
        ftol=1e-9,
        gtol=1e-9,
    )
    c, s = unpack(lower + scale * fit.x)
    return {
        "inputs": asdict(c),
        "shot": asdict(s),
        "residual_norm": float(np.linalg.norm(fit.fun)),
        "encounter_residual_norm": float(np.linalg.norm(fit.fun[:6])),
        "nfev": fit.nfev,
        "solver_message": fit.message,
        "mesh_samples": count,
        "search_bounds": {"lower": lower.tolist(), "upper": upper.tolist()},
    }


def diagnostics(inputs, shot, sol, times, states):
    half = inputs.mother_mass_kg / 2
    masses = np.array([half, half, inputs.scoop_mass_kg])
    positions, velocities, tensions, line_rates, line_lengths, accelerations = (
        [],
        [],
        [],
        [],
        [],
        [],
    )
    for t, y in zip(times, states):
        line = reel(t, shot.flight_s, 2 * shot.arm_m, shot.reel_a_m, shot.reel_b_m)
        r1, v1, r2, v2 = endpoints(y, half, half, *line[:2])
        _, tension, _, _ = pair_dynamics(y, half, half, line, inputs.force)
        positions.append([r1, r2, y[6:8]])
        velocities.append([v1, v2, y[8:10]])
        tensions.append(tension)
        line_rates.append(line[1])
        line_lengths.append(line[0])
        u = (r2 - r1) / line[0]
        a1 = tension * u / half + inputs.force / 2 / half * normal(r1) / np.linalg.norm(
            r1
        )
        a2 = -tension * u / half + inputs.force / 2 / half * normal(
            r2
        ) / np.linalg.norm(r2)
        aero, _ = atmosphere(
            y[6:8],
            y[8:10],
            shot.reference_drag_m_s2,
            inputs.lift_to_drag,
            inputs.perigee_altitude_m,
            inputs.scale_height_m,
        )
        accelerations.append(
            [np.linalg.norm(a1), np.linalg.norm(a2), np.linalg.norm(aero)]
        )
    positions, velocities = np.array(positions), np.array(velocities)
    tension, rate = np.array(tensions), np.array(line_rates)
    accel = np.array(accelerations)
    altitudes = np.linalg.norm(positions, axis=2) - RE
    energy = np.sum(
        masses
        * (np.sum(velocities**2, axis=2) / 2 - MU / np.linalg.norm(positions, axis=2)),
        axis=1,
    )
    momentum = np.sum(masses * cross(positions, velocities), axis=1)
    energy_error = energy - energy[0] - states[:, 11] - states[:, 13] - states[:, 15]
    momentum_error = momentum - momentum[0] - states[:, 12] - states[:, 14]
    dr = positions[-1, 2] - positions[-1, 1]
    dv = velocities[-1, 2] - velocities[-1, 1]
    perigees = [float(np.linalg.norm(y[6:8]) - RE) for y in sol.y_events[0]]
    violations = []

    def check(name, series, limit, lower=False):
        bad = np.flatnonzero(series < limit if lower else series > limit)
        if len(bad):
            i = int(bad[0])
            violations.append(
                {
                    "constraint": name,
                    "first_sample_time_s": float(times[i]),
                    "value": float(series[i]),
                    "limit": float(limit),
                }
            )

    check("negative_tension_N", tension, -1e-5, True)
    check(
        "mother_altitude_m", altitudes[:, :2].min(axis=1), inputs.mother_floor_m, True
    )
    check(
        "non_gravitational_acceleration_m_s2",
        accel.max(axis=1),
        inputs.acceleration_limit_m_s2,
    )
    check("reel_speed_m_s", abs(rate), inputs.reel_speed_limit_m_s)
    check("reel_power_W", abs(tension * rate), inputs.reel_power_limit_W)
    if perigees and min(perigees) < inputs.perigee_altitude_m - 1.0:
        violations.append(
            {
                "constraint": "scoop_perigee_m",
                "value": min(perigees),
                "limit": inputs.perigee_altitude_m,
            }
        )
    if len(perigees) != 1:
        violations.append(
            {"constraint": "one_atmospheric_pass", "value": len(perigees), "limit": 1}
        )
    if abs(states[-1, 10] - inputs.collection_impulse_Ns) > max(
        1.0, 1e-5 * inputs.collection_impulse_Ns
    ):
        violations.append(
            {
                "constraint": "collection_impulse_Ns",
                "value": float(states[-1, 10]),
                "limit": inputs.collection_impulse_Ns,
            }
        )
    if shot.flight_s + inputs.service_time_s > inputs.period:
        violations.append(
            {
                "constraint": "one_orbit_service_time_s",
                "value": inputs.period - shot.flight_s,
                "limit": inputs.service_time_s,
            }
        )
    encounter_closed = np.linalg.norm(dr) < 10 and np.linalg.norm(dv) < 0.01
    mechanical_power = -tension * rate
    motoring = float(np.trapezoid(np.maximum(mechanical_power, 0), times))
    recovered = float(np.trapezoid(np.maximum(-mechanical_power, 0), times))
    status = (
        "CONSTRAINT_VIOLATION"
        if violations
        else ("IDEALIZED_ONLY" if encounter_closed else "NO_FEASIBLE_SOLUTION_FOUND")
    )
    result = {
        "status": status,
        "encounter_closed": bool(encounter_closed),
        "verified_cycle": False,
        "inputs": asdict(inputs),
        "shot": asdict(shot),
        "total_continuous_thrust_N": inputs.force,
        "encounter_position_error_m": float(np.linalg.norm(dr)),
        "encounter_speed_error_m_s": float(np.linalg.norm(dv)),
        "perigee_altitudes_m": perigees,
        "drag_impulse_Ns": float(states[-1, 10]),
        "mother_min_altitude_m": float(altitudes[:, :2].min()),
        "peak_acceleration_m_s2": float(accel.max()),
        "minimum_tension_N": float(tension.min()),
        "peak_tension_N": float(tension.max()),
        "maximum_full_length_m": float(max(line_lengths)),
        "peak_reel_speed_m_s": float(max(abs(rate))),
        "peak_reel_power_W": float(max(abs(tension * rate))),
        "reel_work_J": float(states[-1, 15]),
        "aero_work_J": float(states[-1, 11]),
        "gross_reel_motoring_J": motoring,
        "gross_reel_recovery_J": recovered,
        "reel_electrical_net_J": motoring / inputs.motor_efficiency
        - recovered * inputs.regeneration_efficiency,
        "reel_conversion_heat_J": motoring * (1 / inputs.motor_efficiency - 1)
        + recovered * (1 - inputs.regeneration_efficiency),
        "aero_angular_momentum_kg_m2_s": float(states[-1, 12]),
        "thrust_work_J": float(states[-1, 13]),
        "thrust_angular_momentum_kg_m2_s": float(states[-1, 14]),
        "circular_torque_replacement_work_J": float(
            -states[-1, 12] * 2 * np.pi / inputs.period
        ),
        "energy_not_replaced_by_circular_torque_thrust_J": float(
            -states[-1, 11] + states[-1, 12] * 2 * np.pi / inputs.period
        ),
        "energy_accounting_error_J": float(max(abs(energy_error))),
        "angular_momentum_accounting_error_kg_m2_s": float(max(abs(momentum_error))),
        "mother_phase_turns": float(
            np.unwrap(np.arctan2(states[:, 1], states[:, 0]))[-1] / (2 * np.pi)
        ),
        "violations": violations,
    }
    arrays = {
        "time_s": times,
        "state": states,
        "positions_m": positions,
        "velocities_m_s": velocities,
        "tension_N": tension,
        "length_m": np.array(line_lengths),
        "line_rate_m_s": rate,
        "altitude_m": altitudes,
        "acceleration_m_s2": accel,
        "energy_accounting_error_J": energy_error,
        "angular_momentum_accounting_error": momentum_error,
    }
    return result, arrays


def loaded_reset(
    inputs,
    shot,
    flight_sol,
    *,
    duration=None,
    reel_a_m=0.0,
    reel_b_m=0.0,
    rtol=2e-10,
    max_step=20.0,
):
    """Conditional loaded service/rephase leg; meaningful only at a matched catch.

    Boundary-value continuation starts with the head state, without correcting
    the scoop's arrival. Callers MUST check the four encounter residuals first.
    No inelastic catch or hidden velocity correction is implemented here.
    """
    half = inputs.mother_mass_kg / 2
    m1, m2 = half, half + inputs.scoop_mass_kg
    final = flight_sol.y[:, -1]
    r1, v1, r2, v2 = endpoints(final, half, half, 2 * shot.arm_m, 0.0)
    initial = np.r_[
        (m1 * r1 + m2 * r2) / (m1 + m2),
        (m1 * v1 + m2 * v2) / (m1 + m2),
        final[4:6],
        np.zeros(3),
    ]
    duration = inputs.period - shot.flight_s if duration is None else duration
    if duration < inputs.service_time_s:
        raise ValueError("Less than the requested tip service time remains")

    def rhs(t, y):
        line = reel(t, duration, 2 * shot.arm_m, reel_a_m, reel_b_m)
        dp, tension, power, torque = pair_dynamics(y, m1, m2, line, inputs.force)
        return np.r_[dp, power, torque, -tension * line[1]]

    sol = solve_ivp(
        rhs,
        (0.0, duration),
        initial,
        method="DOP853",
        rtol=rtol,
        atol=rtol * 1e-3,
        max_step=max_step,
        dense_output=True,
    )
    if not sol.success:
        raise RuntimeError(sol.message)
    t = np.linspace(0, duration, 501)
    states = sol.sol(t).T
    rr, vv, tension = [], [], []
    for ti, y in zip(t, states):
        line = reel(ti, duration, 2 * shot.arm_m, reel_a_m, reel_b_m)
        r1, v1, r2, v2 = endpoints(y, m1, m2, *line[:2])
        rr.append([r1, r2])
        vv.append([v1, v2])
        tension.append(pair_dynamics(y, m1, m2, line, inputs.force)[1])
    rr, vv = np.array(rr), np.array(vv)
    # Compare physical mothership halves after subtracting the service payload.
    cm, cv = rr[-1].mean(axis=0), vv[-1].mean(axis=0)
    angle = np.arctan2(cm[1], cm[0])
    rotation = np.array(
        [[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]]
    )
    target = initial_state(inputs, shot)
    cm_error = rotation @ cm - target[:2]
    cv_error = rotation @ cv - target[2:4]
    phase_error = (states[-1, 4] - angle - shot.phase_rad + np.pi) % (2 * np.pi) - np.pi
    spin_error = states[-1, 5] - shot.spin_rad_s
    altitudes = np.linalg.norm(rr, axis=2) - RE
    return {
        "conditional_on_matched_capture": True,
        "service_at_tip": True,
        "duration_s": duration,
        "center_radius_error_m": float(cm_error[0]),
        "center_velocity_error_m_s": cv_error.tolist(),
        "rotor_phase_error_rad": float(phase_error),
        "rotor_spin_error_rad_s": float(spin_error),
        "minimum_tension_N": float(min(tension)),
        "mother_min_altitude_m": float(altitudes.min()),
        "peak_tether_acceleration_m_s2": float(
            max(abs(np.array(tension))) / min(m1, m2)
        ),
        "repeatable": False,
    }, {
        "time_s": t,
        "positions_m": rr,
        "velocities_m_s": vv,
        "state": states,
        "tension_N": np.array(tension),
    }
