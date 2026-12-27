const { authed, fixture, number, page, post, scenarios, submit, text, value } = require("./http");

const history = "/expenses/history?lang=en";
const records = html => [...html.querySelectorAll('tr[id^="record-row-"]')];
const titles = html => records(html).map(row => row.cells[1].textContent.trim());
const calendar = (user, query = "") =>
  "/expenses?lang=en&view=day&date=" + user.today + "&budget_month_id=" + user.month + query;
const summary = (user, view) => "/expenses?lang=en&view=" + view + "&budget_month_id=" + user.month;
const dashboard = user => "/dashboard?lang=en&budget_month_id=" + user.month;
const spend = (user, total) => page(dashboard(user)).then(html =>
  expect(number(text(html, '[data-db-value="spent"]'))).to.equal(total));
const scheduleState = html => html.querySelector("[data-expense-root]")?.dataset.scheduleState;
const taskAction = (task, action) => "/expenses/tasks/" + task + "/" + action;
const recordAction = (record, action) => "/expenses/records/" + record + "/" + action;
const taskRow = (html, id) => html.querySelector('[data-bs-target="#checkin' + id + '"]')?.closest(".schedule-row");
const label = (user, expected) => page(calendar(user)).then(html =>
  expect(text(taskRow(html, user.rent), ".schedule-value small")).to.contain(expected));
const checkin = (user, fields, status = 302) =>
  submit(calendar(user), taskAction(user.rent, "checkin"), {
    action: "actual", amount: "75000", expense_date: user.today, ...fields,
  }, status, "#checkin" + user.rent + " form");
const saveExpense = (user, fields, status = 302) =>
  submit(calendar(user), "/expenses/records", { title: "Extra bus ticket", category: "Transit",
    priority: "P2", amount: "25000", expense_date: user.today, ...fields,
  }, status, "#expense-entry form");
const payment = (user, task, status = 302) => submit(calendar(user), taskAction(task, "payment-status"),
  { payment_status: "PAID", view: "day", date: user.today }, status);
const entry = (record, action) => 'form[action="' + recordAction(record, action) + '"]';
const edit = (user, fields, status = 302, record = user.record) => submit(history, recordAction(record, "edit"),
  { title: "Edited rail ticket", amount: "90000", expense_date: user.today, category: "Transit",
    priority: "P2", ...fields }, status, entry(record, "edit"));
const remove = (record, status = 302) => submit(history, recordAction(record, "delete"), {}, status, entry(record, "delete"));

scenarios(13, "View expense plan", [
  ["day view links the current date to its check-ins", "spending", user => authed(user, () =>
    page(calendar(user)).then(html => {
      expect(text(html, '.schedule-heading [aria-current="page"]')).to.equal("Day");
      expect(taskRow(html, user.rent)).not.to.equal(null);
    }))],
  ["month view displays all monthly obligations", "spending", user => authed(user, () =>
    page(summary(user, "month")).then(html => {
      expect(text(html, '.schedule-heading [aria-current="page"]')).to.equal("Month");
      expect(html.body.textContent).to.contain("Monthly obligations").and.to.contain("Rent");
    }))],
  ["year view keeps the chosen annual navigation and schedule filter", "spending", user => authed(user, () =>
    page("/expenses?view=year&year=2026&tag=MONTHLY&lang=en").then(html => {
      expect(text(html, '.schedule-heading [aria-current="page"]')).to.equal("Year");
      expect(html.body.textContent).to.contain("2026");
      expect(html.querySelector('a[href*="tag=MONTHLY"]')).not.to.equal(null);
    }))],
  ["unconfirmed plans show an actionable schedule state", "draft", user => authed(user, () =>
    page(calendar(user)).then(html => expect(scheduleState(html)).to.equal("UNCONFIRMED")))],
  ["falls back to Day when an unsupported view is requested", "spending", user => authed(user, () =>
    page(summary(user, "unsupported")).then(html => expect(text(html, '.schedule-heading [aria-current="page"]')).to.equal("Day")))],
  ["normalizes a stale calendar date to the explicit owned month", "spending", user => authed(user, () =>
    page(calendar({ ...user, today: "2025-01-01" })).then(html => expect(taskRow(html, user.rent)).not.to.equal(null)))],
  ["reports a malformed date and displays a valid fallback", "spending", user => authed(user, () =>
    page("/expenses?view=year&year=wrong&lang=en").then(html => {
      expect(text(html, '.schedule-heading [aria-current="page"]')).to.equal("Day");
      expect(html.querySelector(".alert")).not.to.equal(null);
    }))],
]);

