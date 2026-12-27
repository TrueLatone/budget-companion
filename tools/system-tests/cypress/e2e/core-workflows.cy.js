const { budget, dashboard, expense, login, period, workspace } = require("../support/selectors");

let fixture;

before(() => {
  cy.env(["fixture"]).then(values => { fixture = values.fixture; });
});

function scenario(id) {
  return fixture.cases[`E2E-${String(id).padStart(2, "0")}`];
}

const money = text => Number(text.replace(/[^0-9]/g, ""));
const overview = (month, lang = "en") => `/dashboard?budget_month_id=${month}&lang=${lang}`;
const calendar = month => `/expenses?budget_month_id=${month}&view=day&date=${fixture.checkinDay}`;

function expectMoney(selector, amount) {
  cy.get(selector).should(element => {
    expect(element.text()).to.match(/\d/);
    expect(money(element.text())).to.equal(amount);
  });
}

function expectGuest() {
  cy.visit("/dashboard?lang=en");
  cy.location("pathname").should("equal", "/login");
  cy.get(login.email).should("be.visible");
}

function submitMonth(funding) {
  cy.visit("/budget-periods/new?lang=en");
  cy.get(period.month).clear().type("11/2026");
  cy.get(period.trackingDay).clear().type("1");
  cy.get(period.funding).clear().type(String(funding));
  cy.get(period.submit).click();
}

function expectSavedMonth(funding) {
  cy.visit("/budget-periods?lang=en");
  cy.contains(period.row, "11/2026").should(row => {
    const funds = row.find("td").eq(2).text();
    expect(funds).to.match(/\d/);
    expect(money(funds)).to.equal(funding);
  });
  cy.contains(period.row, "11/2026").should("be.visible");
  cy.get(period.row).filter((_, row) => row.textContent.includes("11/2026"))
    .should("have.length", 1);
}

function generatePlans(account) {
  cy.signIn(account, `/budget/${account.month}`);
  cy.intercept("POST", `/budget/${account.month}/plans/generate`).as("generatePlans");
  cy.get(budget.generate).click();
  return cy.wait("@generatePlans").its("response.statusCode");
}

function submitCheckin(account, amount) {
  cy.get(expense.task(account.rent)).click();
  cy.get(expense.checkin(account.rent)).should("be.visible").within(() => {
    cy.get('[name="action"][value="actual"]').check();
    const value = String(amount);
    cy.get('[name="amount"]').should("be.enabled").invoke("val", value).trigger("input").should("have.value", value);
    if (amount < 0) {
      // Bypass browser number validation only in this case to verify Flask also rejects it.
      cy.root().invoke("attr", "novalidate", "novalidate");
    }
    cy.get('button[type="submit"]').click();
  });
}

function expectCheckin(account, text, amount) {
  cy.get(expense.task(account.rent)).closest(".schedule-row")
    .find(".schedule-value small").should(label => {
      expect(label.text().trim()).to.match(new RegExp(`^${text}(?: · |$)`));
      if (amount !== undefined) expect(money(label.text())).to.equal(amount);
    });
}

function openBreakdown() {
  cy.get(dashboard.breakdownTab).click();
  cy.get(dashboard.breakdownTab).should("have.attr", "aria-current", "true");
}

function expectCategory(name, amount) {
  cy.get(`${dashboard.categories} > summary`).click();
  cy.contains(dashboard.category, name).within(() => {
    expectMoney(".db-category-amount", amount);
  });
}

describe("UC02 Login", () => {
  it("E2E-01 authenticates valid credentials and retains access after reload", () => {
    expectGuest();
    cy.signIn(scenario(1));
    cy.get(workspace.page("dashboard")).should("have.attr", "aria-current", "page");
    cy.reload();
    cy.contains("h1", "Overview").should("be.visible");
  });

  it("E2E-02 rejects an incorrect password and stays signed out", () => {
    cy.openLogin();
    cy.get(login.email).type(scenario(2).email);
    cy.get(login.password).type("incorrect-fixture-password", { log: false });
    cy.get(login.submit).click();
    cy.contains('form [role="alert"]', "Invalid email or password.").should("be.visible");
    expectGuest();
  });

  it("E2E-03 rejects empty credentials and stays signed out", () => {
    cy.openLogin();
    cy.get(login.submit).click();
    cy.get('form [role="alert"]').should("have.length", 2);
    expectGuest();
  });
});

