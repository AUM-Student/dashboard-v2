# CNIT 399 — Simplified HVAC energy model
**Scope:** uncalibrated simulation, not measured AUM results. No machine learning is included in this revision.

## Inputs and coefficient basis
| Parameter | Value / unit | Basis |
|---|---|---|
| Room area A; volume V | L×W m²; A×H m³ | Classrooms table; hypothetical |
| Effective exposed area Ae | L×H + A, m² | One exterior wall + roof, assumed |
| Effective U | 0.65 W/m²·K | Illustrative composite envelope assumption; replace with actual construction |
| Student sensible / latent gain | 75 / 55 W per student | Illustrative sedentary load assumptions; EnergyPlus separates sensible and latent gains [2] |
| Solar / equipment | 12 / 8 W/m² | Assumed floor-area gains; solar varies by time in history, constant for scenario; equipment when occupied |
| Outdoor air | 3.8 L/s per student + 0.3 L/s per m² | ASHRAE 62.1-2022 Addendum w, lecture classroom category [1]; not a ventilation compliance assessment |
| Air density ρ; heat capacity cp | 1.2 kg/m³; 1.005 kJ/kg·K | Approximate standard air properties |
| Latent heat hfg | 2450 kJ/kg | Approximate water vaporization at room temperature |
| Indoor target RH / pressure | 50%; 101.325 kPa | Demo assumptions |
| Recovery time | 1800 s | Air-only pull-down assumption |
| HVAC capacity, electrical rating, COP | Room A 9 kW / 3 kW / 3; Room B 12.8 / 4 / 3.2; Lab A 10 / 3.125 / 3.2 | Hypothetical equipment records; COP = cooling/electrical rating; replace with nameplate |
| Thermal response | 0.65 h cooled; 3 h off; equilibria 24°C / outdoor + 0.5°C | Illustrative first-order time constants; fit from temperature history |

## Calculation
All Q terms in kW; ΔT = max(Tout − Tset, 0).
- Envelope: Qenv = U × Ae × ΔT / 1000.
- Ventilation: Qvent = ρ × cp × airflow × ΔT, airflow = 0.0038N + 0.0003A (m³/s).
- Internal: Qint = 0.075N + (8A/1000 if occupied) + solar gain.
- Latent: Qlat = 0.055N + ρ × airflow × hfg × max(wout − wtarget, 0). Humidity ratio w = 0.62198pv/(101.325 − pv); pv = RH/100 × 0.61078 exp(17.2694T/(T+237.3)).
- Pull-down: Qpull = ρcpV × max(Tindoor − Tset, 0)/1800.
- Demand = sum of all five terms. Delivered cooling = min(demand, summed cooling capacity).
- Electrical power = delivered cooling × summed electrical rating / summed cooling capacity (equivalent rated COP). Energy = power × duration / 60 (minutes).
- Excess demand is displayed as unmet load; saturated power will not increase beyond equipment rating. Duration affects energy, not instantaneous power.

## Reproducible worked example
Room A: 8 × 6 × 3 m; 8 students, initial 25°C, setpoint 24°C, outdoor 32°C, outdoor RH 30%, duration 90 min.
Python model output: envelope 0.3744 kW; ventilation 0.4322 kW; internal + solar 1.5600 kW; latent 0.4400 kW; pull-down 0.0965 kW. Total demand 2.9031 kW. Power = 2.9031/3 = 0.9677 kW. Energy = 0.9677 × 1.5 = 1.4516 kWh. Values are simulated and rounded only for display.

## Historical state and limitations
Schedule records determine AC availability and expected attendance; seeded attendance noise is deterministic. Temperature uses elapsed time: Tnew = Teq + (Told − Teq) exp(−Δt/τ), where Δt is hours. Zero elapsed time produces zero drift. A fixed timestamp is selected, not advanced per browser request. Power at preceding sample × 5/60 h becomes the next interval's energy; the first sample has zero energy. The dashboard sums elapsed daily intervals to the snapshot. UNIQUE(classroom_id,timestamp) prevents duplicate readings. Hypothetical inputs never write to Readings.
This is a simplified load estimate, not a calibrated building model. The first-order temperature approximation does not explicitly solve the coupled wall/air moisture balance or unmet cooling response. Real weather, dimensions, equipment nameplates, meter readings and ventilation measurements would allow calibration of U, gains, time constants and effective COP, then validation on separate dates.

## References
[1] ASHRAE. (2025). *ANSI/ASHRAE Addendum w to ANSI/ASHRAE Standard 62.1-2022*, Table 6-1. https://www.ashrae.org/file%20library/technical%20resources/standards%20and%20guidelines/standards%20addenda/62_1_2022_w_20250930.pdf
[2] U.S. Department of Energy. (2024). *EnergyPlus engineering reference*, version 24.1.0 (zone internal gains and sensible/latent heat balance). https://energyplus.net/assets/nrel_custom/pdfs/pdfs_v24.1.0/EngineeringReference.pdf
