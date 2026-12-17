/* Smart Expense Tracker — Client Application (safe DOM methods only) */

(function () {
  "use strict";

  const MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
  ];

  const CHART_COLORS = [
    "#2563eb", "#059669", "#d97706", "#dc2626",
    "#7c3aed", "#0891b2", "#db2777", "#65a30d"
  ];

  const state = {
    user: null,
    month: new Date().getMonth() + 1,
    year: new Date().getFullYear(),
    categories: [],
    transactions: [],
    summary: null,
    pendingDeleteId: null
  };

  function formatCurrency(value) {
    const num = Number(value || 0);
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD"
    }).format(num);
  }

  function showAlert(el, message, type) {
    if (!el) return;
    el.textContent = message;
    el.className = "alert alert-" + (type || "info");
  }

  function hideAlert(el) {
    if (!el) return;
    el.textContent = "";
    el.className = "alert hidden";
  }

  async function apiFetch(url, options) {
    const opts = Object.assign(
      {
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" }
      },
      options || {}
    );

    const response = await fetch(url, opts);
    let payload = {};
    try {
      payload = await response.json();
    } catch (_err) {
      payload = {};
    }

    if (!response.ok) {
      if (response.status === 401 && document.body.classList.contains("app-page")) {
        window.location.href = "/login";
      }
      const err = new Error(payload.error || "Request failed. Please try again.");
      err.status = response.status;
      throw err;
    }
    return payload;
  }

  /* ----------------------------------------------------------------
   * Auth Pages (Login & Register)
   * ---------------------------------------------------------------- */
  function initAuthPages() {
    const alertBox = document.getElementById("auth-alert");
    const loginForm = document.getElementById("login-form");
    const registerForm = document.getElementById("register-form");

    if (loginForm) {
      loginForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        hideAlert(alertBox);

        const email = document.getElementById("login-email").value.trim();
        const password = document.getElementById("login-password").value;
        const submitBtn = document.getElementById("login-submit");

        if (!email || !password) {
          showAlert(alertBox, "Please enter both your email and password.", "error");
          return;
        }

        submitBtn.disabled = true;
        submitBtn.textContent = "Logging in...";
        try {
          await apiFetch("/api/auth/login", {
            method: "POST",
            body: JSON.stringify({ email: email, password: password })
          });
          window.location.href = "/dashboard";
        } catch (err) {
          showAlert(alertBox, err.message, "error");
        } finally {
          submitBtn.disabled = false;
          submitBtn.textContent = "Log In";
        }
      });
    }

    if (registerForm) {
      registerForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        hideAlert(alertBox);

        const name = document.getElementById("register-name").value.trim();
        const email = document.getElementById("register-email").value.trim();
        const password = document.getElementById("register-password").value;
        const submitBtn = document.getElementById("register-submit");

        if (!name) {
          showAlert(alertBox, "Full name is required.", "error");
          return;
        }
        if (!email || !email.includes("@")) {
          showAlert(alertBox, "Please enter a valid email address.", "error");
          return;
        }
        if (password.length < 6) {
          showAlert(alertBox, "Password must be at least 6 characters long.", "error");
          return;
        }

        submitBtn.disabled = true;
        submitBtn.textContent = "Creating account...";
        try {
          await apiFetch("/api/auth/register", {
            method: "POST",
            body: JSON.stringify({ name: name, email: email, password: password })
          });
          window.location.href = "/dashboard";
        } catch (err) {
          showAlert(alertBox, err.message, "error");
        } finally {
          submitBtn.disabled = false;
          submitBtn.textContent = "Create Account";
        }
      });
    }
  }

  /* ----------------------------------------------------------------
   * Dashboard Initialization & Navigation
   * ---------------------------------------------------------------- */
  function populateMonthYearSelect(monthSelect, yearSelect, selectedMonth, selectedYear) {
    monthSelect.textContent = "";
    MONTH_NAMES.forEach(function (label, idx) {
      const opt = document.createElement("option");
      opt.value = String(idx + 1);
      opt.textContent = label;
      if (idx + 1 === selectedMonth) opt.selected = true;
      monthSelect.appendChild(opt);
    });

    yearSelect.textContent = "";
    const currentYear = new Date().getFullYear();
    for (let y = currentYear - 3; y <= currentYear + 2; y += 1) {
      const opt = document.createElement("option");
      opt.value = String(y);
      opt.textContent = String(y);
      if (y === selectedYear) opt.selected = true;
      yearSelect.appendChild(opt);
    }
  }

  function switchTab(tabName) {
    document.querySelectorAll(".nav-tab").forEach(function (btn) {
      btn.classList.toggle("active", btn.dataset.tab === tabName);
    });
    document.querySelectorAll(".tab-panel").forEach(function (panel) {
      panel.classList.toggle("active", panel.id === "tab-" + tabName);
    });
  }

  function populateCategoryDropdown(selectedCategoryId) {
    const typeSelect = document.getElementById("tx-type");
    const catSelect = document.getElementById("tx-category");
    const chosenType = typeSelect.value;

    const filtered = state.categories.filter(function (c) {
      return c.category_type === chosenType;
    });

    catSelect.textContent = "";
    if (filtered.length === 0) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "No categories available";
      catSelect.appendChild(opt);
      return;
    }

    filtered.forEach(function (cat) {
      const opt = document.createElement("option");
      opt.value = String(cat.category_id);
      opt.textContent = cat.user_id ? cat.category_name + " (Custom)" : cat.category_name;
      if (selectedCategoryId && Number(selectedCategoryId) === Number(cat.category_id)) {
        opt.selected = true;
      }
      catSelect.appendChild(opt);
    });
  }

  /* ----------------------------------------------------------------
   * Rendering Summary, Budget, and Tables (strictly textContent)
   * ---------------------------------------------------------------- */
  function renderSummaryAndBudget() {
    const summary = state.summary;
    if (!summary) return;

    const periodLabel = MONTH_NAMES[summary.month - 1] + " " + summary.year;
    document.getElementById("card-period-label").textContent = periodLabel;
    document.getElementById("card-total-income").textContent = formatCurrency(summary.total_income);
    document.getElementById("card-total-expenses").textContent = formatCurrency(summary.total_expenses);
    document.getElementById("card-net-balance").textContent = formatCurrency(summary.net_balance);

    const budget = summary.budget;
    const budgetCard = document.querySelector(".stat-budget");
    const budgetRemEl = document.getElementById("card-budget-remaining");
    const budgetMetaEl = document.getElementById("card-budget-meta");

    budgetCard.classList.remove("is-warning", "is-exceeded");

    const overviewSpent = document.getElementById("overview-spent");
    const overviewLimit = document.getElementById("overview-limit");
    const overviewFill = document.getElementById("overview-progress-fill");
    const overviewPct = document.getElementById("overview-usage-pct");
    const overviewBadge = document.getElementById("overview-status-badge");

    const detailPeriod = document.getElementById("budget-detail-period");
    const detailAmount = document.getElementById("detail-budget-amount");
    const detailExpenses = document.getElementById("detail-budget-expenses");
    const detailRem = document.getElementById("detail-budget-remaining");
    const detailPct = document.getElementById("detail-budget-pct");
    const detailFill = document.getElementById("detail-progress-fill");
    const budgetBanner = document.getElementById("budget-status-banner");

    detailPeriod.textContent = periodLabel;
    overviewSpent.textContent = formatCurrency(budget.monthly_expenses);
    detailExpenses.textContent = formatCurrency(budget.monthly_expenses);

    if (!budget.has_budget) {
      budgetRemEl.textContent = "Not set";
      budgetMetaEl.textContent = "Set a monthly limit in Budget tab";
      overviewLimit.textContent = "Not set";
      overviewPct.textContent = "0% used";
      overviewFill.style.width = "0%";
      overviewFill.className = "progress-fill";
      overviewBadge.textContent = "No budget set";
      overviewBadge.className = "status-pill status-neutral";

      detailAmount.textContent = "Not set";
      detailRem.textContent = "Not set";
      detailPct.textContent = "0%";
      detailFill.style.width = "0%";
      detailFill.className = "progress-fill";
      showAlert(
        budgetBanner,
        "No monthly budget has been set for " + periodLabel + " yet.",
        "info"
      );
      return;
    }

    const cappedWidth = Math.min(100, Math.max(0, budget.usage_percentage));
    const remFormatted = formatCurrency(budget.remaining_budget);

    budgetRemEl.textContent = remFormatted;
    budgetMetaEl.textContent = budget.usage_percentage + "% of " + formatCurrency(budget.budget_amount) + " used";

    overviewLimit.textContent = formatCurrency(budget.budget_amount);
    overviewPct.textContent = budget.usage_percentage + "% used";
    overviewFill.style.width = cappedWidth + "%";

    detailAmount.textContent = formatCurrency(budget.budget_amount);
    detailRem.textContent = remFormatted;
    detailPct.textContent = budget.usage_percentage + "%";
    detailFill.style.width = cappedWidth + "%";

    const budgetInput = document.getElementById("budget-amount");
    if (budgetInput && document.activeElement !== budgetInput) {
      budgetInput.value = Number(budget.budget_amount).toFixed(2);
    }

    if (budget.status === "exceeded") {
      budgetCard.classList.add("is-exceeded");
      overviewFill.className = "progress-fill is-exceeded";
      detailFill.className = "progress-fill is-exceeded";
      overviewBadge.textContent = "Budget Exceeded";
      overviewBadge.className = "status-pill status-exceeded";
      showAlert(
        budgetBanner,
        "Budget exceeded! You have spent " +
          formatCurrency(Math.abs(budget.remaining_budget)) +
          " over your monthly limit.",
        "error"
      );
    } else if (budget.status === "warning") {
      budgetCard.classList.add("is-warning");
      overviewFill.className = "progress-fill is-warning";
      detailFill.className = "progress-fill is-warning";
      overviewBadge.textContent = "Approaching Limit (" + budget.usage_percentage + "%)";
      overviewBadge.className = "status-pill status-warning";
      showAlert(
        budgetBanner,
        "Warning: You have used " +
          budget.usage_percentage +
          "% of your monthly budget (threshold: " +
          budget.warning_threshold +
          "%).",
        "warning"
      );
    } else {
      overviewFill.className = "progress-fill is-ok";
      detailFill.className = "progress-fill is-ok";
      overviewBadge.textContent = "On Track";
      overviewBadge.className = "status-pill status-ok";
      showAlert(
        budgetBanner,
        "On track! You still have " + remFormatted + " remaining for " + periodLabel + ".",
        "success"
      );
    }
  }

  function buildTransactionRow(tx, includeActions) {
    const tr = document.createElement("tr");

    const tdDate = document.createElement("td");
    tdDate.textContent = tx.transaction_date;
    tr.appendChild(tdDate);

    const tdCategory = document.createElement("td");
    tdCategory.textContent = tx.category_name;
    tr.appendChild(tdCategory);

    const tdDesc = document.createElement("td");
    tdDesc.textContent = tx.description || "—";
    tr.appendChild(tdDesc);

    const tdType = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = "type-badge type-" + tx.transaction_type;
    badge.textContent = tx.transaction_type;
    tdType.appendChild(badge);
    tr.appendChild(tdType);

    const tdAmount = document.createElement("td");
    tdAmount.className =
      "text-right amount-" + (tx.transaction_type === "income" ? "income" : "expense");
    const prefix = tx.transaction_type === "income" ? "+" : "-";
    tdAmount.textContent = prefix + formatCurrency(tx.amount);
    tr.appendChild(tdAmount);

    if (includeActions) {
      const tdActions = document.createElement("td");
      tdActions.className = "text-right";
      const wrap = document.createElement("div");
      wrap.className = "row-actions";

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "btn btn-secondary btn-sm";
      editBtn.textContent = "Edit";
      editBtn.addEventListener("click", function () {
        startEditingTransaction(tx);
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-ghost btn-sm";
      delBtn.textContent = "Delete";
      delBtn.addEventListener("click", function () {
        openDeleteModal(tx);
      });

      wrap.appendChild(editBtn);
      wrap.appendChild(delBtn);
      tdActions.appendChild(wrap);
      tr.appendChild(tdActions);
    }

    return tr;
  }

  function renderTransactionTables() {
    const recentBody = document.getElementById("recent-transactions-body");
    const fullBody = document.getElementById("transactions-table-body");
    const typeFilter = document.getElementById("tx-filter-type").value;

    recentBody.textContent = "";
    const recentRows = state.transactions.slice(0, 6);
    if (recentRows.length === 0) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 5;
      td.className = "empty-cell";
      td.textContent = "No transactions recorded for this month yet.";
      tr.appendChild(td);
      recentBody.appendChild(tr);
    } else {
      recentRows.forEach(function (tx) {
        recentBody.appendChild(buildTransactionRow(tx, false));
      });
    }

    fullBody.textContent = "";
    const filtered = typeFilter
      ? state.transactions.filter(function (tx) {
          return tx.transaction_type === typeFilter;
        })
      : state.transactions;

    if (filtered.length === 0) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 6;
      td.className = "empty-cell";
      td.textContent = "No matching transactions found for this month.";
      tr.appendChild(td);
      fullBody.appendChild(tr);
    } else {
      filtered.forEach(function (tx) {
        fullBody.appendChild(buildTransactionRow(tx, true));
      });
    }
  }

  /* ----------------------------------------------------------------
   * SVG Charts (Category Donut + Monthly Income vs Expense Bars)
   * ---------------------------------------------------------------- */
  function createSvgElement(tag, attrs) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.keys(attrs || {}).forEach(function (key) {
      el.setAttribute(key, String(attrs[key]));
    });
    return el;
  }

  function renderCategoryChart() {
    const container = document.getElementById("category-chart-container");
    const legend = document.getElementById("category-legend");
    const tableBody = document.getElementById("category-breakdown-body");

    container.textContent = "";
    legend.textContent = "";
    tableBody.textContent = "";

    const breakdown = (state.summary && state.summary.category_breakdown) || [];
    const totalExpenses = breakdown.reduce(function (acc, row) {
      return acc + Number(row.total_amount || 0);
    }, 0);

    if (breakdown.length === 0 || totalExpenses <= 0) {
      const emptyMsg = document.createElement("p");
      emptyMsg.className = "chart-empty";
      emptyMsg.textContent = "No expense transactions recorded for this month yet.";
      container.appendChild(emptyMsg);

      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 4;
      td.className = "empty-cell";
      td.textContent = "Add expense transactions to see category totals.";
      tr.appendChild(td);
      tableBody.appendChild(tr);
      return;
    }

    const svg = createSvgElement("svg", {
      viewBox: "0 0 260 260",
      width: "240",
      height: "240",
      role: "img",
      "aria-label": "Category-wise expense breakdown chart"
    });

    const cx = 130;
    const cy = 130;
    const radius = 92;
    const strokeWidth = 34;
    const circumference = 2 * Math.PI * radius;
    let offset = 0;

    breakdown.forEach(function (item, idx) {
      const amount = Number(item.total_amount);
      const fraction = amount / totalExpenses;
      const dashLen = fraction * circumference;
      const color = CHART_COLORS[idx % CHART_COLORS.length];

      const circle = createSvgElement("circle", {
        cx: cx,
        cy: cy,
        r: radius,
        fill: "transparent",
        stroke: color,
        "stroke-width": strokeWidth,
        "stroke-dasharray": dashLen + " " + (circumference - dashLen),
        "stroke-dashoffset": -offset,
        transform: "rotate(-90 " + cx + " " + cy + ")"
      });

      const title = createSvgElement("title", {});
      title.textContent =
        item.category_name +
        ": " +
        formatCurrency(amount) +
        " (" +
        (fraction * 100).toFixed(1) +
        "%)";
      circle.appendChild(title);
      svg.appendChild(circle);

      offset += dashLen;

      // Legend item
      const chip = document.createElement("span");
      chip.className = "legend-chip";
      const sw = document.createElement("i");
      sw.className = "swatch";
      sw.style.backgroundColor = color;
      const text = document.createElement("span");
      text.textContent = item.category_name + " (" + (fraction * 100).toFixed(0) + "%)";
      chip.appendChild(sw);
      chip.appendChild(text);
      legend.appendChild(chip);

      // Breakdown table row
      const tr = document.createElement("tr");
      const tdName = document.createElement("td");
      tdName.textContent = item.category_name;
      const tdCount = document.createElement("td");
      tdCount.className = "text-right";
      tdCount.textContent = String(item.transaction_count);
      const tdShare = document.createElement("td");
      tdShare.className = "text-right";
      tdShare.textContent = (fraction * 100).toFixed(1) + "%";
      const tdTotal = document.createElement("td");
      tdTotal.className = "text-right amount-expense";
      tdTotal.textContent = formatCurrency(amount);
      tr.appendChild(tdName);
      tr.appendChild(tdCount);
      tr.appendChild(tdShare);
      tr.appendChild(tdTotal);
      tableBody.appendChild(tr);
    });

    // Center total text inside donut
    const centerLabel = createSvgElement("text", {
      x: cx,
      y: cy - 6,
      "text-anchor": "middle",
      "font-size": "12",
      fill: "#475569"
    });
    centerLabel.textContent = "Expenses";
    svg.appendChild(centerLabel);

    const centerVal = createSvgElement("text", {
      x: cx,
      y: cy + 16,
      "text-anchor": "middle",
      "font-size": "16",
      "font-weight": "700",
      fill: "#0f172a"
    });
    centerVal.textContent = formatCurrency(totalExpenses);
    svg.appendChild(centerVal);

    container.appendChild(svg);
  }

  function renderMonthlyTrendChart() {
    const container = document.getElementById("monthly-chart-container");
    const subtitle = document.getElementById("trend-year-subtitle");
    container.textContent = "";

    const trend = (state.summary && state.summary.monthly_trend) || [];
    if (state.summary) {
      subtitle.textContent = "Income vs. Expenses across " + state.summary.year;
    }

    const maxVal = trend.reduce(function (m, row) {
      return Math.max(m, Number(row.income || 0), Number(row.expenses || 0));
    }, 0);

    if (maxVal <= 0) {
      const emptyMsg = document.createElement("p");
      emptyMsg.className = "chart-empty";
      emptyMsg.textContent = "No income or expense records found for this year yet.";
      container.appendChild(emptyMsg);
      return;
    }

    const width = 540;
    const height = 240;
    const padLeft = 48;
    const padRight = 14;
    const padTop = 16;
    const padBottom = 30;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;

    const svg = createSvgElement("svg", {
      viewBox: "0 0 " + width + " " + height,
      width: "100%",
      height: "240",
      role: "img",
      "aria-label": "Monthly income versus expenses bar chart"
    });

    // Horizontal grid lines (4 steps)
    for (let step = 0; step <= 4; step += 1) {
      const ratio = step / 4;
      const y = padTop + plotH - ratio * plotH;
      const line = createSvgElement("line", {
        x1: padLeft,
        y1: y,
        x2: width - padRight,
        y2: y,
        stroke: "#e2e8f0",
        "stroke-width": "1"
      });
      svg.appendChild(line);

      const label = createSvgElement("text", {
        x: padLeft - 6,
        y: y + 4,
        "text-anchor": "end",
        "font-size": "10",
        fill: "#64748b"
      });
      const tickVal = Math.round(maxVal * ratio);
      label.textContent = tickVal >= 1000 ? "$" + (tickVal / 1000).toFixed(1) + "k" : "$" + tickVal;
      svg.appendChild(label);
    }

    const groupW = plotW / trend.length;
    const barW = Math.max(6, Math.min(13, groupW * 0.34));

    trend.forEach(function (item, idx) {
      const groupCenter = padLeft + idx * groupW + groupW / 2;
      const incH = (Number(item.income) / maxVal) * plotH;
      const expH = (Number(item.expenses) / maxVal) * plotH;

      const incRect = createSvgElement("rect", {
        x: groupCenter - barW - 1,
        y: padTop + plotH - incH,
        width: barW,
        height: Math.max(0, incH),
        rx: 2,
        fill: "#059669"
      });
      const incTitle = createSvgElement("title", {});
      incTitle.textContent = item.label + " Income: " + formatCurrency(item.income);
      incRect.appendChild(incTitle);
      svg.appendChild(incRect);

      const expRect = createSvgElement("rect", {
        x: groupCenter + 1,
        y: padTop + plotH - expH,
        width: barW,
        height: Math.max(0, expH),
        rx: 2,
        fill: "#ef4444"
      });
      const expTitle = createSvgElement("title", {});
      expTitle.textContent = item.label + " Expenses: " + formatCurrency(item.expenses);
      expRect.appendChild(expTitle);
      svg.appendChild(expRect);

      const xText = createSvgElement("text", {
        x: groupCenter,
        y: height - 10,
        "text-anchor": "middle",
        "font-size": "10",
        fill: "#475569"
      });
      xText.textContent = item.label;
      svg.appendChild(xText);
    });

    container.appendChild(svg);
  }

  /* ----------------------------------------------------------------
   * Transaction Form, Custom Category, Budget Form & Delete Modal
   * ---------------------------------------------------------------- */
  function resetTransactionForm() {
    document.getElementById("tx-edit-id").value = "";
    document.getElementById("tx-form-title").textContent = "Add Transaction";
    document.getElementById("tx-submit-btn").textContent = "Save Transaction";
    document.getElementById("tx-cancel-edit").classList.add("hidden");
    document.getElementById("tx-amount").value = "";
    document.getElementById("tx-description").value = "";
    document.getElementById("tx-date").value = new Date().toISOString().slice(0, 10);
    hideAlert(document.getElementById("tx-form-alert"));
  }

  function startEditingTransaction(tx) {
    switchTab("transactions");
    document.getElementById("tx-edit-id").value = String(tx.transaction_id);
    document.getElementById("tx-form-title").textContent = "Edit Transaction";
    document.getElementById("tx-submit-btn").textContent = "Update Transaction";
    document.getElementById("tx-cancel-edit").classList.remove("hidden");

    document.getElementById("tx-type").value = tx.transaction_type;
    populateCategoryDropdown(tx.category_id);
    document.getElementById("tx-amount").value = Number(tx.amount).toFixed(2);
    document.getElementById("tx-date").value = tx.transaction_date;
    document.getElementById("tx-description").value = tx.description || "";
    hideAlert(document.getElementById("tx-form-alert"));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function openDeleteModal(tx) {
    state.pendingDeleteId = tx.transaction_id;
    document.getElementById("delete-modal-desc").textContent =
      "Delete " +
      tx.transaction_type +
      " of " +
      formatCurrency(tx.amount) +
      " (" +
      tx.category_name +
      " on " +
      tx.transaction_date +
      ")? All totals will update immediately.";
    document.getElementById("delete-modal").classList.remove("hidden");
  }

  function closeDeleteModal() {
    state.pendingDeleteId = null;
    document.getElementById("delete-modal").classList.add("hidden");
  }

  async function refreshDashboardData() {
    const globalStatus = document.getElementById("global-status");
    const query = "?month=" + state.month + "&year=" + state.year;

    try {
      const [txRes, sumRes] = await Promise.all([
        apiFetch("/api/transactions" + query),
        apiFetch("/api/analytics/summary" + query)
      ]);
      state.transactions = txRes.transactions || [];
      state.summary = sumRes;

      renderSummaryAndBudget();
      renderTransactionTables();
      renderCategoryChart();
      renderMonthlyTrendChart();
    } catch (err) {
      showAlert(globalStatus, err.message, "error");
    }
  }

  async function initDashboardPage() {
    const globalStatus = document.getElementById("global-status");
    const filterMonth = document.getElementById("filter-month");
    const filterYear = document.getElementById("filter-year");
    const budgetMonth = document.getElementById("budget-month");
    const budgetYear = document.getElementById("budget-year");

    populateMonthYearSelect(filterMonth, filterYear, state.month, state.year);
    populateMonthYearSelect(budgetMonth, budgetYear, state.month, state.year);
    document.getElementById("tx-date").value = new Date().toISOString().slice(0, 10);

    try {
      const [meRes, catRes] = await Promise.all([
        apiFetch("/api/auth/me"),
        apiFetch("/api/categories")
      ]);
      state.user = meRes.user;
      state.categories = catRes.categories || [];
      document.getElementById("user-name-label").textContent = state.user.name;
      populateCategoryDropdown();
    } catch (err) {
      showAlert(globalStatus, err.message, "error");
      return;
    }

    await refreshDashboardData();

    // Navigation tabs & jump buttons
    document.querySelectorAll(".nav-tab").forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchTab(btn.dataset.tab);
      });
    });

    document.querySelectorAll("[data-jump-tab]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchTab(btn.dataset.jumpTab);
      });
    });

    document.getElementById("quick-add-expense").addEventListener("click", function () {
      resetTransactionForm();
      document.getElementById("tx-type").value = "expense";
      populateCategoryDropdown();
      switchTab("transactions");
      document.getElementById("tx-amount").focus();
    });

    document.getElementById("quick-add-income").addEventListener("click", function () {
      resetTransactionForm();
      document.getElementById("tx-type").value = "income";
      populateCategoryDropdown();
      switchTab("transactions");
      document.getElementById("tx-amount").focus();
    });

    // Month / Year period switcher
    function onPeriodChange() {
      state.month = Number(filterMonth.value);
      state.year = Number(filterYear.value);
      budgetMonth.value = String(state.month);
      budgetYear.value = String(state.year);
      refreshDashboardData();
    }

    filterMonth.addEventListener("change", onPeriodChange);
    filterYear.addEventListener("change", onPeriodChange);

    // Logout
    document.getElementById("logout-btn").addEventListener("click", async function () {
      try {
        await apiFetch("/api/auth/logout", { method: "POST" });
      } finally {
        window.location.href = "/login";
      }
    });

    // Transaction type & filter
    document.getElementById("tx-type").addEventListener("change", function () {
      populateCategoryDropdown();
    });
    document.getElementById("tx-filter-type").addEventListener("change", renderTransactionTables);
    document.getElementById("tx-cancel-edit").addEventListener("click", resetTransactionForm);

    // Custom category toggle & save
    const customBox = document.getElementById("custom-category-box");
    document.getElementById("toggle-custom-cat").addEventListener("click", function () {
      customBox.classList.toggle("hidden");
    });

    document.getElementById("save-custom-cat").addEventListener("click", async function () {
      const txAlert = document.getElementById("tx-form-alert");
      const nameInput = document.getElementById("custom-cat-name");
      const catName = nameInput.value.trim();
      const catType = document.getElementById("tx-type").value;

      if (!catName) {
        showAlert(txAlert, "Please enter a name for the custom category.", "error");
        return;
      }

      try {
        const res = await apiFetch("/api/categories", {
          method: "POST",
          body: JSON.stringify({ category_name: catName, category_type: catType })
        });
        state.categories.push(res.category);
        populateCategoryDropdown(res.category.category_id);
        nameInput.value = "";
        customBox.classList.add("hidden");
        showAlert(txAlert, "Custom category added.", "success");
      } catch (err) {
        showAlert(txAlert, err.message, "error");
      }
    });

    // Add / Edit Transaction submit
    document.getElementById("transaction-form").addEventListener("submit", async function (event) {
      event.preventDefault();
      const txAlert = document.getElementById("tx-form-alert");
      hideAlert(txAlert);

      const editId = document.getElementById("tx-edit-id").value;
      const submitBtn = document.getElementById("tx-submit-btn");
      const payload = {
        transaction_type: document.getElementById("tx-type").value,
        category_id: Number(document.getElementById("tx-category").value),
        amount: document.getElementById("tx-amount").value,
        transaction_date: document.getElementById("tx-date").value,
        description: document.getElementById("tx-description").value.trim()
      };

      if (!payload.category_id) {
        showAlert(txAlert, "Please select a category.", "error");
        return;
      }
      if (!payload.amount || Number(payload.amount) <= 0) {
        showAlert(txAlert, "Amount must be greater than zero.", "error");
        return;
      }
      if (!payload.transaction_date) {
        showAlert(txAlert, "Please choose a valid transaction date.", "error");
        return;
      }

      submitBtn.disabled = true;
      submitBtn.textContent = editId ? "Updating..." : "Saving...";
      try {
        if (editId) {
          await apiFetch("/api/transactions/" + editId, {
            method: "PUT",
            body: JSON.stringify(payload)
          });
          showAlert(txAlert, "Transaction updated successfully.", "success");
        } else {
          await apiFetch("/api/transactions", {
            method: "POST",
            body: JSON.stringify(payload)
          });
          showAlert(txAlert, "Transaction saved to database.", "success");
        }

        // Switch view period if user logged transaction in a different month
        const parts = payload.transaction_date.split("-");
        const txYear = Number(parts[0]);
        const txMonth = Number(parts[1]);
        if (txMonth !== state.month || txYear !== state.year) {
          state.month = txMonth;
          state.year = txYear;
          filterMonth.value = String(txMonth);
          filterYear.value = String(txYear);
          budgetMonth.value = String(txMonth);
          budgetYear.value = String(txYear);
        }

        resetTransactionForm();
        showAlert(
          txAlert,
          editId ? "Transaction updated successfully." : "Transaction saved to database.",
          "success"
        );
        await refreshDashboardData();
      } catch (err) {
        showAlert(txAlert, err.message, "error");
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = document.getElementById("tx-edit-id").value
          ? "Update Transaction"
          : "Save Transaction";
      }
    });

    // Save Monthly Budget submit
    document.getElementById("budget-form").addEventListener("submit", async function (event) {
      event.preventDefault();
      const budgetAlert = document.getElementById("budget-form-alert");
      hideAlert(budgetAlert);

      const submitBtn = document.getElementById("budget-submit-btn");
      const m = Number(budgetMonth.value);
      const y = Number(budgetYear.value);
      const amt = document.getElementById("budget-amount").value;

      if (amt === "" || Number(amt) < 0) {
        showAlert(budgetAlert, "Budget amount must be 0 or greater.", "error");
        return;
      }

      submitBtn.disabled = true;
      submitBtn.textContent = "Saving...";
      try {
        await apiFetch("/api/budgets", {
          method: "POST",
          body: JSON.stringify({ month: m, year: y, budget_amount: amt })
        });
        state.month = m;
        state.year = y;
        filterMonth.value = String(m);
        filterYear.value = String(y);
        showAlert(budgetAlert, "Monthly budget saved successfully.", "success");
        await refreshDashboardData();
      } catch (err) {
        showAlert(budgetAlert, err.message, "error");
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Save Monthly Budget";
      }
    });

    // Delete modal controls
    document.getElementById("cancel-delete-btn").addEventListener("click", closeDeleteModal);
    document.getElementById("confirm-delete-btn").addEventListener("click", async function () {
      if (!state.pendingDeleteId) return;
      const confirmBtn = document.getElementById("confirm-delete-btn");
      confirmBtn.disabled = true;
      confirmBtn.textContent = "Deleting...";
      try {
        await apiFetch("/api/transactions/" + state.pendingDeleteId, {
          method: "DELETE"
        });
        closeDeleteModal();
        showAlert(globalStatus, "Transaction deleted and totals recalculated.", "success");
        await refreshDashboardData();
      } catch (err) {
        closeDeleteModal();
        showAlert(globalStatus, err.message, "error");
      } finally {
        confirmBtn.disabled = false;
        confirmBtn.textContent = "Delete";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (document.body.classList.contains("auth-page")) {
      initAuthPages();
    } else if (document.body.classList.contains("app-page")) {
      initDashboardPage();
    }
  });
})();
