"""HTTP and browser acceptance checks for an explicitly selected Build 4 target."""

import argparse
import csv
from datetime import datetime, timedelta, timezone
from html import unescape
from http.cookiejar import CookieJar
import json
from pathlib import Path
import re
import secrets
import ssl
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, HTTPSHandler, Request, build_opener


VIETNAM = timezone(timedelta(hours=7))
ID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
LIVENESS = {"status": "ok", "service": "budget-companion"}
WARMUP_STATUSES = {502, 503, 504}
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
CASES = [
    ("DEP-01", "Application liveness", "HTTP 200 with the service liveness payload", "HTTP GET"),
    ("DEP-02", "Database readiness", "HTTP 200 with a connected status and no configuration details", "HTTP GET"),
    ("DEP-03", "Landing page and assets", "Visible page content and usable local CSS and JS", "HTTP GET"),
    ("DEP-04", "Registration", "Synthetic account registers and receives the login redirect", "HTTP form and CSRF"),
    ("DEP-05", "Login and logout", "Authenticated requests persist until logout; protected page then redirects", "HTTP cookies and forms"),
    ("DEP-06", "Budget period", "Owner creates and selects the funded period", "HTTP forms and rendered page"),
    ("DEP-07", "Budget planning", "All three scenarios conserve integer VND", "HTTP forms and rendered plan details"),
    ("DEP-08", "Schedule handoff", "Confirmation renders a ready schedule with an owned check-in", "HTTP forms and rendered schedule"),
    ("DEP-09", "Expense recording", "Planned and unexpected entries appear at their exact amounts", "HTTP forms and rendered history"),
    ("DEP-10", "Expense history", "Edit updates the purchase and deletion removes the other owned purchase", "HTTP forms and rendered history"),
    ("DEP-11", "Dashboard totals", "Selected and explicit period show the updated 20,001 VND", "HTTP rendered Dashboard"),
    ("DEP-12", "Recommendations", "Recommendations evaluate history without changing the visible financial state", "HTTP API and before/after financial readback"),
    ("DEP-13", "Payment reminders", "Preference enables eligibility and paid status removes the reminder", "HTTP forms and rendered Dashboard"),
    ("DEP-14", "Ownership", "Second synthetic account cannot read or delete owner data", "HTTP with an independent cookie jar"),
    ("DEP-15", "Restart persistence", "Authorized restart retains the signed session and stored spending", "Authorized operator or command restart and HTTP reread"),
    ("DEP-16", "HTTPS and session security", "TLS verifies, cookie flags are safe, foreign referrer is rejected and errors stay controlled", "Verified HTTPS and HTTP headers"),
    ("DEP-17", "Desktop and mobile rendering", "Core pages are visible in both real browser viewports", "Playwright"),
    ("DEP-18", "Controlled errors", "Missing CSRF and negative amount return 400 with the ledger preserved", "HTTP invalid forms and Dashboard readback"),
]
FIELDS = ("case_id", "title", "expected", "actual", "status", "method", "revision", "environment", "timestamp")


class SmokeFailure(Exception):
    pass


class UnexpectedStatus(SmokeFailure):
    def __init__(self, status, expected):
        super().__init__(f"Expected HTTP {expected}, received {status}")
        self.status = status


def require(condition, detail):
    if not condition:
        raise SmokeFailure(detail)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Client:
    def __init__(self, base, ssl_context):
        self.base = base
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()), HTTPSHandler(context=ssl_context), NoRedirect())

    def request(self, path, expected=200, *, data=None, json_data=None, headers=None, timeout=20):
        # Every request stays within the explicit origin, including asset requests.
        require(path.startswith("/") and not path.startswith("//"), "Unexpected nonlocal request path")
        target = urljoin(self.base, path)
        request_headers = {"User-Agent": "BudgetCompanion-DeploySmoke", "Referer": self.base + "/"}
        body = None
        if data is not None:
            body = urlencode(data).encode()
        if json_data is not None:
            body = json.dumps(json_data).encode()
            request_headers["Content-Type"] = "application/json"
        request = Request(target, data=body, headers=request_headers | (headers or {}))
        try:
            result = self.opener.open(request, timeout=timeout)
        except HTTPError as error:
            result = error
        with result:
            available = expected if isinstance(expected, tuple) else (expected,)
            if result.status not in available:
                raise UnexpectedStatus(result.status, expected)
            return result.read().decode("utf-8", "replace"), result.headers

    def get(self, path):
        return self.request(path)[0]

    def form(self, path, values, expected=302, *, csrf_from=None):
        return self.request(path, expected, data=values | {"csrf_token": csrf(self.get(csrf_from or path))})


