# Shot xG: refit it once a season

`shot xG` is golazo's own figure for the chances a side has had in a match in play. It is worked out in `golazo/shotxg.py` from where each shot was taken and whether it was a header. The feed has no usable xG in play, and no free source was found.

**It has to be refitted once a season.** What a shot is worth moves: the two seasons before 2026/27, counted in full, expected about 7% more goals from the shots of 2026/27 than were scored, and 17% more in England. Nothing warns that the constants have gone stale. The last fit is of 2026-12-29, on matches to 2026-12-21.

**It is fitted on the present season and the two before it.** Within those, a match counts for less the older it is: its weight halves every 180 days, so a season back counts for about a quarter of the one after it. In the fit of 2026-12-29 the present season had 54% of the weight, with fewer than half its matches played, the one before 37% and the one before that 9%.

This page says how to refit it, how the present form was chosen, and what was tried and refused, so that nobody has to find it out twice.

## How to refit

In the winter break, or at the latest before the last months of a season. By then the season has some 700 matches. Work in the repository, in the virtual environment that Install in `README.md` describes.

1. Fetch two seasons, by the year each starts in: the one before, which was fetched part-way through last time, and the present one. The file for 2026/27 stops at 2026-12-21, so in the winter of 2027/28 it is these two:

   ```bash
   python scripts/fit_shot_xg.py fetch 2026
   ```

   ```bash
   python scripts/fit_shot_xg.py fetch 2027
   ```

   Each adds the matches that are missing to `scripts/shots/<year>.jsonl.gz`, at four requests a second or fewer. A whole season takes about ten minutes when the feed answers within two seconds, and most of an hour when it takes ten, as it did once on 2026-12-29. In January 2027 seven whole seasons took about eight minutes each. It ends with how many matches it has and how many the season files have. A season from 2023/24 on that is over has 1,752, and the ones before have 1,725 to 1,830. A gap of one or two is a match that the feed dates differently, and does not matter. If some matches could not be read, it says so and keeps the rest: run the same command again.

   Keep the older files. `fit` reads the last three, and `scripts/backtest_xg.py` reads them all. The weight of xG in the baseline is chosen on them, and the gain is too small to see on a few seasons.

2. Fit. This takes some seconds and changes no file.

   ```bash
   python scripts/fit_shot_xg.py fit
   ```

3. Read what it prints, as below. If it is in order, copy `CONSTANTS` into `golazo/shotxg.py`, with the counts and dates in the comments there.
4. Run `pytest`. `test_the_constants_that_ship_come_from_the_shots_that_are_kept` fails from step 1 until the constants are in. The tests that hold values of single shots, in `tests/test_shotxg.py` and `tests/test_live.py`, will need the new ones.
5. Bring in line what quotes the fit: the range in `SHOT_XG_NOTE` in `golazo/live.py`, from what `fit` prints under the season file's xG; the date of the last match in the row on `shot xG` under Known simplifications in the main design; and the first paragraphs of this page and the years and the date in step 1. The design of 2026-12-29 keeps its own numbers.

Once `golazo/names/` has moved on to a new season, matches fetched after that of clubs that went down get no season xG. That does no harm, because `fit` checks only the last season against it.

### What it prints, and what to make of it

| Part | In order when |
|---|---|
| `CONSTANTS`, new and now | No sign has changed. A small move is what a refit is for |
| Log loss against a half-life of 180 days | 90 and 365 days stay within about two standard errors of 180. If one of them is clearly better two seasons running, change `HALF_LIFE` |
| `the constants now` | Lower is no reason to keep them when they were fitted on some of the same matches. When they were not, a clearly lower figure means that something is wrong with the refit |
| Total against the season file's xG | Between about 0.9 and 1.05. The fit never sees this xG, so it is a check from outside |
| `PENALTY`, `LONG_SHOT` | Close to the values now. Both are plain shares and can be changed by hand |

Look at the shape as well. A shot must not be worth more from further out. `test_a_shot_from_nearer_the_goal_is_worth_more` holds the line straight in front of the goal.

### To try another form

