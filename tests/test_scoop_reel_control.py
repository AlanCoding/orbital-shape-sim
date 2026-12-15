"""Ideal cycle closure, independent force replay, and reel control authority."""

from dataclasses import replace

import numpy as np
import pytest

from scoop_dance.physics import normal
from scoop_dance.reel_control import (
    Stroke,
    endpoint,
    fleet_state,
    fly,
    inner_jacobian,
    solve_inner,
    solve_outer,
    verify_controller,
)
from scoop_dance.rotovator import Inputs


@pytest.fixture(scope="module")
def closed():
    inputs = replace(Inputs(), center_altitude_m=400000.0)
    flight, metadata = solve_outer(inputs, 175000.0)
    plan, residual = solve_inner(
        flight.release_radius_m,
        flight.initial_spin_rad_s,
        flight.initial_angle_rad,
        flight.capture_phase_s,
        flight.half_period_s,
        flight.target_position_m,
        flight.target_velocity_m_s,
        inputs.acceleration_limit_m_s2,
    )
    return flight, plan, metadata, residual


def test_quintic_boundary_conditions_and_exact_acceleration_peak():
    s = Stroke.between(12, 900, 175000, 0, 182000, -9)
    np.testing.assert_allclose(s.at_fraction(0), [175000, 0, 0], atol=1e-12)
    np.testing.assert_allclose(s.at_fraction(1), [182000, -9, 0], atol=1e-10)
    sampled = np.max(abs(s.at_fraction(np.linspace(0, 1, 10001))[2]))
    assert s.acceleration_peak() >= sampled - 1e-12
    assert s.acceleration_peak() - sampled < 1e-7


def test_two_controls_close_angle_and_diameter(closed):
    f, p, _, residual = closed
    assert abs(residual[0]) < 1e-9
    assert abs(residual[1]) < 1e-5
    jac = inner_jacobian(f, p)
    np.testing.assert_allclose(jac[1], [0, 2], atol=1e-8)
    assert abs(np.linalg.det(jac)) > 1e-6
    assert p.hold_radius_m < f.release_radius_m


def test_spool_acceleration_tension_and_join_continuity(closed):
    f, p, _, _ = closed
    for s in p.strokes:
        assert s.acceleration_peak() <= f.inputs.acceleration_limit_m_s2 * (1 + 1e-7)
        assert s.tension_minimum(p.specific_spin_m2_s) >= 0
    for left, right in zip(p.strokes, p.strokes[1:]):
        np.testing.assert_allclose(left.at_fraction(1), right.at_fraction(0), atol=1e-8)
    np.testing.assert_allclose(
        p.strokes[-1].at_fraction(1), p.strokes[0].at_fraction(0), atol=1e-8
    )
    # Radius is one endpoint's motion; full cable acceleration is twice this.
    assert max(s.acceleration_peak() for s in p.strokes) > 0.49


def test_cartesian_force_replay_conserves_spin_momentum(closed):
    f, p, _, _ = closed
    audit = verify_controller(f, p)
    assert audit["max_position_error_m"] < 0.001
    assert audit["max_velocity_error_m_s"] < 1e-6
    assert audit["max_specific_angular_momentum_error_m2_s"] < 1e-4


def test_capture_position_velocity_and_continuous_atmosphere(closed):
    f, p, _, _ = closed
    np.testing.assert_allclose(
        f.sol.y[:4, -1], endpoint(f.inputs, p, f.flight_s), atol=1e-5
    )
    assert f.perigee_altitude_m == pytest.approx(85000, abs=0.001)
    assert f.sol.y[4, -1] == pytest.approx(6e6, abs=0.01)
    assert f.half_period_s - f.capture_phase_s >= f.inputs.service_time_s