def wait_for_liveness(client, seconds):
    """Wait for ingress to wake the service using only the read-only liveness route."""
    deadline = monotonic() + seconds
    while True:
        try:
            timeout = min(20, max(0.1, deadline - monotonic())) if seconds else 20
            body, headers = client.request("/api/health", timeout=timeout)
        except UnexpectedStatus as error:
            if not seconds or error.status not in WARMUP_STATUSES:
                raise
            last = f"HTTP {error.status}"
        except (URLError, TimeoutError, ConnectionError) as error:
            reason = error.reason if isinstance(error, URLError) else error
            if not seconds or not isinstance(reason, (TimeoutError, ConnectionError)):
                raise
            last = "connection timeout or interruption"
        else:
            try:
                response = json.loads(body)
            except ValueError:
                if not seconds or headers.get_content_type() != "text/html":
                    raise SmokeFailure("Unexpected liveness payload") from None
                last = "HTML response before application startup"
            else:
                require(response == LIVENESS, "Unexpected liveness payload")
                return

        remaining = deadline - monotonic()
        if remaining <= 0:
            raise SmokeFailure(f"Liveness did not become healthy within {seconds}s ({last})")
        sleep(min(3, remaining))


def csrf(page):
    token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page)
    require(token is not None, "A rendered form did not expose a CSRF token")
    return unescape(token[1])


def money(value):
    return int(re.sub(r"\D", "", value))


def metric(page):
    spent = re.search(r'data-db-value="monthly-spent"[^>]*>([^<]+)', page)
    require(spent is not None, "Dashboard monthly spending did not render")
    return money(spent[1])


