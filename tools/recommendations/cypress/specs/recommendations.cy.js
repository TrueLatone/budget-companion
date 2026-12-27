// UC23–UC26 only. Real browser/forms and CSRF; no stubbed Recommendation responses.
let baseline = null;
let month = null;
function fixture(path, method = "GET", body) {
  return cy.env(["fixtureToken"]).then(({ fixtureToken }) => cy.request({
    url: "/__test__/" + path, method, body, headers: { "X-Rec-Test-Token": fixtureToken },
  }));
}
function prepare(options = {}) {
  return fixture("scenario", "POST", options).then(({ body }) => {
    month = body.month;
    baseline = body.financial.digest;
    cy.visit("/login");
    cy.get("#email").type(body.email);
    cy.get("#password").type(body.password, { log: false });
    cy.get("form").find('[type="submit"]').click();
    cy.visit("/recommendations?month=" + month + "&lang=vi");
    cy.get("h1").should("contain", "Gợi ý");
  });
}
function api(method, path, body, failOnStatusCode = true) {
  return cy.get('input[name="csrf_token"]').first().invoke("val").then(token =>
    cy.request({ method, url: path, body, failOnStatusCode, headers: { "X-CSRFToken": token } }));
}
function analysis() {
  return cy.request("/recommendations/analysis?month=" + month).its("body");
}
function signals(body) {
  return body.findings.filter(item => item.category_name === "Category 0" && item.priority === "P1")
    .map(item => item.direction);
}
function run(title, options, assertions) {
  it(title, () => prepare(options).then(assertions));
}