def test_half_orbit_symmetry_and_unsnapped_full_period(closed):
    f, p, _, _ = closed
    H = f.half_period_s
    for t in np.linspace(0, H, 71, endpoint=False):
        np.testing.assert_allclose(
            fleet_state(f, p, t + H), -fleet_state(f, p, t)[[1, 0, 3, 2]], atol=1e-5
        )
    np.testing.assert_allclose(
        fleet_state(f, p, 2 * H), fleet_state(f, p, 0), atol=1e-5
    )
    # A faulty phase must remain visible at the final endpoint (no modulo reset).
    bad = replace(p, specific_spin_m2_s=p.specific_spin_m2_s * 1.0001)
    assert (
        np.linalg.norm(
            fleet_state(f, bad, 2 * H)[0, :2] - fleet_state(f, bad, 0)[0, :2]
        )
        > 10
    )


def test_extra_rotation_is_a_distinct_smaller_radius_branch(closed):
    f, p, _, _ = closed
    q, _ = solve_inner(
        f.release_radius_m,
        f.initial_spin_rad_s,
        f.initial_angle_rad,
        f.capture_phase_s,
        f.half_period_s,
        f.target_position_m,
        f.target_velocity_m_s,
        f.inputs.acceleration_limit_m_s2,
        extra_turns=1,
    )
    assert q.hold_radius_m < p.hold_radius_m
    assert q.intercept_radius_m == pytest.approx(p.intercept_radius_m)
    assert (q.phase(f.half_period_s) - p.phase(f.half_period_s)) == pytest.approx(
        -2 * np.pi, abs=1e-8
    )
    np.testing.assert_allclose(
        endpoint(f.inputs, q, f.flight_s), f.sol.y[:4, -1], atol=1e-5
    )


def test_inner_position_solution_does_not_hide_velocity_error(closed):
    f, p, _, _ = closed
    q = f.target_position_m
    changed_velocity = f.target_velocity_m_s + 10 * normal(q) / np.linalg.norm(q)
    other, _ = solve_inner(
        f.release_radius_m,
        f.initial_spin_rad_s,
        f.initial_angle_rad,
        f.capture_phase_s,
        f.half_period_s,
        q,
        changed_velocity,
        f.inputs.acceleration_limit_m_s2,
    )
    assert other.hold_radius_m == pytest.approx(p.hold_radius_m, abs=1e-6)
    # A 10 m/s tangential error is deliberately left for the outer solve.
    actual_relative = p.specific_spin_m2_s / np.linalg.norm(q)
    supplied_relative = np.dot(changed_velocity, normal(q) / np.linalg.norm(q))
    assert supplied_relative - actual_relative == pytest.approx(10.0, abs=1e-7)


def test_failed_phase_branch_can_be_replaced_by_an_extra_turn(closed):
    f, p, _, _ = closed
    phi = f.initial_angle_rad - 0.1
    q = p.intercept_radius_m * np.array([np.cos(phi), np.sin(phi)])
    radial = np.dot(f.target_velocity_m_s, f.target_position_m) / p.intercept_radius_m
    velocity = radial * q / np.linalg.norm(q) + p.specific_spin_m2_s / np.dot(
        q, q
    ) * normal(q)
    args = (
        f.release_radius_m,
        f.initial_spin_rad_s,
        f.initial_angle_rad,
        f.capture_phase_s,
        f.half_period_s,
        q,
        velocity,
        f.inputs.acceleration_limit_m_s2,
    )
    with pytest.raises(ValueError, match="No phase root"):
        solve_inner(*args, extra_turns=0)
    plan, residual = solve_inner(*args, extra_turns=1)
    assert abs(residual[0]) < 1e-9
    assert plan.hold_radius_m < f.release_radius_m


def test_fixed_control_survives_tighter_atmospheric_integration(closed):
    f, p, _, _ = closed
    tight = fly(
        f.inputs,
        f.release_radius_m,
        f.initial_spin_rad_s,
        f.initial_angle_rad,
        f.capture_phase_s,
        f.reference_drag_m_s2,
        rtol=2e-12,
        max_step=7.5,
    )
    error = tight.sol.y[:4, -1] - endpoint(f.inputs, p, f.flight_s)
    assert np.linalg.norm(error[:2]) < 0.001
    assert np.linalg.norm(error[2:]) < 1e-6
