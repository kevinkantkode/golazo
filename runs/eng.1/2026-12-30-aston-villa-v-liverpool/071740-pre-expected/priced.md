PRICED 401879194 pre-expected 40.1 26.9 33.0
PRICED_AT 2026-12-28T07:22:04+00:00

## Rates

| goal rate | baseline | adjusted |
| --- | --- | --- |
| home: Aston Villa | 1.5882 | 1.6255 |
| away: Liverpool | 1.4268 | 1.4616 |

## Markets

| market, % | baseline | adjusted |
| --- | --- | --- |
| Home win | 39.9 | 40.1 |
| Draw | 27.3 | 26.9 |
| Away win | 32.8 | 33.0 |
| Home by 2+ | 20.8 | 21.1 |
| Home by 1 | 19.1 | 19.0 |
| Away by 1 | 17.0 | 16.9 |
| Away by 2+ | 15.8 | 16.1 |
| Over 1.5 | 81.9 | 82.9 |
| Over 2.5 | 58.0 | 59.6 |
| Over 3.5 | 35.6 | 37.2 |
| Both teams to score | 62.0 | 63.2 |
| Most likely result fails | 60.1 | 59.9 |
| Likeliest scores | 1-1 12.7, 2-1 8.8, 1-2 7.9, 0-0 6.5, 2-2 6.3 | 1-1 12.4, 2-1 8.8, 1-2 7.9, 2-2 6.4, 0-0 6.1 |

## Scorers

wait for the team sheets

## Corners

| corners per match | won | rank, 1 wins the most | conceded | rank, 1 concedes the most |
| --- | --- | --- | --- | --- |
| home: Aston Villa | 4.71 | 12 | 4.76 | 9 |
| away: Liverpool | 6.65 | 2 | 4.12 | 16 |

## Branches

| branch, % | chance | then home win | then draw | then away win |
| --- | --- | --- | --- | --- |
| home scores first | 49.5 | 66.6 | 21.0 | 12.4 |
| away scores first | 44.4 | 16.1 | 23.4 | 60.5 |
| no goals | 6.1 | 0.0 | 100.0 | 0.0 |
| 0-0 at 60 | 14.6 | 25.1 | 53.5 | 21.4 |

## Rulings

RULING shrink home_rate +5 lineup | Both pass the minutes rule: Kerkez 0.91, van Dijk 0.70. Kerkez's suspension is confirmed for this match. Iraola's words on van Dijk were about the Hull City match, and for this one Sports Mole has him only as a major doubt, so that half is not settled. The fact gives no figure against: Liverpool concede 1.12 a match away and drew 1-1 at Hull City without van Dijk. | case-home.md#1
RULING reject home_rate +4 tactics | The figures are quoted correctly, but the rise does not show at this venue: home only is 1.44 goals and 1.33 xG, below the season's 1.82 and 1.59 as well as below the last six. wildcard.md flags the last-six 2.83 goals as likely to fall, which is against this proposal. | case-home.md#2
RULING accept home_rate +2 tactics | Both figures are right and the venue split holds: away only is 1.12 goals against from 1.44 xG against, -2.07 in total over 7 matches with xG, so the shortfall is not milder away. The season 1.00 goals against is the reason the size is small, and it already is. | case-home.md#3
RULING shrink away_rate +4 tactics | The figures are right and wildcard.md expects Liverpool's goals to rise, which agrees. The away only column is milder: 1.50 goals from 1.69 xG, -0.84 in total against -6.14 for the season, so most of the shortfall came at home. Away xG for is still 1.69. | case-away.md#1
RULING shrink home_rate -2 tactics | The figures are right and wildcard.md expects Villa's goals to fall, which agrees. The home only column is much milder: 1.44 goals from 1.33 xG, +0.38 in total against +3.49 for the season, so little of the excess came at this venue. Shrunk on the same venue test as Liverpool's attack. | case-away.md#2
RULING shrink home_rate -1 lineup | Gomes passes the minutes rule at 0.52, only just. The suspension is reported, not confirmed, and the fact gives no figure against: Villa won 2-0 against Leeds United without him in the eleven, and he has 0.07 of the squad goals. | case-away.md#3
RULING reject tempo +3 tactics | The sums are right for the season, but the venue check splits the sides. Villa home only is 1.33 xG for and 1.41 against, below the 3.02 baseline total, and Liverpool away only is 1.69 and 1.44, above it. It does not hold for both sides at this venue. | case-open.md#1
RULING shrink tempo -1.5 tactics | The venue check holds for both sides on goals: Villa home only average 2.67 total goals and Liverpool away only 2.62, over 2.5 in 0.56 and 0.50. Liverpool away only xG of 1.69 for and 1.44 against runs the other way, and wildcard.md expects Liverpool's goals to rise, which is against the 2.41 this rests on. | case-tight.md#1
RULING reject tempo -1.5 context | The ranks and points are right, but no figure ties them to scoring. It is a reading of motivation, and the 21 games left count against it. | case-tight.md#2

## Fragile

FRAGILE Scoring | Aston Villa last six 2.83 goals a match from 2.16 xG, including a 6-0 at Coventry City and a 2-0 over Leeds United, Aston Villa's goals likely to fall | the recent surge runs ahead of its chances, and reading Coventry City and Leeds United as weak opposition is my own judgement, not a sheet number
FRAGILE Scoring | Liverpool 1.41 goals from 1.82 xG a match, 6.14 goals short in total, Liverpool's goals likely to rise | they have scored far less than their chances are worth
FRAGILE Players | Alysson 8 goals from 19 season shots, 0.27 of Aston Villa's squad goals, Aston Villa's goals likely to fall | a large share rests on very hot finishing over limited minutes, and Alysson missed the Leeds United match with availability still unsettled

## Fit

half-life in days: 240
goal weight: 0.60
version: 0.1.0
