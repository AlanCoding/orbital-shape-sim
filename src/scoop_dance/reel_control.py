"""Two-coordinate reel shooting and a periodic, staggered two-collector example.

Explicit first-pass idealization: a prescribed circular mothership midpoint and
a torque-free barbell about it (tidal torque and finite-mass midpoint recoil are
omitted). The collector follows full central gravity with continuous atmosphere.
Spool acceleration means |r_ddot| at EACH endpoint, not the full line's |D_ddot|.
The cable is additionally required to remain in tension in this idealization.
No transverse force or arbitrary angular-acceleration command is used.
"""

from dataclasses import dataclass

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq, minimize_scalar, root

from .physics import MU, RE, atmosphere, cross, normal
from .rotovator import Inputs

_NODES, _WEIGHTS = np.polynomial.legendre.leggauss(64)
_NODES = (_NODES + 1) / 2
_WEIGHTS = _WEIGHTS / 2


@dataclass(frozen=True)
class Stroke:
    """C2 quintic radius trajectory, with physical endpoint rates."""

    start_s: float
    duration_s: float
    coefficients: np.ndarray

    @classmethod
    def between(cls, start, duration, r0, v0, r1, v1):
        if duration <= 0:
            raise ValueError("A stroke needs positive duration")
        dr = r1 - r0
        c = np.array(
            [
                r0,
                duration * v0,
                0.0,
                10 * dr - duration * (6 * v0 + 4 * v1),
                -15 * dr + duration * (8 * v0 + 7 * v1),
                6 * dr - 3 * duration * (v0 + v1),
            ]
        )
        return cls(start, duration, c)

    def at_fraction(self, s):
        c, duration = self.coefficients, self.duration_s
        return (
            np.polynomial.polynomial.polyval(s, c),
            np.polynomial.polynomial.polyval(s, np.arange(1, 6) * c[1:]) / duration,
            np.polynomial.polynomial.polyval(
                s, np.arange(2, 6) * np.arange(1, 5) * c[2:]
            )
            / duration**2,
        )

    def acceleration_peak(self):
        c = self.coefficients
        critical = np.polynomial.polynomial.polyroots([6 * c[3], 24 * c[4], 60 * c[5]])
        points = [0.0, 1.0] + [
            z.real for z in critical if abs(z.imag) < 1e-9 and 0 < z.real < 1
        ]
        return float(max(abs(self.at_fraction(s)[2]) for s in points))

    def radius_minimum(self):
        critical = np.polynomial.polynomial.polyroots(
            np.arange(1, 6) * self.coefficients[1:]
        )
        points = [0.0, 1.0] + [
            z.real for z in critical if abs(z.imag) < 1e-9 and 0 < z.real < 1
        ]
        return float(min(self.at_fraction(s)[0] for s in points))

    def tension_minimum(self, h, refine=True):
        """Required cable acceleration: h²/r³ - r_ddot, positive inward."""
        grid = np.linspace(0.0, 1.0, 97)

        def value(s):
            r, _, a = self.at_fraction(s)
            return h * h / r**3 - a

        values = value(grid)
        result = float(values.min())
        if refine:
            for i in range(1, len(grid) - 1):
                if values[i] <= values[i - 1] and values[i] <= values[i + 1]:
                    fit = minimize_scalar(
                        value,
                        bounds=(grid[i - 1], grid[i + 1]),
                        method="bounded",
                        options={"xatol": 1e-13},
                    )
                    result = min(result, float(fit.fun))
        return result

    def phase(self, h, fraction=1.0):
        r, _, _ = self.at_fraction(_NODES * fraction)
        if np.min(r) <= 0:
            raise ValueError("Stroke crosses zero radius")
        return float(self.duration_s * fraction * np.sum(_WEIGHTS * h / r**2))


