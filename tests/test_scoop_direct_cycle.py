"""Direct exchange must match the flight and remain continuous through service."""

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from scoop_dance.direct_cycle import (
    Inputs,
    cycle_state,
    flight,
    guide_state,
    rotate,
    solve,
)
from scoop_dance.physics import MU, RE, gravity


@pytest.fixture(scope="module")
def example():
    c = Inputs()
    x = solve(c)
    residual, sol, peri, apo = flight(c, x)
    return c, x, residual, sol, peri, apo


def test_drag_loaded_capture_and_higher_apogee(example):
    c, x, residual, sol, peri, apo = example
    assert np.linalg.norm(residual[:2]) * 1e5 < 0.001
    assert np.linalg.norm(residual[2:4]) * 100 < 1e-6
    assert abs(np.linalg.norm(peri[1][:2]) - RE - 85000) < 0.001
    assert abs(sol.y[4, -1] - c.collection_impulse_Ns) < 0.1
    catch_alt = np.linalg.norm(sol.y[:2, -1]) - RE
    assert np.linalg.norm(apo[1][:2]) - RE > catch_alt > c.carrier_altitude_m
    assert peri[0] < apo[0] < sol.t[-1]
    launch, _ = guide_state(c, x[0] * 100, x[1])
    catch, _ = guide_state(c, x[2] * 100, x[3], inward=True)
    vcarrier = np.array([0, c.rate * c.radius])
    assert (
        np.linalg.norm(launch[2:] - vcarrier)
        > np.linalg.norm(catch[2:] - vcarrier) + 20
    )

    # Directly integrated atmospheric work must equal the Kepler energy change.
    def energy(y):
        return c.collector_mass_kg * (
            np.dot(y[2:4], y[2:4]) / 2 - MU / np.linalg.norm(y[:2])
        )

    assert abs(energy(sol.y[:, -1]) - energy(sol.y[:, 0]) - sol.y[5, -1]) < 100


def test_capture_transfer_and_relaunch_have_no_velocity_snap(example):
    c, x, _, sol, _, _ = example
    T, tc, tl = sol.t[-1], x[2] * 100, x[0] * 100
    for t in [T, T + tc, T + tc + c.service_time_s]:
        before = cycle_state(c, x, sol, t - 1e-6)[0]
        after = cycle_state(c, x, sol, t + 1e-6)[0]
        assert np.linalg.norm(after[:2] - before[:2]) < 0.02
        assert np.linalg.norm(after[2:] - before[2:]) < 3e-5
    for t in np.linspace(T + tc, T + tc + c.service_time_s, 9):
        y, _ = cycle_state(c, x, sol, t)
        local = rotate(y.reshape(2, 2), -c.rate * t).ravel()
        np.testing.assert_allclose(
            local, [c.radius, 0, 0, c.rate * c.radius], atol=1e-8
        )
    end = T + tc + c.service_time_s + tl
    y, _ = cycle_state(c, x, sol, end)
    np.testing.assert_allclose(
        rotate(y.reshape(2, 2), -c.rate * end).ravel(), sol.y[:4, 0], atol=1e-7
    )


def test_contact_force_includes_transverse_and_tidal_terms(example):
    c, x, _, _, _, _ = example
    for duration, angle, inward in [
        (x[0] * 100, x[1], False),
        (x[2] * 100, x[3], True),
    ]:
        force = np.array(
            [guide_state(c, t, angle, inward)[1] for t in np.linspace(0, duration, 101)]
        )
        assert np.linalg.norm(force, axis=1).max() < 0.980665
        u = np.array([np.cos(angle), np.sin(angle)])
        assert abs(force @ np.array([-u[1], u[0]])).max() > 0.3
    # Tightening the integration without refitting must retain the catch match.
    check, _, _, _ = flight(c, x, rtol=5e-13, max_step=3.0)
    assert np.linalg.norm(check[:2]) * 1e5 < 0.001
    assert np.linalg.norm(check[2:4]) * 100 < 1e-6


def test_independent_newtonian_replay_of_both_guided_strokes(example):
    c, x, _, _, _, _ = example
    for duration, angle, inward in [
        (x[0] * 100, x[1], False),
        (x[2] * 100, x[3], True),
    ]:
        initial, _ = guide_state(c, duration if inward else 0, angle, inward)

        def rhs(t, y, duration=duration, angle=angle, inward=inward):
            _, force = guide_state(c, duration - t if inward else t, angle, inward)
            return np.r_[y[2:], gravity(y[:2]) + rotate(force, c.rate * t)]

        replay = solve_ivp(
            rhs,
            (0, duration),
            initial,
            method="DOP853",
            rtol=2e-12,
            atol=1e-10,
            max_step=1,
        )
        target, _ = guide_state(c, 0 if inward else duration, angle, inward)
        target = rotate(target.reshape(2, 2), c.rate * duration).ravel()
        assert np.linalg.norm(replay.y[:2, -1] - target[:2]) < 1e-4
        assert np.linalg.norm(replay.y[2:, -1] - target[2:]) < 1e-7
