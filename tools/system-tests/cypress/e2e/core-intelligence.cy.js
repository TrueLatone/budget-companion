const { scenarios, submit, number, fixture } = require("../scenarios/http");

const dashboard = user => "/dashboard?lang=en&budget_month_id=" + user.month;
const alertBox = "[data-budget-alert]";

function changeTotal(user, total) {
  const action = "/expenses/records/" + user.record + "/edit";
  submit("/expenses/history?lang=en", action, {
    title: "Train", category: "Transit", expense_date: user.today,
    priority: "P2", amount: String(total - 100000),
  }, 302, 'form[action="' + action + '"]');
  cy.visit(dashboard(user));
}

function checkAlert(state, total, limit) {
  cy.get(alertBox).should("have.attr", "data-budget-alert", state);
  cy.get(alertBox + " b").then(nodes => {
    expect([...nodes].map(n => number(n.textContent))).to.deep.equal([total, limit]);
  });
}

scenarios(22, "Monthly alerts", [
  ["warns at 80 percent after editing a purchase", "alerts", user => {
    cy.signIn(user, dashboard(user));
    const threshold = user.limit * 4 / 5;
    changeTotal(user, threshold - 1);
    cy.get(alertBox).should("not.exist");
    changeTotal(user, threshold);
    checkAlert("warning", threshold, user.limit);
    cy.get(alertBox).should("contain", "80%").then(el =>
      el[0].scrollIntoView({ behavior: "instant", block: "center" }));
    cy.screenshot("F32", { capture: "viewport" });
  }],
  ["distinguishes reached and exceeded with planned and unexpected purchases", "alerts", user => {
    cy.signIn(user, dashboard(user));
    checkAlert("reached", user.limit, user.limit);
    changeTotal(user, user.limit + 1);
    checkAlert("exceeded", user.limit + 1, user.limit);
    cy.get(alertBox).should("contain", "exceeded");
  }],
  ["respects disabled alerts at the limit", "muted", user => {
    cy.signIn(user, dashboard(user));
    cy.get('[data-db-value="spent"]').then(el => expect(number(el.text())).to.equal(user.limit));
    cy.get(alertBox).should("not.exist");
  }],
  ["isolates owners and months", "alerts", user => {
    cy.signIn(user, dashboard(user));
    checkAlert("reached", user.limit, user.limit);
    cy.visit(dashboard({ month: user.future }));
    cy.get(alertBox).should("not.exist");
    fixture("alerts").then(other => cy.request({url: dashboard(other), failOnStatusCode: false})
      .then(response => {
        expect(response.status).to.equal(404);
        expect(response.body).not.to.contain('data-budget-alert="reached"');
      }));
  }],
  ["ignores draft budgets", "draft", user => {
    cy.signIn(user, dashboard(user));
    cy.get('[data-db-value="planned"]').should("contain", "Unknown");
    cy.get(alertBox).should("not.exist");
  }],
], 51);
