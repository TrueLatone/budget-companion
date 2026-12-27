const { authed, fixture, number, page, scenarios, submit, text, value } = require("./http");

const overview = (user, changes = "") => "/dashboard?lang=en&budget_month_id=" + user.month + changes;
const metric = (html, key) => text(html, '[data-db-value="' + key + '"]');
const spending = html => number(metric(html, "spent"));
const calendar = user => "/expenses?lang=en&budget_month_id=" + user.month + "&view=day&date=" + user.today;
const quality = html => html.querySelector(".db-metric-comparison").dataset.spendingQuality;
const comparison = html => html.querySelector("[data-db-provisional-delta]");
const reminders = html => [...html.querySelectorAll(".db-reminder-link")];
const pay = (user, id) => submit(calendar(user), "/expenses/tasks/" + id + "/payment-status",
  { payment_status: "PAID", date: user.today, view: "day" }, 302);
const point = (html, month) => html.querySelector('[data-month="' + month + '-01"]');

scenarios(22, "View the monthly financial overview", [
  ["reconciles recorded spending with category and recent expense details", "spending", user => authed(user, () =>
    page(overview(user, "&chart=breakdown")).then(html => {
      expect(spending(html)).to.equal(200_000);
      const amounts = [...html.querySelectorAll(".db-category-amount")].map(node => number(node.textContent));
      expect(amounts).to.have.members([160_000, 40_000]);
      expect(text(html, "#db-recent-list")).to.contain("July train ticket").and.to.contain("July grocery receipt");
    }))],
  ["withholds planned balance and exposes positive funding for an unconfirmed month", "draft", user => authed(user, () =>
    page(overview(user)).then(html => {
      expect(metric(html, "planned")).to.equal("Unknown");
      expect(metric(html, "remaining")).to.equal("Unknown");
      expect(number(text(html, "#db-funding-heading"))).to.equal(7_000_000);
    }))],
  ["shows an explicit shortfall state for legacy confirmed funding", "shortfall", user => authed(user, () =>
    page(overview(user)).then(html => {
      expect(html.querySelector("[data-db-funding-notice]").dataset.dbFundingNotice).to.equal("shortfall");
      expect(html.querySelector(".db-funding-link")).to.equal(null);
    }))],
  ["switches between daily and monthly progress without changing recorded spending", "spending", user => {
    cy.signIn(user, overview(user));
    cy.get('[data-db-value="spent"]').should("contain.text", "200,000");
    cy.contains("#db-progress nav a", "Day").click();
    cy.get("#db-day").should("have.value", user.today);
    cy.contains("#db-progress nav a", "Month").click();
    cy.get("#db-day").should("not.exist");
    cy.get('[data-db-value="spent"]').should("contain.text", "200,000");
  }],
  ["opens an item in the category drill-down and shows the original title", "spending", user => {
    cy.signIn(user, overview(user, "&chart=breakdown"));
    cy.get(".db-category-details > summary").click();
    cy.contains(".db-category-row summary", "Train").click();
    cy.contains(".db-category-records", "July train ticket").should("be.visible");
  }],
  ["keeps selected period and active Workspace page across EN/VI on mobile", "spending", user => {
    cy.viewport(320, 720);
    cy.signIn(user, overview(user, "&progress=day&date=" + user.today));
    cy.get('[hreflang="vi"].ws-language-option').click();
    cy.get("html").should("have.attr", "lang", "vi");
    cy.get("#workspace-month").should("have.value", user.month);
    cy.get("#db-day").should("have.value", user.today);
    cy.get("[data-sidebar-toggle]").click();
    cy.get('#workspace-sidebar [data-workspace-page="dashboard"]').should("have.attr", "aria-current", "page");
    cy.get("body").type("{esc}");
    cy.get("[data-sidebar-toggle]").should("have.attr", "aria-expanded", "false").and("have.focus");
    cy.document().then(doc => expect(doc.documentElement.scrollWidth).to.be.at.most(doc.documentElement.clientWidth));
  }],
  ["switches the same month from Dashboard to Budget and Expenses", "spending", user => {
    cy.signIn(user, overview(user));
    cy.get('[data-workspace-page="budgets"]').click();
    cy.location("pathname").should("contain", "/budget");
    cy.get('[data-workspace-page="expenses"]').click();
    cy.location("pathname").should("equal", "/expenses");
    cy.get("#workspace-month").should("have.value", user.month);
  }],
]);

