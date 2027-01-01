// Only for the isolated copy made by review.py. The pinned CLI's runtime loader
// accepts Codex -c overrides. Keep all of Ocra's sandbox and event checks intact.
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
const pkg = join(process.env.LOCALAPPDATA, "Programs", "Ocra", "0.33.1", "node_modules", "@open-cr-agent", "cli");
const load = file => import(pathToFileURL(join(pkg, "dist", file)));
if (JSON.parse(readFileSync(join(pkg, "package.json"),"utf8")).version !== "0.33.1" ||
    process.env.OCRA_CLOUD !== "off" || !process.env.OCRA_CODEX_BIN) {
  throw new Error("Unexpected Ocra runtime settings");
}
const { run, defaultDeps } = await load("run.js");
const deps = defaultDeps();
deps.runtimes = { codex: async () => {
  const { CodexRuntime } = await load("runtimes/codex/runtime.js");
  const home = process.env.CODEX_HOME || join(process.env.USERPROFILE, ".codex");
  const { models } = JSON.parse(readFileSync(join(home, "models_cache.json"), "utf8"));
  const selected = models.filter(m => m.visibility === "list").sort((a,b) => a.priority - b.priority)[0];
  if (!selected || selected.slug !== process.env.OCRA_REVIEW_MODEL) {
    throw new Error("Model catalog changed. Plan the selection again.");
  }
  // Ocra disables the code-mode host. Offer only its own direct MCP tools.
  const model = { ...selected, tool_mode: "direct", supports_search_tool: false };
  const path = join(process.cwd(), ".git", "ocra-model.json");
  writeFileSync(path, JSON.stringify({models: [model]}), { flag: "wx", mode: 0o600 });
  console.error("[ocra-review] direct MCP, isolated Codex model " + model.slug);
  return {name: "runtime-codex", configure(ctx) {
    ctx.registerRuntime("codex", options => new CodexRuntime({
      ...options, config: ["model_catalog_json=" + JSON.stringify(path)]
    }));
  }};
}};
process.exitCode = await run(["review", ...process.argv.slice(2)], process.stdout, process.stderr, deps);
