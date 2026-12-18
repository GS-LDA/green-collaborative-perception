#!/usr/bin/env python3
"""Green-CP paper companion: deterministic illustrative accounting only.

Contributor: Sanaa Saud Mahdi

Nothing here is a measurement of radio power, perception accuracy, or safety.
Run: python3 green_cp_reproducible_model.py [--check]
"""
from dataclasses import dataclass
import math
import sys

V_KMH = 40.0                 # time-mean route speed, NOT mean of per-context speeds
ETA = 1.0                    # charging efficiency, illustrative default
GAMMA_B = 250.0              # battery charging mix g CO2e / kWh
GAMMA_G = 350.0              # grid MEC/RAN mix g CO2e / kWh
P_FIXED = 40.0               # assumed incremental server overhead W
SHARES = {'cruise': 0.70, 'urban': 0.25, 'blind': 0.05}

@dataclass(frozen=True)
class Mode:
    battery_w: float
    grid_dynamic_w: float
    mbps: float
    is_mec: bool = False


def direct_rate(payload_kb, hz, helpers=2):
    return 8.0 * helpers * payload_kb * hz / 1000.0


def mec_rate(payload_kb, hz=10, helpers=2, return_kb=10):
    return 8.0 * ((helpers + 1) * payload_kb + return_kb) * hz / 1000.0

MODES = {
    'off': Mode(0, 0, 0),
    'object': Mode(4, 0, direct_rate(2, 5)),
    'v2v_sparse': Mode(30, 0, direct_rate(60, 10)),
    'v2v_dense': Mode(70, 0, direct_rate(250, 10)),
    'mec_sparse': Mode(12, 14, mec_rate(60), True),
    'mec_dense': Mode(22, 22, mec_rate(250), True),
}

POLICIES = {
    'No CP': {'cruise':'off', 'urban':'off', 'blind':'off'},
    'Always dense V2V': {s:'v2v_dense' for s in SHARES},
    'Always sparse V2V': {s:'v2v_sparse' for s in SHARES},
    'Always dense MEC': {s:'mec_dense' for s in SHARES},
    'Adaptive V2V': {'cruise':'object', 'urban':'v2v_sparse', 'blind':'v2v_dense'},
    'Adaptive hybrid': {'cruise':'object', 'urban':'v2v_sparse', 'blind':'mec_dense'},
}


def report(policy, shares=SHARES, active_n=4, fixed_w=P_FIXED, allocation='active',
           subscribed_m=4, battery_override_mec_dense=None,
           speed=V_KMH, eta=ETA, gamma_b=GAMMA_B, gamma_g=GAMMA_G):
    """Return fleet-attributed average increment per ego service.

    'active' allocation: rho=1 for MEC active context only, m=n active sessions.
    'dedicated' allocation: rho=1 always, m=subscribed fleet vehicles.
    P_fixed is the incremental chargeable idle/fixed node power in either case.
    """
    if not 0 < eta <= 1 or active_n < 1 or subscribed_m < 1 or speed <= 0:
        raise ValueError('invalid efficiency, capacity, or speed')
    if not math.isclose(sum(shares.values()), 1, abs_tol=1e-12):
        raise ValueError('context shares must sum to one')
    b = g = rate = 0.0
    for context, p in shares.items():
        mode = MODES[policy[context]]
        battery_w = (battery_override_mec_dense
                     if policy[context] == 'mec_dense' and battery_override_mec_dense is not None
                     else mode.battery_w)
        b += p*battery_w
        g += p*mode.grid_dynamic_w
        rate += p*mode.mbps
        if allocation == 'active' and mode.is_mec:
            g += p*fixed_w/active_n
    if allocation == 'dedicated':
        g += fixed_w/subscribed_m
    elif allocation != 'active':
        raise ValueError('allocation must be active or dedicated')
    return {
        'battery_w': b, 'grid_w': g, 'total_w': b+g, 'mbps': rate,
        'wh_per_km': (b+g)/speed,
        'wall_wh_per_km': (b/eta+g)/speed,
        'gco2_per_km': (gamma_b*b/eta+gamma_g*g)/(1000*speed),
    }


def pct_savings(reference, comparison, metric):
    return (1 - comparison[metric]/reference[metric])*100


def latency_ms(v2v_capacity=100.0, mec_ul=120.0, mec_dl=30.0):
    # 40 Mbit/s V2V and 60/0.8 Mbit/s MEC at 10 Hz (no queuing, no reliability).
    lv = (40/10)*1000/v2v_capacity + 25+5
    lm = (60/10)*1000/mec_ul + (0.8/10)*1000/mec_dl + 20+10
    return lv, lm


def carbon_reversal_threshold(active_n=4, fixed_w=P_FIXED, eta=1.0,
                              battery_mec=22, battery_v2v=70, grid_dyn=22,
                              battery_intensity=GAMMA_B):
    return ((battery_v2v-battery_mec)*battery_intensity/
            (eta*(grid_dyn+fixed_w/active_n)))