def transition_duration(r0, v0, r1, v1, h, acceleration_limit):
    """Choose duration, not a third shooting coordinate.

    Start with a smooth conservative estimate; stretch it until both the exact
    acceleration peak and unilateral-tension condition pass. No claim of a
    time-optimal bang-bang maneuver is made. The small tension margin avoids a
    numerically marginal slack/taut switch.
    """
    duration = max(
        1.0,
        np.sqrt(6 * abs(r1 - r0) / acceleration_limit),
        2 * abs(v1 - v0) / acceleration_limit,
    )

    def stroke(t):
        return Stroke.between(0.0, t, r0, v0, r1, v1)

    for _ in range(80):
        peak = stroke(duration).acceleration_peak()
        if peak <= acceleration_limit * (1 + 1e-11):
            break
        duration *= np.sqrt(peak / acceleration_limit) * (1 + 1e-12)
    else:
        raise ValueError("Could not bound transition acceleration")

    def margin(t):
        s = stroke(t)
        if s.radius_minimum() <= 100.0:
            return -1e6
        return s.tension_minimum(h, refine=False) - 0.001

    if margin(duration) < 0:
        low, high = duration, duration
        for _ in range(40):
            high *= 1.08
            if margin(high) >= 0:
                duration = brentq(margin, low, high, xtol=1e-9) * (1 + 1e-5)
                break
        else:
            raise ValueError("No positive-radius, tension-only transition found")
    result = stroke(duration)
    if (
        result.acceleration_peak() > acceleration_limit * (1 + 1e-8)
        or result.tension_minimum(h) < 0
    ):
        raise ValueError("Transition failed independent force audit")
    return duration


@dataclass(frozen=True)
class ReelPlan:
    initial_angle_rad: float
    specific_spin_m2_s: float
    half_period_s: float
    capture_phase_s: float
    hold_radius_m: float
    intercept_radius_m: float
    strokes: tuple[Stroke, ...]

    def local_state(self, t):
        for stroke in self.strokes:
            if t <= stroke.start_s + stroke.duration_s + 1e-8:
                return stroke.at_fraction(
                    np.clip((t - stroke.start_s) / stroke.duration_s, 0.0, 1.0)
                )
        return self.strokes[-1].at_fraction(1.0)

    def phase(self, t):
        turns = int(np.floor(t / self.half_period_s))
        local = t - turns * self.half_period_s
        full = sum(s.phase(self.specific_spin_m2_s) for s in self.strokes)
        partial = 0.0
        for s in self.strokes:
            fraction = np.clip((local - s.start_s) / s.duration_s, 0.0, 1.0)
            partial += s.phase(self.specific_spin_m2_s, fraction)
        return self.initial_angle_rad + turns * full + partial

    def state(self, t):
        local = t % self.half_period_s
        r, rate, accel = self.local_state(local)
        return np.array([r, rate, accel, self.phase(t), self.specific_spin_m2_s / r**2])


def make_plan(
    r0,
    omega0,
    phi0,
    capture_phase,
    half_period,
    hold_radius,
    intercept_radius,
    intercept_rate,
    acceleration_limit,
):
    h = r0 * r0 * omega0
    if (
        min(r0, hold_radius, intercept_radius) <= 0
        or not 0 < capture_phase < half_period
    ):
        raise ValueError("Invalid reel geometry or event order")
    t1 = transition_duration(r0, 0.0, hold_radius, 0.0, h, acceleration_limit)
    t2 = transition_duration(
        hold_radius, 0.0, intercept_radius, intercept_rate, h, acceleration_limit
    )
    dwell = capture_phase - t1 - t2
    if dwell < 0:
        raise ValueError("Reel strokes do not fit before interception")
    strokes = [Stroke.between(0.0, t1, r0, 0.0, hold_radius, 0.0)]
    if dwell > 1e-8:
        strokes.append(Stroke.between(t1, dwell, hold_radius, 0.0, hold_radius, 0.0))
    strokes.append(
        Stroke.between(
            capture_phase - t2, t2, hold_radius, 0.0, intercept_radius, intercept_rate
        )
    )
    strokes.append(
        Stroke.between(
            capture_phase,
            half_period - capture_phase,
            intercept_radius,
            intercept_rate,
            r0,
            0.0,
        )
    )
    if any(s.radius_minimum() <= 0 for s in strokes):
        raise ValueError("Reset crosses zero radius")
    return ReelPlan(
        phi0,
        h,
        half_period,
        capture_phase,
        hold_radius,
        intercept_radius,
        tuple(strokes),
    )


