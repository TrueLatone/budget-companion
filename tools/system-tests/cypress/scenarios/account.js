const { authed, fixture, login, page, post, request, scenarios, statusBody, submit, text, value } = require("./http");

const loginPath = "/login?lang=en";
const registerPath = "/register?lang=en";
const account = "/account?lang=en";
const newPeriod = "/budget-periods/new?lang=en";
const periodList = "/budget-periods?lang=en";
const logout = "/logout?lang=en";
const notifications = "/account/notification-preferences?lang=en";
const notificationForm = 'form[action*="/notification-preferences"]';
const profileForm = 'form:has([name="preferred_plan_type"])';
const signUp = (user, changes = {}, status = 302) => {
  const email = "new-" + user.email;
  return submit(registerPath, registerPath, { email, password: user.password, confirm_password: user.password, ...changes }, status);
};
const choose = month => "/budget-periods/" + month + "/select";
const check = (html, name) => html.querySelector('input[name="' + name + '"]').checked;

scenarios(1, "Register an account", [
  ["creates an account usable at login", "empty", user => {
    signUp(user).its("headers.location").should("include", "/login");
    login({ ...user, email: "new-" + user.email });
  }],
  ["normalizes case and whitespace in a new email", "empty", user => {
    signUp(user, { email: "  NEW-" + user.email.toUpperCase() + "  " });
    login({ ...user, email: "new-" + user.email });
    page(account).then(html => expect(value(html, "email")).to.equal("new-" + user.email));
  }],
  ["rejects a duplicate normalized address", "empty", user =>
    signUp(user, { email: user.email.toUpperCase() }, 200).then(res =>
      expect(text(statusBody(res), "form [role=alert]")).to.match(/already|exists|registered/i))],
  ["rejects a short password", "empty", user =>
    signUp(user, { password: "short", confirm_password: "short" }, 200).then(res =>
      expect(text(statusBody(res), "form [role=alert]")).to.contain("8"))],
  ["rejects a mismatched password confirmation", "empty", user =>
    signUp(user, { confirm_password: "Different-password" }, 200).then(res =>
      expect(statusBody(res).querySelector("#confirm_password.is-invalid")).not.to.equal(null))],
]);

scenarios(2, "Log in", [
  ["redirects a valid session to a selected protected page", "empty", user => {
    login(user, "/account");
    page(account).then(html => expect(value(html, "email")).to.equal(user.email));
  }],
  ["rejects a wrong password and preserves guest access", "empty", user => {
    submit(loginPath, loginPath, { email: user.email, password: "wrong" }, 200)
      .its("body").should("include", "Invalid email or password.");
    request("/dashboard").its("headers.location").should("include", "/login");
  }],
  ["rejects empty login fields", "empty", () =>
    submit(loginPath, loginPath, {}, 200).then(res =>
      expect(statusBody(res).querySelectorAll("form [role=alert]")).to.have.length(2))],
  ["remember-me sends a persistent session cookie", "empty", user =>
    submit(loginPath, loginPath, { email: user.email, password: user.password, remember: "y" }, 302)
      .then(res => expect(String(res.headers["set-cookie"])).to.match(/expires=/i))],
  ["ordinary login sends a browser-session cookie", "empty", user =>
    submit(loginPath, loginPath, { email: user.email, password: user.password }, 302)
      .then(res => expect(String(res.headers["set-cookie"])).not.to.match(/expires=/i))],
]);

scenarios(3, "Log out", [
  ["requires a POST to sign out", "empty", user => authed(user, () => page("/logout", 405))],
  ["clears the authenticated session after sign-out", "empty", user => authed(user, () => {
    submit(account, logout, {}, 302, 'form[action*="/logout"]');
    request("/dashboard").its("headers.location").should("include", "/login");
  })],
  ["rejects sign-out without the form token and keeps the session", "empty", user => authed(user, () => {
    post(logout, {}, 400);
    page(account).then(html => expect(value(html, "email")).to.equal(user.email));
  })],
  ["redirects a repeat sign-out from an expired session", "empty", user => authed(user, () => {
    submit(account, logout, {}, 302, 'form[action*="/logout"]').then(() =>
      post(logout, {}, 302).its("headers.location").should("include", "/login"));
  })],
  ["a fresh sign-in after sign-out starts a usable session", "empty", user => authed(user, () => {
    submit(account, logout, {}, 302, 'form[action*="/logout"]');
    login(user, "/account");
    page(account).then(html => expect(value(html, "email")).to.equal(user.email));
  })],
]);