scenarios(14, "View due dates and payment status", [
  ["shows the bill due date and Unpaid in Day view", "spending", user => authed(user, () =>
    page(calendar(user)).then(html => {
      expect(taskRow(html, user.rent).textContent).to.match(/30\/07\/2026/);
      expect(text(html, "#payment-" + user.rent + " .badge")).to.equal("Unpaid");
    }))],
  ["retains the later due date in the monthly obligations", "spending", user => authed(user, () =>
    page(summary(user, "month")).then(html => expect(html.body.textContent).to.match(/31\/07\/2026/)))],
  ["marks a bill paid without altering recorded spending", "spending", user => authed(user, () => {
    payment(user, user.rent);
    page(calendar(user)).then(html => expect(text(html, "#payment-" + user.rent + " .badge")).to.equal("Paid"));
    spend(user, 200_000);
  })],
  ["returns a paid bill to unpaid", "spending", user => authed(user, () => {
    payment(user, user.rent);
    submit(calendar(user), taskAction(user.rent, "payment-status"), {}, 302, "#payment-" + user.rent);
    page(calendar(user)).then(html => expect(text(html, "#payment-" + user.rent + " .badge")).to.equal("Unpaid"));
  })],
  ["rejects a payment update for a non-bill task", "spending", user => authed(user, () =>
    page(calendar(user)).then(html => {
      const form = [...html.querySelectorAll("[data-checkin-form]")].find(node =>
        node.querySelector(".modal-header").textContent.includes("Food"));
      const other = form.getAttribute("action").split("/").at(-2);
      payment(user, other, 400);
    }))],
  ["protects a different owner's payment status", "spending", user => authed(user, () =>
    fixture("spending").then(other => payment(user, other.rent, 404)))],
]);

scenarios(15, "Check in a planned expense", [
  ["displays selecting planned, actual and no-expense choices", "spending", user => authed(user, () =>
    page(calendar(user)).then(html => {
      const options = [...html.querySelectorAll("#checkin" + user.rent + ' input[name="action"]')].map(el => el.value);
      expect(options).to.have.members(["planned", "actual", "no_expense"]);
    }))],
  ["records the frozen planned limit when that mode is selected", "spending", user => authed(user, () => {
    checkin(user, { action: "planned", amount: "1" });
    label(user, "2.000.000");
    spend(user, 2_200_000);
  })],
  ["rejects an unrecognized check-in action without creating spending", "spending", user => authed(user, () => {
    checkin(user, { action: "invalid" }, 400);
    spend(user, 200_000);
  })],
  ["records an overdue daily task using its original date", "spending", user => authed(user, () => {
    const day = "2026-07-02";
    const url = calendar({ ...user, today: day });
    page(url).then(html => {
      const task = [...html.querySelectorAll("[data-checkin-form]")].find(form => form.querySelector(".modal-header").textContent.includes("Food"));
      const action = task.getAttribute("action");
      submit(url, action, { action: "actual", expense_date: day, amount: "12000" }, 302, "#" + task.closest(".modal").id + " form");
    });
    spend(user, 212_000);
  })],
  ["rejects a future-dated purchase through check-in", "spending", user => authed(user, () => {
    checkin(user, { expense_date: "2026-07-31" }, 400).its("body").should("include", "Future spending");
    spend(user, 200_000);
  })],
]);

scenarios(16, "Record actual expense for a planned task", [
  ["saves a within-budget purchase with its category", "spending", user => authed(user, () => {
    checkin(user, { category: "Housing bill" });
    label(user, "Within budget");
    page(history).then(html => expect(records(html).some(row => row.cells[5].textContent.includes("Housing bill"))).to.equal(true));
  })],
  ["marks an over-budget purchase without capping actual spending", "spending", user => authed(user, () => {
    checkin(user, { amount: "2500000" });
    label(user, "Over budget");
    spend(user, 2_700_000);
  })],
  ["replays the same explicit idempotency key without a second record", "spending", user => authed(user, () => {
    const fields = { submission_token: "", idempotency_key: "planned-repeat", title: "Single planned receipt" };
    checkin(user, fields);
    checkin(user, fields);
    page(history).then(html => expect(titles(html).filter(name => name === fields.title)).to.have.length(1));
  })],
  ["rejects a changed purchase submitted with the same key", "spending", user => authed(user, () => {
    const fields = { submission_token: "", idempotency_key: "changed-planned" };
    checkin(user, fields);
    checkin(user, { ...fields, amount: "76000" }, 409);
    spend(user, 275_000);
  })],
  ["rejects a missing amount and leaves the ledger intact", "spending", user => authed(user, () => {
    checkin(user, { amount: "" }, 400);
    spend(user, 200_000);
  })],
  ["sums two distinct actual purchases against one task", "spending", user => authed(user, () => {
    checkin(user, { amount: "75000" });
    checkin(user, { amount: "25000" });
    spend(user, 300_000);
  })],
]);

