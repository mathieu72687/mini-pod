// The booth in the browser: the air model of booth.py, and core/pod.c compiled to WebAssembly.
// The constants must stay equal to those of booth.py; test.mjs checks the result.
const VOLUME = 2100; // L
const MAX_FLOW = 20; // L/s
const LEAK = 1; // L/s
const ROOM_CO2 = 600; // ppm
const PERSON_CO2 = (0.0048 * 293.15) / 273.15; // L/s
const DT = 0.1; // s
const SENSOR_LAG = 30; // s
const SENSOR_STEPS = 50; // steps of DT between two readings

const STATES = ["free", "occupied", "grace", "purge"];

/** wasm: the bytes of pod.wasm. Returns a new, empty booth. */
export async function create(wasm) {
	const { instance } = await WebAssembly.instantiate(wasm);
	const core = instance.exports;
	core.init();

	let people = 0;
	let sensorOk = true;
	let co2 = ROOM_CO2;
	let lagged = ROOM_CO2;
	let reading = 0;
	let steps = 0;
	let waiting = 0; // ms asked for but not simulated yet

	function oneStep() {
		lagged += ((co2 - lagged) * DT) / SENSOR_LAG;
		if (steps % SENSOR_STEPS === 0) {
			reading = Math.floor(lagged + 0.5);
		}
		steps += 1;

		core.step(people > 0, sensorOk, sensorOk ? reading : 0, 100);

		const flow = LEAK + MAX_FLOW * (core.fan() / 1000);
		co2 += (DT / VOLUME) * (people * PERSON_CO2 * 1e6 + flow * (ROOM_CO2 - co2));
	}

	return {
		setPeople(count) { people = count; },
		setSensorOk(ok) { sensorOk = ok; },
		setLight(percent) { core.set_light(percent); },
		step(seconds) {
			for (waiting += seconds * 1000; waiting >= 100; waiting -= 100) {
				oneStep();
			}
		},
		read() {
			return {
				seconds: steps / 10,
				state: STATES[core.state()],
				co2, // ppm, the true value in the booth
				reading: sensorOk ? reading : null, // ppm, what the pod sees
				fan: core.fan() / 10, // percent
				light: core.light(), // percent
			};
		},
	};
}
