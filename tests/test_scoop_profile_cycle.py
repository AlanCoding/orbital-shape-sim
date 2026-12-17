"""Whole-cycle reel profiles preserve kinematics and atmospheric event ordering."""

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from scoop_dance.physics import MU, RE
from scoop_dance.profile_cycle import propagate, unpack
from scoop_dance.rotovator import Inputs

ROOT = Path(__file__).resolve().parents[1]


def inputs():
    return Inputs(
        **json.loads((ROOT / "configs/scoop_dance/free_cycle.json").read_text())[
            "inputs"
        ]
    )


def prograde_seed():
    # An inward departure on the equal-period, 85 km-perigee collector ellipse.
    # This is intentionally a geometry seed, not a closed capture cycle.
    H = np.pi / np.sqrt(MU / (RE + 400000.0) ** 3)
    r = 104928.33393114846
    rd = -15.63636914917791
    phase = np.linspace(0, 2 * np.pi, 17)[:-1]
    radii = r + rd * H / (2 * np.pi) * np.sin(phase)
    return np.r_[
        0.0,
        0.0,
        4.52546661444409,
        np.pi / 2,
        H / 3000,
        0.9,
        -1.43,
        1.03,
        4.0,
        radii / 1e5,
    ]


def test_periodic_cable_is_c2_even_at_the_capture_split():
    _, _, plan, _, _ = unpack(inputs(), prograde_seed())
    assert any(abs(s.start_s - plan.capture_phase_s) < 1e-9 for s in plan.strokes)
    for left, right in zip(plan.strokes, plan.strokes[1:]):
        np.testing.assert_allclose(
            left.at_fraction(1), right.at_fraction(0), rtol=0, atol=1e-8
        )
    np.testing.assert_allclose(
        plan.local_state(0), plan.local_state(plan.half_period_s), rtol=0, atol=1e-8
    )


def test_launched_collector_can_make_the_half_cells_atmospheric_pass():
    cycle = propagate(inputs(), prograde_seed(), turns=-2, rtol=2e-10, max_step=20.0)
    assert cycle.perigee_local_collector == 0
    assert 0 < cycle.perigee_time_s < cycle.half_period_s
    assert abs(cycle.perigee_altitude_m - 85000) < 1000
    # Symmetry constructs the incoming free trajectory, not a forced latch.
    np.testing.assert_allclose(
        cycle.segments[-1].y[6:10, -1], -cycle.initial[10:14], rtol=0, atol=1e-5
    )
    assert np.linalg.norm(cycle.catch_error[:2]) > 1000


@pytest.mark.skipif(
    shutil.which("g++") is None, reason="Optional shooting accelerator needs g++"
)
def test_native_shot_agrees_with_independent_adaptive_propagation():
    from scoop_dance.profile_search import evaluate

    c, z = inputs(), prograde_seed()
    reference = propagate(c, z, turns=-2)
    coarse = evaluate(c, z, turns=-2, step=2.0)
    fine = evaluate(c, z, turns=-2, step=0.25)
    np.testing.assert_allclose(fine.equations, reference.residual, rtol=0, atol=2e-8)
    np.testing.assert_allclose(
        fine.catch_error[:2], reference.catch_error[:2], rtol=0, atol=0.001
    )
    np.testing.assert_allclose(
        fine.catch_error[2:], reference.catch_error[2:], rtol=0, atol=1e-6
    )
    assert np.linalg.norm(fine.equations - reference.residual) < np.linalg.norm(
        coarse.equations - reference.residual
    )


@pytest.mark.skipif(
    shutil.which("g++") is None, reason="Optional shooting accelerator needs g++"
)
def test_constraint_quadrature_has_no_extra_weight_at_a_capture_knot():
    from scoop_dance.profile_search import evaluate

    c, z = inputs(), prograde_seed()
    weights = []
    for offset in [-1e-6, 0.0, 1e-6]:
        z[5] = 14 / 16 + offset
        shot = evaluate(c, z, turns=-2, step=1.0)
        weights.append(shot.penalty_weights.sum())
        assert shot.penalty_weights.shape == shot.margins.shape
    # Splitting an interval cannot change the quadrature of a constant.
    np.testing.assert_allclose(weights, weights[1], rtol=0, atol=1e-10)


