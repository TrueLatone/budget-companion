const { execFileSync, spawn } = require("node:child_process");
const { randomBytes } = require("node:crypto");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const javascript = require("./javascript.cjs");

const root = path.resolve(__dirname, "../..");
const python = process.env.BUDGET_PYTHON || (process.platform === "win32" ? "python" : "python3");
const browser = process.env.BUDGET_BROWSER || "chrome";

function waitForExit(child) {
  return new Promise((resolve, reject) => {
    child.once("error", reject);
    child.once("close", code => resolve(code ?? 1));
  });
}

async function waitForFixture(server, readyFile) {
  const deadline = Date.now() + 90_000;
  while (server.exitCode === null && server.signalCode === null && Date.now() < deadline) {
    if (fs.existsSync(readyFile)) return JSON.parse(fs.readFileSync(readyFile, "utf8")).url;
    await delay(150);
  }
  throw new Error("The local Flask fixture did not start. See flask.log.");
}

async function runSuite(suite, output, temporary, instrumented) {
  const directory = path.join(output, suite);
  const database = fs.mkdtempSync(path.join(temporary, suite + "-"));
  const ready = path.join(database, "server.json");
  fs.mkdirSync(directory);
  const env = {
    ...process.env,
    PA5_TEST_TOKEN: randomBytes(24).toString("hex"),
    BUDGET_E2E_FIXTURE: ready,
    BUDGET_E2E_RUN: directory,
    BUDGET_E2E_SUITE: suite,
  };
  delete env.ELECTRON_RUN_AS_NODE;
  const log = fs.openSync(path.join(directory, "flask.log"), "w");
  let server;
  try {
    server = spawn(python, [path.join(__dirname, "serve.py"), suite, "--ready", ready,
      "--output", output, "--javascript", instrumented], { cwd: root, env, stdio: ["ignore", log, log] });
  } finally {
    fs.closeSync(log);
  }
  const serverExit = waitForExit(server);
  let cypress;
  const stop = () => {
    cypress?.kill();
    server.kill();
  };
  process.once("SIGINT", stop);
  process.once("SIGTERM", stop);
  try {
    const url = await Promise.race([
      waitForFixture(server, ready),
      serverExit.then(() => { throw new Error(`${suite} Flask fixture stopped. See flask.log.`); }),
    ]);
    console.log("Testing", suite, "at", url);
    const args = [require.resolve("cypress/bin"), "run", "--project", __dirname, "--browser", browser];
    if (process.env.BUDGET_E2E_SPEC) args.push("--spec", process.env.BUDGET_E2E_SPEC);
    cypress = spawn(process.execPath, args, { cwd: __dirname, env, stdio: "inherit" });
    return await waitForExit(cypress);
  } finally {
    process.removeListener("SIGINT", stop);
    process.removeListener("SIGTERM", stop);
    if (server.exitCode === null && fs.existsSync(ready)) {
      // Let the Flask test server flush coverage before removing its database.
      const url = JSON.parse(fs.readFileSync(ready, "utf8")).url;
      try {
        const header = suite === "recommendations" ? "X-Rec-Test-Token" : "X-PA5-Token";
        const response = await fetch(url + "/__test__/stop", {
          method: "POST", headers: { [header]: env.PA5_TEST_TOKEN },
          signal: AbortSignal.timeout(5000),
        });
        if (!response.ok) server.kill();
      } catch {
        server.kill();
      }
    } else {
      server.kill();
    }
    if (await serverExit) throw new Error(`${suite} Flask fixture could not save coverage. See flask.log.`);
  }
}

async function run() {
  const parent = path.resolve(process.env.BUDGET_E2E_OUTPUT || path.join(root, "instance", "cypress-runs"));
  const git = (...args) => execFileSync("git", args, { cwd: root, encoding: "utf8" }).trim();
  const selection = process.env.BUDGET_E2E_SUITE || "all";
  const suites = selection === "all" ? ["core", "recommendations"] : [selection];
  if (suites.some(suite => !["core", "recommendations"].includes(suite))) {
    throw new Error("BUDGET_E2E_SUITE must be all, core, or recommendations.");
  }
  if (suites.length > 1 && process.env.BUDGET_E2E_SPEC) throw new Error("Select a suite before filtering specs.");
  const metadata = {
    commit: git("rev-parse", "HEAD"),
    cleanCheckout: !git("status", "--porcelain"),
    suites, browser, node: process.version,
    python: execFileSync(python, ["--version"], { encoding: "utf8" }).trim(),
    platform: process.platform, osRelease: os.release(), architecture: os.arch(),
    startedAt: new Date().toISOString(),
  };
  fs.mkdirSync(parent, { recursive: true });
  const output = fs.mkdtempSync(path.join(parent, "run-"));
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "budget-cypress-"));
  const instrumented = path.join(temporary, "javascript");
  try {
    console.log("Cypress evidence:", output);
    const empty = javascript.instrument(root, instrumented);
    const exits = [];
    for (const suite of suites) exits.push(await runSuite(suite, output, temporary, instrumented));
    metadata.exitCode = process.exitCode = exits.some(Boolean) ? 1 : 0;
    if (suites.length === 2) {
      execFileSync(python, [path.join(__dirname, "system_coverage.py"), output], { cwd: root, stdio: "inherit" });
      javascript.report(empty, output);
      execFileSync(python, [path.join(__dirname, "traceability.py"), output], { cwd: root, stdio: "inherit" });
    }
  } catch (error) {
    metadata.error = error.message;
    metadata.exitCode = 1;
    throw error;
  } finally {
    fs.rmSync(temporary, { recursive: true, force: true });
    metadata.finishedAt = new Date().toISOString();
    fs.writeFileSync(path.join(output, "environment.json"), JSON.stringify(metadata, null, 2) + "\n");
  }
}

run().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