describe("KAN-101 Recommendation rules and integrated browser boundaries", () => {
  beforeEach(() => { baseline = null; cy.clearCookies(); });
  afterEach(() => {
    if (baseline !== null) fixture("snapshot").its("body.digest").should("eq", baseline);
  });

  run("REC-S01 / UC23,24,25: complete history and explained personalized guidance", {}, () => {
    cy.contains("Đủ điều kiện phân tích cá nhân hóa").should("be.visible");
    cy.get("section[aria-label='Gợi ý chi tiêu'] article").should("have.length.greaterThan", 0);
    analysis().then(body => {
      expect(body.completeness.status).eq("SUFFICIENT");
      expect(body.completeness.complete_transaction_count).eq(10);
      expect(body.completeness.category_count).eq(3);
      expect(body.completeness.coverage_days).eq(30);
      expect(body.findings[0].reason).to.be.a("string").and.not.be.empty;
      expect(body.findings[0].expected_impact).to.be.a("string").and.not.be.empty;
      expect(body.adjustments_enabled).eq(false);
    });
  });

  [[79999, "REVIEW_UNDER_BUDGET"], [80000, "REVIEW_UNDER_BUDGET"], [80001, null],
    [100000, null], [109999, null], [110000, "REVIEW_OVER_BUDGET"], [110001, "REVIEW_OVER_BUDGET"],
  ].forEach(([amount, expected], index) => {
    run("REC-S" + String(index + 2).padStart(2, "0") + " / UC23: boundary " + amount + "/100000",
      { amount }, () => analysis().then(body => {
        const actual = signals(body).filter(code => code.startsWith("REVIEW_"));
        expect(actual).deep.eq(expected ? [expected] : []);
        expect(body.findings.filter(f => f.priority === "P0" && f.direction.startsWith("REVIEW_"))).to.be.empty;
      }));
  });

  [[{ count: 9 }, "INSUFFICIENT", 9, null], [{ categories: 2 }, "INSUFFICIENT", 10, null],
    [{ coverage: 29 }, "INSUFFICIENT", 10, null], [{ invalid: 1 }, "SUFFICIENT", 10, 0.9091],
    [{ count: 12, invalid: 3 }, "SUFFICIENT", 12, 0.8],
    [{ count: 12, invalid: 4 }, "INSUFFICIENT", 12, 0.75],
  ].forEach(([options, expected, count, rate], index) => {
    run("REC-S" + String(index + 9).padStart(2, "0") + " / UC25: readiness " + JSON.stringify(options),
      options, () => {
        cy.request("/recommendations/completeness?month=" + month).its("body").then(body => {
          expect(body.status).eq(expected);
          expect(body.complete_transaction_count).eq(count);
          if (rate !== null) {
            expect(body.completeness_rate).eq(rate);
            expect(body.checks.no_incomplete_transactions).eq(false);
            expect(body.issues.some(issue => issue.type === "INCOMPLETE_TRANSACTION")).eq(true);
          }
        });
      });
  });

  run("REC-S15 / UC23,25,26: missing check-in is unknown", { mode: "missing" }, () => {
    analysis().then(body => {
      expect(body.completeness.status).eq("INSUFFICIENT");
      expect(body.completeness.unrecorded_task_count).eq(1);
      expect(body.review.review_status).eq("INCOMPLETE_DATA");
      expect(body.review.remaining_vs_plan).eq(null);
    });
  });

  run("REC-S16 / UC25,26: explicit no-expense review without purchase readiness", { mode: "empty" }, () => {
    analysis().then(body => {
      expect(body.completeness.complete_transaction_count).eq(0);
      expect(body.completeness.status).eq("INSUFFICIENT");
      expect(body.review.review_status).eq("COMPLETE");
      expect(body.review.recorded_expense_total).eq(0);
    });
  });

  run("REC-S17 / UC23: open-period low spending waits for closure", { mode: "open", amount: 80000 }, () => {
    analysis().then(body => {
      expect(body.findings.filter(f => f.direction === "REVIEW_UNDER_BUDGET")).to.be.empty;
      expect(body.completeness.status).eq("INSUFFICIENT");
      expect(body.review.remaining_vs_plan).eq(null);
    });
  });

  run("REC-S18 / UC23: open-period 110% stays provisional", { mode: "open", amount: 110000 }, () => {
    analysis().then(body => {
      expect(body.suggestions.some(s => s.kind === "EARLY_SIGNAL")).eq(true);
      expect(body.completeness.status).eq("INSUFFICIENT");
    });
    api("POST", "/recommendations/generate", { month }).its("body").then(body => {
      expect(body.created_count).eq(0);
      expect(body.recommendations).to.be.empty;
    });
  });

  run("REC-S19 / UC23,24: analyze, replay and browser dismissal", {}, () => {
    cy.get('form[action="/recommendations/analyze"]').submit();
    cy.contains("Ngân sách và khoản chi không bị thay đổi").should("be.visible");
    api("POST", "/recommendations/generate", { month }).its("body").then(first => {
      expect(first.recommendations).not.to.be.empty;
      api("POST", "/recommendations/generate", { month }).its("body").then(second => {
        expect(second.created_count).eq(0);
        expect(second.recommendations.map(r => r.id)).deep.eq(first.recommendations.map(r => r.id));
      });
    });
    cy.get('form[action$="/dismiss"]').first().then(form => {
      const id = form.attr("action").split("/")[2];
      cy.wrap(form).submit();
      cy.request("/recommendations/" + id).its("body.status").should("eq", "REJECTED");
    });
    cy.get("form[action$='/decision']").should("not.exist");
  });

  run("REC-S20 / UC24: ACCEPT is status-only and repeat is refused", {}, () => {
    api("POST", "/recommendations/generate", { month }).its("body").then(body => {
      const id = body.recommendations[0].id;
      cy.request("/recommendations/" + id).its("body").then(detail => {
        expect(detail.reason).not.to.be.empty;
        expect(detail.expected_impact).not.to.be.empty;
      });
      api("POST", "/recommendations/" + id + "/decision", { decision: "ACCEPT" }).its("body").then(result => {
        expect(result.status).eq("ACCEPTED");
        expect(result.financial_adjustment_applied).eq(false);
      });
      api("POST", "/recommendations/" + id + "/decision", { decision: "ACCEPT" }, false).its("status").should("eq", 409);
    });
  });

  run("REC-S21 / UC24: changed source refuses stale ACCEPT", {}, () => {
    api("POST", "/recommendations/generate", { month }).its("body").then(body => {
      const id = body.recommendations[0].id;
      fixture("mutate", "POST", {}).then(({ body }) => { baseline = body.digest; });
      api("POST", "/recommendations/" + id + "/decision", { decision: "ACCEPT" }, false).its("status").should("eq", 409);
    });
  });

  [1, 5].forEach((rating, index) => {
    run("REC-S" + (22 + index) + " / UC26: real feedback form, rating " + rating, {}, () => {
      cy.get("#monthly-rating").select(String(rating));
      cy.get("#monthly-comment").clear().type("Review " + rating);
      cy.get('form[action="/recommendations/monthly-review/feedback"]').submit();
      cy.get("#monthly-rating").should("have.value", String(rating));
      cy.get("#monthly-comment").should("have.value", "Review " + rating);
      cy.request("/recommendations/monthly-review?month=" + month).its("body").then(body => {
        expect(body.rating).eq(rating);
        expect(body.review_status).eq("COMPLETE");
      });
    });
  });

  [{ rating: 0 }, { rating: 6 }, { rating: 4, comment: "x".repeat(2001) },
    { rating: 4, as_of: "2026-09-30" }, { rating: 4, as_of: "bad-date" },
  ].forEach((invalid, index) => {
    run("REC-S" + (24 + index) + " / UC26: invalid feedback preserves previous response " + (index + 1), {}, () => {
      api("POST", "/recommendations/monthly-review/feedback", { month, rating: 3, comment: "Previous" });
      api("POST", "/recommendations/monthly-review/feedback", { month, ...invalid }, false).its("status").should("eq", 400);
      cy.request("/recommendations/monthly-review?month=" + month).its("body").then(body => {
        expect(body.rating).eq(3);
        expect(body.comment).eq("Previous");
      });
    });
  });

  run("REC-S29 / UC26: future-month feedback returns provisional page", { mode: "future" }, () => {
    cy.get("#monthly-rating").select("4");
    cy.get("#monthly-comment").type("Future review");
    cy.get('form[action="/recommendations/monthly-review/feedback"]').submit();
    cy.get("#monthly-rating").should("have.value", "4");
    cy.request("/recommendations/monthly-review?month=" + month).its("body").then(body => {
      expect(body.review_status).eq("INCOMPLETE_DATA");
      expect(body.remaining_vs_plan).eq(null);
    });
  });

  run("REC-S30 / UC26: last calendar day is not a closed month", { mode: "last_day" }, () => {
    cy.request("/recommendations/monthly-review?month=" + month).its("body").then(body => {
      expect(body.review_status).eq("INCOMPLETE_DATA");
      expect(body.remaining_vs_plan).eq(null);
    });
  });

  run("REC-S31 / UC23,25: absent confirmed plan explains prerequisites", { mode: "no_plan" }, () => {
    analysis().then(body => {
      expect(body.completeness.checks.confirmed_plan).eq(false);
      expect(body.completeness.status).eq("INSUFFICIENT");
      expect(body.review.remaining_vs_plan).eq(null);
    });
  });

  run("REC-S32 / UC24,26: CSRF protects browser-session writes", {}, () => {
    cy.request({ method: "POST", url: "/recommendations/monthly-review/feedback",
      body: { month, rating: 5 }, failOnStatusCode: false }).its("status").should("eq", 400);
  });

  run("REC-S33 / UC23,24: protected P0 overspending produces no adjustment proposal",
    { target_priority: "P0", amount: 135000 }, () => {
      analysis().then(body => {
        expect(body.completeness.status).eq("SUFFICIENT");
        expect(body.findings.filter(f => f.priority === "P0" && f.direction.startsWith("REVIEW_"))).to.be.empty;
      });
    });

  run("REC-S34 / UC24: P1 overspend with zero savings explains the correct constraint",
    { no_savings: true, amount: 110000 }, () => {
      analysis().then(body => {
        const finding = body.findings.find(f => f.category_name === "Category 0" && f.priority === "P1");
        expect(finding.direction).eq("REVIEW_OVER_BUDGET");
        expect(finding.adjustment.constraint_applied).eq("NO_AVAILABLE_SAVINGS");
        expect(finding.expected_impact).contain("Không tăng phân bổ");
        expect(finding.expected_impact).not.contain("mức tối thiểu P1");
      });
      cy.contains("Không tăng phân bổ").scrollIntoView().should("be.visible");
    });

  run("REC-S35 / UC26: oversized form rating returns HTML 400 and preserves feedback", {}, () => {
    api("POST", "/recommendations/monthly-review/feedback", { month, rating: 3, comment: "Previous" });
    cy.get('input[name="csrf_token"]').first().invoke("val").then(token =>
      cy.request({ method: "POST", url: "/recommendations/monthly-review/feedback",
        form: true, failOnStatusCode: false,
        body: { csrf_token: token, month, rating: "9".repeat(5000) } })).then(response => {
          expect(response.status).eq(400);
          expect(response.headers["content-type"]).contain("text/html");
        });
    cy.request("/recommendations/monthly-review?month=" + month).its("body").then(body => {
      expect(body.rating).eq(3);
      expect(body.comment).eq("Previous");
    });
  });

  run("REC-S36 / UC25,26: February keeps 30-day readiness while closed review can complete",
    { mode: "february" }, () => {
      analysis().then(body => {
        expect(body.completeness.coverage_days).eq(28);
        expect(body.completeness.status).eq("INSUFFICIENT");
        expect(body.review.review_status).eq("COMPLETE");
      });
    });
});
