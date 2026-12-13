const { defineConfig } = require("cypress");
const fs = require("node:fs");
const path = require("node:path");

const output = process.env.BUDGET_E2E_RUN || path.join(__dirname, "reports");

module.exports = defineConfig({
  allowCypressEnv: false,
  video: false,
  screenshotsFolder: path.join(output, "screenshots"),
  reporter: "junit",
  reporterOptions: {
    mochaFile: path.join(output, "results-[hash].xml"),
    toConsole: false,
  },
  viewportWidth: 1280,
  viewportHeight: 800,
  e2e: {
    setupNodeEvents(on, config) {
      const fixtureFile = process.env.BUDGET_E2E_FIXTURE;
      if (!fixtureFile) throw new Error("Start the Flask fixture with npm run test:e2e.");
      const fixture = JSON.parse(fs.readFileSync(fixtureFile, "utf8"));
      config.baseUrl = fixture.url;
      config.env.fixture = { checkinDay: fixture.checkinDay, cases: fixture.cases };

      on("after:run", result => {
        const cases = (result.runs || []).flatMap(run => run.tests.map(test => {
          const title = test.title.join(" / ");
          return { id: title.match(/E2E-\d+/)?.[0], title, status: test.state };
        }));
        const report = {
          status: result.status,
          browser: result.browserName,
          browserVersion: result.browserVersion,
          cypressVersion: result.cypressVersion,
          total: result.totalTests,
          passed: result.totalPassed,
          failed: result.totalFailed,
          pending: result.totalPending,
          skipped: result.totalSkipped,
          cases,
        };
        fs.writeFileSync(path.join(output, "cypress-results.json"), JSON.stringify(report, null, 2) + "\n");
      });
      return config;
    },
  },
});