class Workflow:
    def __init__(self, args, context):
        self.args = args
        self.owner = Client(args.base_url, context)
        self.visitor = Client(args.base_url, context)
        key = secrets.token_hex(8)
        self.email = f"dep-{key}@example.com"
        self.other_email = f"dep-{key}-other@example.com"
        self.password = secrets.token_urlsafe(24)
        self.today = datetime.now(VIETNAM).date()
        self.month = self.today.strftime("%Y-%m")

    def liveness(self):
        wait_for_liveness(self.owner, self.args.cold_start_timeout)
        return "HTTP 200 and expected public payload"

    def readiness(self):
        require(json.loads(self.owner.get("/api/health/database")) == {"status": "ok", "database": "connected"},
                "Unexpected database health payload")
        return "HTTP 200 with the minimal connected payload"

    def public(self):
        require("<h1" in self.owner.get("/"), "Missing public heading")
        for asset, mime in (("/static/css/app.css", "css"), ("/static/js/app.js", "javascript")):
            data, headers = self.owner.request(asset)
            require(len(data) > 100 and mime in headers.get("Content-Type", ""), "Local asset missing or empty")
        return "Landing page, app CSS and JavaScript returned HTTP 200"

    def register(self):
        self.register_user(self.owner, self.email)
        return "Synthetic registration redirected to login"

    def register_user(self, client, email):
        _, headers = client.form("/register?lang=en", {
            "email": email, "password": self.password, "confirm_password": self.password,
        })
        require(headers.get("Location", "").startswith("/login"), "Registration did not redirect to login")

    def login(self, client, email):
        _, headers = client.form("/login?lang=en", {"email": email, "password": self.password, "remember": "y"})
        require(headers.get("Location", "").startswith("/account"), "Login did not redirect to the account")
        return headers

    def session(self):
        self.login(self.owner, self.email)
        require(self.email in self.owner.get("/account"), "Authenticated account did not persist")
        self.owner.get("/account")
        self.owner.form("/logout", {}, csrf_from="/account")
        _, headers = self.owner.request("/account", 302)
        require(headers.get("Location", "").startswith("/login"), "Protected page did not redirect after logout")
        self.login_headers = self.login(self.owner, self.email)
        return "Login persisted across requests; logout redirected the protected page; signed in again"

    def period(self):
        self.owner.form("/budget-periods/new", {"month": self.month, "available_vnd": "2000000",
                                               "tracking_start_day": str(self.today.day)})
        page = self.owner.get("/budget-periods?lang=en")
        matches = re.findall(rf'href="/budget/({ID})(?:[?#][^"]*)?"', page)
        require(len(set(matches)) == 1, "Failed to find the owner's one created period")
        self.month_id = matches[0]
        self.budget = f"/budget/{self.month_id}"
        self.dashboard = f"/dashboard?budget_month_id={self.month_id}&lang=en"
        self.history = (f"/expenses/history?budget_month_id={self.month_id}"
                        f"&start={self.today}&end={self.today}&lang=en")
        self.schedule = f"/expenses?budget_month_id={self.month_id}&view=day&date={self.today}&lang=en"
        self.owner.form(f"/budget-periods/{self.month_id}/select", {}, csrf_from="/budget-periods")
        require(self.month_id in self.owner.get("/dashboard?lang=en"), "Dashboard did not select the owned period")
        return "Created the funded period and selected it through the owner form"

    def planning(self):
        for name, priority, frequency, amounts in (
            ("Rent", "P0", "MONTHLY", {"estimated_amount": "120000", "due_day": str(self.today.day)}),
            ("Electricity", "P0", "MONTHLY", {"estimated_amount": "121000", "due_day": str(self.today.day)}),
            ("Water", "P0", "MONTHLY", {"estimated_amount": "122000", "due_day": str(self.today.day)}),
            ("Smoke food", "P1", "DAILY", {"minimum_amount": "310000"}),
        ):
            self.owner.form(self.budget + "/expenses/new", {
                "expense_name": name, "category_id": "", "category_name": name, "priority": priority,
                "allocation_frequency": frequency, **amounts,
            })
        self.owner.form(self.budget + "/plans/generate", {}, csrf_from=self.budget)
        page = self.owner.get(self.budget + "?lang=en")
        links = set(re.findall(rf'href="({self.budget}/plans/{ID})(?:[?#][^"]*)?"', page))
        require(len(links) == 3, "Expected three distinct generated plans")
        self.plan = None
        for link in sorted(links):
            detail = self.owner.get(link + "?lang=en")
            savings = re.search(r"<small>GENERATED</small>.*?<strong>([\d., ]+) VND</strong>", detail, re.S)
            allocations = re.findall(r'class="bp-line"><strong>.*?</strong><span>([\d., ]+) VND</span>', detail)
            require(savings is not None and len(allocations) == 4, "Plan savings or allocations did not render")
            values = list(map(money, allocations))
            require(sum(values) + money(savings[1]) == 2_000_000 and {120_000, 121_000, 122_000} <= set(values),
                    "Plan did not conserve VND or preserve the bill allocation")
            if re.search(r"<h1[^>]*>[^<]*Balanced", detail, re.I):
                self.plan = link
        require(self.plan is not None, "Balanced plan could not be identified")
        return "Three plans conserved 2,000,000 VND each and preserved all three mandatory bills"

    def schedule_handoff(self):
        self.owner.form(self.plan + "/confirm", {}, csrf_from=self.plan)
        page = self.owner.get(self.schedule)
        require('data-schedule-state="READY"' in page, "Confirmed expense schedule did not become ready")
        task_forms = re.findall(rf'<form[^>]+action="(/expenses/tasks/{ID}/checkin)"[^>]*>(.*?)</form>', page, re.S)
        self.checkin = next((url for url, form in task_forms if "Smoke food" in form), None)
        require(self.checkin is not None, "Ready schedule had no food check-in form")
        return "Plan confirmation created a ready schedule and an owned food check-in"

    def transactions(self):
        self.owner.form(self.checkin, {"action": "actual", "amount": "12345", "expense_date": str(self.today),
                                      "idempotency_key": secrets.token_hex(16)}, csrf_from=self.schedule)
        self.owner.form("/expenses/records", {"budget_month_id": self.month_id, "title": "Smoke repair",
                                             "category": "Smoke other", "priority": "P2", "amount": "6789",
                                             "expense_date": str(self.today), "budget_impact_scope": "MONTHLY",
                                             "idempotency_key": secrets.token_hex(16)}, csrf_from=self.schedule)
        rows = re.findall(rf'<tr id="record-row-({ID})">(.*?)</tr>', self.owner.get(self.history), re.S)
        self.planned = next((row for row, html in rows if re.search(r"12[,. ]345", html)), None)
        self.unexpected = next((row for row, html in rows if "Smoke repair" in html and re.search(r"6[,. ]789", html)), None)
        require(self.planned and self.unexpected and self.planned != self.unexpected,
                "History did not show the two distinct transactions with the expected amounts")
        return "History showed one 12,345 VND planned transaction and one 6,789 VND unexpected transaction"

    def edits(self):
        self.owner.form(f"/expenses/records/{self.planned}/edit",
                        {"amount": "20001", "expense_date": str(self.today)}, csrf_from=self.history)
        self.owner.form(f"/expenses/records/{self.unexpected}/delete", {}, csrf_from=self.history)
        page = self.owner.get(self.history)
        require(self.planned in page and self.unexpected not in page and re.search(r"20[,. ]001", page),
                "History did not reflect the edit and deletion")
        return "Edited the planned record to 20,001 VND and removed the synthetic unexpected record"

    def dashboard_totals(self):
        selected = self.owner.get("/dashboard?lang=en")
        require(self.month_id in selected and metric(selected) == metric(self.owner.get(self.dashboard)) == 20001,
                "Dashboard spending or selected-period consistency was incorrect")
        return "The selected and explicitly requested period both showed 20,001 VND"

    def financial_readback(self):
        history = self.owner.get(self.history)
        ids = sorted(re.findall(rf'id="record-row-({ID})"', history))
        return metric(self.owner.get(self.dashboard)), ids

    def recommendations(self):
        before = self.financial_readback()
        path = "/recommendations?month=" + self.month + "&lang=en"
        page = self.owner.get(path)
        self.owner.get("/recommendations/analysis?month=" + self.month)
        response, _ = self.owner.request("/recommendations/generate", json_data={"month": self.month},
                                         headers={"X-CSRFToken": csrf(page)})
        require(json.loads(response)["status"] == "SKIPPED_INSUFFICIENT_DATA", "Unexpected Recommendation outcome")
        require(self.financial_readback() == before, "Visible ledger or Dashboard changed")
        return "Insufficient-history Recommendation response left spending and visible history unchanged"

    def reminders(self):
        path = "/account/notification-preferences"
        self.owner.form(path, {"notification_settings": "1", "payment_reminders_enabled": "y"}, 303, csrf_from="/account")
        page = self.owner.get(self.dashboard)
        panel = re.search(r'id="db-payment-reminders".*?</section>', page, re.S)
        require(panel is not None and "Rent" in panel[0], "Eligible due bill did not render")
        task = re.search(rf'#payment-({ID})">\s*Rent\s*</a>', panel[0])
        require(task is not None, "Eligible bill had no payment action")
        self.owner.form(f"/expenses/tasks/{task[1]}/payment-status", {"payment_status": "PAID"},
                        csrf_from=self.schedule)
        updated = self.owner.get(self.dashboard)
        panel = re.search(r'id="db-payment-reminders".*?</section>', updated, re.S)
        require(panel is None or "Rent" not in panel[0], "Paid bill remained eligible")
        return "Opt-in exposed the due bill; marking it paid removed the in-app reminder"

    def ownership(self):
        self.register_user(self.visitor, self.other_email)
        self.login(self.visitor, self.other_email)
        self.visitor.request(self.budget, 404)
        self.visitor.request(self.dashboard, 404)
        self.visitor.form(f"/expenses/records/{self.planned}/delete", {}, 404, csrf_from="/account")
        require(metric(self.owner.get(self.dashboard)) == 20001, "Foreign delete changed owner spending")
        return "Foreign budget read, Dashboard read and transaction deletion all returned 404"

    def restart(self):
        if self.args.manual_restart:
            confirmation = input(
                "Restart the approved staging service from its dashboard. Wait for the same commit to show Live, "
                "then type restarted to verify persistence: "
            )
            require(confirmation.strip() == "restarted", "Operator did not confirm the staging restart")
        else:
            result = subprocess.run(self.args.restart_command, check=False, timeout=90,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            require(result.returncode == 0, "The authorized restart command did not complete successfully")
        wait_for_liveness(self.owner, self.args.cold_start_timeout)
        self.readiness()
        require(self.email in self.owner.get("/account") and metric(self.owner.get(self.dashboard)) == 20001,
                "Session or spending did not survive restart")
        return "Existing signed session and the 20,001 VND ledger survived an authorized restart"

    def transport(self):
        values = self.login_headers.get_all("Set-Cookie") or []
        signed = [value.lower() for value in values if value.startswith("session=")]
        require(any(all(flag in value for flag in ("; secure", "; httponly", "; samesite=lax")) for value in signed),
                "The authenticated session cookie did not carry the required flags")
        page = self.owner.get("/account")
        rejection, _ = self.owner.request("/logout", 400, data={"csrf_token": csrf(page)},
                                          headers={"Referer": "https://invalid.example/"})
        require("Werkzeug Debugger" not in rejection and "Traceback" not in rejection,
                "An error page exposed debug diagnostics")
        require(self.email in self.owner.get("/account"), "Foreign-referrer POST changed the session")
        return "Verified HTTPS and Secure, HttpOnly, SameSite=Lax; cross-origin form rejected with a controlled error"

    def browser(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=self.args.browser_executable)
            try:
                for width, height, label in ((1440, 1000, "desktop"), (390, 844, "mobile")):
                    context = browser.new_context(viewport={"width": width, "height": height},
                        # Playwright's trust store differs from Python's on the local rehearsal host.
                        ignore_https_errors=bool(self.args.ca_file and urlsplit(self.args.base_url).hostname in LOOPBACK))
                    try:
                        page = context.new_page()
                        page.goto(self.args.base_url + "/login?lang=en", wait_until="domcontentloaded")
                        page.locator("#email").fill(self.email)
                        page.locator("#password").fill(self.password)
                        page.locator('form button[type="submit"], form input[type="submit"]').first.click()
                        page.wait_for_url("**/account")
                        for path, marker in ((self.dashboard, '[data-db-value="monthly-spent"]'),
                                             (self.budget, "h1"), (self.schedule, "[data-expense-root]"),
                                             ("/recommendations?month=" + self.month, "h1")):
                            page.goto(self.args.base_url + path, wait_until="domcontentloaded")
                            page.locator(marker).first.wait_for(state="visible")
                        page.goto(self.args.base_url + self.dashboard, wait_until="domcontentloaded")
                        require(page.locator('[data-db-value="monthly-spent"]').first.is_visible(),
                                "Dashboard spending was not visible in a browser viewport")
                        if self.args.screenshots:
                            self.args.screenshots.mkdir(parents=True, exist_ok=True)
                            page.screenshot(path=self.args.screenshots / f"dashboard-{label}.png")
                    finally:
                        context.close()
            finally:
                browser.close()
        return "Signed in and rendered Dashboard, Budget, Expense and Recommendations at 1440×1000 and 390×844"

    def validation(self):
        self.owner.request(self.checkin, 400, data={"action": "actual", "amount": "1"})
        self.owner.form(self.checkin, {"action": "actual", "amount": "-1", "expense_date": str(self.today)},
                        400, csrf_from=self.schedule)
        require(metric(self.owner.get(self.dashboard)) == 20001, "Invalid submission changed spending")
        return "Missing CSRF and negative expense amount returned HTTP 400; spending stayed 20,001 VND"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--revision", required=True, help="Exact tested Git commit")
    parser.add_argument("--environment", required=True, choices=["local-production", "staging"])
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--ca-file", type=Path, help="Optional HTTPS CA for an authorized private environment")
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--browser-executable")
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--cold-start-timeout", type=int,
                        help="Retry only liveness for this many seconds (staging default: 180, local default: 0)")
    restart = parser.add_mutually_exclusive_group()
    restart.add_argument("--manual-restart", action="store_true", help="Pause for an authorized Dashboard restart")
    restart.add_argument("--restart-command", nargs=argparse.REMAINDER, help="Explicitly authorized command, supplied last")
    args = parser.parse_args()

    if args.cold_start_timeout is None:
        args.cold_start_timeout = 180 if args.environment == "staging" else 0
    if not 0 <= args.cold_start_timeout <= 600:
        parser.error("--cold-start-timeout must be between 0 and 600 seconds.")
    if args.manual_restart and args.environment != "staging":
        parser.error("--manual-restart is for an authorized staging service.")

    args.base_url = args.base_url.rstrip("/")
    parsed = urlsplit(args.base_url)
    valid_origin = (parsed.hostname and not parsed.username and not parsed.password and not parsed.path
                    and not parsed.query and not parsed.fragment)
    local_http = parsed.scheme == "http" and parsed.hostname in LOOPBACK and args.environment == "local-production"
    if not valid_origin or (parsed.scheme != "https" and not local_http):
        parser.error("Supply a base HTTPS origin; loopback HTTP is allowed only for explicitly local verification.")
    if not re.fullmatch(r"[a-f0-9]{40}", args.revision):
        parser.error("Supply the full Git commit SHA.")

    ssl_context = ssl.create_default_context(cafile=str(args.ca_file) if args.ca_file else None)
    workflow = Workflow(args, ssl_context)
    sequence = [
        (workflow.liveness, (), True), (workflow.readiness, ("DEP-01",), True), (workflow.public, ("DEP-01",), True),
        (workflow.register, ("DEP-02",), True), (workflow.session, ("DEP-04",), True),
        (workflow.period, ("DEP-05",), True), (workflow.planning, ("DEP-06",), True),
        (workflow.schedule_handoff, ("DEP-07",), True), (workflow.transactions, ("DEP-08",), True),
        (workflow.edits, ("DEP-09",), True), (workflow.dashboard_totals, ("DEP-10",), True),
        (workflow.recommendations, ("DEP-11",), True), (workflow.reminders, ("DEP-11",), True),
        (workflow.ownership, ("DEP-11",), True), (workflow.restart, ("DEP-11",), bool(args.manual_restart or args.restart_command)),
        (workflow.transport, ("DEP-05",), parsed.scheme == "https"),
        (workflow.browser, ("DEP-11",), args.browser), (workflow.validation, ("DEP-11",), True),
    ]

    statuses = {}
    args.results.parent.mkdir(parents=True, exist_ok=True)
    with args.results.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for case, (check, prerequisites, enabled) in zip(CASES, sequence, strict=True):
            key, title, expected, method = case
            blocked = [dependency for dependency in prerequisites if statuses[dependency] != "PASS"]
            if not enabled:
                status, actual = "NOT RUN", "Optional execution mode was not requested"
            elif blocked:
                status, actual = "BLOCKED", "Prerequisites incomplete: " + ", ".join(blocked)
            else:
                try:
                    actual, status = check(), "PASS"
                except SmokeFailure as error:
                    status, actual = "FAIL", str(error)
                except Exception as error:
                    # Never copy request bodies, response headers, cookies or provider errors into evidence.
                    status, actual = "FAIL", f"Unexpected {type(error).__name__} during {method}"
            statuses[key] = status
            writer.writerow(dict(case_id=key, title=title, expected=expected, actual=actual, status=status, method=method,
                                 revision=args.revision, environment=args.environment,
                                 timestamp=datetime.now(VIETNAM).isoformat(timespec="seconds")))
            stream.flush()
            print(f"{key} {status} {actual}", flush=True)
    return int(any(value in {"FAIL", "BLOCKED"} for value in statuses.values()))


if __name__ == "__main__":
    sys.exit(main())
