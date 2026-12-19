const selectors = require("./selectors");

let collected = {};
Cypress.on("window:before:load", win => {
  // Keep counters across page navigations. Istanbul writes into the same map.
  Object.defineProperty(win, "__coverage__", { configurable: true, value: collected, writable: true });
});
afterEach(() => {
  cy.task("saveBrowserCoverage", collected, { log: false }).then(() => {
    collected = {};
  });
});

Cypress.Commands.add("openLogin", (next = "/dashboard", locale = "en") => {
  cy.visit(`/login?lang=${locale}&next=${encodeURIComponent(next)}`);
});

Cypress.Commands.add("signIn", (account, next = "/dashboard", locale = "en") => {
  cy.openLogin(next, locale);
  cy.get(selectors.login.email).type(account.email);
  cy.get(selectors.login.password).type(account.password, { log: false });
  cy.get(selectors.login.submit).click();
  cy.location("pathname").should("equal", new URL(next, Cypress.config("baseUrl")).pathname);
});
