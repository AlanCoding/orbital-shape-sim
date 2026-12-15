"""Conservation, independent propagators, force limits, and phase cancellation."""

from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from scoop_dance.fleet import phase_density, propagate_fleet
from scoop_dance.physics import (
    MU,
    RE,
    atmosphere,
    cable_force,
    cross,
    elements,
    gravity,
    kepler,
    resonance,
    tether_tension,
)
from scoop_dance.rotovator import (
    Inputs,
    Shot,
    diagnostics,
    endpoints,
    initial_state,
    pair_dynamics,
    propagate,
    reel,
)


@pytest.mark.parametrize("eccentricity", [0.0, 1e-10, 0.01, 0.4])
def test_kepler_against_independent_cartesian_integration(eccentricity):
    radius = RE + 300_000.0
    a = radius / (1 - eccentricity)
    r = np.array([radius, 0.0])
    v = np.array([0.0, np.sqrt(MU * (2 / radius - 1 / a))])
    period = 2 * np.pi * np.sqrt(a**3 / MU)
    duration = 0.73 * period
    analytic = np.concatenate(kepler(r, v, duration))
    sol = solve_ivp(
        lambda t, y: np.r_[y[2:], gravity(y[:2])],
        (0, duration),
        np.r_[r, v],
        method="DOP853",
        rtol=2e-12,
        atol=1e-9,
        max_step=period / 100,
    )
    np.testing.assert_allclose(analytic[:2], sol.y[:2, -1], atol=0.001, rtol=0)
    np.testing.assert_allclose(analytic[2:], sol.y[2:, -1], atol=1e-6, rtol=0)
    back = np.concatenate(kepler(*kepler(r, v, duration), -duration))
    np.testing.assert_allclose(back, np.r_[r, v], atol=1e-7, rtol=0)
    np.testing.assert_allclose(
        np.concatenate(kepler(r, v, period)), np.r_[r, v], atol=1e-7, rtol=0
    )


def test_unilateral_cable_never_pushes_or_damps_slack():
    assert (
        np.linalg.norm(
            cable_force(np.array([9.0, 0]), np.array([100.0, 0]), 10, 100, 20)
        )
        == 0
    )
    force = cable_force(np.array([11.0, 0]), np.array([1.0, 0]), 10, 100, 20)
    np.testing.assert_array_equal(force, [120, 0])
    np.testing.assert_array_equal(force + -force, [0, 0])
    np.testing.assert_array_equal(
        cable_force(np.array([11.0, 0]), np.array([-100.0, 0]), 10, 100, 20), [0, 0]
    )
    with pytest.raises(ValueError):
        tether_tension(1, 0, np.array([10.0, 0]), np.zeros(2), np.zeros(2))


def test_smooth_reel_derivatives_and_endpoints():
    for t in (0.0, 1000.0):
        np.testing.assert_allclose(
            reel(t, 1000, 140000, 20000, -8000), [140000, 0, 0], atol=1e-10
        )
    t, h = 345.0, 0.01
    _l, v, a = reel(t, 1000, 140000, 20000, -8000)
    left, right = (
        reel(t - h, 1000, 140000, 20000, -8000),
        reel(t + h, 1000, 140000, 20000, -8000),
    )
    assert (right[0] - left[0]) / (2 * h) == pytest.approx(v, rel=1e-8)
    assert (right[1] - left[1]) / (2 * h) == pytest.approx(a, rel=1e-8)


def test_finite_mass_reduced_pair_against_cartesian_and_work():
    m1, m2 = 2.5e6, 3e6
    radius = RE + 400000
    y = np.array([radius, 0, 0, np.sqrt(MU / radius), 2.0, -0.002])
    duration = 900.0

    def line(t):
        return reel(t, duration, 140000, 20000, 5000)

    def reduced(t, y):
        dy, T, _, _ = pair_dynamics(y, m1, m2, line(t), 0.0)
        return np.r_[dy, -T * line(t)[1]]

    def cartesian(t, y):
        r1, v1, r2, v2 = y[:2], y[2:4], y[4:6], y[6:8]
        d, w = r2 - r1, v2 - v1
        T = tether_tension(m1, m2, d, w, gravity(r2) - gravity(r1), line(t)[2])
        u = d / np.linalg.norm(d)
        return np.r_[v1, gravity(r1) + T * u / m1, v2, gravity(r2) - T * u / m2]

    direct0 = np.concatenate(endpoints(y, m1, m2, *line(0)[:2]))
    a = solve_ivp(
        reduced,
        (0, duration),
        np.r_[y, 0],
        method="DOP853",
        rtol=1e-11,
        atol=1e-10,
        max_step=10,
    )
    b = solve_ivp(
        cartesian,
        (0, duration),
        direct0,
        method="DOP853",
        rtol=1e-11,
        atol=1e-10,
        max_step=10,
    )
    final = np.concatenate(endpoints(a.y[:, -1], m1, m2, *line(duration)[:2]))
    np.testing.assert_allclose(final, b.y[:, -1], atol=2e-4, rtol=0)

    def accounts(s):
        r1, v1, r2, v2 = s[:2], s[2:4], s[4:6], s[6:8]
        return (
            m1 * elements(r1, v1)["energy"] + m2 * elements(r2, v2)["energy"],
            m1 * cross(r1, v1) + m2 * cross(r2, v2),
        )

    e0, h0 = accounts(direct0)
    e1, h1 = accounts(final)
    assert abs(e1 - e0 - a.y[-1, -1]) < 5.0
    assert abs((h1 - h0) / h0) < 1e-12