Change `inputs` in `golazo/shotxg.py`. When the number of inputs changes, give `CONSTANTS` as many values: zeros will do. Then compare the losses before and after, from the root of the repository, with `from scripts.fit_shot_xg import walk, against` and `against(walk(180.0), before)`, where `before` is the list that `walk(180.0)` gave with the old form. `walk` covers only the last season in the folder, so to choose on earlier ones, point `SHOTS` in the script at a folder without the later files. Choose on those, and look at the last season once.

The known weak spots are the best lead. On shots it had not seen, the present form expects too many goals from the foot at 4 to 6 metres (15%) and at 16 to 20 metres (18%), and from headers at 9 to 12 metres (26%). From headers at 6 to 9 metres it expects about 7% too few.

## How the present form was chosen

The aim was the lowest error that holds on matches the fit has not seen. Every month was predicted from the days before it. Choices were made on 2024/25 and 2025/26 and checked on 2026/27. Two forms with a lower loss were refused for their shape. 2026/27 had been looked at before, in the first fit and in the comparison of leagues, so it is a check and not an untouched test.

The tests also used 2023/24, which is in the folder again. To repeat them, set `SEASONS` in the script to 4, and point `SHOTS` at a folder without the files after 2026, as under To try another form.

The figures are the change in log loss a match, with one standard error. Below zero is better.

| Question | Chosen on | Checked on 2026/27 | Answer |
|---|---|---|---|
| Position and header, against counting shots | | | Yes. Against the season file's xG, per side and match: a correlation of 0.90, where the number of shots has 0.68 and shots on target 0.61. This was the first fit, on 160 English matches |
| One fit for the five leagues, or one for each | +0.003 (0.003) for one each | +0.005 (0.006) | One fit |
| Past seasons in full, or fading | -0.002 (0.001) for fading | -0.006 (0.003) | Fading, by half every 180 days |
| The log of the distance, and a header's own distance and angle | -0.032 (0.004) | -0.050 (0.011) | In. The largest gain of all. The form before it expected too much of a foot within 6 metres, too little of a header from 6 to 9 metres and too much of one from further out |
| A floor of 0.025 on a shot with the foot | -0.011 (0.003) | -0.005 (0.006) | In. Without it, unseen shots from 30 metres or more had 69 goals expected and 125 scored |
| The square of the distance | -0.015 (0.003) | -0.005 (0.007) | Refused. A shot would be worth more the further out it is, beyond about 47 metres |
| The square of the angle | -0.003 (0.001) | -0.007 (0.005) | Refused. A shot from half a metre would be worth less than one from two |

On 2026/27 the result has a correlation of 0.91 with the season file's xG per side and match and misses by 0.28 goals. The first fit, on England alone, missed by 0.32.

### Why not a fit for each league

This was asked twice and tested in several ways, because the leagues do look different. These are of the first form, with neither the log nor the floor.

- On half a season, a fit for each league was clearly worse than one for all: 0.022 a match (0.007). Each had only 320 to 450 goals to learn from.
- On one, two and three past seasons the gap closed: 0.012, 0.002 and 0.001. More data cures the overfitting, and the league fits come level. They do not pass.
- A blend, where each league moves from the common fit as far as its own data says, gained 0.001 at best.
- A level of its own for each league, on one common shape, did not help on half a season: +0.002 (0.004).
- By league, over 919 to 931 later matches each, England's own fit was better than the common one by 0.009 (0.002) and Italy's by 0.005 (0.002). Spain's was worse by 0.006 (0.002).

In the present form England's gain is gone: +0.001 (0.005) on the seasons it was chosen on, and -0.011 (0.015) on 2026/27. A level for each league gives -0.001 (0.001) and -0.001 (0.003).

The differences are real: five fits explain the data better than one by more than chance allows. They are too small to help. The two kinds of fit differ by about 0.03 goals a side in a match. Nearly all of what there is comes from England, which scored 10 to 12% fewer goals than expected in the last two seasons. With several more seasons it may be worth asking again.

### Why past seasons fade

