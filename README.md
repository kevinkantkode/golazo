# golazo

## Baseline check

The goal-rate fit uses a half-life of 240 days and a goal weight of 0.6. The pair was chosen on 2024/25, as the lowest average result log loss over the five leagues out of 16 pairs. The prior for promoted teams comes from seasons up to 2024/25. It was computed after the pair was chosen, so the choice was made with an interim prior of 0.85 and 1.15. With the final prior, 0.773 and 1.274, a half-life of 120 days and a goal weight of 0.4 is ahead by 0.0002, so the choice between the two is close to a tie. The table is `golazo backtest` on 2025/26 with 240 days, 0.6 and the final prior.

The figures are log loss, so lower is better. `closing` is the bookmakers' average closing odds with the margin removed. `base_rates` gives every match the league's own shares for that season. `gap` is how much worse the baseline is than the closing odds. The mark is a result gap of at most 5% in every league, and all five are within it.

| League | Market | `closing` | `baseline` | `base_rates` | `gap` |
|---|---|---|---|---|---|
| `eng.1` | result | 1.0118 | 1.0287 | 1.0793 | +1.7% |
| `esp.1` | result | 0.9650 | 0.9802 | 1.0464 | +1.6% |
| `ger.1` | result | 0.9510 | 0.9736 | 1.0704 | +2.4% |
| `ita.1` | result | 0.9784 | 0.9933 | 1.0851 | +1.5% |
| `fra.1` | result | 0.9755 | 0.9977 | 1.0616 | +2.3% |
| `eng.1` | over 2.5 | 0.6836 | 0.6990 | 0.6881 | +2.3% |
| `esp.1` | over 2.5 | 0.6717 | 0.6820 | 0.6931 | +1.5% |
| `ger.1` | over 2.5 | 0.6374 | 0.6562 | 0.6550 | +2.9% |
| `ita.1` | over 2.5 | 0.6996 | 0.7045 | 0.6896 | +0.7% |
| `fra.1` | over 2.5 | 0.6649 | 0.6898 | 0.6918 | +3.7% |

Over 2.5 has no mark. There the baseline is worse than the base rates in `eng.1`, `ger.1` and `ita.1`: on that season it did no better than the league's average, which the base rates know in hindsight.
