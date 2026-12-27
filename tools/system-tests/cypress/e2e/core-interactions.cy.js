const { scenarios } = require("../scenarios/http");

const budget = user => "/budget/" + user.month;
const custom = user => budget(user) + "/plans/" + user.plans.BALANCED + "/customize";
const calendar = user => "/expenses?view=day&date=" + user.today + "&budget_month_id=" + user.month;
const motion = (type, x, y) => ({ eventConstructor: "PointerEvent", pointerType: type,
  isPrimary: true, clientX: x, clientY: y });

scenarios(5, "Browser month picker", [
  ["chooses a month by keyboard-accessible picker and clamps the tracking day", "empty", user => {
    cy.signIn(user, "/budget-periods/new");
    cy.get("#tracking_start_day").should("have.attr", "min", "30");
    cy.get("#open-picker").click();
    cy.get("#month-options button[aria-label='06/2026']").should("be.disabled");
    cy.get("#year-next").click();
    cy.get("#picker-year").should("have.text", "2027");
    cy.get("#year-prev").click();
    cy.get("#month-options button[aria-label='11/2026']").click();
    cy.get("#month").should("have.value", "11/2026");
    cy.get("#tracking_start_day").should("have.attr", "max", "30");
    cy.get("#open-picker").should("have.focus").click();
    cy.press(Cypress.Keyboard.Keys.ESC);
    cy.get("#open-picker").should("have.attr", "aria-expanded", "false");
  }],
  ["uses the correct leap-February day range and closes from its close button", "empty", user => {
    cy.signIn(user, "/budget-periods/new");
    cy.get("#month").clear().type("02/2028").blur();
    cy.get("#tracking_start_day").should("have.attr", "max", "29");
    cy.get("#open-picker").click();
    cy.get("#picker-close").click();
    cy.get("#open-picker").should("have.attr", "aria-expanded", "false").and("have.focus");
  }],
], 20);

scenarios(8, "Budget editor interactions", [
  ["shows monthly due-day and P1 minimum fields only when applicable", "setup", user => {
    cy.signIn(user, budget(user) + "#add-expense");
    cy.get("#add-expense").should("have.attr", "open");
    cy.get("#add-expense [name=priority]").select("P1");
    cy.get("#add-expense [name=minimum_amount]").should("be.enabled");
    cy.get("#add-expense [name=priority]").select("P2");
    cy.get("#add-expense [name=minimum_amount]").should("be.disabled");
    cy.get("#add-expense [name=allocation_frequency]").select("MONTHLY");
    cy.get("#add-expense [name=due_day]").should("be.enabled");
    cy.get("#add-expense [name=allocation_frequency]").select("WEEKLY");
    cy.get("#add-expense [name=due_day]").should("be.disabled");
  }],
  ["shows the documented minimum reference ranges and leaves optional values editable", "months", user => {
    cy.signIn(user, budget(user));
    cy.get("#suggested-expenses").should("contain.text", "1,200,000–1,800,000")
      .and("contain.text", "300,000–600,000");
    cy.get('[name="suggestion"][value="food"]').check();
    cy.get('[name="food_minimum_amount"]').should("be.enabled").clear().type("1300000")
      .should("have.value", "1300000");
  }],
], 20);

scenarios(15, "Browser expense controls", [
  ["opens the linked task and validates the actual amount in Vietnamese", "spending", user => {
    const path = calendar(user) + "&lang=vi#checkin" + user.rent;
    cy.signIn(user, path, "vi");
    cy.get("#checkin" + user.rent).should("be.visible").within(() => {
      cy.get('[name=amount]').should("be.disabled");
      cy.get('[name=action][value=actual]').check();
      cy.get('[name=amount]').should("be.enabled").and("have.attr", "required");
      cy.get('[name=amount]').then(input => input[0].checkValidity());
      cy.get('[name=amount]').invoke("prop", "validationMessage").should("equal", "Vui lòng điền trường này.");
      cy.get('[name=amount]').invoke("val", "45000").trigger("input", { eventConstructor: "Event" });
      cy.get('[name=amount]').invoke("prop", "validationMessage").should("equal", "");
    });
  }],
  ["opens an unexpected expense from its Dashboard link", "spending", user => {
    cy.signIn(user, "/dashboard?budget_month_id=" + user.month + "&lang=en");
    cy.get(".db-heading-actions a").click();
    cy.location("hash").should("equal", "#expense-entry");
    cy.get("#expense-entry").should("be.visible");
    cy.get("#unexpected-title").should("be.visible");
    cy.get("#unexpected-title").type("Browser rail pass");
    cy.get("#unexpected-amount").type("10000");
    cy.get("#unexpected-category").type("Rail");
    cy.get("#unexpected-date").clear().type(user.today);
    cy.get("#unexpected-priority").select("P2");
    cy.intercept("POST", "/expenses/records").as("saveLinkedExpense");
    cy.get("#expense-entry button[type=submit]").click();
    cy.wait("@saveLinkedExpense").its("response.statusCode").should("equal", 302);
    cy.visit("/expenses/history?q=Browser+rail+pass&lang=en");
    cy.contains('tr[id^="record-row-"]', "Browser rail pass").should("be.visible");
  }],
], 20);

scenarios(21, "Browser delete confirmation", [
  ["dismisses a native delete confirmation without losing the expense", "spending", user => {
    cy.signIn(user, "/expenses/history?lang=en");
    cy.contains("tr", "July train ticket").find("button").click();
    cy.on("window:confirm", () => false);
    cy.get('form[action="/expenses/records/' + user.record + '/delete"] button[type="submit"]').click();
    cy.reload();
    cy.contains('tr[id^="record-row-"]', "July train ticket").should("be.visible");
  }],
], 20);

