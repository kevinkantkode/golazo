PRICED 401879192 half-time 19.5 42.5 37.9
PRICED_AT 2026-12-29T21:11:05+00:00 minute 45 score 0-0

## Rates

| goals still expected in the time left | baseline | adjusted |
| --- | --- | --- |
| home: Everton | 0.5881 | 0.5750 |
| away: Manchester City | 0.9397 | 0.8911 |

| full-match goal rate, sendings-off not counted | baseline | adjusted |
| --- | --- | --- |
| home: Everton | 1.0911 | 1.0669 |
| away: Manchester City | 1.7289 | 1.6402 |

## Markets

| market, % | baseline | adjusted |
| --- | --- | --- |
| Home win | 19.1 | 19.5 |
| Draw | 41.6 | 42.5 |
| Away win | 39.3 | 37.9 |
| Home by 2+ | 5.6 | 5.6 |
| Home by 1 | 13.5 | 13.9 |
| Away by 1 | 23.2 | 23.0 |
| Away by 2+ | 16.1 | 15.0 |
| Over 1.5 | 47.8 | 45.7 |
| Over 2.5 | 20.7 | 19.1 |
| Over 3.5 | 7.4 | 6.6 |
| Both teams to score | 29.6 | 28.2 |
| Most likely result fails | 58.4 | 57.5 |
| Likeliest scores | 0-0 26.0, 0-1 16.8, 1-1 13.7, 0-2 9.5, 1-0 9.5 | 0-0 27.3, 0-1 17.0, 1-1 13.6, 1-0 10.0, 0-2 9.1 |

## Next goal

next goal, %: home 28.2 none 27.3 away 44.5

## Scorers

chance to score from here, %
home: Everton
Kiernan Dewsbury-Hall 14.0
Harrison Armstrong 9.3
Jake O'Brien 9.3
away: Manchester City
Erling Haaland 34.2
Rayan Cherki 11.4
Antoine Semenyo 9.1
not rated (no minutes in the window): Gerónimo Rulli; the chances above share the goals among the rated players on the pitch only

## Corners

| corners per match | won | rank, 1 wins the most | conceded | rank, 1 concedes the most |
| --- | --- | --- | --- | --- |
| home: Everton | 5.35 | 9 | 5.41 | 4 |
| away: Manchester City | 6.06 | 3 | 4.53 | 11 |

## Branches

| branch, % | chance | then home win | then draw | then away win |
| --- | --- | --- | --- | --- |
| home scores next | 28.2 | 63.8 | 27.1 | 9.1 |
| away scores next | 44.5 | 3.4 | 17.2 | 79.4 |
| no goal in the next 15 minutes | 60.9 | 15.8 | 54.8 | 29.4 |

## Rulings

RULING accept away_rate -7 in-play | the figures are in live.md: 2 shots, 0 on target, 0.10 shot xG and no shot from minute 31, counted once as one fact; the figure against, 58.2% possession, also checks out, and City had the ball without turning it into shots; no line in live.md says that shot xG leaves anything out for City; inside the cap of 10 | case-home.md#1
RULING shrink home_rate +3 lineup | the team sheet has Donnarumma 1.00, Khusanov 0.90 and Gvardiol 0.78 all out of the eleven and all three pass the minutes rule; the Eleven flag in wildcard.md agrees with the direction; shrunk because the two defenders are replaced by Nunes 0.46 and O'Reilly 0.33, who already have minutes behind the baseline, so the new part is mainly the goalkeeper | case-home.md#2
RULING accept home_rate -6 lineup | the team sheet has Barry on the bench; 0.93 of the minutes and 0.41 of the squad goals are in Players and he passes the minutes rule; the figure against, City without Donnarumma and Khusanov, is a separate fact ruled on under case-home.md#2; he can still come on, and 6 is half the cap | case-away.md#1
RULING shrink away_rate +1 tactics | the figures are in Scoring: 1.83 goals and 1.79 xG against in the last six, above the season 1.47 and 1.64; the home only split is 1.25 and 1.38, below even the season, so the decline does not show at this venue, and City make 1.69 xG away against 2.01 for the season | case-away.md#2
RULING shrink tempo +1 tactics | the counts add up from Timing, 59 of 99 goals after half-time, and cover both sides; shrunk because City have conceded only 10 of 22 after the break, the baseline from here already puts more than half of the goals after it, and the venue check runs opposite ways: Everton home only over 2.5 is 0.38 with 2.62 goals a match, City away only 0.75 with 3.12 | case-open.md#1
RULING reject tempo +2 context | it rests on one side's fact, City's place and gap to the leader, and the proposal itself says that Everton have less reason to open up; no figure shows either side scoring more for it | case-open.md#2
RULING reject tempo -6 in-play | it rests on the same first-half shots as case-home.md#1, and one fact makes one move; the shortfall is on one side, because City had 2 shots and Everton had 6 with 2 on target, so it is not a fact that lowers both sides' scoring | case-tight.md#1

## Fragile

FRAGILE Eleven | Manchester City start without Donnarumma 1.00, Khusanov 0.90, Gvardiol 0.78, Fernández 0.76 and Ndiaye 0.73 of minutes, with Rulli in goal on 0.00, Manchester City's goals against likely to rise | the defensive record behind the baseline was largely built with a different keeper and two different defenders
FRAGILE Scoring | Everton 1.06 goals from 1.31 xG a match, 4.28 goals short over 17 matches, Everton's goals likely to rise | they have scored less than their chances are worth

## Fit

half-life in days: 240
goal weight: 0.60
version: 0.1.0
