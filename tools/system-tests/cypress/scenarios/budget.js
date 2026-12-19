const { authed, fixture, number, page, post, request, scenarios, submit, text, value } = require("./http");

const setup = user => "/budget/" + user.month;
const plan = (user, style = "BALANCED") => setup(user) + "/plans/" + user.plans[style];
const budgetForm = "#suggested-expenses";
const expense = {
  expense_name: "PA5 tuition", category_name: "Learning", priority: "P1",
  estimated_amount: "450000", minimum_amount: "200000", allocation_frequency: "MONTHLY",
};
const createItem = (user, changes, status = 302) =>
  submit(setup(user), setup(user) + "/expenses/new", { ...expense, ...changes }, status, budgetForm);
const rows = html => [...html.querySelectorAll("#saved-expenses tbody tr")];
const styles = html => [...html.querySelectorAll("#compare article h3")].map(x => x.textContent.trim());
const generate = (user, fields, status) => submit(setup(user), setup(user) + "/plans/generate", fields, status, budgetForm);
const confirm = (user, style, status) => {
  const url = plan(user, style);
  return submit(url, url + "/confirm", {}, status);
};
const calendar = (user, view = "month") => "/expenses?budget_month_id=" + user.month + "&view=" + view + "&date=" + user.today;
const schedule = user => setup(user) + "/schedule";
const ready = (url, state = "READY") => page(url).then(html =>
  expect(html.querySelector("[data-expense-root]")?.dataset.scheduleState).to.equal(state));
const budgetScheduleMode = (user, view, date) => schedule(user) + "?view=" + view + "&date=" + date + "&lang=en";
const makePlans = { suggestion: ["rent", "electricity", "water", "food"], rent_estimated_amount: "2000000",
  electricity_estimated_amount: "200000", water_estimated_amount: "100000", food_minimum_amount: "1200000" };

scenarios(8, "Set up a monthly budget", [
  ["adds a custom P1 item with its category and minimum", "setup", user => authed(user, () => {
    createItem(user, {});
    page(setup(user)).then(html => {
      const row = rows(html).find(row => row.textContent.includes("PA5 tuition"));
      expect(row.textContent).to.match(/Learning[\s\S]*P1[\s\S]*450,000[\s\S]*200,000/);
    });
  })],
  ["rejects a duplicate planned expense name", "setup", user => authed(user, () =>
    createItem(user, { expense_name: "Rent" }, 400).then(res => expect(res.body).to.match(/duplicate|already|unique/i)))],
  ["rejects a negative minimum for a custom P1 expense", "setup", user => authed(user, () =>
    createItem(user, { minimum_amount: "-1000" }, 400).then(res => expect(res.body).to.match(/minimum/i)))],
  ["edits a saved expense without creating another item", "setup", user => authed(user, () => {
    const url = setup(user) + "/expenses/" + user.items.Entertainment + "/edit";
    page(url).then(html => {
      submit(url, url, {
        ...expense, expense_name: "Cinema budget", category_name: "",
        category_id: value(html, "category_id"), priority: "P2", minimum_amount: "",
      }, 302);
    });
    page(setup(user)).then(html => {
      expect(rows(html)).to.have.length(7);
      expect(text(html, "#saved-expenses")).to.include("Cinema budget");
    });
  })],
  ["deletes an editable item and invalidates its drafts", "draft", user => authed(user, () => {
    const action = setup(user) + "/expenses/" + user.items.Entertainment + "/delete";
    submit(setup(user), action, {}, 302, 'form[action$="/delete"]');
    page(setup(user)).then(html => {
      expect(rows(html)).to.have.length(6);
      expect(styles(html)).to.have.length(0);
    });
  })],
  ["applies suggested expenses through the saved-setup route", "months", user => authed(user, () => {
    submit(setup(user), setup(user) + "/expenses/suggested", { suggestion: "rent", rent_estimated_amount: "2000000" }, 302, budgetForm);
    page(setup(user)).then(html => expect(text(html, "#saved-expenses")).to.contain("2,000,000"));
  })],
  ["protects the editor after the month is confirmed", "spending", user => authed(user, () => {
    page(setup(user)).then(html => expect(html.querySelector(budgetForm)).to.equal(null));
    const url = setup(user) + "/expenses/new";
    submit(url, url, expense, 409);
  })],
]);