def solve_inner(
    r0,
    omega0,
    phi0,
    capture_phase,
    half_period,
    target_position,
    target_velocity,
    acceleration_limit,
    extra_turns=0,
):
    """Solve angle and diameter with exactly (hold radius, intercept radius).

    The two-dimensional system is triangular: diameter fixes the second
    coordinate directly, and a bracketed scalar solve fixes the first. Radial
    catch speed is an orbital boundary condition, not another control variable.
    The tangential speed remains a residual for the outer orbit solve.
    """
    rc = np.linalg.norm(target_position)
    rate = np.dot(target_position, target_velocity) / rc
    angle = np.arctan2(target_position[1], target_position[0])
    if omega0 >= 0:
        raise ValueError("This first-pass branch uses retrograde rotor spin")
    target_change = -((phi0 - angle) % (2 * np.pi)) - 2 * np.pi * extra_turns

    def trial(rh):
        return make_plan(
            r0,
            omega0,
            phi0,
            capture_phase,
            half_period,
            rh,
            rc,
            rate,
            acceleration_limit,
        )

    def residual(rh):
        p = trial(rh)
        return p.phase(capture_phase) - phi0 - target_change

    previous = None
    for rh in np.geomspace(max(1000.0, r0 * 0.015), r0, 65):
        try:
            value = residual(rh)
        except ValueError:
            previous = None
            continue
        if previous is not None and value * previous[1] <= 0:
            radius = brentq(residual, previous[0], rh, xtol=1e-7)
            plan = trial(radius)
            # The reset is part of the periodic controller, so it is audited too.
            if any(
                s.acceleration_peak() > acceleration_limit * (1 + 1e-7)
                or s.tension_minimum(plan.specific_spin_m2_s) < -1e-7
                for s in plan.strokes
            ):
                raise ValueError(
                    "Capture fits, but reset violates a spool/tension constraint"
                )
            return plan, np.array(
                [residual(radius), 2 * (plan.intercept_radius_m - rc)]
            )
        previous = (rh, value)
    raise ValueError("No phase root for this winding count within the available time")


@dataclass
class CollectorFlight:
    inputs: Inputs
    release_radius_m: float
    initial_spin_rad_s: float
    initial_angle_rad: float
    capture_phase_s: float
    reference_drag_m_s2: float
    sol: object
    target_position_m: np.ndarray
    target_velocity_m_s: np.ndarray
    perigee_altitude_m: float
    perigee_time_s: float

    @property
    def half_period_s(self):
        return self.inputs.period / 2

    @property
    def flight_s(self):
        return self.half_period_s + self.capture_phase_s

    @property
    def initial_h(self):
        return self.release_radius_m**2 * self.initial_spin_rad_s


def circle(inputs, t):
    radius = RE + inputs.center_altitude_m
    n = 2 * np.pi / inputs.period
    r = radius * np.array([np.cos(n * t), np.sin(n * t)])
    return r, n * normal(r)


def fly(
    inputs, r0, omega, phi, capture_phase, reference_drag, rtol=2e-10, max_step=30.0
):
    duration = inputs.period / 2 + capture_phase
    if not 0 < capture_phase < inputs.period / 2 or r0 <= 0:
        raise ValueError("Require a flight between half and one mothership orbit")
    cm, cv = circle(inputs, 0.0)
    u = np.array([np.cos(phi), np.sin(phi)])
    initial = np.r_[cm + r0 * u, cv + r0 * omega * normal(u), 0.0, 0.0, 0.0]

    def rhs(t, y):
        aero, drag = atmosphere(
            y[:2],
            y[2:4],
            reference_drag,
            inputs.lift_to_drag,
            inputs.perigee_altitude_m,
            inputs.scale_height_m,
        )
        g = -MU * y[:2] / np.linalg.norm(y[:2]) ** 3
        force = inputs.scoop_mass_kg * aero
        return np.r_[
            y[2:4],
            g + aero,
            inputs.scoop_mass_kg * drag,
            np.dot(force, y[2:4]),
            cross(y[:2], force),
        ]

    def peri(t, y):
        return np.dot(y[:2], y[2:4])

    peri.direction = 1

    def ground(t, y):
        return np.linalg.norm(y[:2]) - RE - 30000.0

    ground.terminal = True
    ground.direction = -1
    sol = solve_ivp(
        rhs,
        (0, duration),
        initial,
        method="DOP853",
        rtol=rtol,
        atol=rtol * 0.001,
        max_step=max_step,
        dense_output=True,
        events=(peri, ground),
    )
    if not sol.success or sol.t[-1] < duration - 1e-6 or len(sol.y_events[0]) != 1:
        raise ValueError("Require one complete, non-impacting atmospheric pass")
    cm, cv = circle(inputs, duration)
    return CollectorFlight(
        inputs,
        r0,
        omega,
        phi,
        capture_phase,
        reference_drag,
        sol,
        sol.y[:2, -1] - cm,
        sol.y[2:4, -1] - cv,
        float(np.linalg.norm(sol.y_events[0][0, :2]) - RE),
        float(sol.t_events[0][0]),
    )


