const submit = 'form input[type="submit"]';

module.exports = {
  login: { email: "#email", password: "#password", submit },
  period: {
    month: "#month", trackingDay: "#tracking_start_day", funding: "#available_vnd",
    submit, row: "tbody tr",
  },
  budget: {
    generate: '#suggested-expenses > button[type="submit"]',
    plan: "#compare article",
    alert: '#setup [role="alert"]',
    confirm: 'form[action$="/confirm"] button',
  },
  workspace: {
    month: "#workspace-month",
    openMonth: '.ws-month-switcher button[type="submit"]',
    language: locale => `.ws-language-option[hreflang="${locale}"]`,
    page: name => `[data-workspace-page="${name}"]`,
    menu: "[data-sidebar-toggle]",
    drawer: "#workspace-sidebar",
    closeMenu: ".ws-sidebar-close",
  },
  dashboard: {
    metric: name => `[data-db-value="${name}"]`,
    comparison: "[data-db-provisional-delta]",
    funding: "#db-funding-heading",
    breakdownTab: '#db-spending nav a[href*="chart=breakdown"]',
    categories: ".db-category-details",
    category: ".db-category-row",
    recent: "#db-recent-list",
  },
  expense: {
    schedule: "[data-expense-root]",
    task: id => `[data-bs-target="#checkin${id}"]`,
    checkin: id => `#checkin${id} form`,
    history: '.schedule-heading a[href*="/expenses/history"]',
    entry: "#expense-entry",
  },
};