describe("UC05 Create a monthly budget period", () => {
  it("E2E-04 creates and persists November with 7,000,000 VND", () => {
    cy.signIn(scenario(4));
    submitMonth(7_000_000);
    cy.location("pathname").should("equal", "/budget-periods");
    expectSavedMonth(7_000_000);
  });

  it("E2E-05 rejects a duplicate month and preserves the original funds", () => {
    cy.signIn(scenario(5));
    submitMonth(1_000_000);
    cy.get('form [role="alert"]').should("be.visible").and("contain.text", "already");
    expectSavedMonth(7_000_000);
  });

  it("E2E-06 creates and persists a month with explicitly zero funds", () => {
    cy.signIn(scenario(6));
    submitMonth(0);
    cy.location("pathname").should("equal", "/budget-periods");
    expectSavedMonth(0);
  });
});

describe("UC09 Generate budget plans", () => {
  it("E2E-07 generates and persists three D1 alternatives", () => {
    generatePlans(scenario(7)).should("equal", 302);
    cy.reload();
    cy.get(`${budget.plan} h3`).should(headings => {
      expect([...headings].map(heading => heading.textContent.trim()))
        .to.have.members(["Saving", "Balanced", "Lifestyle"]);
    });
  });

  it("E2E-08 conserves D1 funds and respects P0 allocations and P1 floors", () => {
    generatePlans(scenario(8)).should("equal", 302);
    cy.get(budget.plan).should("have.length", 3).each(plan => {
      const priorities = [...plan.find(".bp-line > span:last-child")].map(item => money(item.textContent));
      expect(priorities).to.have.length(3);
      expect(priorities[0]).to.equal(2_500_000);
      const savings = money(plan.find("p strong").text());
      expect(priorities.reduce((sum, amount) => sum + amount, savings)).to.equal(7_000_000);
    });
    cy.get(`${budget.plan} a[href*="/plans/"]:not([href$="/customize"])`).then(links => {
      const urls = [...links].map(link => link.getAttribute("href"));
      cy.wrap(urls).each(url => {
        cy.visit(url);
        cy.get(".bp-block").should("have.length", 7);
        for (const [name, floor] of [["Food", 1_200_000], ["Transportation", 300_000]]) {
          cy.contains(".bp-block", name).find(".bp-line span").should(element => {
            expect(money(element.text())).to.be.at.least(floor);
          });
        }
      });
    });
  });

  it("E2E-09 rejects generation with 2,000,000 VND and saves no proposals", () => {
    const account = scenario(9);
    generatePlans(account).should("equal", 400);
    cy.get(budget.alert).should("be.visible").and("contain.text", "P0");
    cy.visit(`/budget/${account.month}`);
    cy.get(budget.plan).should("not.exist");
  });
});

describe("Planned expense check-in", () => {
  for (const [id, amount, status] of [[10, 75_000, "Within budget"], [11, 120_000, "Over budget"]]) {
    it(`E2E-${id} saves ${amount} VND with status "${status}"`, () => {
      const account = scenario(id);
      cy.signIn(account, calendar(account.month));
      submitCheckin(account, amount);
      expectCheckin(account, status, amount);
      cy.reload();
      expectCheckin(account, status, amount);
      cy.get(expense.history).click();
      cy.location("pathname").should("equal", "/expenses/history");
      cy.contains("tbody tr", "Rent").should(row => {
        expect(row.text()).to.match(new RegExp(`${amount / 1_000}[.,]000`));
      });
    });
  }

  it("E2E-12 rejects a negative amount in Flask and saves no expense", () => {
    const account = scenario(12);
    cy.signIn(account, calendar(account.month));
    cy.intercept("POST", `/expenses/tasks/${account.rent}/checkin`).as("submitCheckin");
    submitCheckin(account, -1);
    cy.wait("@submitCheckin").its("response.statusCode").should("equal", 400);
    cy.visit(calendar(account.month));
    expectCheckin(account, "Pending");
    cy.get(expense.history).click();
    cy.contains("tbody tr", "Rent").should("not.exist");
  });
});