def outer_residual(flight):
    """Perigee, scalar collection impulse, catch tangential speed, periodic reset.

    The reset's angular advance fixes the outer orbit independently of how many
    extra full turns the inner controller adds before capture.
    """
    q, dv = flight.target_position_m, flight.target_velocity_m_s
    rc = np.linalg.norm(q)
    rate = np.dot(q, dv) / rc
    angle = np.arctan2(q[1], q[0])
    h = flight.initial_h
    remaining = flight.half_period_s - flight.capture_phase_s
    reset = Stroke.between(0.0, remaining, rc, rate, flight.release_radius_m, 0.0)
    if reset.radius_minimum() <= 0:
        raise ValueError("Reset crosses zero radius")
    change = -((flight.initial_angle_rad - angle) % (2 * np.pi))
    return np.array(
        [
            (flight.perigee_altitude_m - flight.inputs.perigee_altitude_m) / 100000.0,
            (flight.sol.y[4, -1] - flight.inputs.collection_impulse_Ns)
            / max(flight.inputs.collection_impulse_Ns, 1.0),
            (cross(q, dv) - h) / 1e7,
            change + reset.phase(h) + 2 * np.pi,
        ]
    )


def solve_outer(inputs, release_radius, seed=None):
    if seed is None:
        seed = [-1.16208, 1.01368, 0.80059, -1.5]

    def make(x, **kwargs):
        return fly(
            inputs,
            release_radius,
            x[0] * 0.001,
            x[1],
            x[2] * inputs.period / 2,
            10 ** x[3],
            **kwargs,
        )

    def residual(x):
        if not (-10 < x[0] < -0.01 and 0.1 < x[2] < 0.98 and -8 < x[3] < 1):
            return np.full(4, 1e3)
        try:
            return outer_residual(make(x, rtol=3e-9, max_step=50.0))
        except ValueError:
            return np.full(4, 1e3)

    fit = root(residual, seed, tol=1e-9)
    if np.linalg.norm(fit.fun) > 1e-7:
        raise RuntimeError(f"Outer solve did not close: residual {fit.fun.tolist()}")
    # Refine with the tighter propagator, retaining every boundary condition.
    tight = root(
        lambda x: outer_residual(make(x, rtol=2e-11, max_step=15.0)), fit.x, tol=1e-10
    )
    flight = make(tight.x, rtol=2e-11, max_step=15.0)
    if np.linalg.norm(outer_residual(flight)) > 1e-8:
        raise RuntimeError("Tight outer replay did not close")
    return flight, {
        "coordinates": tight.x.tolist(),
        "residual": outer_residual(flight).tolist(),
        "evaluations": fit.nfev + tight.nfev,
        "release_radius_m": flight.release_radius_m,
        "solver_message": tight.message,
    }


def endpoint(inputs, plan, t, sign=1):
    """Inertial endpoint state; spin/position are never reset at an event."""
    cm, cv = circle(inputs, t)
    r, rate, _, phi, omega = plan.state(t)
    u = np.array([np.cos(phi), np.sin(phi)])
    return np.r_[cm + sign * r * u, cv + sign * (rate * u + r * omega * normal(u))]


def fleet_state(flight, plan, t):
    """One complete periodic state: two mothership halves, two collectors.

    A launches at 0 from +tip; B launches H later from -tip. At epoch zero B
    is already flying, having launched at -H. The event states are matched by
    the shooting solution; no impact or velocity projection is applied.
    """
    H = flight.half_period_s
    local = t % (2 * H)
    if t > 0 and abs(local) < 1e-9:
        local = 2 * H
    plus = endpoint(flight.inputs, plan, t, 1)
    minus = endpoint(flight.inputs, plan, t, -1)
    if local <= flight.flight_s:
        a = flight.sol.sol(local)[:4]
    else:
        a = plus
    if local <= flight.capture_phase_s:
        b = -flight.sol.sol(local + H)[:4]
    elif local < H:
        b = minus
    else:
        b = -flight.sol.sol(local - H)[:4]
    return np.array([plus, minus, a, b])


