// The same day in Python and in JavaScript must give the same curve.
// Run with: node --test web/test.mjs
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { create } from "./pod.js";

const wasm = readFileSync(new URL("pod.wasm", import.meta.url));
const TOLERANCE = 0.01; // ppm

test("JavaScript and Python agree over the whole day", async () => {
	const script = new URL("../booth.py", import.meta.url).pathname;
	const output = execFileSync("python3", [script], { maxBuffer: 1e8 });
	const { open, day, failure, trace } = JSON.parse(output);
	const booth = await create(wasm);
	let worst = 0;

	trace.forEach(([people, co2, fan], second) => {
		const now = open + second;
		const visit = day.find(([start, end]) => start <= now && now < end);
		booth.setPeople(visit ? visit[2] : 0);
		booth.setSensorOk(!(failure[0] <= now && now < failure[1]));
		booth.step(1);

		const js = booth.read();
		assert.equal(js.fan, Math.round(fan * 1000) / 10, `fan at second ${second}`);
		worst = Math.max(worst, Math.abs(js.co2 - co2));
	});
	console.log(`${trace.length} points, largest difference ${worst} ppm`);
	assert.equal(trace.length, 36000);
	assert.ok(worst < TOLERANCE);
});

test("the light follows the setting, only when somebody is inside", async () => {
	const booth = await create(wasm);
	booth.setLight(40);
	booth.step(1);
	assert.equal(booth.read().light, 0);
	booth.setPeople(1);
	booth.step(1);
	assert.deepEqual([booth.read().state, booth.read().light], ["occupied", 40]);
});

test("a failed sensor gives no reading and a 60 % fan", async () => {
	const booth = await create(wasm);
	booth.setPeople(1);
	booth.setSensorOk(false);
	booth.step(20);
	assert.deepEqual([booth.read().reading, booth.read().fan], [null, 60]);
});
