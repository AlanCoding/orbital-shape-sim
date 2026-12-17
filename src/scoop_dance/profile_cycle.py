"""Periodic cable-length profiles for the freely moving rotovator.

This is a design/search model. A root alone is not an accepted cable cycle:
``free_cycle.summarize`` must also pass its tension, acceleration, catch,
Cartesian replay and conservation checks. The old ideal and signed-force
solutions are left intact.
"""

from dataclasses import replace
from itertools import pairwise
from math import factorial

import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline

from .free_cycle import Cycle, advance_cell
from .physics import MU, RE, atmosphere, gravity
from .reel_control import ReelPlan, Stroke
from .rotovator import endpoints


def unpack(inputs, coordinates, base_strokes=None):
    """Decode the scaled search vector and construct a periodic C2 radius.

    First nine coordinates: CM radial speed / 100 m/s, tangential departure
    from circular speed / 100 m/s, spin / 0.001 rad/s, inertial angle, half
    period / 3000 s, catch-time fraction, log10 drag acceleration, total
    thrust / 2000 N, and initial CM altitude / 100 km. Remaining coordinates
    are uniformly spaced half-length samples / 100 km over one half cycle.
    With base_strokes, they are corrections to the saved ideal program instead.
    Base starts/durations use half-cycle fractions; coefficients remain metres.
    """
    z = np.asarray(coordinates, dtype=float)
    if len(z) < 15 or not np.all(np.isfinite(z)):
        raise ValueError("Need nine orbital coordinates and at least six radius knots")
    vr, dvt, omega, phi, H, fraction, logdrag, thrust, altitude = z[:9]
    H *= 3000
    delta = H * fraction
    if not (1500 < H < 5000 and 0 < fraction < 1 and altitude > 0):
        raise ValueError("Outside the orbital profile domain")
    inputs = replace(inputs, center_altitude_m=altitude * 1e5)
    knots = np.linspace(0, H, len(z) - 8)
    spline = CubicSpline(knots, np.r_[z[9:], z[9]] * 1e5, bc_type="periodic")
    # The catch is a mass-change boundary even when it falls inside a spline
    # interval. Split the polynomial there, preserving position/rate/acceleration.
    base_strokes = base_strokes or []
    edges = np.unique(np.r_[knots, delta, [b["start"] * H for b in base_strokes]])
    strokes = []
    for start, end in pairwise(edges):
        duration = end - start
        if duration < 1e-8:
            continue
        coefficients = np.array(
            [
                spline(start),
                duration * spline(start, 1),
                duration**2 * spline(start, 2) / 2,
                duration**3 * spline(start, 3) / 6,
                0.0,
                0.0,
            ]
        )
        if base_strokes:
            base = next(
                (
                    b
                    for b in base_strokes
                    if start / H < b["start"] + b["duration"] - 1e-12
                ),
                base_strokes[-1],
            )
            local = (start / H - base["start"]) / base["duration"]
            for order in range(len(base["coeff"])):
                coefficients[order] += (
                    np.polynomial.polynomial.polyval(
                        local,
                        np.polynomial.polynomial.polyder(base["coeff"], order),
                    )
                    * (duration / H / base["duration"]) ** order
                    / factorial(order)
                )
        strokes.append(Stroke(float(start), float(duration), coefficients))
    minimum = min(s.radius_minimum() for s in strokes)
    if minimum <= 1000:
        raise ValueError("Cable half-length fell below 1 km")
    R = RE + inputs.center_altitude_m
    pair = np.array([R, 0.0, vr * 100, np.sqrt(MU / R) + dvt * 100, phi, omega * 0.001])
    plan = ReelPlan(
        phi,
        float(strokes[0].at_fraction(0)[0] ** 2 * pair[5]),
        H,
        delta,
        minimum,
        float(next(s for s in strokes if s.start_s >= delta - 1e-7).at_fraction(0)[0]),
        tuple(strokes),
    )
    return inputs, pair, plan, float(thrust * 2000), float(10**logdrag)


def propagate(
    inputs, coordinates, turns=2, rtol=2e-12, max_step=7.5, base_strokes=None
):
    """Adaptive full-gravity shot; no clamping of a negative cable force.

    The incoming collector is the outgoing collector advanced by half a cycle
    and rotated 180 degrees. This eliminates four shooting coordinates without
    altering either spacecraft's physical trajectory. Matching the catch still
    requires all four position/velocity conditions.
    """
    inputs, pair, plan, force, drag = unpack(inputs, coordinates, base_strokes)
    m = inputs.mother_mass_kg / 2
    r0, rd0, _ = plan.local_state(0)
    _, _, ap, av = endpoints(pair, m, m, 2 * r0, 2 * rd0)

    def collector_rhs(t, y):
        if np.linalg.norm(y[:2]) < RE + 60000:
            raise ValueError("Collector entered the ground guard")
        aero, _ = atmosphere(
            y[:2],
            y[2:],
            drag,
            lift_to_drag=inputs.lift_to_drag,
            reference_altitude=inputs.perigee_altitude_m,
            scale_height=inputs.scale_height_m,
        )
        return np.r_[y[2:], gravity(y[:2]) + aero]

    flight = solve_ivp(
        collector_rhs,
        (0, plan.half_period_s),
        np.r_[ap, av],
        method="DOP853",
        rtol=rtol,
        atol=rtol * 0.001,
        max_step=max_step,
    )
    if not flight.success:
        raise ValueError(f"Collector propagation failed: {flight.message}")
    incoming = -flight.y[:, -1]
    initial = np.r_[pair, ap, av, incoming, np.zeros(6)]
    segments, end, catch, (pt, py) = advance_cell(
        inputs, plan, initial, force, drag, rtol=rtol, max_step=max_step
    )
    last = segments[-1].y[:, -1]
    residual = np.r_[
        (end[:2] + pair[:2]) / 1e5,
        (end[2] + pair[2]) / 100,
        (last[16] + last[18])
        / (inputs.collection_impulse_Ns * np.linalg.norm(pair[:2])),
        end[4] - pair[4] + 2 * np.pi * turns,
        (end[5] - pair[5]) * 1000,
        catch[:2] / 1e5,
        catch[2:] / 100,
        (np.linalg.norm(py[10:12]) - RE - inputs.perigee_altitude_m) / 1e5,
        last[14] / inputs.collection_impulse_Ns - 1,
    ]
    # Legacy report fields hold physical boundary data, never substitute a
    # different trajectory. The actual strokes remain attached to the Cycle.
    z = np.asarray(coordinates)
    rc, vc, _ = plan.local_state(plan.capture_phase_s)
    old_coordinates = np.r_[
        z[:4],
        r0 / 1e5,
        plan.hold_radius_m / 1e5,
        rc / 1e5,
        vc / 100,
        z[4:8],
        (incoming[:2] - pair[:2]) / 1e5,
        (incoming[2:] - pair[2:4]) / 100,
    ]
    cycle = Cycle(
        inputs,
        old_coordinates,
        plan,
        segments,
        initial,
        end,
        catch,
        float(np.linalg.norm(py[10:12]) - RE),
        float(pt),
        force,
        residual,
    )
    event = next(s for s in segments if s.t[0] <= pt <= s.t[-1]).sol(pt)
    cycle.perigee_local_collector = (
        0 if np.linalg.norm(event[6:10] - py[10:14]) < 0.001 else 1
    )
    cycle.perigee_state = py[10:14].copy()
    return cycle