def verify_controller(flight, plan, rtol=2e-11, max_step=5.0):
    """Independent Cartesian force replay of the ideal unladen rotor.

    Integrates q,v under inward force, rather than assigning q=r(t)*u(phi(t)).
    Each segment is integrated separately so no adaptive step skips a join.
    """
    r0 = flight.release_radius_m
    phi = flight.initial_angle_rad
    u = np.array([np.cos(phi), np.sin(phi)])
    state = np.r_[r0 * u, r0 * flight.initial_spin_rad_s * normal(u)]
    largest_position, largest_velocity, h_error = 0.0, 0.0, 0.0
    for stroke in plan.strokes:

        def rhs(t, y, stroke=stroke):
            radius, _, accel = stroke.at_fraction(
                (t - stroke.start_s) / stroke.duration_s
            )
            inward = plan.specific_spin_m2_s**2 / radius**3 - accel
            return np.r_[y[2:], -inward * y[:2] / np.linalg.norm(y[:2])]

        times = np.linspace(stroke.start_s, stroke.start_s + stroke.duration_s, 101)
        sol = solve_ivp(
            rhs,
            (times[0], times[-1]),
            state,
            t_eval=times,
            method="DOP853",
            rtol=rtol,
            atol=rtol * 0.001,
            max_step=max_step,
        )
        if not sol.success:
            raise RuntimeError(sol.message)
        for t, y in zip(sol.t, sol.y.T):
            cm, cv = circle(flight.inputs, t)
            expected = endpoint(flight.inputs, plan, t) - np.r_[cm, cv]
            largest_position = max(
                largest_position, float(np.linalg.norm(y[:2] - expected[:2]))
            )
            largest_velocity = max(
                largest_velocity, float(np.linalg.norm(y[2:] - expected[2:]))
            )
            h_error = max(
                h_error, float(abs(cross(y[:2], y[2:]) - plan.specific_spin_m2_s))
            )
        state = sol.y[:, -1]
    return {
        "max_position_error_m": largest_position,
        "max_velocity_error_m_s": largest_velocity,
        "max_specific_angular_momentum_error_m2_s": h_error,
        "rtol": rtol,
        "max_step_s": max_step,
    }


def inner_jacobian(flight, plan):
    """Dimensional 2x2 Jacobian: angle and diameter vs the two radii."""
    x = np.array([plan.hold_radius_m, plan.intercept_radius_m])
    rate = (
        np.dot(flight.target_position_m, flight.target_velocity_m_s)
        / plan.intercept_radius_m
    )

    def outputs(z):
        p = make_plan(
            flight.release_radius_m,
            flight.initial_spin_rad_s,
            flight.initial_angle_rad,
            flight.capture_phase_s,
            flight.half_period_s,
            *z,
            rate,
            flight.inputs.acceleration_limit_m_s2,
        )
        return np.array([p.phase(flight.capture_phase_s), 2 * p.intercept_radius_m])

    columns = []
    for i in range(2):
        d = np.zeros(2)
        d[i] = 0.1
        columns.append((outputs(x + d) - outputs(x - d)) / 0.2)
    return np.column_stack(columns)


