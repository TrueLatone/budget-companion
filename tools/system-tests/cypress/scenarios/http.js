const dom = body => new DOMParser().parseFromString(body, "text/html");
const number = string => Number(string.replace(/[^0-9]/g, ""));
const shortId = id => String(id).padStart(2, "0");

function request(url, options = {}) {
  return cy.request({
    url, followRedirect: false, failOnStatusCode: false, log: false, ...options,
  });
}

function page(url, status = 200) {
  return request(url).then(response => {
    expect(response.status, url).to.equal(status);
    return dom(response.body);
  });
}

function post(url, fields, status) {
  const form = new URLSearchParams();
  for (const [name, values] of Object.entries(fields)) {
    for (const value of [].concat(values)) form.append(name, value);
  }
  return request(url, { method: "POST", body: form.toString(),
    headers: { "Content-Type": "application/x-www-form-urlencoded" } }).then(response => {
    expect(response.status, url).to.equal(status);
    return response;
  });
}

function submit(source, action, fields, status, selector = 'form:has(input[name="csrf_token"])') {
  return page(source).then(html => {
    const form = html.querySelector(selector);
    expect(form, "form in " + source).not.to.equal(null);
    const hidden = Object.fromEntries([...form.querySelectorAll('input[type="hidden"][name]')]
      .map(input => [input.name, input.value]));
    expect(hidden.csrf_token, "form CSRF token").to.be.a("string").and.not.be.empty;
    return post(action, { ...hidden, ...fields }, status);
  });
}

function fixture(profile) {
  return cy.env(["fixtureToken"]).then(({ fixtureToken }) =>
    request("/__test__/pa5", { method: "POST", headers: { "X-PA5-Token": fixtureToken }, body: { profile } })
  ).then(response => {
    expect(response.status, "fixture").to.equal(200);
    return response.body;
  });
}

function login(user, next = "/dashboard", locale = "en") {
  const url = "/login?lang=" + locale + "&next=" + encodeURIComponent(next);
  return submit(url, url, { email: user.email, password: user.password }, 302)
    .its("headers.location").should("equal", next);
}

function scenarios(uc, title, cases, first = 1) {
  describe("UC" + shortId(uc) + " " + title, () => {
    cases.forEach(([name, profile, run], index) => {
      it("PA5-" + shortId(uc) + "-" + shortId(index + first) + " " + name, () => {
        return fixture(profile).then(run);
      });
    });
  });
}

function authed(user, action) {
  return login(user).then(() => action(user));
}

const value = (html, name) => html.querySelector('[name="' + name + '"]')?.value;
const text = (html, selector) => html.querySelector(selector)?.textContent.trim();
const statusBody = response => dom(response.body);

module.exports = { authed, dom, fixture, login, number, page, post, request, scenarios, statusBody, submit, text, value };
