# Does a high press concede fewer chances? An A/B test on Premier League 2015/16

**TL;DR.** Team-matches with a high press (PPDA below the league median) conceded **16% less non-penalty xG**
than the rest (1.08 vs 1.29 per match, p < 0.001). But "pressing" was not randomly assigned. Better teams press more.
Once team strength, opponent and venue are controlled for, the effect halves to **−0.11 xG** (95% CI −0.20 to −0.02).
When a team presses harder than its *own* usual level, the effect is **−0.06 xG** and no longer significant.
High-press matches also did not win more often (36.8% vs 35.0%, p = 0.65).

![High press vs lower press](figures/pressing_ab_test.png)

---

## 1. Question

Coaches and analysts often say that pressing high "protects the defence": if the opponent can't build out,
they can't create chances. The question for this test:

> Do teams that press high concede fewer good chances than teams that don't?

The business framing: a club deciding whether to invest in a pressing-based playing model
(recruitment, conditioning, coaching time) wants to know whether pressing itself reduces chances conceded,
or whether good teams just happen to press.

## 2. Data

- **Source:** [StatsBomb open data](https://github.com/statsbomb/open-data), Premier League 2015/16.
  This is a full season: 380 matches, 20 teams, about 3,500 events per match.
- **Unit:** one row per team per match, so **760 team-matches** (`data/team_matches.csv`).
- **Sanity check:** points rebuilt from the match scores match the real final table
  (Leicester 81, Arsenal 71, Tottenham 70, Aston Villa 17).

### Pressing metric: PPDA

PPDA (passes allowed per defensive action) is the standard measure of pressing intensity:

```
PPDA = opponent passes in their own defensive 60% of the pitch
       / my tackles + interceptions + fouls in that same zone
```

Lower PPDA means a more intense press. Pressures are left out, as in the classic definition.
Because challenges and blocks are not counted either, values run a bit higher than some public PPDA tables
(league median here is 15.2). The ranking still looks right: Man United, Liverpool, Tottenham and Man City
press the most; Aston Villa, West Brom and Swansea the least.

### Outcome metric

**Non-penalty expected goals conceded (npxG against)** per match, from StatsBomb's shot-level xG.
xG is a better primary metric than goals conceded because it is far less noisy over one match.
Penalties are left out because they say little about open-play pressing.

## 3. Method

| Item | Choice |
|---|---|
| Group A ("treatment") | High press: team-match PPDA below the league median (15.2), n = 380 |
| Group B ("control") | Lower press: PPDA at or above the median, n = 380 |
| Hypothesis | H0: mean npxG conceded is the same. H1: it differs (two-sided) |
| Primary test | Welch's t-test (unequal variances), α = 0.05; bootstrap CI (10,000 resamples) as a check |
| Secondary test | Chi-square test on win rate |
| Sample size check | With 380 per group, 80% power, α = 0.05, the smallest detectable difference is **0.135 xG** (about 10% of group B's mean) |
| Balance check | Compare the groups on team strength, opponent strength and home share |
| Adjusted models | OLS with team, opponent and home fixed effects; SEs clustered by match |
| Within-team version | A = matches where a team pressed harder than its own season median |

The sample-size check matters: it tells us up front that this season of data can only see effects of
about a tenth of a goal or more. A smaller real effect could exist and go undetected.

## 4. Result

### Raw A/B comparison

| Metric | A: high press | B: lower press | Difference | 95% CI | p-value |
|---|---|---|---|---|---|
| npxG conceded / match | 1.078 | 1.290 | **−0.212 (−16.4%)** | −0.305 to −0.119 | 9.3e−06 |
| Win rate | 36.8% | 35.0% | +1.8 pts | | 0.65 (chi-square) |

Bootstrap CI for the xG difference: −0.303 to −0.118, which matches the t-test. Effect size: Cohen's d = −0.32 (small to moderate).

### The balance check fails

In a real A/B test, random assignment makes the two groups look alike before the treatment.
Here they don't:

| | A: high press | B: lower press |
|---|---|---|
| Team strength (season npxG difference per match) | **+0.10** | **−0.10** |
| Opponent strength | −0.05 | +0.05 |
| Home share | 50.5% | 49.5% |

High-press matches are played by stronger teams against slightly weaker opponents.
Both of those reduce chances conceded on their own, so the raw −0.21 overstates what pressing does.

### Adjusted estimates

| Model | Effect on npxG conceded | 95% CI | p-value |
|---|---|---|---|
| Naive A vs B | −0.212 | −0.305 to −0.119 | < 0.001 |
| + team, opponent and home fixed effects | **−0.110** | −0.200 to −0.021 | 0.016 |
| Within-team (press above own norm) | −0.063 | −0.149 to 0.024 | 0.16 |

About half of the raw effect is explained by *who* presses and *who they play*.
The rest is still there after adjustment, but it is smaller than the test's minimum detectable effect
in the within-team version, so that version can't confirm it.

## 5. Decision

**Recommendation:** pressing is associated with conceding fewer chances, but the size of the benefit is
about **0.1 xG per match, not 0.2**. That is roughly 4 fewer expected goals conceded over a 38-game season.
It is worth having, but it should not be the main reason to rebuild a squad around pressing.
In this season, pressing did not translate into a higher win rate.

If I were advising a club, I'd say:

1. Don't use the raw comparison. It credits pressing for what is really squad quality.
2. Treat pressing as a modest defensive gain. Judge it together with what it costs (fatigue, space behind the line)
   and what it adds going forward (high turnovers, shots after regains), which this test didn't measure.
3. Get a cleaner estimate before investing: more seasons, and a test closer to a real experiment
   (for example, a coach's planned change in pressing height, compared before and after against similar teams).

### Caveats

- **This is not a randomized experiment.** It's an observational comparison set up like an A/B test.
  Fixed effects remove fixed differences between teams, not everything.
- **Reverse causality from game state.** A team that is losing tends to press more, and a team that is winning sits deeper.
  Match-level PPDA mixes intent with scoreline. A minute-by-minute version split by game state would help.
- **PPDA depends on the opponent.** A team that keeps the ball gives the presser fewer chances to press.
- **One season, one league.** 2015/16 was an unusual season (Leicester won the league with a low press).
- **xG model.** Results rely on StatsBomb's xG. Another provider's model could shift the numbers a little.

---

## Reproduce

```bash
pip install -r requirements.txt
python build_dataset.py   # downloads 380 event files (~1.1 GB) into cache/, writes data/team_matches.csv
python analysis.py        # prints results, writes results.json and figures/pressing_ab_test.png
```

`data/team_matches.csv` is committed, so `analysis.py` runs without the download.

Data: StatsBomb open data, used under the [StatsBomb public data user agreement](https://github.com/statsbomb/open-data/blob/master/LICENSE.pdf).
