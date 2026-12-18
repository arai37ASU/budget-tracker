import matplotlib

matplotlib.use("Agg")  # write files only, no window
import matplotlib.pyplot as plt
import pandas as pd


BLUE = "#257de0"
ORANGE = "#f47230"
RED = "#dc3c3d"
GRAY = "#b4b4b4"
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"


def style(ax):
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def budget_usage_chart(bva, months, path):
    df = bva.iloc[::-1]  # matplotlib draws the first row at the bottom
    spent = df["actual"] / df["annual_budget"] * 100
    on_order = df["encumbered"] / df["annual_budget"] * 100

    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.barh(df["account_name"], spent, height=0.55, color=BLUE, edgecolor="white", linewidth=2, label="Spent")
    ax.barh(df["account_name"], on_order, left=spent, height=0.55, color=ORANGE,
            edgecolor="white", linewidth=2, label="Open purchase orders")

    ax.axvline(100, color=INK, linewidth=1)
    elapsed = months / 12 * 100
    ax.axvline(elapsed, color=MUTED, linewidth=1, linestyle="--")
    ax.text(elapsed, len(df) - 0.35, f" {months} of 12 months gone", color=MUTED, fontsize=9, va="bottom")

    for y, (pct, status) in enumerate(zip(df["percent_used"], df["status"])):
        label = f"{pct:.0f}%" + ("  over budget" if status == "Over budget" else "")
        ax.text(pct + 1.5, y, label, va="center", fontsize=9,
                color=RED if status == "Over budget" else INK,
                fontweight="bold" if status == "Over budget" else "normal")

    style(ax)
    ax.set_xlim(0, 125)
    ax.set_xlabel("% of annual budget", color=MUTED)
    ax.set_title("Budget committed so far (spent + open POs)", loc="left", color=INK, fontsize=12, pad=22)
    ax.legend(loc="lower right", frameon=False, fontsize=9, labelcolor=MUTED)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def forecast_chart(forecast, path):
    df = forecast.iloc[::-1]
    pct = df["projected_year_end"] / df["annual_budget"] * 100
    colors = [RED if over else GRAY for over in df["projected_overspend"]]

    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.barh(df["account_name"], pct, height=0.55, color=colors)
    ax.axvline(100, color=INK, linewidth=1)
    ax.text(100, len(df) - 0.35, " budget", color=INK, fontsize=9, va="bottom")

    for y, (p, over, variance) in enumerate(zip(pct, df["projected_overspend"], df["projected_variance"])):
        label = f"{p:.0f}%"
        if over:
            label += f"  over by ${-variance:,.0f}"
        ax.text(p + 1.5, y, label, va="center", fontsize=9, color=RED if over else INK,
                fontweight="bold" if over else "normal")

    style(ax)
    ax.set_xlim(0, 150)
    ax.set_xlabel("Projected year-end spending, % of budget", color=MUTED)
    ax.set_title("Year-end forecast at the current monthly pace", loc="left", color=INK, fontsize=12, pad=22)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def monthly_trend_chart(ledger, accounts, budget, fy_start, months, account_ids, path):
    budgets = budget.set_index("account_id")["annual_budget"]
    names = accounts.set_index("account_id")["account_name"]
    fiscal_month = (ledger["date"].dt.year - fy_start.year) * 12 + ledger["date"].dt.month - fy_start.month + 1

    fig, axes = plt.subplots(1, len(account_ids), figsize=(9, 3.8), squeeze=False)
    for ax, account in zip(axes[0], account_ids):
        rows = ledger[ledger["account_id"] == account]
        net = rows["debit"] - rows["credit"]
        monthly = net.groupby(fiscal_month[rows.index]).sum().reindex(range(1, months + 1), fill_value=0)
        cumulative = monthly.cumsum()
        annual = budgets[account]

        # budget pace: an even share of the budget each month
        ax.plot([0, 12], [0, annual], color=MUTED, linewidth=1, linestyle="--")
        ax.text(8, annual * 8 / 12, "  even pace", color=MUTED, fontsize=8, va="top")
        ax.axhline(annual, color=INK, linewidth=1)
        ax.text(0.2, annual, "budget", color=INK, fontsize=8, va="bottom")

        ax.plot([0] + list(cumulative.index), [0] + list(cumulative), color=BLUE, linewidth=2, marker="o", markersize=4)
        projected = cumulative.iloc[-1] / months * 12
        ax.plot([months, 12], [cumulative.iloc[-1], projected], color=RED, linewidth=2, linestyle=":")
        ax.text(12, projected, f"${projected / 1000:,.0f}k", color=RED, fontsize=9, ha="right", va="bottom")

        style(ax)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_xlim(0, 12.3)
        ax.set_ylim(0, max(projected, annual) * 1.15)
        ax.set_xticks([0, 3, 6, 9, 12], ["Jul 1", "Oct", "Jan", "Apr", "Jun 30"])
        ax.yaxis.set_major_formatter(lambda v, _: f"${v / 1000:,.0f}k")
        ax.set_title(f"{names[account]} (budget ${annual / 1000:,.0f}k)", loc="left", color=INK, fontsize=10)

    fig.suptitle("Cumulative spending: actual (blue) and projected (red dotted)", x=0.01, ha="left",
                 color=INK, fontsize=12)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def write_charts(ledger, accounts, budget, bva, forecast, fy_start, months, folder):
    folder.mkdir(parents=True, exist_ok=True)
    budget_usage_chart(bva, months, folder / "budget_usage.png")
    forecast_chart(forecast, folder / "year_end_forecast.png")
    flagged = list(forecast.loc[forecast["projected_overspend"], "account_id"])
    if flagged:
        monthly_trend_chart(ledger, accounts, budget, fy_start, months, flagged[:2], folder / "monthly_trend.png")