scenarios(17, "Confirm no expense", [
  ["shows zero without recording a purchase", "spending", user => authed(user, () => {
    checkin(user, { action: "no_expense", amount: "" });
    label(user, "No expense");
    spend(user, 200_000);
    page(history).then(html => expect(titles(html)).not.to.contain("Rent"));
  })],
  ["accepts a repeat no-expense confirmation without changing totals", "spending", user => authed(user, () => {
    checkin(user, { action: "no_expense" });
    checkin(user, { action: "no_expense" });
    label(user, "No expense");
    spend(user, 200_000);
  })],
  ["preserves actual purchases when no-expense conflicts", "spending", user => authed(user, () => {
    checkin(user, {});
    checkin(user, { action: "no_expense" }, 409);
    label(user, "Within budget");
    spend(user, 275_000);
  })],
  ["allows a later actual correction to a previously declared zero", "spending", user => authed(user, () => {
    checkin(user, { action: "no_expense" });
    checkin(user, {});
    label(user, "Within budget");
    spend(user, 275_000);
  })],
  ["denies the no-expense action to a different account", "spending", user => authed(user, () =>
    fixture("spending").then(other => submit("/account", taskAction(other.rent, "checkin"), { action: "no_expense" }, 404)))],
]);

scenarios(18, "Record an unexpected expense", [
  ["persists an unexpected purchase, category, scope and note", "spending", user => authed(user, () => {
    saveExpense(user, { budget_impact_scope: "WEEKLY", note: "PA5 one-off travel" });
    page(history + "&q=one-off").then(html => expect(titles(html)).to.deep.equal(["Extra bus ticket"]));
    spend(user, 225_000);
  })],
  ["rejects an unsupported impact scope", "spending", user => authed(user, () => {
    saveExpense(user, { budget_impact_scope: "YEARLY" }, 400);
    spend(user, 200_000);
  })],
  ["rejects a purchase outside the selected tracking month", "spending", user => authed(user, () =>
    saveExpense(user, { expense_date: "2026-06-30" }, 400))],
  ["requires a title even for an otherwise valid purchase", "spending", user => authed(user, () =>
    saveExpense(user, { title: "" }, 400))],
  ["shows duplicate review and allows dismissal without extra spending", "spending", user => authed(user, () => {
    saveExpense(user, { submission_token: "duplicate-fixture" });
    saveExpense(user, { submission_token: "duplicate-fixture" }).then(res => {
      const review = res.headers.location;
      expect(review).to.include("/expenses/duplicates/");
      submit(review, review + "/dismiss", {}, 302, 'form[action$="/dismiss"]');
    });
    spend(user, 225_000);
  })],
  ["allows explicit confirmation of an additional distinct purchase", "spending", user => authed(user, () => {
    saveExpense(user, { submission_token: "duplicate-confirm" });
    saveExpense(user, { submission_token: "duplicate-confirm" }).then(res => {
      const review = res.headers.location;
      submit(review, review + "/confirm", {}, 302, 'form[action$="/confirm"]');
    });
    spend(user, 250_000);
  })],
  ["rejects an invalid category while leaving planned limits untouched", "spending", user => authed(user, () => {
    saveExpense(user, { category: "" }, 400);
    spend(user, 200_000);
  })],
]);