def test_impulse_and_external_work_accounting():
    c = Inputs(thrust_N=1000.0)
    s = Shot(arm_m=75000, flight_s=4400)
    sol, t, y = propagate(c, s, rtol=2e-11, max_step=20)
    report, _arrays = diagnostics(c, s, sol, t, y)
    assert report["energy_accounting_error_J"] < 1000.0
    assert report["angular_momentum_accounting_error_kg_m2_s"] < 1e6
    assert not report["verified_cycle"]
    # Releasing a scoop does not change either mother's Cartesian state.
    y0 = initial_state(c, s)
    _r1, _v1, r2, v2 = endpoints(
        y0, c.mother_mass_kg / 2, c.mother_mass_kg / 2, 2 * s.arm_m, 0
    )
    np.testing.assert_array_equal(y0[6:8], r2)
    np.testing.assert_array_equal(y0[8:10], v2)


@pytest.mark.parametrize("p,q", [(2, 3), (3, 4), (4, 5)])
def test_ideal_resonance_and_drag_breaking(p, q):
    seed = resonance(p, q)
    rm, ra = seed["mother_radius_m"], seed["apogee_radius_m"]
    rp = RE + 85000
    n = np.sqrt(MU / rm**3)
    va = np.sqrt(2 * MU * rp / (ra * (rp + ra)))
    assert n * ra == pytest.approx(va, rel=1e-12)
    assert seed["scoop_period_s"] / seed["mother_period_s"] == pytest.approx(
        p / q, rel=1e-12
    )
    vp = np.sqrt(2 * MU * ra / (rp * (rp + ra)))
    after = elements(np.array([rp, 0]), np.array([0, vp - 12]))
    assert after["apogee"] < ra
    assert 2 * np.pi * np.sqrt(after["a"] ** 3 / MU) < seed["scoop_period_s"]


def test_two_opposed_encounters_cancel_leading_eccentricity():
    mass, radius, impulse = 5e6, RE + 300000, 6e6
    period = 2 * np.pi * np.sqrt(radius**3 / MU)
    _, one = propagate_fleet(mass, radius, impulse, [np.pi / 2], impulse / period)
    _, two = propagate_fleet(
        mass, radius, impulse, [np.pi / 2, 3 * np.pi / 2], 2 * impulse / period
    )
    assert two["eccentricity"][-1] < one["eccentricity"][-1] / 100
    theta = np.linspace(0, 2 * np.pi, 10001)
    assert np.trapezoid(phase_density(theta, np.pi / 2), theta) == pytest.approx(
        1.0, abs=1e-12
    )


def test_mass_and_impulse_interface_validation():
    with pytest.raises(ValueError):
        Inputs(mother_mass_kg=0)
    with pytest.raises(ValueError):
        Inputs(collection_impulse_Ns=-1)
    with pytest.raises(ValueError):
        Inputs(lift_to_drag=2)
    c = Inputs()
    assert replace(c, scoop_mass_kg=1e6).force == c.force
    a, d = atmosphere(np.array([RE + 85000, 0]), np.array([0, 8000.0]), 0.1)
    assert d > 0 and a[1] < 0


def test_equal_barbell_two_scoops_have_opposite_perigees():
    from scoop_dance.paired import opposite_perigee_seed

    _pair, scoops, report = opposite_perigee_seed(Inputs())
    a = elements(scoops[:2], scoops[2:4])
    b = elements(scoops[4:6], scoops[6:8])
    np.testing.assert_allclose(a["e_vector"], -b["e_vector"], atol=1e-12)
    assert a["perigee"] - RE == pytest.approx(85000, abs=1e-5)
    assert a["a"] == pytest.approx(b["a"], abs=1e-7)
    assert report["ideal_apsidal_separation_deg"] == pytest.approx(180.0)


def test_compliant_cable_accounts_for_heat_and_cannot_push():
    from scoop_dance.cable import replay

    c = Inputs(collection_impulse_Ns=0, thrust_N=0)
    s = Shot(
        flight_s=200, spin_rad_s=-0.0025, phase_rad=np.pi / 2, reference_drag_m_s2=0
    )
    report, arrays = replay(c, s, stiffness=5000, samples=301)
    assert np.all(arrays["tension_N"] >= 0)
    assert report["dissipated_energy_J"] > 0
    assert report["energy_accounting_error_J"] < 1000
    assert report["angular_momentum_accounting_error_kg_m2_s"] < 1e5