scenarios(30, "Compare month-over-month spending", [
  ["shows a provisional delta for a pending bill in the cutoff", "comparison", user => authed(user, () =>
    page(overview(user)).then(html => {
      expect(quality(html)).to.equal("provisional");
      expect(comparison(html).dataset.dbProvisionalDelta).to.equal("-100000");
      expect(spending(html)).to.equal(200_000);
    }))],
  ["updates to a complete same-day comparison after confirming zero for the remaining bill", "comparison", user => authed(user, () => {
    submit(calendar(user), "/expenses/tasks/" + user.rent + "/checkin", { action: "no_expense" }, 302, "#checkin" + user.rent + " form");
    page(overview(user)).then(html => {
      expect(quality(html)).to.equal("complete");
      expect(comparison(html).dataset.dbDelta).to.equal("-100000");
      expect(spending(html)).to.equal(200_000);
      expect(point(html.querySelector("#db-balance-plot"), "2026-07").dataset.totalStatus).to.equal("open");
    });
  })],
  ["withholds the delta when the previous calendar month is absent", "spending", user => authed(user, () =>
    page(overview(user)).then(html => expect(quality(html)).to.equal("unavailable")))],
  ["tags February as short while retaining its full-month total", "comparison", user => authed(user, () =>
    page("/dashboard/balance-window?budget_month_id=" + user.month + "&offset=1&lang=en").then(html => {
      const february = point(html, "2026-02");
      expect(february.dataset.monthStatus).to.equal("short_month");
      expect(february.dataset.samePeriod).to.equal("");
      expect(february.dataset.total).to.equal("220000");
    }))],
  ["scrolls the six-month comparison without changing the selected-month metric", "comparison", user => {
    cy.signIn(user, overview(user));
    cy.get("#db-balance-plot [data-month]").should("have.length", 6);
    cy.get("#db-balance-plot [data-month]").first().should("have.attr", "data-month", "2026-02-01");
    cy.get('input[aria-controls="db-balance-plot"]').invoke("val", "0").trigger("input").trigger("change");
    cy.get("#db-balance-plot [data-month]").first().should("have.attr", "data-month", "2026-01-01");
    cy.get('[data-db-value="spent"]').should("contain.text", "200,000");
  }],
  ["opens a chart detail and dismisses it with Escape", "comparison", user => {
    cy.signIn(user, overview(user));
    cy.get('#db-balance-plot [data-month="2026-07-01"] button').click().focus();
    cy.get('#db-balance-plot [data-month="2026-07-01"] button').should("have.attr", "aria-expanded", "true")
      .type("{esc}").should("have.attr", "aria-expanded", "false");
  }],
]);

scenarios(31, "View in-app payment reminders", [
  ["shows unpaid bills due today or later within the selected July period", "reminders", user => authed(user, () =>
    page(overview(user)).then(html => {
      expect(reminders(html).map(link => link.textContent.trim())).to.deep.equal(["Rent", "Electricity"]);
      expect(reminders(html)[0].hash).to.equal("#payment-" + user.rent);
      expect(reminders(html)[1].href).to.contain("date=2026-07-31");
    }))],
  ["shows no upcoming bills in an owned month without scheduled obligations", "reminders", user => authed(user, () =>
    page(overview({ ...user, month: user.future })).then(html => {
      expect(reminders(html)).to.have.length(0);
      expect(text(html, "#db-payment-reminders")).to.contain("No unpaid payments are due");
    }))],
  ["removes a paid bill while retaining other upcoming obligations", "reminders", user => authed(user, () => {
    pay(user, user.rent);
    page(overview(user)).then(html => expect(reminders(html).map(link => link.textContent.trim())).to.deep.equal(["Electricity"]));
  })],
  ["honors the saved opt-out for Dashboard reminders", "reminders", user => authed(user, () => {
    submit("/account?lang=en", "/account/notification-preferences?lang=en", {}, 303,
      'form[action*="/notification-preferences"]');
    page(overview(user)).then(html => expect(html.querySelector("#db-payment-reminders")).to.equal(null));
  })],
  ["localizes the unpaid status and keeps the due link in Vietnamese", "reminders", user => authed(user, () =>
    page("/dashboard?lang=vi&budget_month_id=" + user.month).then(html => {
      expect(text(html, ".db-reminder-status")).to.equal("Chưa thanh toán");
      expect(reminders(html)[0].href).to.contain("lang=vi");
    }))],
  ["does not show reminders for another account's selected period", "reminders", user => authed(user, () =>
    fixture("reminders").then(other => page(overview(other), 404)))],
]);