scenarios(9, "Generate budget plans", [
  ["generates three strategies for a valid saved setup", "setup", user => authed(user, () => {
    generate(user, {}, 302);
    page(setup(user)).then(html => expect(styles(html)).to.have.members(["Saving", "Balanced", "Lifestyle"]));
  })],
  ["keeps all plan allocations plus savings equal to original funds", "setup", user => authed(user, () => {
    generate(user, {}, 302);
    page(setup(user)).then(html => {
      const cards = [...html.querySelectorAll("#compare article")];
      expect(cards).to.have.length(3);
      for (const card of cards) {
        const money = [...card.querySelectorAll("p strong, .bp-line span:last-child")].map(node => number(node.textContent));
        expect(money).to.have.length(4);
        expect(money.reduce((a, b) => a + b)).to.equal(7_000_000);
      }
    });
  })],
  ["rejects candidates with mandatory costs beyond the opening balance", "months", user => authed(user, () => {
    const edit = "/budget-periods/" + user.month + "/edit";
    submit(edit, edit, { available_vnd: "2000000" }, 302);
    generate(user, makePlans, 400).its("body").should("include", "shortfall");
    page(setup(user)).then(html => expect(styles(html)).to.have.length(0));
  })],
  ["requires the mandatory P0 expenses", "months", user => authed(user, () =>
    generate(user, { suggestion: "rent", rent_estimated_amount: "2000000" }, 400)
      .its("body").should("include", "Required P0"))],
  ["rejects regeneration of a confirmed plan", "spending", user => authed(user, () => {
    const account = "/account";
    submit(account, setup(user) + "/plans/generate", {}, 409);
    ready(calendar(user));
  })],
  ["handles custom entries together with plan generation", "months", user => authed(user, () => {
    generate(user, { ...makePlans, ...expense }, 302);
    page(setup(user)).then(html => {
      expect(styles(html)).to.have.length(3);
      expect(text(html, "#saved-expenses")).to.contain("PA5 tuition");
    });
  })],
]);

scenarios(10, "Select and confirm a budget plan", [
  ["confirms the balanced plan and opens its schedule", "draft", user => authed(user, () => {
    confirm(user, "BALANCED", 302).its("headers.location").should("include", user.month);
    ready(calendar(user));
  })],
  ["can select the Saving candidate and locks the remaining candidates", "draft", user => authed(user, () => {
    confirm(user, "SAVING", 302);
    page(plan(user, "SAVING")).then(html => expect(html.querySelector('a[href$="/schedule"]')).not.to.equal(null));
    page(plan(user, "LIFESTYLE")).then(html => expect(html.querySelector('form[action$="/confirm"]')).to.equal(null));
  })],
  ["prevents confirming a different candidate after the first confirmation", "draft", user => authed(user, () => {
    confirm(user, "LIFESTYLE", 302);
    submit("/account", plan(user, "BALANCED") + "/confirm", {}, 409);
  })],
  ["refuses confirmation without a valid CSRF token", "draft", user => authed(user, () => {
    post(plan(user) + "/confirm", {}, 400);
    ready(calendar(user), "UNCONFIRMED");
  })],
  ["prevents one account from confirming another owner's draft", "draft", user => authed(user, () =>
    fixture("draft").then(other => submit("/account", plan(other) + "/confirm", {}, 404)))],
]);