def verify_second_collector(flight, plan):
    """Numerically fly B from its actual later endpoint release, without mirroring A."""
    H = flight.half_period_s
    initial = endpoint(flight.inputs, plan, H, -1)
    c = flight.inputs

    def rhs(t, y):
        aero, _ = atmosphere(
            y[:2],
            y[2:],
            flight.reference_drag_m_s2,
            c.lift_to_drag,
            c.perigee_altitude_m,
            c.scale_height_m,
        )
        return np.r_[y[2:], -MU * y[:2] / np.linalg.norm(y[:2]) ** 3 + aero]

    def peri(t, y):
        return np.dot(y[:2], y[2:])

    peri.direction = 1
    times = np.linspace(0, flight.flight_s, 501)
    sol = solve_ivp(
        rhs,
        (0, flight.flight_s),
        initial,
        t_eval=times,
        method="DOP853",
        rtol=2e-11,
        atol=2e-14,
        max_step=15.0,
        events=peri,
    )
    if not sol.success or len(sol.y_events[0]) != 1:
        raise RuntimeError("Independent second-collector verification failed")
    symmetry = sol.y.T + flight.sol.sol(times)[:4].T
    catch = sol.y[:, -1] - endpoint(c, plan, H + flight.flight_s, -1)
    ra = flight.sol.y_events[0][0, :2]
    rb = sol.y_events[0][0, :2]
    separation = abs(np.arctan2(cross(ra, rb), np.dot(ra, rb)))
    return {
        "catch_position_error_m": float(np.linalg.norm(catch[:2])),
        "catch_velocity_error_m_s": float(np.linalg.norm(catch[2:])),
        "maximum_rotated_trajectory_error_m": float(
            np.linalg.norm(symmetry[:, :2], axis=1).max()
        ),
        "maximum_rotated_velocity_error_m_s": float(
            np.linalg.norm(symmetry[:, 2:], axis=1).max()
        ),
        "perigee_longitude_separation_deg": float(np.degrees(separation)),
        "perigee_epoch_spacing_s": float(
            H + sol.t_events[0][0] - flight.perigee_time_s
        ),
    }