def risk_gated_urban_candidate(active_n=16, tail_feasible=True, risk_feasible=True):
    """Offload medium-risk only if feasible and MEC sparse W < V2V sparse W.

    This is NOT validated risk feasibility. Bool arguments are external facts
    that cannot be established from this synthetic model.
    """
    p = dict(POLICIES['Adaptive V2V'])
    if (tail_feasible and risk_feasible and 26 + P_FIXED/active_n < 30):
        p['urban'] = 'mec_sparse'
    return p


def check():
    expected = {
        'Always dense V2V': (70, 40),
        'Always sparse V2V': (30, 9.6),
        'Always dense MEC': (54, 60.8),
        'Adaptive V2V': (13.8, 4.512),
        'Adaptive hybrid': (13.0, 5.552),
    }
    for name, (p, b) in expected.items():
        x = report(POLICIES[name]);
        assert math.isclose(x['total_w'], p, abs_tol=1e-9), (name,x)
        assert math.isclose(x['mbps'], b, abs_tol=1e-9), (name,x)
    assert math.isclose(report(POLICIES['Adaptive hybrid'],allocation='dedicated')['total_w'], 22.5)
    assert math.isclose(carbon_reversal_threshold(), 375)
    lv,lm=latency_ms(); assert round(lv,1)==70 and round(lm,1)==82.7
    assert round(latency_ms(mec_ul=80)[1],1)==107.7
    assert math.isclose(report(risk_gated_urban_candidate(),active_n=16)['total_w'],13.425)
    x = report(POLICIES['Adaptive hybrid']); y=report(POLICIES['Always sparse V2V'])
    assert round(pct_savings(y,x,'total_w'),1)==56.7
    assert round(pct_savings(y,x,'mbps'),1)==42.2
    return True


def main():
    if '--check' in sys.argv:
        check(); print('PASS: baseline, duty cycle, stress, thresholds, and latency tests')
    print('ILLUSTRATIVE INPUTS, NOT MEASURED. n=4, P_fixed=40W, eta=1, v=40km/h')
    print(f"{'Policy':23s} {'Battery W':>9s} {'Grid W':>9s} {'Total W':>9s} {'Mbit/s':>9s} {'Wh/km':>9s} {'gCO2e/km':>10s}")
    for name,p in POLICIES.items():
        r=report(p)
        print(f"{name:23s} {r['battery_w']:9.3f} {r['grid_w']:9.3f} {r['total_w']:9.3f} {r['mbps']:9.3f} {r['wh_per_km']:9.4f} {r['gco2_per_km']:10.5f}")
    print('\nAdaptive hybrid vs adaptive V2V: delta P (W), by n (rows) and P_fixed (cols)')
    print('n \\ P_fixed |  20W    40W    80W   120W')
    for n in [1,2,4,8]:
        diffs=[report(POLICIES['Adaptive hybrid'],active_n=n,fixed_w=f)['total_w']-
               report(POLICIES['Adaptive V2V'])['total_w'] for f in [20,40,80,120]]
        print(f'{n:2d}          | '+' '.join(f'{x:+6.2f}' for x in diffs))
    print('\nSensitivity at n=4, P_fixed=40W:')
    for batt in [22,32,38,40,50]:
        d=report(POLICIES['Adaptive hybrid'],battery_override_mec_dense=batt)['total_w']-13.8
        print(f'P_veh,MEC,dense={batt:2d}W: hybrid minus V2V = {d:+.3f}W')
    for q in [.01,.05,.10,.20]:
        shares={'cruise':.75-q, 'urban':.25, 'blind':q}
        diff = (report(POLICIES['Adaptive hybrid'],shares=shares)['total_w']-
                report(POLICIES['Adaptive V2V'],shares=shares)['total_w'])
        print(f'blind time share {q:4.0%}: difference {diff:+.3f}W')
    dedicated=report(POLICIES['Adaptive hybrid'],allocation='dedicated',subscribed_m=4)
    print(f'Dedicated MEC m=4: {dedicated["total_w"]:.1f}W, {dedicated["wh_per_km"]:.4f}Wh/km')
    print(f'Carbon reversal gamma_g for eta=1: {carbon_reversal_threshold():.1f}g/kWh')
    print(f'Carbon reversal gamma_g for eta=.9: {carbon_reversal_threshold(eta=.9):.1f}g/kWh')
    print('V2V latency and MEC latency (nominal):', latency_ms())
    print('V2V latency and MEC latency (80Mb/s MEC uplink):', latency_ms(mec_ul=80))
    urban=report(risk_gated_urban_candidate(),active_n=16)
    print(f'Medium-risk-only MEC candidate at n=16 (conditional): {urban["total_w"]:.3f}W and {urban["mbps"]:.3f}Mbps')

if __name__ == '__main__':
    main()
