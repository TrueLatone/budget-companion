const selectors = require("./selectors");

Cypress.Commands.add("openLogin", (next = "/dashboard", locale = "en") => {
  cy.visit(`/login?lang=${locale}&next=${encodeURIComponent(next)}`);
});

Cypress.Commands.add("signIn", (account, next = "/dashboard", locale = "en") => {
  cy.openLogin(next, locale);
  cy.get(selectors.login.email).type(account.email);
  cy.get(selectors.login.password).type(account.password, { log: false });
  cy.get(selectors.login.submit).click();
  cy.location("pathname").should("equal", next.split("?")[0]);
});
