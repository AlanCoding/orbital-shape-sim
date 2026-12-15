"""Independent force checks for the second-stage tidal model."""

import json
from pathlib import Path

import numpy as np
import pytest

from scoop_dance.physics import gravity, normal
from scoop_dance.reel_control import circle, endpoint, fly, solve_inner
from scoop_dance.rotovator import Inputs
from scoop_dance.tidal import (
    ResetStroke,
    audit,
    candidate,
    forces,
    integrate_rotor,
    refine,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def tidal_case():
    config = json.loads((ROOT / "configs/scoop_dance/tidal_cycle.json").read_text())
    inputs = Inputs(**config["inputs"])
    seed = np.array(config["branches"][1]["seed"])
    seed[0] += 1e-5
    flight, rotor, solver = refine(inputs, seed, strengths=[1.0], turns=2)
    rotor = integrate_rotor(
        inputs, rotor.plan, flight.initial_spin_rad_s, rtol=2e-12, max_step=7.5, cells=3
    )
    return flight, rotor, audit(flight, rotor, solver)[0]


def test_zero_tidal_limit_recovers_checkpoint():
    s = json.loads((ROOT / "results/scoop_dance/reel_cycle/solution.json").read_text())
    c = Inputs(**s["inputs"])
    w, phi, fraction, logdrag = s["outer_coordinates"]
    f = fly(
        c, s["release_radius_m"], w * 0.001, phi, fraction * c.period / 2, 10**logdrag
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
    rotor = integrate_rotor(c, plan, f.initial_spin_rad_s, strength=0.0, cells=2)
    for t in np.linspace(0, c.period, 101):
        assert np.linalg.norm(endpoint(c, rotor, t) - endpoint(c, plan, t)) < 1e-4


def test_full_gravity_endpoint_newton_equations(tidal_case):
    f, rotor, _ = tidal_case
    for t in np.linspace(10, 2 * f.half_period_s - 10, 73):
        r, v, a, phi, omega = rotor.state(t)
        u = np.array([np.cos(phi), np.sin(phi)])
        R, _ = circle(f.inputs, t)
        gp, gm = gravity(R + r * u), gravity(R - r * u)
        alpha = np.dot(normal(u), gp - gm) / (2 * r) - 2 * v * omega / r
        qdd = (a - r * omega**2) * u + (2 * v * omega + r * alpha) * normal(u)
        T, common, masses, _ = forces(f, rotor, t)
        np.testing.assert_allclose(
            gp + common - T / masses[0] * u, gravity(R) + qdd, atol=2e-14
        )
        np.testing.assert_allclose(
            gm + common + T / masses[1] * u, gravity(R) - qdd, atol=2e-14
        )


def test_tidal_spin_and_catches_repeat_without_reset(tidal_case):
    _, _, report = tidal_case
    assert abs(report["spin_return_error_rad_s"]) < 1e-10
    assert report["half_orbit_symmetry_position_error_m"] < 0.01
    assert report["events"]["catch"]["tip_relative_speed_m_s"] < 1e-5
    assert report["independent_second_collector"]["catch_position_error_m"] < 0.01
    assert report["independent_second_collector"][
        "perigee_longitude_separation_deg"
    ] == pytest.approx(180.0, abs=1e-7)


def test_periodic_signed_force_root_is_rejected_as_a_cable(tidal_case):
    _, _, report = tidal_case
    assert report["minimum_tension_N"] < -1e6
    assert report["status"] == "CONSTRAINT_VIOLATION"
    assert not report["circular_reference_cycle_closed"]
    assert not report["verified_finite_mass_cycle"]
    assert report["peak_spool_acceleration_each_end_m_s2"] <= 0.980665 * (1 + 1e-8)
    assert any(v["constraint"] == "negative_tension_N" for v in report["violations"])


def test_cartesian_replay_and_external_budgets(tidal_case):
    _, _, report = tidal_case
    assert report["cartesian_replay"]["max_position_error_m"] < 0.001
    assert report["cartesian_replay"]["max_velocity_error_m_s"] < 1e-6
    assert abs(report["energy_balance_error_J"] / report["aerodynamic_work_J"]) < 1e-8
    assert (
        abs(
            report["angular_momentum_balance_error_kg_m2_s"]
            / report["aerodynamic_angular_impulse_kg_m2_s"]
        )
        < 1e-8
    )
    assert (
        report["peak_support_force_N"]
        > 100 * report["equivalent_circular_torque_replacement_thrust_N"]
    )


def test_reset_shape_retains_position_velocity_acceleration_boundaries():
    from scoop_dance.reel_control import Stroke

    original = Stroke.between(0.0, 500.0, 180000.0, -60.0, 140000.0, 0.0)
    changed = ResetStroke(
        0.0,
        500.0,
        np.r_[original.coefficients, 0.0] + 1e6 * np.array([0, 0, 0, 1, -3, 3, -1]),
    )
    for fraction in [0.0, 1.0]:
        np.testing.assert_allclose(
            changed.at_fraction(fraction), original.at_fraction(fraction), atol=1e-10
        )
    sampled = max(abs(changed.at_fraction(t)[2]) for t in np.linspace(0, 1, 10001))
    assert sampled <= changed.acceleration_peak() + 1e-10
    assert changed.acceleration_peak() - sampled < 1e-6


def test_fixed_control_tolerance_convergence(tidal_case):
    f, _, report = tidal_case
    x = report["solver"]["coordinates"]
    for tol, step in [(2e-9, 60), (2e-12, 7.5)]:
        flight, rotor, _ = candidate(f.inputs, x, rtol=tol, max_step=step, turns=2)
        rotor = integrate_rotor(
            f.inputs,
            rotor.plan,
            flight.initial_spin_rad_s,
            rtol=tol,
            max_step=step,
            cells=3,
        )
        difference = flight.sol.y[:4, -1] - endpoint(f.inputs, rotor, flight.flight_s)
        assert np.linalg.norm(difference[:2]) < 0.01
        assert np.linalg.norm(difference[2:]) < 1e-5
