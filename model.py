"""Simplified, uncalibrated classroom cooling model; all heat rates are kW."""
import math
RHO, CP, HFG = 1.2, 1.005, 2450.0
U, SOLAR, EQUIPMENT = 0.65, 12.0, 8.0  # assumed effective W/m²K, W/m², W/m²
RP, RA = 0.0038, 0.0003  # ASHRAE lecture classroom outdoor airflow m³/s/student, m³/s/m²
SENSIBLE, LATENT = 0.075, 0.055  # engineering assumptions kW/student
def humidity_ratio(t, rh):
    pressure = 0.61078 * math.exp(17.2694*t/(t+237.3))*rh/100
    return 0.62198*pressure/(101.325-pressure)

def loads(room, students, indoor, target, outdoor, rh, solar=SOLAR):
    a=room['length']*room['width']; v=a*room['height']
    exposed=room['length']*room['height']+a  # one exterior wall and roof
    flow=RP*students+RA*a
    delta=max(0,outdoor-target)
    env=U*exposed*delta/1000
    vent=RHO*CP*flow*delta
    gain=students*SENSIBLE + (EQUIPMENT*a/1000 if students else 0) + solar*a/1000
    moisture=students*LATENT + RHO*flow*HFG*max(0,humidity_ratio(outdoor,rh)-humidity_ratio(target,50))
    pull=RHO*CP*v*max(0,indoor-target)/1800 # air-only recovery over 30 min
    return dict(envelope=env, ventilation=vent, internal=gain, latent=moisture,pull_down=pull,
                sensible=env+vent+gain+pull, demand=env+vent+gain+moisture+pull)

def estimate(room, hvac, students, indoor, target, outdoor, rh, minutes, solar=SOLAR):
    q=loads(room,students,indoor,target,outdoor,rh,solar)
    cap=sum(h['rated_cooling_capacity'] for h in hvac)
    electric=sum(h['rated_electrical_power'] for h in hvac)
    delivered=min(cap,q['demand'])
    power=delivered*electric/cap if cap else 0
    return dict(**q, capacity=cap, power=power, energy=power*minutes/60, unmet=max(0,q['demand']-cap))
