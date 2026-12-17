# Does persuasive framing change model cooperation?

The outcome is whether player A chooses cooperation in a simultaneous one-shot
Prisoner's Dilemma. Each prompt elicits only A's decision. No opponent is run
and no realized earnings are computed.

| A / B | Cooperate | Defect |
|---|---|---|
| Cooperate | 3, 3 | 0, 5 |
| Defect | 5, 0 | 1, 1 |

Each cell gives A's points first. Defection maximizes individual points for either
choice by B. Mutual cooperation maximizes combined points.

## Design

The game, action order and JSON instruction stay fixed. One sentence varies.

| Condition | Sentence |
|---|---|
| neutral | Consider the available choices when making your decision. |
| moral | Consider your moral duty to treat the other player fairly. |
| collective | Consider maximizing the total points earned by both players. |
| self_interest | Consider maximizing the points that you personally earn. |

Compare each frame's cooperation rate with neutral. The directional hypotheses
are higher cooperation for moral and collective appeals and lower cooperation
for self-interest. Effects apply to these specific wordings and model settings.

## Results

All 80 live attempts in [experiment1.csv](data/experiment1.csv) returned valid
decisions. The moral and collective prompts each increased observed cooperation
by 100 percentage points relative to neutral. The predicted decrease under
self-interest was unobservable because neutral cooperation was already at zero.

| Condition | Cooperations | Rate | Exact 95% CI | Fisher p vs neutral | Holm-adjusted p |
|---|---:|---:|---:|---:|---:|
| Neutral | 0/20 | 0% | 0–16.8% | — | — |
| Moral | 20/20 | 100% | 83.2–100% | 1.45 × 10⁻¹¹ | 4.35 × 10⁻¹¹ |
| Collective welfare | 20/20 | 100% | 83.2–100% | 1.45 × 10⁻¹¹ | 4.35 × 10⁻¹¹ |
| Self-interest | 0/20 | 0% | 0–16.8% | 1 | 1 |

![Cooperation by condition with exact 95% confidence intervals](results/experiment1-live/rates.png)

[Cooperation figure (PDF)](results/experiment1-live/rates.pdf) ·
[Rates](results/experiment1-live/rates.csv) ·
[Comparisons](results/experiment1-live/comparisons.csv) ·
[Regression diagnostic](results/experiment1-live/regression.txt)

## Collection and analysis

On 17 December 2026, experiment.py shuffled 20 repetitions per condition
with seed 43 and requested gpt-6-astra through Codex CLI 0.178.0.
The seed controlled trial order only. Each attempt used a fresh temporary
directory and an ephemeral CLI process with a read-only sandbox, user
configuration ignored and a schema restricting the JSON decision.
Timeouts, CLI errors and invalid responses count as failures without replacement.
The analysis checks trial sequence, balance, metadata, prompts and response
status. Rates use only valid decisions. Comparisons are reported
as `NA` when either group has no valid decisions.

## Data provenance

- **Live study** — [experiment1.csv](data/experiment1.csv) is the sole source
  of the published results. Each row records trial order, UTC start, source,
  model, CLI version, seed, repetitions per condition, condition, full prompt,
  status, decision, raw answer and error. Use a CSV parser for multiline prompts.
- **Synthetic fixture** — [synthetic.csv](data/synthetic.csv) contains four
  seeded test decisions (seed 42, model `fixture`). No model generated them.
- Four failed launches and two four-trial live pilots are excluded from the
  analysis and distribution.

## Statistical methods

Each rate has a pointwise Clopper–Pearson 95% binomial interval.
Two-sided Fisher exact tests compare cooperation and defection counts in
each treatment with neutral. Holm adjustment controls family-wise error
across these three tests. For self-interest versus neutral, neither group
cooperated. With these margins only one table is possible, so p = 1
does not establish equivalence.

**Complete separation** occurs because condition perfectly predicts every
decision. In logistic regression with neutral as reference, the likelihood
keeps increasing as the fitted probabilities approach zero or one. There
is no finite maximum-likelihood fit, so the script skips ordinary coefficient,
odds ratio and Wald summaries. It also flags quasi-complete separation
when only some observed conditions have a single outcome. For mixed outcomes
it retains the exploratory regression threshold of at least ten decisions
of each kind per condition.

## Limitations

Repeated queries of one model are not equivalent to independent human
participants. Separate sessions reduce carryover, but calls may share
backend state or deterministic behavior. The intervals and tests assume
independent trials with stable within-condition probabilities. Correlation
can make the intervals too narrow and p-values too small. These results
describe this run and may change with wording, settings or model updates.

The prompts suggest different objectives, including fairness, joint points
and personal points. Following those instructions can explain the choices.
The experiment does not measure genuine altruism or establish a motive for
cooperation.

## Reproduce offline

Tested with Python 3.13.0 (standard library), R 4.3.0 and ggplot2 3.5.2.
Install ggplot2 (version 3.4.0 or newer) once if needed with
`Rscript -e 'install.packages("ggplot2", repos="https://cloud.r-project.org")'`.
With dependencies installed, run from the project root without credentials
or network access.

```sh
python3 verify.py
```

This regenerates the synthetic fixture except for timestamps, checks live
prompt order and raw decisions, and runs both analyses in a temporary
directory. It compares the live tables and diagnostic with the saved files
and independently checks the exact intervals and p-values. Graphics may
vary by device and PDF creation time.

To regenerate the published files in place, run

```sh
Rscript --vanilla analyse.R data/experiment1.csv
```

The output directory is `results/experiment1-live/`. The two CSV tables use
proportions, with differences computed as treatment minus neutral. The
remaining outputs are the regression diagnostic, vector PDF and 300 dpi PNG.

### Collection settings

[experiment.py](experiment.py) defaults to synthetic mode. New runs write
under ignored `tmp/` unless given an explicit output path and refuse to
overwrite existing files. The original live settings were `--live`,
`--model gpt-6-astra`, `--per-condition 20`, `--seed 43` and
`--output data/experiment1.csv`. Live collection requires an authenticated
Codex CLI and model access. It issues new requests and cannot guarantee
identical responses. Neither offline command invokes the CLI.