def summarize(flight, plan, extra_turns, outer_metadata, samples=1601):
    c = flight.inputs
    H = flight.half_period_s
    times = np.linspace(0, 2 * H, samples)
    states = np.array([fleet_state(flight, plan, t) for t in times])
    rotor = np.array([plan.state(t) for t in times])
    radius, rate, acceleration, _angle, omega = rotor.T
    tension_acceleration = plan.specific_spin_m2_s**2 / radius**3 - acceleration
    actual = endpoint(c, plan, flight.flight_s)
    target = flight.sol.y[:4, -1]
    error = target - actual
    altitudes = np.linalg.norm(states[:, :, :2], axis=2) - RE
    symmetry_position, symmetry_velocity = 0.0, 0.0
    for t in np.linspace(0, H, 201, endpoint=False):
        # π rotation and exchange of the two identical mothers and collectors.
        difference = (
            fleet_state(flight, plan, t + H)
            + fleet_state(flight, plan, t)[[1, 0, 3, 2]]
        )
        symmetry_position = max(
            symmetry_position, float(np.linalg.norm(difference[:, :2], axis=1).max())
        )
        symmetry_velocity = max(
            symmetry_velocity, float(np.linalg.norm(difference[:, 2:], axis=1).max())
        )
    total_phase = plan.phase(H) - plan.initial_angle_rad
    controller_peak = max(s.acceleration_peak() for s in plan.strokes)
    tension_min = min(s.tension_minimum(plan.specific_spin_m2_s) for s in plan.strokes)
    weights = np.array(
        [c.mother_mass_kg / 2, c.mother_mass_kg / 2, c.scoop_mass_kg, c.scoop_mass_kg]
    )
    radii = np.linalg.norm(states[:, :, :2], axis=2)
    energy = np.sum(
        weights * (np.sum(states[:, :, 2:] ** 2, axis=2) / 2 - MU / radii), axis=1
    )
    momentum = np.sum(weights * cross(states[:, :, :2], states[:, :, 2:]), axis=1)
    # Local reel accounting in the torque-free prescribed-midpoint model.
    loaded = times % H >= flight.capture_phase_s
    effective_mass = c.mother_mass_kg + c.scoop_mass_kg * loaded
    reel_power = -effective_mass * tension_acceleration * rate
    matched = bool(
        np.linalg.norm(error[:2]) < 0.01 and np.linalg.norm(error[2:]) < 1e-5
    )
    closed = bool(
        matched
        and abs(total_phase + 2 * np.pi * (extra_turns + 1)) < 1e-8
        and controller_peak <= c.acceleration_limit_m_s2 * (1 + 1e-7)
        and tension_min >= -1e-7
        and symmetry_position < 0.01
        and symmetry_velocity < 1e-5
    )
    report = {
        "status": "IDEALIZED_ONLY",
        "idealized_cycle_closed": closed,
        "verified_finite_mass_cycle": False,
        "model": "prescribed circular midpoint, torque-free rotor, continuous atmospheric collection",
        "control_coordinates": ["hold_radius_m", "intercept_radius_m"],
        "extra_turns": extra_turns,
        "full_rotations_per_half_orbit": extra_turns + 1,
        "half_period_s": H,
        "flight_s": flight.flight_s,
        "capture_phase_s": flight.capture_phase_s,
        "service_and_reset_time_s": H - flight.capture_phase_s,
        "initial_spin_rad_s": flight.initial_spin_rad_s,
        "initial_angle_rad": flight.initial_angle_rad,
        "release_radius_m": flight.release_radius_m,
        "hold_radius_m": plan.hold_radius_m,
        "intercept_radius_m": plan.intercept_radius_m,
        "intercept_radial_velocity_m_s": float(
            np.dot(flight.target_position_m, flight.target_velocity_m_s)
            / plan.intercept_radius_m
        ),
        "maximum_full_diameter_m": float(2 * radius.max()),
        "phase_change_per_half_orbit_rad": total_phase,
        "inner_residual": [
            float(
                (
                    plan.phase(flight.capture_phase_s)
                    - np.arctan2(
                        flight.target_position_m[1], flight.target_position_m[0]
                    )
                    + np.pi
                )
                % (2 * np.pi)
                - np.pi
            ),
            float(
                2 * (plan.intercept_radius_m - np.linalg.norm(flight.target_position_m))
            ),
        ],
        "inner_jacobian": inner_jacobian(flight, plan).tolist(),
        "catch_position_error_m": float(np.linalg.norm(error[:2])),
        "catch_velocity_error_m_s": float(np.linalg.norm(error[2:])),
        "half_orbit_symmetry_position_error_m": symmetry_position,
        "half_orbit_symmetry_velocity_error_m_s": symmetry_velocity,
        "perigee_altitude_m": flight.perigee_altitude_m,
        "collection_impulse_each_Ns": float(flight.sol.y[4, -1]),
        "perigee_time_A_s": flight.perigee_time_s,
        "perigee_time_B_s": (flight.perigee_time_s + H) % (2 * H),
        "mother_min_altitude_m": float(altitudes[:, :2].min()),
        "peak_spool_acceleration_each_end_m_s2": controller_peak,
        "full_line_acceleration_limit_m_s2": 2 * c.acceleration_limit_m_s2,
        "minimum_inward_tension_acceleration_m_s2": tension_min,
        "peak_centripetal_acceleration_m_s2": float(max(radius * omega**2)),
        "peak_inward_tension_acceleration_m_s2": float(tension_acceleration.max()),
        "peak_reel_rate_each_end_m_s": float(max(abs(rate))),
        "peak_ideal_reel_power_W": float(max(abs(reel_power))),
        "per_orbit_aerodynamic_energy_loss_J": float(-2 * flight.sol.y[5, -1]),
        "per_orbit_aerodynamic_angular_momentum_loss_kg_m2_s": float(
            -2 * flight.sol.y[6, -1]
        ),
        "equivalent_circular_torque_replacement_thrust_N": float(
            -2 * flight.sol.y[6, -1] / ((RE + c.center_altitude_m) * c.period)
        ),
        "full_orbit_total_energy_state_residual_J": float(energy[-1] - energy[0]),
        "full_orbit_total_angular_momentum_state_residual_kg_m2_s": float(
            momentum[-1] - momentum[0]
        ),
        "outer_solve": outer_metadata,
        "stroke_times_s": [[s.start_s, s.start_s + s.duration_s] for s in plan.strokes],
    }
    # Closure is checked at the actual propagated event above; the periodic
    # display function's modulo endpoint is not used as a capture/reset test.
    report["controller_force_replay"] = verify_controller(flight, plan)
    report["independent_second_collector"] = verify_second_collector(flight, plan)
    replay = report["controller_force_replay"]
    report["idealized_cycle_closed"] &= (
        replay["max_position_error_m"] < 0.01
        and replay["max_velocity_error_m_s"] < 1e-5
    )
    second = report["independent_second_collector"]
    report["idealized_cycle_closed"] &= (
        second["catch_position_error_m"] < 0.01
        and second["catch_velocity_error_m_s"] < 1e-5
    )
    return report, {
        "time_s": times,
        "body_states": states,
        "rotor_states": rotor,
        "altitude_m": altitudes,
        "tension_acceleration_m_s2": tension_acceleration,
        "reel_power_W": reel_power,
        "total_energy_J": energy,
        "total_angular_momentum": momentum,
    }
