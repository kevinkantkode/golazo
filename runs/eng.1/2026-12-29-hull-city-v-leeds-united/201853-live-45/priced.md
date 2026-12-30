PRICED 401879190 live-45 0.1 0.9 99.0
PRICED_AT 2026-12-29T20:24:26+00:00 minute 45 score 0-3

## Rates

| goals still expected in the time left | baseline | adjusted |
| --- | --- | --- |
| home: Hull City | 0.6123 | 0.5384 |
| away: Leeds United | 0.6376 | 0.6463 |

| full-match goal rate, sendings-off not counted | baseline | adjusted |
| --- | --- | --- |
| home: Hull City | 1.1396 | 1.0022 |
| away: Leeds United | 1.1868 | 1.2029 |

## Markets

| market, % | baseline | adjusted |
| --- | --- | --- |
| Home win | 0.2 | 0.1 |
| Draw | 1.2 | 0.9 |
| Away win | 98.6 | 99.0 |
| Home by 2+ | 0.0 | 0.0 |
| Home by 1 | 0.2 | 0.1 |
| Away by 1 | 6.1 | 5.0 |
| Away by 2+ | 92.5 | 94.0 |
| Over 1.5 | 100.0 | 100.0 |
| Over 2.5 | 100.0 | 100.0 |
| Over 3.5 | 71.3 | 69.4 |
| Both teams to score | 45.8 | 41.6 |
| Most likely result fails | 1.4 | 1.0 |
| Likeliest scores | 0-3 28.7, 0-4 18.3, 1-3 17.5, 1-4 11.2, 0-5 5.8 | 0-3 30.6, 0-4 19.8, 1-3 16.5, 1-4 10.6, 0-5 6.4 |

## Next goal

next goal, %: home 31.5 none 30.6 away 37.9

## Scorers

chance to score from here, %
home: Hull City
Mohamed Belloumi 13.3
Sorba Thomas 10.5
Ilyas Ansah 9.5
away: Leeds United
Dominic Calvert-Lewin 20.4
Noah Okafor 14.6
Sean Longstaff 9.9

## Corners

| corners per match | won | rank, 1 wins the most | conceded | rank, 1 concedes the most |
| --- | --- | --- | --- | --- |
| home: Hull City | 4.12 | 14 | 6.53 | 2 |
| away: Leeds United | 4.41 | 13 | 4.06 | 18 |

## Branches

| branch, % | chance | then home win | then draw | then away win |
| --- | --- | --- | --- | --- |
| home scores next | 31.5 | 0.4 | 2.7 | 96.9 |
| away scores next | 37.9 | 0.0 | 0.0 | 100.0 |
| no goal in the next 15 minutes | 69.6 | 0.0 | 0.4 | 99.6 |

## Rulings

RULING shrink away_rate -2 tactics | The figures match the sheet, though the 0.56 failed-to-score share is from Scoreline profile, not Scoring. Away xG for of 1.14 against 1.54 over the season backs the direction. Halved because it rests on 0.78 away goals, which wildcard.md flags as likely to rise, because Hull City's home-only xG against is 1.80, and because the last three away matches were at sides ranked 5, 4 and 2. | case-home.md#1
RULING reject away_rate -3 context | The dates match Schedule, but both sides have a match soon, Leeds United in 3 days and Hull City in 4, and no figure shows Leeds United scoring less when ahead or before a short turnaround. Against it, 8 of their goals came in 76-90+. | case-home.md#2
RULING accept home_rate -7 lineup | The confirmed eleven leaves out McBurnie, and his 0.65 share passes the minutes rule. 7 goals and 0.33 of squad goals match Players. The return of Giles, with 0 goals, does little against it. The goals against Manchester City and Liverpool, played without McBurnie in the eleven, are the stronger figure against, and the size is already well under the cap. | case-away.md#1
RULING accept away_rate +5 lineup | The confirmed eleven settles all three absences, and 0.86, 0.56 and 0.63 pass the minutes rule. The figure against is that Leeds United also lack Gudmundsson at 0.68 and Wilson at 0.54, but neither has a season goal, and Okafor, with 4, comes in. The wildcard.md flag on Hull City's goals against points the same way. | case-away.md#2
RULING shrink home_rate -4 in-play | The figures match live.md, and no line there says that the shot xG is incomplete. Shrunk because it is one half, because 25.7% possession is not far from Hull City's usual 31.48 in Style, where they still average 10.35 shots a match in Scoring, and because the loss of McBurnie in case-away.md#1 may already account for part of it. | case-away.md#3
RULING reject tempo -6 in-play | It rests on Hull City's lack of shots, the same fact as case-away.md#3, which is one side's fact and already has its move. That Leeds United will slow the match at three up is not shown by any figure, and their 6 shots in 31-45+ run against it. | case-tight.md#1
RULING shrink tempo -1.5 tactics | The figures match Scoreline profile, and both venue columns agree, with over 2.5 in 0.22 of each and average total goals of 2.22 and 1.89. Halved because Scoring runs against it at the same venues, with xG of 1.33 for and 1.80 against for Hull City at home and 1.14 for and 1.45 against for Leeds United away, and because the low goals are already in the fit. | case-tight.md#2

## Fragile

FRAGILE Scoring | Leeds United 0.82 goals against from 1.15 xG against a match, Leeds United's goals against likely to rise | they have conceded fewer than the chances against them were worth, by 5.49 over 17 matches
FRAGILE Scoring | Hull City 1.00 goals against from 1.60 xG against a match, Hull City's goals against likely to rise | they have conceded 10.24 fewer than their xG against, and this one counts against the route below
FRAGILE Scoring | Leeds United away 0.78 goals from 1.14 xG a match over 9 matches, Leeds United's goals likely to rise | a small venue split well short of its chances, which also counts against the route below

## Fit

half-life in days: 240
goal weight: 0.60
version: 0.1.0