scenarios(11, "Generate the spending schedule", [
  ["creates dated tasks automatically when a draft is confirmed", "draft", user => authed(user, () => {
    confirm(user, "BALANCED", 302);
    page(calendar(user, "day")).then(html => {
      expect(html.querySelector("[data-expense-root]").dataset.scheduleState).to.equal("READY");
      expect(html.querySelector("[data-checkin-form]")).not.to.equal(null);
    });
  })],
  ["re-verifies the schedule without replacing assigned task IDs", "spending", user => authed(user, () => {
    const path = "/expenses/months/" + user.month + "/schedule";
    submit("/account", path, {}, 302);
    page(calendar(user, "day")).then(html => expect(html.querySelector("#checkin" + user.rent)).not.to.equal(null));
  })],
  ["refuses generation for an unconfirmed month", "draft", user => authed(user, () => {
    submit("/account", "/expenses/months/" + user.month + "/schedule", {}, 400);
    ready(calendar(user), "UNCONFIRMED");
  })],
  ["refuses generation for a different owner's month", "spending", user => authed(user, () =>
    fixture("spending").then(other => submit("/account", "/expenses/months/" + other.month + "/schedule", {}, 404)))],
  ["refuses generation without a valid form token", "draft", user => authed(user, () => {
    post("/expenses/months/" + user.month + "/schedule", {}, 400);
    ready(calendar(user), "UNCONFIRMED");
  })],
]);

scenarios(12, "View the original planned schedule", [
  ["shows the original daily allocation and meal split", "spending", user => authed(user, () =>
    page(budgetScheduleMode(user, "day", user.today)).then(html => {
      expect(text(html, 'nav[aria-label="Original spending schedule"] [aria-current="page"]')).to.equal("Day");
      expect(html.body.textContent).to.contain("Meal breakdown");
    }))],
  ["clips a week to the selected month's last day", "spending", user => authed(user, () =>
    page(budgetScheduleMode(user, "week", "2026-07-31")).then(html => {
      expect(text(html, 'nav[aria-label="Original spending schedule"] [aria-current="page"]')).to.equal("Week");
      expect(text(html, "h2.ws-card-title")).to.match(/27\/07\/2026.*31\/07\/2026/);
    }))],
  ["lists all originally confirmed allocations in the month view", "spending", user => authed(user, () =>
    page(budgetScheduleMode(user, "month", user.today)).then(html => {
      expect(text(html, 'nav[aria-label="Original spending schedule"] [aria-current="page"]')).to.equal("Month");
      expect(html.querySelectorAll(".bp-block")).to.have.length(7);
    }))],
  ["redirects an unconfirmed plan back to setup", "draft", user => authed(user, () =>
    request(schedule(user)).its("headers.location").should("equal", setup(user)))],
  ["falls back to the selected month for an invalid schedule date", "spending", user => authed(user, () =>
    page(budgetScheduleMode(user, "invalid", "impossible")).then(html => {
      expect(text(html, 'nav[aria-label="Original spending schedule"] [aria-current="page"]')).to.equal("Day");
      expect(value(html, "date")).to.equal(user.today);
    }))],
  ["does not expose a different owner's original schedule", "spending", user => authed(user, () =>
    fixture("spending").then(other => page(schedule(other), 404)))],
]);

function manual(user, changes, status) {
  const path = plan(user) + "/customize";
  return page(path).then(html => {
    const fields = Object.fromEntries([...html.querySelectorAll('input[name^="allocation_"]')].map(el => [el.name, el.value]));
    return submit(path, path, { ...fields, ...changes(fields) }, status, 'form:has([name="plan_snapshot"])');
  });
}

scenarios(27, "Customize a budget plan", [
  ["saves a separate manual candidate and preserves generated options", "draft", user => authed(user, () => {
    manual(user, () => ({}), 302).then(res => page(res.headers.location).then(html =>
      expect(text(html, "h1")).to.contain("Custom")));
    page(setup(user)).then(html => expect(styles(html)).to.have.members(["Saving", "Balanced", "Lifestyle", "Custom"]));
  })],
  ["rejects a P1 custom value below its minimum", "draft", user => authed(user, () =>
    manual(user, () => ({ ["allocation_" + user.items.Food]: "1000" }), 400)
      .its("body").should("match", /minimum|below/i))],
  ["rejects custom allocations over available funds", "draft", user => authed(user, () =>
    manual(user, () => ({ ["allocation_" + user.items.Food]: "9000000" }), 400)
      .its("body").should("match", /budget|funds/i))],
  ["rejects attempts to change the fixed P0 allocation", "draft", user => authed(user, () =>
    manual(user, () => ({ ["allocation_" + user.items.Rent]: "1000" }), 400)
      .its("body").should("include", "exactly one amount"))],
  ["rejects a stale manual form revision", "draft", user => authed(user, () =>
    manual(user, () => ({ plan_snapshot: "stale-snapshot" }), 409))],
  ["confirms a custom candidate from its current review snapshot", "draft", user => authed(user, () => {
    manual(user, () => ({}), 302).then(res => {
      const url = res.headers.location;
      submit(url, url + "/confirm", {}, 302);
    });
    ready(calendar(user));
  })],
]);