scenarios(19, "View expense history", [
  ["shows newest transactions first", "spending", user => authed(user, () =>
    page(history).then(html => expect(titles(html)).to.deep.equal(["July train ticket", "July grocery receipt"])))],
  ["filters transactions by case-insensitive keyword", "spending", user => authed(user, () =>
    page(history + "&q=TRAIN").then(html => expect(titles(html)).to.deep.equal(["July train ticket"])))],
  ["filters by category and shows its total", "spending", user => authed(user, () =>
    page(history).then(html => {
      const option = [...html.querySelectorAll("#category_id option")].find(opt => opt.textContent === "Train");
      page(history + "&category_id=" + option.value).then(filtered => {
        expect(titles(filtered)).to.deep.equal(["July train ticket"]);
        expect(filtered.body.textContent).to.match(/Filtered total.*160.000/);
      });
    }))],
  ["filters planned purchases separately from unexpected spending", "spending", user => authed(user, () => {
    checkin(user, {});
    page(history + "&record_type=PLANNED").then(html => expect(titles(html)).to.deep.equal(["Rent"]));
  })],
  ["returns only the queried date range when dates are in reverse order", "spending", user => authed(user, () =>
    page(history + "&start=2026-07-29&end=2026-07-01").then(html =>
      expect(titles(html)).to.deep.equal(["July grocery receipt"])))],
  ["falls back to a valid date range after an invalid date filter", "spending", user => authed(user, () =>
    page(history + "&start=invalid").then(html => {
      expect(titles(html)).to.have.length(2);
      expect(value(html, "start")).to.equal("2026-07-01");
    }))],
]);

scenarios(20, "Edit an expense record", [
  ["updates the recorded amount and reconciles Dashboard", "spending", user => authed(user, () => {
    edit(user, {});
    page(history).then(html => expect(titles(html)).to.contain("Edited rail ticket"));
    spend(user, 130_000);
  })],
  ["moves the purchase date and preserves its identity", "spending", user => authed(user, () => {
    edit(user, { expense_date: "2026-07-28" });
    page(history).then(html => {
      const row = html.querySelector("#record-row-" + user.record);
      expect(row.cells[0].textContent).to.equal("28/07/2026");
      expect(titles(html)[0]).to.equal("July grocery receipt");
    });
  })],
  ["rejects a nonpositive edited amount and preserves the previous total", "spending", user => authed(user, () => {
    edit(user, { amount: "0" }, 400);
    spend(user, 200_000);
  })],
  ["rejects a different owner's edit without changing owned spending", "spending", user => authed(user, () =>
    fixture("spending").then(other => submit("/account", recordAction(other.record, "edit"), { amount: "1" }, 404)))],
  ["persists updated priority, category, note and scope of an unexpected expense", "spending", user => authed(user, () => {
    edit(user, { priority: "P1", budget_impact_scope: "DAILY", note: "Revised receipt" });
    page(history).then(html => {
      const row = html.querySelector("#record-row-" + user.record);
      expect(row.cells[5].textContent).to.equal("Transit");
      expect(row.cells[6].textContent).to.equal("Revised receipt");
    });
  })],
  ["recalculates a planned task after editing its transaction", "spending", user => authed(user, () => {
    checkin(user, {});
    page(history).then(html => {
      const rec = records(html).find(row => row.cells[1].textContent === "Rent").id.replace("record-row-", "");
      edit(user, { title: "", amount: "2500000", category: "" }, 302, rec);
    });
    label(user, "Over budget");
  })],
]);

scenarios(21, "Delete an expense record", [
  ["removes the selected transaction and updates totals", "spending", user => authed(user, () => {
    remove(user.record);
    page(history).then(html => expect(titles(html)).to.deep.equal(["July grocery receipt"]));
    spend(user, 40_000);
  })],
  ["returns a planned task to pending when its last transaction is deleted", "spending", user => authed(user, () => {
    checkin(user, {});
    page(history).then(html => {
      const record = records(html).find(row => row.cells[1].textContent === "Rent").id.replace("record-row-", "");
      remove(record);
    });
    label(user, "Pending");
    spend(user, 200_000);
  })],
  ["does not remove an expense if the form token is missing", "spending", user => authed(user, () => {
    post(recordAction(user.record, "delete"), {}, 400);
    page(history).then(html => expect(titles(html)).to.have.length(2));
  })],
  ["refuses an expense deletion for a different owner", "spending", user => authed(user, () =>
    fixture("spending").then(other => submit("/account", recordAction(other.record, "delete"), {}, 404)))],
  ["a repeated deletion leaves the remaining purchase intact", "spending", user => authed(user, () => {
    remove(user.record);
    submit("/account", recordAction(user.record, "delete"), {}, 404);
    spend(user, 40_000);
  })],
]);
