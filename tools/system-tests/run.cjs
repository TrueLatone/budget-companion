const { execFileSync, spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");

const root = path.resolve(__dirname, "../..");

function waitForExit(child) {
  return new Promise((resolve, reject) => {
    child.once("error", reject);
    child.once("close", code => resolve(code ?? 1));
  });
}

async function waitForFixture(server, readyFile) {
  const deadline = Date.now() + 60_000;
  while (server.exitCode === null && server.signalCode === null && Date.now() < deadline) {
    if (fs.existsSync(readyFile)) {
      const { url } = JSON.parse(fs.readFileSync(readyFile, "utf8"));
      return url;
    }
    await delay(150);
  }
  throw new Error("The local Flask fixture did not start. See flask.log.");
}

async function run() {
  const python = process.env.BUDGET_PYTHON || (process.platform === "win32" ? "python" : "python3");
  const browser = process.env.BUDGET_BROWSER || "chrome";
  const parent = path.resolve(process.env.BUDGET_E2E_OUTPUT || path.join(root, "instance", "cypress-runs"));
  const git = (...args) => execFileSync("git", args, { cwd: root, encoding: "utf8" }).trim();
  const metadata = {
    commit: git("rev-parse", "HEAD"),
    cleanCheckout: !git("status", "--porcelain"),
    browser,
    node: process.version,
    python: execFileSync(python, ["--version"], { encoding: "utf8" }).trim(),
    platform: process.platform,
    osRelease: os.release(),
    architecture: process.arch,
    startedAt: new Date().toISOString(),
  };

  fs.mkdirSync(parent, { recursive: true });
  const output = fs.mkdtempSync(path.join(parent, "run-"));
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "budget-cypress-"));
  const readyFile = path.join(temporary, "fixture.json");
  let server;
  let cypress;
  let serverExit;
  const stop = () => {
    cypress?.kill();
    server?.kill();
  };
  process.once("SIGINT", stop);
  process.once("SIGTERM", stop);

  try {
    console.log("Cypress evidence:", output);
    const log = fs.openSync(path.join(output, "flask.log"), "w");
    try {
      server = spawn(python, [path.join(__dirname, "fixture.py"), "--ready", readyFile], {
        cwd: root,
        stdio: ["ignore", log, log],
      });
      serverExit = waitForExit(server);
    } finally {
      fs.closeSync(log);
    }

    const url = await Promise.race([
      waitForFixture(server, readyFile),
      serverExit.then(() => { throw new Error("The Flask fixture stopped. See flask.log."); }),
    ]);
    const env = { ...process.env };
    delete env.ELECTRON_RUN_AS_NODE;
    // Keep Cypress pointed at this run's disposable fixture and results.
    env.BUDGET_E2E_FIXTURE = readyFile;
    env.BUDGET_E2E_RUN = output;
    console.log("Testing", metadata.commit, "at", url);
    cypress = spawn(process.execPath, [
      require.resolve("cypress/bin"), "run", "--project", __dirname, "--browser", browser,
    ], { cwd: __dirname, env, stdio: "inherit" });

    process.exitCode = metadata.exitCode = await waitForExit(cypress);
  } catch (error) {
    metadata.error = error.message;
    metadata.exitCode = 1;
    throw error;
  } finally {
    process.removeListener("SIGINT", stop);
    process.removeListener("SIGTERM", stop);
    server?.kill();
    await serverExit?.catch(() => {});
    fs.rmSync(temporary, { recursive: true, force: true });
    metadata.finishedAt = new Date().toISOString();
    fs.writeFileSync(path.join(output, "environment.json"), JSON.stringify(metadata, null, 2) + "\n");
  }
}

run().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