const reuse = (user, mode, status, source = user.month) => {
  const dest = "/budget/" + user.future;
  return submit(dest, dest + "/reuse", { mode, source_month: source }, status, budgetForm);
};

scenarios(28, "Reuse prior-month budget settings", [
  ["copies all editable expense settings into an empty next month", "spending", user => authed(user, () => {
    reuse(user, "all", 302);
    page("/budget/" + user.future).then(html => {
      expect(rows(html)).to.have.length(7);
      expect(styles(html)).to.have.length(0);
      expect(html.body.textContent).to.include("6,000,000");
    });
  })],
  ["copies only the two recurring entries when requested", "spending", user => authed(user, () => {
    reuse(user, "recurring", 302);
    page("/budget/" + user.future).then(html => {
      expect(rows(html)).to.have.length(2);
      expect(text(html, "#saved-expenses")).to.contain("Rent").and.to.contain("Food");
    });
  })],
  ["prevents reuse of a previous month with no confirmed plan", "draft", user => authed(user, () =>
    reuse(user, "all", 409))],
  ["refuses to overwrite a destination already populated by reuse", "spending", user => authed(user, () => {
    reuse(user, "all", 302);
    reuse(user, "all", 409);
    page("/budget/" + user.future).then(html => expect(rows(html)).to.have.length(7));
  })],
  ["rejects a nonmatching source month", "spending", user => authed(user, () =>
    reuse(user, "all", 409, user.future))],
  ["rejects unsupported reuse modes", "spending", user => authed(user, () =>
    reuse(user, "invalid", 400))],
]);

scenarios(29, "Allocate a monthly savings target", [
  ["preserves the distinct default plans when the goal is left blank", "setup", user => authed(user, () => {
    generate(user, { savings_target: "" }, 302);
    page(setup(user)).then(html => {
      const savings = [...html.querySelectorAll("#compare article p strong")].map(x => number(x.textContent));
      expect(new Set(savings).size).to.equal(3);
    });
  })],
  ["keeps every generated candidate at or above a feasible savings goal", "setup", user => authed(user, () => {
    generate(user, { savings_target: "1800000" }, 302);
    page(setup(user)).then(html => {
      const values = [...html.querySelectorAll("#compare article p strong")].map(x => number(x.textContent));
      expect(values).to.have.length(3);
      values.forEach(amount => expect(amount).to.be.at.least(1_800_000));
    });
  })],
  ["rejects an infeasible goal with the maximum amount", "setup", user => authed(user, () => {
    generate(user, { savings_target: "6000000" }, 400).its("body").should("include", "Maximum savings");
    page(setup(user)).then(html => expect(styles(html)).to.have.length(0));
  })],
  ["rejects a goal outside the planning unit", "setup", user => authed(user, () =>
    generate(user, { savings_target: "123" }, 400).its("body").should("match", /1,000|1000|planning unit/i))],
  ["clears a previously saved goal when generating without one", "setup", user => authed(user, () => {
    generate(user, { savings_target: "1800000" }, 302);
    generate(user, { savings_target: "" }, 302);
    page(setup(user)).then(html => expect(value(html, "savings_target")).to.equal(""));
  })],
  ["protects the savings target during manual customization", "draft", user => authed(user, () => {
    generate(user, { savings_target: "2000000" }, 302);
    page(setup(user)).then(html => {
      const link = html.querySelector('a[href$="/customize"]').getAttribute("href");
      user.plans.BALANCED = link.split("/").at(-2);
      manual(user, () => ({ ["allocation_" + user.items.Food]: "3500000" }), 400)
        .its("body").should("match", /savings|available funds/i);
    });
  })],
]);