const saveProfile = (user, fields, status) =>
  submit(account, account, { email: user.email, preferred_plan_type: "BALANCED", ...fields }, status, profileForm);
scenarios(4, "Profile and plan preferences", [
  ["saves an alternative budget preference without changing email", "empty", user => authed(user, () => {
    saveProfile(user, { preferred_plan_type: "SAVING" }, 303);
    page(account).then(html => expect(value(html, "preferred_plan_type")).to.equal("SAVING"));
  })],
  ["clears a saved preferred strategy", "empty", user => authed(user, () => {
    saveProfile(user, {}, 303);
    saveProfile(user, { preferred_plan_type: "NONE" }, 303);
    page(account).then(html => expect(value(html, "preferred_plan_type")).to.equal("NONE"));
  })],
  ["changes the registered email with the current password", "empty", user => authed(user, () => {
    const email = "updated-" + user.email;
    saveProfile(user, { email, current_password: user.password }, 303);
    page(account).then(html => expect(value(html, "email")).to.equal(email));
  })],
  ["rejects an email change supplied with an incorrect current password", "empty", user => authed(user, () => {
    saveProfile(user, { email: "updated-" + user.email, current_password: "incorrect" }, 200)
      .then(res => expect(text(statusBody(res), '#current_password-errors')).to.be.a("string").and.not.be.empty);
    page(account).then(html => expect(value(html, "email")).to.equal(user.email));
  })],
  ["rejects a second registered user's address", "empty", user => authed(user, () =>
    fixture("empty").then(other => {
      saveProfile(user, { email: other.email, current_password: user.password }, 200)
        .then(res => expect(statusBody(res).querySelector("#email-errors")).not.to.equal(null));
      page(account).then(html => expect(value(html, "email")).to.equal(user.email));
    }))],
  ["rejects an unsupported preferred strategy", "empty", user => authed(user, () => {
    saveProfile(user, { preferred_plan_type: "UNRECOGNIZED" }, 200)
      .then(res => expect(statusBody(res).querySelector("#preferred_plan_type-errors")).not.to.equal(null));
  })],
]);

const create = (data, status) => submit(newPeriod, newPeriod,
  { month: "11/2026", tracking_start_day: "5", available_vnd: "7000000", ...data }, status);
scenarios(5, "Create a monthly budget period", [
  ["creates a future month and persists date and funds", "empty", user => authed(user, () => {
    create({}, 302);
    page(periodList).then(html => expect(text(html, "tbody tr")).to.match(/2026-11-05[\s\S]*7,000,000/));
  })],
  ["accepts explicitly zero starting funds", "empty", user => authed(user, () => {
    create({ available_vnd: "0" }, 302);
    page(periodList).then(html => expect(text(html, "tbody tr td:nth-child(3)")).to.equal("0 VND"));
  })],
  ["rejects a duplicate month for the same owner", "empty", user => authed(user, () => {
    create({}, 302);
    create({ available_vnd: "5000000" }, 200).its("body").should("include", "already have a budget period");
    page(periodList).then(html => expect(html.querySelectorAll("tbody tr")).to.have.length(1));
  })],
  ["rejects a past tracking start", "empty", user => authed(user, () =>
    create({ month: "06/2026" }, 200).its("body").should("include", "Select today or a later tracking day."))],
  ["rejects a negative starting balance", "empty", user => authed(user, () =>
    create({ available_vnd: "-1" }, 200).then(res =>
      expect(statusBody(res).querySelector("#available_vnd.is-invalid")).not.to.equal(null)))],
  ["rejects an invalid calendar month", "empty", user => authed(user, () =>
    create({ month: "13/2026" }, 200).then(res =>
      expect(statusBody(res).querySelector("#month").parentElement.parentElement.querySelector("[role=alert]")).not.to.equal(null)))],
]);