describe("UC22 View the financial dashboard", () => {
  it("E2E-13 shows unknown confirmed values when only drafts exist", () => {
    const account = scenario(13);
    cy.signIn(account, overview(account.month));
    cy.get(dashboard.metric("planned")).should("have.text", "Unknown");
    cy.get(dashboard.metric("remaining")).should("have.text", "Unknown");
    expectMoney(dashboard.funding, 5_000_000);
  });

  it("E2E-14 shows a persisted expense in total spending, categories and recent transactions", () => {
    const account = scenario(14);
    cy.signIn(account, calendar(account.month));
    cy.contains("summary", "Transactions & unexpected expenses").click();
    cy.get(expense.entry).within(() => {
      cy.get('[name="title"]').type("Test railway ticket");
      cy.get('[name="amount"]').type("85000");
      cy.get('[name="expense_date"]').clear().type(fixture.checkinDay);
      cy.get('[name="category"]').type("Train travel");
      cy.get('[name="priority"]').select("P2");
      cy.get('button[type="submit"]').click();
    });
    cy.visit(overview(account.month));
    expectMoney(dashboard.metric("spent"), 85_000);
    openBreakdown();
    expectCategory("Train travel", 85_000);
    cy.get(dashboard.recent).should("contain.text", "Test railway ticket");
    cy.reload();
    expectMoney(dashboard.metric("spent"), 85_000);
  });

  it("E2E-15 switches owned months without mixing totals, categories or records", () => {
    const account = scenario(15);
    cy.signIn(account, overview(account.month));
    expectMoney(dashboard.metric("spent"), 160_000);
    openBreakdown();
    expectCategory("July transport", 160_000);
    cy.get(dashboard.recent).should("contain.text", "July bus pass").and("not.contain.text", "June groceries");
    cy.get(workspace.month).select(account.june);
    cy.get(workspace.openMonth).click();
    cy.get(workspace.month).should("have.value", account.june);
    expectMoney(dashboard.metric("spent"), 300_000);
    expectCategory("June market", 300_000);
    cy.get(dashboard.categories).should("not.contain.text", "July transport");
    cy.get(dashboard.recent).should("contain.text", "June groceries").and("not.contain.text", "July bus pass");
    cy.get(`${workspace.month} option[value="${account.other}"]`).should("not.exist");
  });
});

describe("Budget confirmation and Workspace handoff", () => {
  it("E2E-16 confirms a plan with real CSRF and opens its generated schedule", () => {
    const account = scenario(16);
    const plan = `/budget/${account.month}/plans/${account.draft}`;
    cy.signIn(account, plan);
    cy.get(`form[action="${plan}/confirm"] [name="csrf_token"]`)
      .should("have.attr", "value").and("not.be.empty");
    cy.get(budget.confirm).click();
    cy.location("pathname").should("equal", "/expenses");
    cy.location("search").should("include", `budget_month_id=${account.month}`);
    cy.get(expense.schedule).should("have.attr", "data-schedule-state", "READY");
    cy.reload();
    cy.get(expense.schedule).should("have.attr", "data-schedule-state", "READY");
  });

  it("E2E-17 distinguishes provisional spending and unallocated funds from monthly spending", () => {
    const account = scenario(17);
    cy.signIn(account, overview(account.month));
    expectMoney(dashboard.metric("spent"), 160_000);
    expectMoney(dashboard.funding, 1_000_000);
    cy.get(dashboard.comparison).should("have.attr", "data-db-provisional-delta", "-140000");
    cy.get('[data-spending-quality="provisional"]').should("have.length", 2);
    cy.screenshot("dashboard-desktop-en", { capture: "viewport" });
  });

  it("E2E-18 preserves the month/day through EN/VI and restores mobile menu focus", () => {
    const account = scenario(18);
    cy.signIn(account, overview(account.month) + `&progress=day&date=${fixture.checkinDay}`);
    cy.get(workspace.language("vi")).click();
    cy.get("html").should("have.attr", "lang", "vi");
    cy.contains("h1", "Tổng quan").should("be.visible");
    cy.get(workspace.month).should("have.value", account.month);
    cy.get("#db-day").should("have.value", fixture.checkinDay);
    cy.viewport(390, 844);
    cy.get(workspace.menu).should("have.attr", "aria-expanded", "false").click();
    cy.get(workspace.menu).should("have.attr", "aria-expanded", "true");
    cy.focused().should("have.class", "ws-brand");
    cy.get(workspace.drawer).find(workspace.page("dashboard")).should("have.attr", "aria-current", "page");
    cy.get(workspace.closeMenu).click();
    cy.get(workspace.menu).should("have.attr", "aria-expanded", "false");
    cy.focused().should("match", workspace.menu);
    cy.document().should(doc => expect(doc.documentElement.scrollWidth).to.be.at.most(doc.documentElement.clientWidth));
    cy.screenshot("dashboard-mobile-vi", { capture: "viewport" });
  });
});
