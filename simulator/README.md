# Simulator: the air in the booth

A model of the CO2 in a small office booth, driven by the real control logic: `core/pod.c` is compiled and
called from Python (ctypes) and from JavaScript (WebAssembly). The logic is never rewritten.
**Everything here is simulated.** No booth, sensor or fan was measured.

```sh
uv sync                          # Python packages, about 500 MB because of the Zig compiler
uv run pytest                    # the air model and the link with the core
uv run python compare.py         # the table and the charts below (written to ../docs/img)
uv run sh web/build.sh           # core/pod.c to web/pod.wasm
uv run node --test web/test.mjs  # JavaScript against Python
```

It also needs a C compiler (`cc`) and Node.

## The model

The air is supposed perfectly mixed. In one step of 0.1 s:

    change of CO2 (ppm) = dt / V * (people * G * 1e6 + Q * (room - CO2))

| Constant | Value | Where it comes from |
|---|---|---|
| G, CO2 from one person | 0.0048 L/s at 0 °C, so 0.00515 at 20 °C | [Persily and de Jonge, 2017](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=920870), table 5, office |
| V, air in the booth | 2100 L | **assumption**: 1.0 x 1.0 x 2.1 m |
| Q at full speed | 20 L/s, proportional to fan speed | **assumption**: two people at the 10 L/s each asked for offices by [Approved Document F, volume 2](https://assets.publishing.service.gov.uk/media/62a761edd3bf7f03667c667e/ADF2_revised.pdf), 1.32. That rule is about outdoor air; a booth takes office air |
| Leak | 1 L/s, always | **assumption** |
| CO2 in the office | 600 ppm | **assumption**: [425 ppm outdoors](https://gml.noaa.gov/ccgg/trends/global.html) (world mean, September 2026) plus 175, inside the 6 to 418 ppm found in [41 office buildings](https://eta-publications.lbl.gov/sites/default/files/lbnl-45019.pdf) |
| Sensor lag | 30 s | time response without forced air given by [this preprint](https://amt.copernicus.org/preprints/amt-2022-50/amt-2022-50.pdf), introduction. Used here as a first-order time constant |
| Sensor noise | 10 ppm, one reading every 5 s | **assumption**, between the 4 to 6 ppm (1 min means) and about 30 ppm (raw, every 2 s) of [this test of a low-cost sensor](https://doi.org/10.5194/amt-10-2383-2017) |
| Fan power | 10 W at full speed | **assumption**: 0.5 W per L/s, the limit for "other local ventilation units" in [Approved Document L, volume 2](https://assets.publishing.service.gov.uk/media/63d8edbde90e0773d8af2c98/Approved_Document_L__Conservation_of_fuel_and_power__Volume_2_Buildings_other_than_dwellings__2021_edition_incorporating_2023_amendments.pdf), table 6.9 |

**Energy is an estimate**: power = 10 W x speed³, the [fan law](https://www.energy.gov/sites/prod/files/2014/05/f16/fan_sourcebook.pdf)
(power goes with the cube of speed). A real motor and its electronics also draw some power at low speed, so
slow fans look better here than they are.

## Results

An invented busy day, 8:00 to 18:00, 6.8 hours occupied by one or two people (`DAY` in `booth.py`).
Output of `uv run python compare.py`:

| Strategy | Peak CO2, occupied | Mean CO2, occupied | Fan on | Energy |
|---|---|---|---|---|
| always full speed | 1091 ppm | 917 ppm | 10.0 h | 100.0 Wh |
| 60 % with presence | 1393 ppm | 1120 ppm | 6.8 h | 14.7 Wh |
| 75 % with presence | 1244 ppm | 1024 ppm | 6.8 h | 28.7 Wh |
| core | 1149 ppm | 1026 ppm | 7.4 h | 28.8 Wh |
| core, sensor failed for 1 h | 1393 ppm | 1048 ppm | 7.4 h | 25.6 Wh |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/img/day-dark.svg">
  <img src="../docs/img/day-light.svg" width="100%" alt="CO2 over the simulated day: the core peaks at 1149 ppm, a fan fixed at 75 % with presence at 1244 ppm, for the same energy">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/img/tradeoff-dark.svg">
  <img src="../docs/img/tradeoff-light.svg" width="100%" alt="Mean and peak CO2 against fan energy. For the mean, the core is on the curve of the fixed speeds, next to 75 %. For the peak, it is below that curve.">
</picture>

- **The core is not the best at everything.** Full speed gives cleaner air. A fan fixed at 60 % uses half the
  energy. A fan fixed at 75 % uses the same energy as the core for the same mean CO2.
- What the core does better is the peak: 95 ppm less than the 75 % fan for the same energy, because it speeds
  up for two people. It also needs no tuning: 75 % was found after the fact, for this day.
- It depends on the sensor. With `SENSOR_LAG = 120` the core's peak becomes 1266 ppm, worse than the 75 % fan.
- With a failed sensor the core falls back to 60 %, which is too little for two people:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/img/sensor-failure-dark.svg">
  <img src="../docs/img/sensor-failure-light.svg" width="100%" alt="With two people inside, the CO2 rises to 1393 ppm when the sensor fails, instead of 1149 ppm at most when it works">
</picture>

## In the browser

`web/pod.js` is the same air model, without sensor noise. `web/pod.wasm` (802 bytes) is committed, so the page
works without a compiler: `python3 -m http.server`, then open `http://localhost:8000/web/`.

```js
import { create } from "./pod.js";
const response = await fetch("pod.wasm");
const booth = await create(await response.arrayBuffer()); // several booths can live side by side

booth.setPeople(2);       // 0, 1, 2...
booth.setSensorOk(false); // the CO2 sensor fails
booth.setLight(40);       // percent
booth.step(6);            // advance by 6 simulated seconds, computed in steps of 0.1 s
booth.read();
// { seconds, state: "free" | "occupied" | "grace" | "purge", co2, reading, fan, light }
// co2: true value, ppm. reading: what the pod sees, null if the sensor failed. fan, light: percent.
```

`web/test.mjs` runs the same day, sensor failure included, in both languages. The fan must be equal and the
CO2 within 0.01 ppm at each of the 36,000 seconds. Measured difference: 0 ppm.

## Not modelled, not tested

- Presence detection is perfect: no missed person, no false alarm.
- No door opening, no uneven air, no temperature or humidity.
- The model was not compared with a real booth.
- Run on macOS, and on GitHub's Ubuntu machines at each change. The page was opened in one browser only (Chromium-based).