One season alone is too little, and all seasons in full expect too many goals. The price model does the same with its matches, with a half-life of 240 days. Here anything from 90 to 365 days gives nearly the same error, so 180 is not a fine choice and need not be tuned.

Why the present season and two more: the owner chose it on 2026-12-29 because it is easy to reason about, and it costs nothing. With 2023/24 as well, or with one season less, the error on unseen matches is the same to within 0.001 a match, and 2023/24 had 2% of the weight. The data grows from a little over two seasons to almost three as the season goes on.

Two other ways to count the past for less were tried:

- One flat weight for all past seasons. At 0.05 to 0.1 it was as good as fading on the seasons it was chosen on (-0.0015 against -0.0016) and less good on 2026/27 (-0.003 to -0.004 against -0.006).
- The shape from past seasons and the level from the present one. It gained nothing over the present season alone: -0.001 (0.004).

## What does not work

- **It has not been shown to predict.** On 160 matches the first half's shot xG said nothing about the second half's goals: a correlation of 0.01, give or take 0.11. Neither did shots, shots on target or goals. A back-test of a half-time figure on the price of the second half, on 743 matches of 2026/27, found this. Allowing for which side is leading, a side whose first-half `shot xG` is one standard deviation above what its rate implies scores 5.5% (2.7) more in the second half, and 2.6% (2.8) more when the market's rates are the start. Added to the forecast, it made the log loss of second-half goals worse on leagues left out of the fit, by 0.0054 (0.0020) a side. So Python still prices nothing from it.
- **The words `direct free kick` give the answer away.** The commentary writes them only on a miss, so a fit that reads them learns that a free kick never scores. `header` is safe: it is written whatever the outcome.
- **More words look like a large gain and are not.** With `fast break`, `cross`, `through ball` and set pieces read as well, the log loss fell by about 0.24 a match, more than anything in the table above. Agreement with the season file's xG did not get better: a correlation of 0.900 against 0.902, and a miss of 0.290 against 0.279. A better log loss that brings the figure no nearer to real xG is the sign of words that depend on the outcome.
- **Buying live xG** starts at about EUR 199 a month. Understat, FotMob, Sofascore and FBref refuse a plain request.

## Traps in the data

| Trap | What the script does |
|---|---|
| Until 2025/26 the feed's `x` ran from 0 to 1, as the share of half the pitch from the goal line, and `y` from 0 to 1. Its penalty spot was at 0.23, 0.5, which is 88.5, 50 today | `load` converts a match whose positions are all 1 or less |
| In those seasons `0, 0` stood for no position. From 2023/24 to 2025/26 that was 3% of the shots, and all but 7 of 3,846 were misses | The placed shots of the same kind and season stand in for them. Left out, they would make every past season look like better finishing. The stand-in goes by kind alone: almost none of the lost shots is marked as a header, and allowing for that moves no value by more than about 0.005 |
| Those seasons have no shot from a side's own half | Nothing. They are about 2 in 1,000 and do not move the fit |
| If the feed went back to the old scale in play, every shot would be worth next to nothing | `golazo` treats such a position as none, and `live.md` says how many shots are left out |
| The feed's scale is not even: its penalty spot is 12.1 metres out on a pitch of 105 by 68 | Nothing. `metres` is a fitted measure, and the constants hold only in this frame |
| The season file has xG from 2026/27 on only | The check against it covers the last season |

## Where things are

| What | Where |
|---|---|
| The formula and its constants | `golazo/shotxg.py` |
| The refit, and its tests | `scripts/fit_shot_xg.py`, `tests/test_fit_shot_xg.py` |
| The shots of every season from 2018/19 on | `scripts/shots/`. A shot is `[side, kind, x, y, header]`, as the feed gave it, with the minute after it up to 2025/26. Ten shots have an empty minute. Side is 0 for home and 1 for away. Only event 746714 has no side and no minute. The stored shots of 2024/25 and 2025/26 kept their values and gained the side and the minute |
| What `live.md` prints and the workers are told | `docs/superpowers/specs/2026-12-29-live-shot-xg-design.md` |
| What it still cannot know | Defenders, the goalkeeper and the kind of chance. A direct free kick is valued as open play |
