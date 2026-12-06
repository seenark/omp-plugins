import { expect, test } from "bun:test";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import { fileURLToPath } from "node:url";


test("valid legacy sections migrate and invalid root configuration remains untouched", () => {
	const directory = mkdtempSync(path.join(os.tmpdir(), "settings-migration-"));
	try {
		const script = `
			import assert from "node:assert/strict";
			import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
			import path from "node:path";
			const home = process.env.SETTINGS_MIGRATION_HOME;
			const config = path.join(home, ".config/codesook-omp/config.json");
			const caveman = path.join(home, ".config/codesook-omp/caveman/config.json");
			const prompt = path.join(home, ".config/codesook-omp/prompt-border/config.json");
			for (const file of [config, caveman, prompt]) mkdirSync(path.dirname(file), { recursive: true });
			writeFileSync(config, JSON.stringify({ version: 1, rootCustom: "retain", display: { custom: { keep: true } }, behavior: { custom: { keep: true } } }));
			writeFileSync(caveman, JSON.stringify({ defaultMode: "ultracave", nativeVisible: true, display: { visible: false, template: "legacy", glyphDirectory: "~/legacy-glyphs" } }));
			writeFileSync(prompt, JSON.stringify({ promptBorder: { style: "round", layout: "bottom" }, contextRail: { enabled: false } }));
			const { loadSettingsDraft, persistDraftToRoot } = await import("./index.ts");
			const loaded = loadSettingsDraft(home, config);
			persistDraftToRoot(loaded.draft, config, loaded.legacySources);
			const saved = JSON.parse(readFileSync(config, "utf8"));
			assert.equal(saved.rootCustom, "retain");
			assert.deepEqual(saved.display.custom, { keep: true });
			assert.deepEqual(saved.behavior.custom, { keep: true });
			assert.equal(saved.behavior.caveman.defaultMode, "ultracave");
			assert.equal(saved.display.caveman.visible, false);
			assert.equal(saved.display.promptBorder.style, "round");
			assert.equal(saved.display.contextRail.enabled, false);
			const invalid = path.join(home, "invalid.json");
			const original = "{broken root";
			writeFileSync(invalid, original);
			assert.throws(() => persistDraftToRoot(loaded.draft, invalid), /Invalid Codesook OMP config/);
			assert.equal(readFileSync(invalid, "utf8"), original);
		`;
		const result = spawnSync(process.execPath, ["-e", script], {
			cwd: path.dirname(fileURLToPath(import.meta.url)),
			env: { ...process.env, HOME: directory, SETTINGS_MIGRATION_HOME: directory },
			encoding: "utf8",
		});
		expect(result.status, result.stderr).toBe(0);
	} finally {
		rmSync(directory, { recursive: true, force: true });
	}
});
