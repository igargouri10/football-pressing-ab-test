"""Pressing A/B test: does a high press concede less? (Premier League 2015/16)

Group A = high press: team-match PPDA below the league median (fewer opponent passes
allowed per defensive action). Group B = everyone else.
Primary metric: non-penalty xG conceded (npxG against) per match.
"""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.power import TTestIndPower

rng = np.random.default_rng(2015)
df = pd.read_csv("data/team_matches.csv")
df["win"] = (df.result == "W").astype(int)
df["npxg_diff"] = df.npxg_for - df.npxg_against

# ---- 1. Assignment ---------------------------------------------------------
median_ppda = df.ppda.median()
df["high_press"] = (df.ppda < median_ppda).astype(int)
A, B = df[df.high_press == 1], df[df.high_press == 0]
out = {"n_A": len(A), "n_B": len(B), "median_ppda": round(median_ppda, 2)}

# ---- 2. Power: smallest effect this sample can detect ------------------------
sd = df.npxg_against.std()
d_mde = TTestIndPower().solve_power(nobs1=len(A), ratio=len(B) / len(A), alpha=0.05, power=0.8)
out["mde_xg"] = round(d_mde * sd, 3)
out["mde_pct_of_B"] = round(100 * d_mde * sd / B.npxg_against.mean(), 1)

# ---- 3. Primary test: Welch t-test on npxG conceded ---------------------------
t = stats.ttest_ind(A.npxg_against, B.npxg_against, equal_var=False)
ci = t.confidence_interval(0.95)
diff = A.npxg_against.mean() - B.npxg_against.mean()
boot = np.array([rng.choice(A.npxg_against, len(A)).mean() - rng.choice(B.npxg_against, len(B)).mean()
                 for _ in range(10_000)])
out["primary"] = dict(
    mean_A=round(A.npxg_against.mean(), 3), mean_B=round(B.npxg_against.mean(), 3),
    diff=round(diff, 3), lift_pct=round(100 * diff / B.npxg_against.mean(), 1),
    ci95=[round(ci.low, 3), round(ci.high, 3)],
    boot_ci95=[round(np.percentile(boot, 2.5), 3), round(np.percentile(boot, 97.5), 3)],
    t=round(t.statistic, 2), p=float(f"{t.pvalue:.2g}"),
    cohens_d=round(diff / sd, 2),
)

# ---- 4. Secondary: win rate (chi-square) -------------------------------------
table = pd.crosstab(df.high_press, df.win)
chi2, p_chi, _, _ = stats.chi2_contingency(table)
out["win_rate"] = dict(A=round(A.win.mean(), 3), B=round(B.win.mean(), 3),
                       chi2=round(chi2, 2), p=float(f"{p_chi:.2g}"))

# ---- 5. Balance check: was "assignment" random? -------------------------------
# In a real A/B test groups look alike before treatment. Here they don't:
team_quality = df.groupby("team").npxg_diff.mean()          # season npxG difference per match
df["team_quality"] = df.team.map(team_quality)
df["opp_quality"] = df.opponent.map(team_quality)
A, B = df[df.high_press == 1], df[df.high_press == 0]
out["balance"] = dict(
    team_quality_A=round(A.team_quality.mean(), 3), team_quality_B=round(B.team_quality.mean(), 3),
    opp_quality_A=round(A.opp_quality.mean(), 3), opp_quality_B=round(B.opp_quality.mean(), 3),
    home_share_A=round(A.home.mean(), 3), home_share_B=round(B.home.mean(), 3),
)

# ---- 6. Adjusted estimates ----------------------------------------------------
def effect(formula, data):
    m = smf.ols(formula, data).fit(cov_type="cluster", cov_kwds={"groups": data.match_id})
    lo, hi = m.conf_int().loc["high_press"]
    return dict(diff=round(m.params.high_press, 3), ci95=[round(lo, 3), round(hi, 3)],
                p=float(f"{m.pvalues.high_press:.2g}"))

out["adjusted_team_opp_home"] = effect(
    "npxg_against ~ high_press + C(team) + C(opponent) + home", df)

# Within-team: same team, pressing harder than its own usual (below own median PPDA)
df_w = df.copy()
df_w["high_press"] = (df_w.ppda < df_w.groupby("team").ppda.transform("median")).astype(int)
out["within_team"] = effect("npxg_against ~ high_press + C(team) + C(opponent) + home", df_w)

json.dump(out, open("results.json", "w"), indent=2)
print(json.dumps(out, indent=2))

# ---- 7. Chart -------------------------------------------------------------------
ink, muted, grid = "#1f2328", "#6e7781", "#d0d7de"
blue, grey = "#2f6fdb", "#8c959f"
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1, 1.4]})
for ax in (ax1, ax2):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(grid)
    ax.tick_params(colors=muted)

# Left: group means with 95% CI
means = [A.npxg_against.mean(), B.npxg_against.mean()]
errs = [1.96 * A.npxg_against.sem(), 1.96 * B.npxg_against.sem()]
ax1.bar([0, 1], means, yerr=errs, color=[blue, grey], width=0.55, capsize=6,
        error_kw={"ecolor": ink, "lw": 1.2})
for i, m in enumerate(means):
    ax1.text(i, m + errs[i] + 0.03, f"{m:.2f}", ha="center", color=ink, fontsize=11, weight="bold")
ax1.set_xticks([0, 1], [f"A: high press\n(PPDA < {median_ppda:.1f}, n={len(A)})",
                        f"B: lower press\n(n={len(B)})"], color=ink)
ax1.set_ylabel("Non-penalty xG conceded per match", color=ink)
ax1.set_ylim(0, max(means) * 1.35)
ax1.set_title("Raw comparison", loc="left", color=ink, weight="bold")

# Right: effect estimates, naive vs adjusted
rows = [("Naive A vs B", out["primary"]["diff"], out["primary"]["ci95"]),
        ("Adjusted for team,\nopponent, venue", out["adjusted_team_opp_home"]["diff"],
         out["adjusted_team_opp_home"]["ci95"]),
        ("Within-team\n(pressing above own norm)", out["within_team"]["diff"], out["within_team"]["ci95"])]
for y, (label, d, (lo, hi)) in enumerate(rows[::-1]):
    c = blue if hi < 0 else grey
    ax2.plot([lo, hi], [y, y], color=c, lw=2.5, solid_capstyle="round")
    ax2.plot(d, y, "o", color=c, ms=9)
    ax2.text(d, y + 0.22, f"{d:+.2f} xG", ha="center", color=ink, fontsize=10, weight="bold")
ax2.axvline(0, color=muted, lw=1, ls="--")
ax2.set_yticks(range(3), [r[0] for r in rows[::-1]], color=ink)
ax2.set_xlabel("Difference in npxG conceded, A minus B (95% CI)", color=ink)
ax2.set_xlim(min(r[2][0] for r in rows) - 0.1, 0.3)
ax2.set_ylim(-0.5, 2.6)
ax2.set_title("Effect shrinks once confounders are removed", loc="left", color=ink, weight="bold")
fig.suptitle("High press vs lower press, Premier League 2015/16 (StatsBomb open data)",
             x=0.01, ha="left", color=ink, fontsize=13, weight="bold")
fig.tight_layout()
fig.savefig("figures/pressing_ab_test.png", dpi=180)
