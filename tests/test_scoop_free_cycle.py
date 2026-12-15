"""Free-CM propagation, conservative mass transitions and complete-cycle checks."""

import json
from pathlib import Path

import numpy as np
import pytest

from scoop_dance.free_cycle import change_masses, replay, shoot, summarize
from scoop_dance.physics import MU, RE, cross, gravity, normal
from scoop_dance.rotovator import Inputs, endpoints, pair_dynamics

ROOT = Path(__file__).resolve().parents[1]


def test_capture_and_release_change_coordinates_not_physical_states():
    bare = (2.5e6, 2.5e6)
    loaded = (3e6, 2.5e6)
    line = (300000.0, 40.0)
    pair = np.array(
        [RE + 400000.0, 0.0, -2.0, np.sqrt(MU / (RE + 400000.0)), 1.2, -0.0015]
    )
    before = np.array(endpoints(pair, *bare, *line))
    caught = change_masses(pair, bare, loaded, line)
    after = np.array(endpoints(caught, *loaded, *line))
    np.testing.assert_allclose(after, before, rtol=0, atol=2e-9)
    assert np.linalg.norm(caught[:2] - pair[:2]) > 10000
    # Add the returned collector to the first endpoint without discarding it
    # from total-system CM or momentum bookkeeping.
    rm, vm, rp, vp = before
    expected_r = (loaded[0] * rm + loaded[1] * rp) / sum(loaded)
    expected_v = (loaded[0] * vm + loaded[1] * vp) / sum(loaded)
    np.testing.assert_allclose(caught[:2], expected_r, atol=1e-9)
    np.testing.assert_allclose(caught[2:4], expected_v, atol=1e-12)
    released = change_masses(caught, loaded, bare, line)
    np.testing.assert_allclose(released, pair, atol=2e-9, rtol=0)


def test_pair_cm_acceleration_is_gravity_and_engine_force_only():
    masses = (3e6, 2.5e6)
    pair = np.array([RE + 400000.0, 0.0, 0.0, 7650.0, 0.9, -0.002])
    line = (280000.0, 100.0, 0.5)
    thrust = 2100.0
    derivative, T, power, torque = pair_dynamics(pair, *masses, line, thrust)
    rm, vm, rp, vp = endpoints(pair, *masses, *line[:2])
    fm = thrust / 2 * normal(rm) / np.linalg.norm(rm)
    fp = thrust / 2 * normal(rp) / np.linalg.norm(rp)
    expected = (masses[0] * gravity(rm) + masses[1] * gravity(rp) + fm + fp) / sum(
        masses
    )
    np.testing.assert_allclose(derivative[2:4], expected, atol=1e-14)
    assert power == pytest.approx(fm @ vm + fp @ vp)
    assert torque == pytest.approx(cross(rm, fm) + cross(rp, fp))
    assert T != 0


@pytest.fixture(scope="module")
def free_case():
    config = json.loads((ROOT / "configs/scoop_dance/free_cycle.json").read_text())
    cycle = shoot(
        Inputs(**config["inputs"]),
        config["coordinates"],
        config["turns"],
        rtol=2e-12,
        max_step=10.0,
        tension_target=None,
    )
    report, arrays = summarize(cycle)
    return cycle, report, arrays


def test_closed_signed_force_cycle_is_rejected_as_a_cable(free_case):
    cycle, report, _ = free_case
    assert report["periodic_shot_closed"]
    assert not report["verified_cycle"]
    assert report["status"] == "CONSTRAINT_VIOLATION"
    assert "Cable would need compression" in report["constraint_failures"]
    assert not report["fixed_midpoint"]
    assert report["minimum_tension_N"] < -1e6
    assert (
        report["peak_spool_acceleration_m_s2"]
        <= cycle.inputs.acceleration_limit_m_s2 + 1e-9
    )
    assert report["full_cycle_position_error_m"] < 0.01
    assert report["full_cycle_velocity_error_m_s"] < 1e-5
    assert all(abs(h - 85000) < 0.01 for h in report["perigee_altitudes_m"])
    assert report["collection_impulse_per_orbit_Ns"] == pytest.approx(12e6, abs=1.0)


def test_four_cartesian_bodies_and_conservation(free_case):
    _, report, _ = free_case
    check = report["cartesian_verification"]
    assert check["no_state_resets"]
    assert check["max_position_difference_m"] < 0.01
    assert check["max_velocity_difference_m_s"] < 1e-5
    assert check["max_line_constraint_error_m"] < 0.001
    assert check["max_catch_position_error_m"] < 0.01
    assert abs(report["energy_balance_error_J"] / report["aerodynamic_work_J"]) < 1e-8
    assert report["gross_motor_energy_J"] - report[
        "gross_recovered_energy_J"
    ] == pytest.approx(report["reel_work_J"], rel=1e-7)
    assert (
        abs(
            report["angular_momentum_balance_error_kg_m2_s"]
            / report["aerodynamic_angular_impulse_kg_m2_s"]
        )
        < 1e-8
    )


def test_cm_is_not_constrained_to_a_circle(free_case):
    _, _, arrays = free_case
    mother_alt = np.linalg.norm(arrays["mother_cm_states"][:, :2], axis=1) - RE
    assert np.ptp(mother_alt) > 100.0
    weights = np.array([2.5e6, 2.5e6, 0.5e6, 0.5e6])
    whole = (
        np.sum(arrays["body_states"] * weights[None, :, None], axis=1) / weights.sum()
    )
    np.testing.assert_allclose(arrays["total_cm_states"], whole, rtol=0, atol=1e-9)


def test_unmatched_catch_is_not_silently_latched(free_case):
    from dataclasses import replace

    cycle, _, _ = free_case
    state = cycle.initial.copy()
    state[12] += 1.0
    with pytest.raises(ValueError, match="Unmatched catch"):
        replay(replace(cycle, initial=state), strict=True)


def test_fixed_controls_survive_tolerance_change(free_case):
    original, _, _ = free_case
    for tol, step in [(2e-10, 30.0), (2e-12, 7.5)]:
        case = shoot(
            original.inputs,
            original.coordinates,
            2,
            rtol=tol,
            max_step=step,
            tension_target=None,
        )
        assert np.linalg.norm(case.catch_error[:2]) < 0.01
        assert np.linalg.norm(case.catch_error[2:]) < 1e-5
        assert np.linalg.norm(case.residual) < 1e-7