@pytest.mark.skipif(
    shutil.which("g++") is None, reason="Optional shooting accelerator needs g++"
)
def test_slack_cable_leaves_both_halves_on_independent_kepler_orbits():
    from scoop_dance.native_profile import library
    from scoop_dance.physics import kepler
    from scoop_dance.rotovator import endpoints

    mass = 2.5e6
    initial = np.zeros(22)
    initial[:6] = [RE + 400000, 0, 0, np.sqrt(MU / (RE + 400000)), np.pi / 2, 0.01]
    initial[20:] = [100000, 0]
    before = endpoints(initial[:6], mass, mass, 200000, 0)
    stroke = np.array([0.0, 30.0, 150000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    parameters = np.array([mass, 500000.0, 0.0, 0.0, 0.0, 85000.0, 7000.0])
    end, grid = np.empty(22), np.empty((9, 8))
    assert (
        library().hybrid_flow_grid(
            initial, stroke, parameters, 0.05, -1, 0, 1, 9, end, grid
        )
        == 0
    )
    after = endpoints(end[:6], mass, mass, 2 * end[20], 2 * end[21])
    expected = (
        *kepler(before[0], before[1], 30.0),
        *kepler(before[2], before[3], 30.0),
    )
    np.testing.assert_allclose(after, expected, rtol=0, atol=1e-5)
    assert np.all(
        grid[:, 2] == 0
    )  # Exactly zero cable force, not a clipped audit value.
    assert np.all(grid[:, 5] > 0)  # Payout exceeds actual end-to-end separation.
    assert np.all(grid[:, 1] == 0)  # Stationary spool command.
    assert (
        end[21] > 100
    )  # Natural separation can accelerate despite a stationary spool.


@pytest.mark.skipif(
    shutil.which("g++") is None, reason="Optional shooting accelerator needs g++"
)
def test_continuation_recovers_exact_gravity_and_zero_torque_reference():
    from scoop_dance.native_profile import library

    initial = np.zeros(22)
    initial[:6] = [RE + 400000, 0, 0, np.sqrt(MU / (RE + 400000)), 0.7, -0.002]
    initial[20:] = [100000, -20]
    stroke = np.array([0.0, 60.0, 100000.0, -1200.0, 300.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    parameters = np.array([2.5e6, 500000.0, 0.0, 0.0, 0.0, 85000.0, 7000.0])
    exact, continuation, reference = np.empty(22), np.empty(22), np.empty(22)
    grid, other = np.empty((9, 5)), np.empty((9, 5))
    lib = library()
    assert lib.flow_grid(initial, stroke, parameters, 0.1, -1, 0, 9, exact, grid) == 0
    assert (
        lib.gravity_flow_grid(
            initial, stroke, parameters, 0.1, -1, 0, 1.0, 9, continuation, other
        )
        == 0
    )
    np.testing.assert_array_equal(continuation, exact)
    np.testing.assert_array_equal(other, grid)
    assert (
        lib.gravity_flow_grid(
            initial, stroke, parameters, 0.1, -1, 0, 0.0, 9, reference, other
        )
        == 0
    )
    # The artificial zero-tide reference has exactly conserved specific spin.
    assert (
        abs(reference[20] ** 2 * reference[5] / (initial[20] ** 2 * initial[5]) - 1)
        < 1e-12
    )
    assert abs(exact[20] ** 2 * exact[5] / (initial[20] ** 2 * initial[5]) - 1) > 0.001


def test_zero_spline_correction_preserves_the_ideal_program_exactly():
    from scoop_dance.reel_control import Stroke

    seed = json.loads((ROOT / "configs/scoop_dance/profile_search.json").read_text())
    c = Inputs(**seed["inputs"])
    _, _, plan, _, _ = unpack(c, seed["coordinates"], seed["base_strokes"])
    H = plan.half_period_s
    for base in seed["base_strokes"]:
        original = Stroke(
            base["start"] * H, base["duration"] * H, np.array(base["coeff"])
        )
        for f in np.linspace(0.001, 0.999, 17):
            t = original.start_s + f * original.duration_s
            np.testing.assert_allclose(
                plan.local_state(t), original.at_fraction(f), rtol=0, atol=2e-8
            )
    np.testing.assert_allclose(
        plan.local_state(0), plan.local_state(H), rtol=0, atol=2e-8
    )
