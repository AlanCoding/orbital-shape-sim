"""The tidal-tether animation must capture and hold for one carrier orbit."""

import numpy as np
import pytest

from scoop_dance.concept_figures import slippage_state
from scoop_dance.physics import MU, kepler, resonance


@pytest.mark.parametrize("p,q", [(2, 3), (3, 4), (4, 5)])
def test_capture_matches_free_flight_position_and_velocity(p, q):
    row = {"mother_turns": p, "scoop_turns": q, **resonance(p, q)}
    n = np.sqrt(MU / row["mother_radius_m"] ** 3)
    r = row["apogee_radius_m"]
    capture = p * row["mother_period_s"]
    # Evaluate the free trajectory independently, before assigning a held state.
    position, velocity = kepler([r, 0], [0, n * r], capture)
    held = slippage_state(capture, row)
    assert np.linalg.norm(position - held[1, :2]) < 1e-5
    assert np.linalg.norm(velocity - held[1, 2:]) < 1e-8
    np.testing.assert_array_equal(held[2], held[1])


@pytest.mark.parametrize("p,q", [(2, 3), (3, 4), (4, 5)])
def test_attached_payload_travels_one_full_carrier_orbit_before_release(p, q):
    row = {"mother_turns": p, "scoop_turns": q, **resonance(p, q)}
    P = row["mother_period_s"]
    times = np.linspace(p * P, (p + 1) * P, 101)
    states = np.array([slippage_state(t, row) for t in times])
    np.testing.assert_array_equal(states[:, 2], states[:, 1])
    np.testing.assert_allclose(
        np.linalg.norm(states[:, 2, :2], axis=1),
        row["apogee_radius_m"],
        atol=1e-7,
        rtol=0,
    )
    angles = np.unwrap(np.arctan2(states[:, 2, 1], states[:, 2, 0]))
    assert abs(angles[-1] - angles[0] - 2 * np.pi) < 1e-12
    np.testing.assert_allclose(states[-1], slippage_state(0, row), atol=1e-6, rtol=0)
    # Continuing in free fall through the service orbit would not hold the tip.
    n = 2 * np.pi / P
    r = row["apogee_radius_m"]
    free_position, _ = kepler([r, 0], [0, n * r], p * P + P / 2)
    assert np.linalg.norm(free_position - states[50, 2, :2]) > 1e5
