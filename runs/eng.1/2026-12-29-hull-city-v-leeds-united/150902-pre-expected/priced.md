PRICED 401879190 pre-expected 29.1 32.2 38.7
PRICED_AT 2026-12-29T15:17:14+00:00

## Rates

| goal rate | baseline | adjusted |
| --- | --- | --- |
| home: Hull City | 1.1396 | 1.0327 |
| away: Leeds United | 1.1868 | 1.2272 |

## Markets

| market, % | baseline | adjusted |
| --- | --- | --- |
| Home win | 32.9 | 29.1 |
| Draw | 31.9 | 32.2 |
| Away win | 35.2 | 38.7 |
| Home by 2+ | 14.2 | 11.7 |
| Home by 1 | 18.7 | 17.4 |
| Away by 1 | 19.6 | 21.0 |
| Away by 2+ | 15.7 | 17.8 |
| Over 1.5 | 69.4 | 67.8 |
| Over 2.5 | 41.1 | 39.3 |
| Over 3.5 | 20.6 | 19.3 |
| Both teams to score | 49.1 | 47.4 |
| Most likely result fails | 64.8 | 61.3 |
| Likeliest scores | 1-1 15.1, 0-0 11.6, 0-1 9.7, 1-0 9.3, 1-2 7.8 | 1-1 15.1, 0-0 12.3, 0-1 11.0, 1-0 8.9, 1-2 8.1 |

## Scorers

wait for the team sheets

## Corners

| corners per match | won | rank, 1 wins the most | conceded | rank, 1 concedes the most |
| --- | --- | --- | --- | --- |
| home: Hull City | 4.12 | 14 | 6.53 | 2 |
| away: Leeds United | 4.41 | 13 | 4.06 | 18 |

## Branches

| branch, % | chance | then home win | then draw | then away win |
| --- | --- | --- | --- | --- |
| home scores first | 40.0 | 63.1 | 24.9 | 12.0 |
| away scores first | 47.7 | 8.0 | 20.9 | 71.1 |
| no goals | 12.3 | 0.0 | 100.0 | 0.0 |
| 0-0 at 60 | 25.0 | 18.5 | 58.0 | 23.5 |

## Rulings

RULING shrink away_rate -2 tactics | All four figures match Scoring, and away xG for of 1.14 against 1.54 over the season backs the direction. Halved because the proposal rests on 0.78 away goals, which wildcard.md flags as thin and likely to rise, because Hull City's home-only xG against is 1.80, and because the last three away matches were at sides ranked 5, 4 and 2. | case-home.md#1
RULING accept home_rate -8 lineup | Minutes share 0.65 passes the minutes rule and his manager's timeline of 2026-12-23, three weeks more at least, covers this match. 7 goals and 0.33 of squad goals match the Players section. The goals against Liverpool and Manchester City without him are the figure against, and the size is already well under the cap. The wildcard.md flag on his goals points the same way. | case-away.md#1
RULING shrink away_rate +4 lineup | Shares of 0.86, 0.63 and 0.56 match the Players section and all pass the minutes rule. Only Coyle's absence is confirmed. Mendy is a doubt, with one page listing him at 75%, and the Gourna-Douath suspension is reported, so the size comes down until the team sheet is out. | case-away.md#2
RULING shrink away_rate +3 tactics | Figures match Scoring. Last six checked against season and home only: shots against 18.67 is above 16.41 and 16.33, so the split is milder there, while xG against 1.75 is below the home-only 1.80, so the split supports it there. Shrunk for the milder shots, for 0.78 goals against at home, and because shots on target against are already in the fit. | case-away.md#3
RULING reject tempo +3 tactics | The totals 2.70, 2.69 and 2.11 are not on the sheet, which prints 2.12 as Leeds United's average total goals. At this venue the goals also run the other way, 2.22 in Hull City's home matches and 1.89 in Leeds United's away matches, and the Hull City half of the gap is the same fact as case-away.md#3. | case-open.md#1
RULING shrink tempo -1.5 tactics | Figures match Scoreline profile, and both venue columns agree: over 2.5 in 0.22 of each, average total goals 2.22 and 1.89. Halved because Scoring runs against it at the same venues, with xG of 1.33 for and 1.80 against for Hull City at home and 1.14 for and 1.45 against for Leeds United away, and because the low goals are already in the fit. | case-tight.md#1

## Fragile

FRAGILE Players | Oliver McBurnie 7 goals, 1.08 per 90, 0.33 of Hull City's roster goals, Hull City's goals likely to fall | the manager's timeline of 2026-12-23 (at least three more weeks) rules out a usual starter whose goals are in the record the baseline is fitted on
FRAGILE Scoring | Hull City 1.00 goals against from 1.60 xG against a match, Hull City's goals against likely to rise | they have conceded 10.24 fewer than xG over 17 matches while facing 16.41 shots a match
FRAGILE Scoring | Leeds United 0.78 goals from 1.14 xG a match away, Leeds United's goals likely to rise | only nine matches, and the finishing sits well below the chances

## Fit

half-life in days: 240
goal weight: 0.60
version: 0.1.0