scenarios(27, "Browser manual plan preview", [
  ["updates projected savings and blocks invalid and over-budget amounts", "draft", user => {
    cy.signIn(user, custom(user));
    const field = '[name="allocation_' + user.items.Food + '"]';
    cy.get("#bp-savings").should("contain.text", "VND");
    cy.get(field).clear().type("123");
    cy.get(field).should("have.attr", "aria-invalid", "true");
    cy.get("#bp-warning").should("include.text", "Check the highlighted");
    cy.get(field).clear().type("9000000");
    cy.get("#bp-warning").should("include.text", "Over budget");
    cy.get(field).clear().type("2000000");
    cy.get("#bp-warning").should("have.text", "");
    cy.get("#bp-savings").should("contain.text", "VND");
  }],
], 20);

scenarios(30, "Touch and keyboard chart controls", [
  ["ignores vertical movement and cancels a touch gesture before swiping", "comparison", user => {
    cy.signIn(user, "/dashboard?budget_month_id=" + user.month + "&lang=en");
    const plot = "#db-balance-plot";
    cy.get(plot).trigger("pointerdown", motion("mouse", 20, 50))
      .trigger("pointerdown", motion("touch", 20, 50))
      .trigger("pointerup", motion("touch", 25, 220));
    cy.location("search").should("not.include", "history_offset");
    cy.get(plot).trigger("pointerdown", motion("touch", 20, 50)).trigger("pointercancel")
      .trigger("pointerup", motion("touch", 180, 50));
    cy.location("search").should("not.include", "history_offset");
    cy.get(plot).trigger("pointerdown", motion("touch", 20, 50))
      .trigger("pointerup", motion("touch", 180, 50));
    cy.location("search").should("include", "history_offset=1");
    cy.get(plot + " [data-month]").first().should("have.attr", "data-month", "2026-01-01");
  }],
], 20);

scenarios(1, "Public navigation to registration", [
  ["closes the mobile menu after following a home-page anchor", "empty", () => {
    cy.viewport(390, 844);
    cy.visit("/?lang=en");
    cy.get('[aria-controls="mainNav"]').click();
    cy.get("#mainNav a[href$='#tinh-nang']").should("be.visible").click();
    cy.location("hash").should("equal", "#tinh-nang");
    cy.get('[aria-controls="mainNav"]').should("have.attr", "aria-expanded", "false");
    cy.get("#tinh-nang").should("exist");
    cy.get('[aria-controls="mainNav"]').click();
    cy.get("#mainNav a[href*='/register']").click();
    cy.location("pathname").should("equal", "/register");
  }],
], 20);

scenarios(22, "Workspace keyboard focus", [
  ["wraps keyboard focus inside the mobile navigation and returns it on close", "spending", user => {
    cy.viewport(390, 844);
    cy.signIn(user, "/dashboard?budget_month_id=" + user.month + "&lang=en");
    cy.get("[data-sidebar-toggle]").click();
    cy.focused().should("have.class", "ws-brand").trigger("keydown", { key: "Tab", shiftKey: true });
    cy.focused().should("have.attr", "href", "/account").trigger("keydown", { key: "Tab" });
    cy.focused().should("have.class", "ws-brand");
    cy.get(".ws-sidebar-overlay").click({ force: true });
    cy.get("[data-sidebar-toggle]").should("have.attr", "aria-expanded", "false").and("have.focus");
  }],
], 20);

scenarios(5, "Localized month input validation", [
  ["shows the smallest and largest valid tracking days in Vietnamese", "empty", user => {
    cy.signIn(user, "/budget-periods/new?lang=vi", "vi");
    const day = "#tracking_start_day";
    cy.get(day).invoke("val", "1").trigger("input").then(el => { expect(el[0].checkValidity()).to.equal(false); });
    cy.get(day).invoke("prop", "validationMessage").should("equal", "Giá trị nhỏ nhất là 30.");
    cy.get(day).invoke("val", "32").trigger("input").then(el => { expect(el[0].checkValidity()).to.equal(false); });
    cy.get(day).invoke("prop", "validationMessage").should("equal", "Giá trị lớn nhất là 31.");
    cy.get(day).invoke("val", "31").trigger("input").then(el => { expect(el[0].checkValidity()).to.equal(true); });
  }],
], 25);

scenarios(13, "Expense navigation restoration", [
  ["restores a saved scroll offset when reopening the day calendar", "spending", user => {
    cy.signIn(user, "/dashboard");
    cy.visit(calendar(user) + "&lang=en", {
      onBeforeLoad(win) {
        win.sessionStorage.setItem("expense-scroll:/expenses", JSON.stringify({ top: 450, at: Date.now() }));
      },
    });
    cy.window().its("scrollY").should("be.at.least", 400);
    cy.get(".schedule-heading a[href*='/expenses/history']").click();
    cy.location("pathname").should("equal", "/expenses/history");
  }],
], 20);

scenarios(30, "Chart error recovery", [
  ["retains the last valid range when the chart request fails", "comparison", user => {
    cy.signIn(user, "/dashboard?budget_month_id=" + user.month + "&lang=en");
    const control = 'input[aria-controls="db-balance-plot"]';
    cy.get(control).invoke("val").then(current => {
      cy.intercept("GET", "**/dashboard/balance-window?*", { statusCode: 503 }).as("chartFailure");
      cy.get(control).invoke("val", "0").trigger("input");
      cy.wait("@chartFailure");
      cy.get(control).should("have.value", current);
      cy.get("#db-balance-plot").should("not.have.attr", "aria-busy");
      cy.get("#db-balance-plot [data-month]").first().should("have.attr", "data-month", "2026-02-01");
    });
  }],
], 25);
