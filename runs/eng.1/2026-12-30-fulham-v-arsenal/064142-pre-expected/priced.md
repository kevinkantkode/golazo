PRICED 401879191 pre-expected 16.5 28.4 55.1
PRICED_AT 2026-12-28T06:45:57+00:00

## Rates

| goal rate | baseline | adjusted |
| --- | --- | --- |
| home: Fulham | 0.7488 | 0.7695 |
| away: Arsenal | 1.5516 | 1.5814 |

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
| Over 2.5 | 40.4 | 41.7 |
| Over 3.5 | 20.1 | 21.1 |
| Both teams to score | 43.2 | 44.3 |
| Most likely result fails | 45.1 | 44.9 |
| Likeliest scores | 0-1 13.9, 1-1 13.3, 0-2 12.1, 0-0 11.7, 1-2 9.0 | 0-1 13.4, 1-1 13.2, 0-2 11.9, 0-0 11.2, 1-2 9.2 |

## Scorers

wait for the team sheets

## Branches

| branch, % | chance | then home win | then draw | then away win |
| --- | --- | --- | --- | --- |
| home scores first | 28.8 | 49.3 | 30.0 | 20.7 |
| away scores first | 60.0 | 3.8 | 14.4 | 81.8 |
| no goals | 11.2 | 0.0 | 100.0 | 0.0 |
| 0-0 at 60 | 22.9 | 11.8 | 56.5 | 31.7 |

## Rulings

RULING accept home_rate +5 tactics | The figures match Scoring: 0.88 goals from 1.35 xG, total -6.58 over the 16 matches with xG. The first FRAGILE line in wildcard.md points the same way, Fulham's goals likely to rise, so it agrees with the proposal. | case-home.md#1
RULING accept home_rate +3.5 tactics | The figures match Scoring: xG against 1.72 in the last six against 1.12, shots on target against 3.83 against 3.06, and the missing Crystal Palace match is declared. The second FRAGILE line in wildcard.md agrees with the direction. The size is modest for five matches of xG. | case-home.md#2
RULING shrink away_rate +4 tactics | The figures match Scoring: xG against 2.12 in the last six against 1.62, goals against 2.33 against 1.59. Shrunk because wildcard.md flags Fulham's home goals against as likely to fall, 2.00 conceded from 1.46 xG against, and this match is at home. | case-away.md#1
RULING accept home_rate -3.5 lineup | Josh King is confirmed out for around six weeks from 2026-12-11, his minutes share is 0.55 and he has 0.16 of the squad's shots on target. He passes the minutes rule and the size is small because he has 0.00 goals per 90 in the window. | case-away.md#2
RULING reject tempo +4 tactics | Its Arsenal xG against of 1.72 against 1.12 is the fact already accepted on home_rate from case-home.md#2. One fact, one move. | case-open.md#1
RULING reject tempo +2.5 tactics | Its main figure, Fulham's -6.58 goals minus xG, is the fact already accepted on home_rate from case-home.md#1. One fact, one move. | case-open.md#2
RULING shrink tempo -2 tactics | The figures match Scoreline profile: 2.00 total goals away against 2.59, over 2.5 in 0.22 against 0.47. Shrunk because Arsenal's away xG is 1.50 for and 1.25 against, well above their away goals, and wildcard.md flags Arsenal's goals against as likely to rise. | case-tight.md#1
RULING reject tempo -2 tactics | The counts are right, but Timing shows when Arsenal's goals fall, not that their matches have fewer of them, and Fulham have conceded 9 after minute 75. | case-tight.md#2

## Fragile

FRAGILE Scoring | Fulham 0.88 goals from 1.35 xG a match, total -6.58 over 16 matches, Fulham's goals likely to rise | they have scored far less than their chances were worth
FRAGILE Scoring | Arsenal 0.88 goals against from 1.12 xG against, total -3.87, last six 1.33 from 1.72, Arsenal's goals against likely to rise | they have conceded less than the chances allowed, and the recent chances allowed are higher than the season figure
FRAGILE Scoring | Fulham at home 2.00 goals against from 1.46 xG against, xG on 7 matches, Fulham's goals against likely to fall | a small home sample where goals conceded run well above the chances allowed

## Fit

half-life in days: 240
goal weight: 0.60
version: 0.1.0