scenarios(6, "View and switch budget period", [
  ["selects the requested owned month", "months", user => authed(user, () =>
    page("/dashboard?budget_month_id=" + user.month).then(html => expect(value(html, "budget_month_id")).to.equal(user.month)))],
  ["persists the explicit month selection", "months", user => authed(user, () => {
    submit(periodList, choose(user.month), {}, 302, 'form[action$="/select"]');
    page("/dashboard").then(html => expect(value(html, "budget_month_id")).to.equal(user.month));
  })],
  ["empty workspace links to month creation", "empty", user => authed(user, () =>
    page("/dashboard").then(html => expect(html.querySelector('.db-dashboard a[href*="/budget-periods/new"]')).not.to.equal(null)))],
  ["excludes another owner's month from the selection", "months", user => authed(user, () =>
    fixture("months").then(other => page("/dashboard?budget_month_id=" + other.month, 404)))],
  ["updates funds for an editable month and sees them in the list", "months", user => authed(user, () => {
    const edit = "/budget-periods/" + user.future + "/edit";
    submit(edit, edit, { available_vnd: "8000000" }, 302);
    page(periodList).then(html => expect(html.querySelector("tbody").textContent).to.contain("8,000,000"));
  })],
  ["deletes an owned unused month only after supplying its confirmation value", "months", user => authed(user, () => {
    const path = "/budget-periods/" + user.future + "/delete";
    submit(periodList, path, { confirm_month: "cancel" }, 400);
    submit(periodList, path, { confirm_month: user.future }, 302);
    page(periodList).then(html => expect(html.querySelector("tbody").textContent).not.to.contain("08/2026"));
  })],
  ["prevents editing the opening funds of a saved plan", "draft", user => authed(user, () =>
    page("/budget-periods/" + user.month + "/edit", 409))],
]);

const saveNotifications = (changes, status = 303, source = account) => submit(source, notifications, changes, status, notificationForm);
scenarios(7, "Manage notification preferences", [
  ["defaults in-app alerts on and email off", "empty", user => authed(user, () =>
    page(account).then(html => {
      expect(check(html, "budget_alerts_enabled")).to.equal(true);
      expect(check(html, "payment_reminders_enabled")).to.equal(true);
      expect(check(html, "email_reminders_enabled")).to.equal(false);
    }))],
  ["saves email opt-in independently of dashboard reminders", "empty", user => authed(user, () => {
    saveNotifications({ email_reminders_enabled: "y" });
    page(account).then(html => {
      expect(check(html, "email_reminders_enabled")).to.equal(true);
      expect(check(html, "payment_reminders_enabled")).to.equal(false);
    });
  })],
  ["revokes email consent and retains the other selected alerts", "empty", user => authed(user, () => {
    saveNotifications({ email_reminders_enabled: "y" });
    saveNotifications({ budget_alerts_enabled: "y", payment_reminders_enabled: "y" });
    page(account).then(html => {
      expect(check(html, "email_reminders_enabled")).to.equal(false);
      expect(check(html, "budget_alerts_enabled")).to.equal(true);
    });
  })],
  ["rejects an invalid checkbox value and retains the last preference", "empty", user => authed(user, () => {
    saveNotifications({ email_reminders_enabled: "y" });
    saveNotifications({ email_reminders_enabled: "yes" }, 400);
    page(account).then(html => expect(check(html, "email_reminders_enabled")).to.equal(true));
  })],
  ["maintains opt-in across a new login with Vietnamese selected", "empty", user => authed(user, () => {
    const vi = "/account?lang=vi";
    submit(vi, "/account/notification-preferences?lang=vi", { email_reminders_enabled: "y" }, 303, notificationForm);
    submit(account, logout, {}, 302, 'form[action*="/logout"]');
    login(user, vi, "vi");
    page(vi).then(html => {
      expect(html.documentElement.lang).to.equal("vi");
      expect(check(html, "email_reminders_enabled")).to.equal(true);
    });
  })],
]);
