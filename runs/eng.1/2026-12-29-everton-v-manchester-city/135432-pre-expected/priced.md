PRICED 401879192 pre-expected 22.6 26.9 50.5
PRICED_AT 2026-12-29T13:58:59+00:00

## Rates

| goal rate | baseline | adjusted |
| --- | --- | --- |
| home: Everton | 1.0911 | 1.1020 |
| away: Manchester City | 1.7289 | 1.7284 |

## Markets

| market, % | baseline | adjusted |
| --- | --- | --- |
| Home win | 22.4 | 22.6 |
| Draw | 26.9 | 26.9 |
| Away win | 50.7 | 50.5 |
| Home by 2+ | 9.0 | 9.2 |
| Home by 1 | 13.3 | 13.4 |
| Away by 1 | 22.0 | 22.0 |
| Away by 2+ | 28.7 | 28.5 |
| Over 1.5 | 78.8 | 79.0 |
| Over 2.5 | 53.5 | 53.8 |
| Over 3.5 | 31.3 | 31.5 |
| Both teams to score | 56.2 | 56.5 |
| Most likely result fails | 49.3 | 49.5 |
| Likeliest scores | 1-1 12.8, 1-2 9.7, 0-2 8.9, 0-1 8.7, 0-0 7.5 | 1-1 12.8, 1-2 9.7, 0-2 8.8, 0-1 8.6, 0-0 7.5 |

## Scorers

wait for the team sheets

## Corners

| corners per match | won | rank, 1 wins the most | conceded | rank, 1 concedes the most |
| --- | --- | --- | --- | --- |
| home: Everton | 5.35 | 9 | 5.41 | 4 |
| away: Manchester City | 6.06 | 3 | 4.53 | 11 |

## Branches

| branch, % | chance | then home win | then draw | then away win |
| --- | --- | --- | --- | --- |
| home scores first | 35.9 | 52.0 | 27.1 | 20.9 |
| away scores first | 56.7 | 7.0 | 17.1 | 75.8 |
| no goals | 7.5 | 0.0 | 100.0 | 0.0 |
| 0-0 at 60 | 17.2 | 15.7 | 53.9 | 30.3 |

## Rulings

RULING shrink home_rate +1 tactics | the figures are on the sheet (Scoring): 4.28 goals under xG for the season and 2.41 under in the last six, and the Everton scoring flag in wildcard.md points the same way; the home only split shows a gap of 0.08, so the shortfall does not show at this venue, and shots on target, already in the fit, fell to 3.50 in the last six; cut by the same share as case-away.md#1, which fails the same venue test | case-home.md#1
RULING shrink away_rate -2 tactics | the figures are on the sheet (Scoring) and the away only split is the evidence itself: xG for 1.69 away against 2.01 for the season; Everton's home only xG against of 1.38 agrees with it; shrunk because City's away shots on target of 5.50 are above the season 5.24, and a lower away figure is partly what the home advantage in the fit already covers | case-home.md#2
RULING reject away_rate -2 context | the only figure behind it is the minutes share of a goalkeeper, which does not bear on City's scoring; the notes give the resting quote as about the squad in general and it names no outfield player | case-home.md#3
RULING shrink away_rate +1 tactics | the figures are on the sheet (Scoring): 1.83 goals and 1.79 xG against in the last six, above the season 1.47 and 1.64; the home only split is 1.25 and 1.38, below even the season, so the decline does not show at this venue; cut by the same share as case-home.md#1, which fails the same venue test | case-away.md#1
RULING shrink away_rate +1 lineup | Cherki has a minutes share of 0.34 and is reported to start, so the return counts; shrunk because the team sheet is not out and two of the predicted elevens in notes-away.md leave him out, and his 5 goals came from 2.53 xG in the same file | case-away.md#2
RULING reject tempo +3 tactics | it rests on one side's fact; checked at this venue in Scoreline profile, City's away matches go over 2.5 in 0.75 and average 3.12 goals, but Everton's home matches go over in 0.38 and average 2.62, with both teams scoring in 0.50, so the two sides run opposite ways | case-open.md#1

## Fragile

FRAGILE Scoring | Everton 1.06 goals from 1.31 xG a match, total -4.28 over 17 matches, Everton's goals likely to rise | they have scored well below their chances, and the baseline is fitted without xG
FRAGILE Eleven | Donnarumma minutes share 1.00 for Manchester City, Manchester City's goals against could go either way | reported previews disagree on whether he starts, and Maresca has said he probably needs to think about resting him, so the defence behind the figure may change

## Fit

half-life in days: 240
goal weight: 0.60
version: 0.1.0
