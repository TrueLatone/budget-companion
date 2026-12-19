const fs = require("node:fs");
const path = require("node:path");
const { createInstrumenter } = require("istanbul-lib-instrument");
const { createCoverageMap } = require("istanbul-lib-coverage");

function instrument(root, destination) {
  const originals = path.join(root, "app", "static", "js");
  fs.mkdirSync(destination);
  const empty = createCoverageMap();
  for (const name of fs.readdirSync(originals).filter(name => name.endsWith(".js"))) {
    const instrumenter = createInstrumenter({ compact: false });
    const source = fs.readFileSync(path.join(originals, name), "utf8");
    const code = instrumenter.instrumentSync(source, `app/static/js/${name}`);
    fs.writeFileSync(path.join(destination, name), code);
    empty.addFileCoverage(instrumenter.lastFileCoverage());
  }
  return empty;
}

function report(empty, output) {
  for (const suite of ["core", "recommendations"]) {
    const file = path.join(output, suite, "browser-coverage.json");
    if (!fs.existsSync(file)) throw new Error(`Missing JavaScript coverage for ${suite}`);
    empty.merge(JSON.parse(fs.readFileSync(file, "utf8")));
  }
  fs.writeFileSync(path.join(output, "javascript-coverage.json"), JSON.stringify(empty.toJSON(), null, 2) + "\n");
  const summary = empty.getCoverageSummary().toJSON();
  fs.writeFileSync(path.join(output, "javascript-summary.json"), JSON.stringify(summary, null, 2) + "\n");
  console.log("Browser JavaScript coverage", JSON.stringify(summary));
}

module.exports = { instrument, report };
