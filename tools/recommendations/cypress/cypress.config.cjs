const { defineConfig } = require("cypress");
const path = require("node:path");
module.exports = defineConfig({
  video: false,
  screenshotOnRunFailure: true,
  screenshotsFolder: path.join(process.env.REC_EVIDENCE_DIR || "screenshots", "screenshots"),
  reporter: "junit",
  reporterOptions: { mochaFile: path.join(process.env.REC_EVIDENCE_DIR || ".", "results-[hash].xml") },
  e2e: {
    baseUrl: process.env.REC_BASE_URL || "http://127.0.0.1:5059",
    specPattern: "specs/**/*.cy.js",
    supportFile: false,
    setupNodeEvents(on, config) {
      config.env.fixtureToken = process.env.REC_TEST_TOKEN;
      on("after:run", results => {
        require("node:fs").writeFileSync(path.join(process.env.REC_EVIDENCE_DIR, "cypress-results.json"),
          JSON.stringify({
            totalTests: results.totalTests, totalPassed: results.totalPassed,
            totalFailed: results.totalFailed, totalPending: results.totalPending,
            totalSkipped: results.totalSkipped, browser: results.browserVersion,
            browserName: results.browserName, cypressVersion: results.cypressVersion,
            startedTestsAt: results.startedTestsAt, endedTestsAt: results.endedTestsAt,
          }, null, 2));
      });
      return config;
    },
  },
});
