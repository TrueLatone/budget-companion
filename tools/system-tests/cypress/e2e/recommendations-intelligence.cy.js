function fixture(path, method = "GET", body) {
  return cy.env(["fixtureToken"]).then(({ fixtureToken }) => cy.request({
    url: "/__test__/" + path, method, body, headers: { "X-Rec-Test-Token": fixtureToken },
  }));
}

function scenario(title, options, verify) {
  it(title, () => {
    fixture("scenario", "POST", options).then(({ body }) => {
      cy.signIn(body, "/recommendations?lang=en&month=" + body.month);
      verify(body);
      fixture("snapshot").its("body.digest").should("eq", body.financial.digest);
    });
  });
}

function capture(selector, name) {
  cy.get(selector).first().then(el => el[0].scrollIntoView({ behavior: "instant", block: "center" }));
  cy.screenshot(name, { capture: "viewport" });
}

const patterns = "#spending-patterns";
scenario("REC-S37 / UC23,25 weekly purchases and dates", { weekly: true }, () => {
  cy.get(patterns).should("contain", "Category 0").and("contain", "Thursday")
    .and("contain", "4 dates").and("contain", "104,000 VND")
    .and("contain", "2026-10-01 · 2026-10-08 · 2026-10-15 · 2026-10-22");
  capture(patterns, "F14");
});
scenario("REC-S38 / UC23 repeated purchases on one date", {}, () => {
  cy.get(patterns).should("contain", "No category repeated");
});
scenario("REC-S39 / UC23,25 unresolved history", { mode: "missing" }, () => {
  cy.get(patterns).should("contain", "Insufficient verified history");
});
scenario("REC-S40 / UC23,26 confirmed zero", { mode: "empty" }, () => {
  cy.get(patterns).should("contain", "No spending confirmed");
});

const forecast = "#expense-forecast";
scenario("REC-S41 / UC23,25 projects the remaining 15 days", { mode: "open", history: "complete", no_savings: true }, () => {
  cy.get(forecast).should("contain", "2026-11-15").and("contain", "610,000 VND")
    .and("contain", "previous daily average (2026-10, 310,000 VND / 31 days)")
    .and("contain", "remaining 15 days").and("contain", "Estimated total 760,000 VND")
    .and("contain", "+160,000 VND");
  capture(forecast, "F15");
});
scenario("REC-S42 / UC23,25 missing previous check-ins", { mode: "open", history: "missing" }, () => {
  cy.get(forecast).should("contain", "Insufficient verified history").and("not.contain", "Estimated total");
});
scenario("REC-S43 / UC23 confirmed zero history", { mode: "open", history: "zero" }, () => {
  cy.get(forecast).should("contain", "0 VND / 31 days").and("contain", "Estimated total 610,000 VND");
});
scenario("REC-S44 / UC23 closed period", {}, () => {
  cy.get(forecast).should("contain", "Available only").and("not.contain", "Estimated total");
});

const follow = "[data-follow-up]";
const prior = { history: "complete" };
scenario("REC-S45 / UC23,24,26 low plan rating leads to weekly checks", { ...prior, rating: 2 }, () => {
  cy.get(follow).should("contain", "2026-09 plan 2/5").and("contain", "every 7 days")
    .and("not.contain", "Ignore limits");
  capture(follow, "F20-low");
  cy.get('input[name="csrf_token"]').first().invoke("val").then(token =>
    cy.request({ method: "POST", url: "/recommendations/generate",
      headers: { "X-CSRFToken": token }, body: { month: "2026-10" } })
      .then(({ body }) => {
        expect(body.status).to.equal("GENERATED");
        expect(body.suggestions[0].follow_up.days).to.equal(7);
        expect(body.adjustments_enabled).to.equal(false);
      }));
});
scenario("REC-S46 / UC23,24,26 high plan rating keeps a lighter routine", { ...prior, rating: 5 }, () => {
  cy.get(follow).should("contain", "2026-09 plan 5/5").and("contain", "every 14 days");
  capture(follow, "F20-high");
});
scenario("REC-S47 / UC23 unrated equivalent history", prior, () => {
  cy.get(follow).should("contain", "Review at month-end");
});
scenario("REC-S48 / UC23 another owner rated their plan", { ...prior, other: true, rating: 1 }, () => {
  cy.get(follow).should("contain", "Review at month-end");
});
scenario("REC-S49 / UC23 later feedback cannot affect October", { ...prior, later: true, rating: 5 }, () => {
  cy.get(follow).should("contain", "Review at month-end");
});
scenario("REC-S50 / UC23,25 unresolved prior plan", { history: "missing", rating: 1 }, () => {
  cy.get(follow).should("contain", "Review at month-end");
});
scenario("REC-S51 / UC23,25 short current history", { ...prior, rating: 1, coverage: 29 }, () => {
  cy.get(patterns).should("contain", "Insufficient verified history");
  cy.get(follow).should("not.exist");
});
scenario("REC-S52 / UC23 another owner has complete history", { mode: "open", ...prior, other: true }, () => {
  cy.get(forecast).should("contain", "Insufficient verified history").and("not.contain", "Estimated total");
});
