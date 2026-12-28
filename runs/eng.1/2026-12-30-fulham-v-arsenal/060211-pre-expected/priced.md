PRICED 401879191 pre-expected 16.5 28.4 55.1
PRICED_AT 2026-12-28T06:06:47+00:00

## Rates

| goal rate | baseline | adjusted |
| --- | --- | --- |
| home: Fulham | 0.7488 | 0.7705 |
| away: Arsenal | 1.5516 | 1.5827 |

## Markets

| market, % | baseline | adjusted |
| --- | --- | --- |
| Home win | 16.4 | 16.5 |
| Draw | 28.8 | 28.4 |
| Away win | 54.9 | 55.1 |
| Home by 2+ | 5.2 | 5.3 |
| Home by 1 | 11.2 | 11.2 |
| Away by 1 | 24.9 | 24.7 |
| Away by 2+ | 30.0 | 30.4 |
| Over 1.5 | 68.6 | 69.7 |
| Over 2.5 | 40.4 | 41.8 |
| Over 3.5 | 20.1 | 21.2 |
| Both teams to score | 43.2 | 44.3 |
| Most likely result fails | 45.1 | 44.9 |
| Likeliest scores | 0-1 13.9, 1-1 13.3, 0-2 12.1, 0-0 11.7, 1-2 9.0 | 0-1 13.4, 1-1 13.2, 0-2 11.9, 0-0 11.1, 1-2 9.2 |

## Scorers

wait for the team sheets

## Branches

| branch, % | chance | then home win | then draw | then away win |
| --- | --- | --- | --- | --- |
| home scores first | 29.6 | 53.7 | 26.3 | 20.0 |
| away scores first | 60.9 | 3.8 | 12.8 | 83.4 |
| no goals | 9.5 | 0.0 | 100.0 | 0.0 |
| 0-0 at 60 | 22.2 | 14.8 | 49.9 | 35.3 |

## Rulings

RULING shrink home_rate +4 tactics | 0.88 goals against 1.35 xG a match is in the sheet over 16 matches with xG and is a real gap, but wildcard.md marks the figure FRAGILE, and part of that chance creation belonged to Josh King, the team leader in shots on target, who is reported out | case-home.md#1
RULING shrink home_rate +2 tactics | Arsenal's 3.87 goals conceded under xG against is in the sheet and is a separate fact about their defence, but wildcard.md marks the margin FRAGILE and the last-six xG against of 1.72 covers only five matches | case-home.md#2
RULING shrink home_rate -3 lineup | King passes the minutes rule at 0.55 and has 0.16 of the team's shots on target, but the absence is reported and not confirmed, and he already missed close to half the minutes in the window | case-away.md#1
RULING shrink away_rate +2 tactics | Arsenal's xG for of 2.13 and Fulham's xG against of 2.12 over the last six are in the sheet, but each covers five matches at mixed venues and Arsenal's away xG is 1.50, under the baseline rate of 1.55 | case-away.md#2
RULING reject tempo +5 tactics | the goals missing against xG sit mostly in Fulham's attack and Arsenal's defence, the same facts already ruled on for home_rate in case-home.md, and Arsenal's own scoring is level with their xG, so this would count one fact twice | case-open.md#1
RULING reject tempo -3 tactics | wildcard.md marks the 0.22 share over 2.5 FRAGILE at 9 matches, and those same away matches carry 1.50 xG for and 1.25 against, so the low totals owe more to finishing than to slow matches | case-tight.md#1
RULING reject tempo -1.5 tactics | the record after scoring first is a fact about Arsenal's results and not about both sides' scoring, and the late shares rest on 4 goals for and 2 against while Fulham concede 0.33 of theirs after minute 75 | case-tight.md#2

## Fragile

FRAGILE Scoring | Arsenal goals minus xG against, total -3.87 for the season and -3.01 away | they have conceded well under the chances given up, away on only 8 matches with xG, and that margin tends not to last
FRAGILE Scoring | Fulham goals minus xG for, total -6.58, with 0.88 goals against 1.35 xG a match | the low scoring figure sits far below the chances created, so it may understate what they do with the next ones
FRAGILE Scoreline profile | Arsenal away only, over 2.5 0.22 and drawn 0.44 in 9 matches | a small venue split, where one or two results move these shares a long way

## Fit

half-life in days: 240
goal weight: 0.60
version: 0.1.0
