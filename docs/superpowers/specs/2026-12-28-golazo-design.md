# Golazo

Approved by the owner on 2026-12-28. The repository, the package and the command are all named `golazo`.

A research run on one football match, from Claude Code. Python prints every number and prices every market. Subagents gather what Python cannot see, argue about how far the numbers should move, and write the read. The trading desk in `kevinkantkode/tradingagents` is the model for the shape. None of its code is reused. It is built in a new private repository under the owner's account.

## Contents

1. What this is for
2. What the owner decided
3. Goals, limits and failure conditions
4. Evidence behind the design
5. What carries over from the trading desk
6. Data sources, as tested
7. Approaches considered
8. A run, end to end
9. Commands
10. The sheet
11. The baseline
12. Pricing
13. Adjustments
14. Workers
15. Dispatch
16. Where each thing the owner asked for lives
17. Recording and scoring
18. Worked example
19. Edge cases
20. Known simplifications
21. Repository and Claude Code setup
22. Tests
23. Build order and done
24. Phases
25. Left to the builder
26. Calls made in the design, for the owner to check
27. Decided after the draft

Terms used throughout:

- **Rate**: the number of goals a side is expected to score in this match.
- **Baseline**: the two rates the model produces before any subagent is involved.
- **Grid**: the table of probabilities for every scoreline, computed from the two rates.
- **Tempo**: a multiplier applied to both rates at once. More open raises both. Tighter lowers both.
- **Adjustment**: a signed percentage change to one rate or to tempo, with a kind and a fact behind it.
- **Sheet**: the file of numbers Python writes for a match.
- **Read**: the final write-up.
- **State**: the moment a run describes: before kickoff, half-time, or a minute in play.

## 1. What this is for

The owner bets on football and makes every betting decision himself. Search engines already show a win, draw and loss probability for most matches. He considers those decent and wants more than them: a read with detail and nuance, built on real numbers, that says which facts moved it.

In his words, the read should be well rounded and "not just strong vs weak". A favourite is one fact among several. The things he listed:

- The form of both teams, and how each plays: whether they score a lot or concede a lot.
- Recent absences and injuries, the starting lineup, and which players add to the team's numbers, including creative players who improve chance creation.
- Whether a team scores late, and whether it is a cautious side that would rather draw.
- In-game substitutions, and what they indicate: more control, better defence, or more attacking power.
- Momentum: which side is likelier to score next, given everything that has happened.
- The coach's style and mentality.
- Whether this is a match where a side rests players or goes all out, and how much it matters next to the matches after it (a Champions League night, a rival).
- The table: comfortable at the top, chasing a Champions League place, or fighting relegation. He notes this is a broad position and may matter less inside one match.
- The draw as a real outcome. The trading desk wanted a buy or sell verdict, and a draw has no place in that. In football a strong favourite held by a weaker side is common and valuable.
- Beyond who wins: the margin, total goals, both teams to score, high-scoring against low-scoring match-ups, and who scores.
- Corners matter less and vary too much, unless a team relies on them, is very good at defending them, or gives many away.
- The unexpected. He wants a voice that assumes there is more to a match than the current consensus.

A run happens on demand at one of three moments: before kickoff, at half-time, or occasionally mid-half (around minute 60). It describes the state of the match at that moment and how it may play out to the end. Nothing watches a match continuously.

## 2. What the owner decided

| Decision | Detail |
|---|---|
| Purpose | Reading the match better. He bets on it. Betting decisions are his. The tool does not need the bookmaker's price at run time. Since 2027-01-01 a finished run is compared with that price, for him only. |
| Where the numbers come from | A model in Python. Subagents adjust its inputs. |
| Scope | The top five European leagues. Champions League ties next. National sides are also wanted, and he accepts they have fewer matches. |
| National sides | The rating may draw on each player's club performance, even though the system differs. |
| When it runs | Before kickoff and at half-time, mainly. Sometimes around minute 60. Not always live. |
| What the subagents argue | Two pairs: each side stronger than the baseline says, and the match more open or tighter than the baseline says. |
| Number of workers | Fewer than the first draft. He asked whether ten was too many. |
| Fact gathering | A worker whose whole job is gathering data about the teams, without assumptions or decisions. |
| Live match | A separate worker that reads the match so far. |
| Omissions check | Cut. He called it more of a stock-research device. |
| Wild card | Added at his suggestion, in place of the omissions check. |
| Coach press conferences | Not important as a source of mood. |
| Platform | Claude Code, not Cursor. Subagents or nested sessions are both acceptable. |
| This document | To be detailed, including the research. |

## 3. Goals, limits and failure conditions

### Goals

- One run produces a consistent set of numbers for: result including the draw, margin, total goals, both teams to score, likely scorers, and next goal when the match is live. Corners appear only when a team is an outlier.
- Every number comes from a Python command. Every change to a number is a logged adjustment with a size, a kind and the fact behind it.
- Subagents argue from shared facts, on both sides of each question.
- Every run is recorded and can later be scored, so the owner can see whether the adjustments beat the unadjusted baseline.

### Not in this version

- Bookmaker prices inside a run, stake sizing, and placing bets. They are read only once the run is recorded.
- Continuous live tracking, alerts, or a run that refreshes itself.
- Leagues outside England, Spain, Germany, Italy and France.
- Champions League and national sides. See Phases.
- A player-level expected-goals model. Python has no reliable source for player xG.
- A web page of past runs, and a GitHub Actions workflow that runs the desk.
- A provider that needs a key. One is named as the fallback and is not built.

### What would make this a failure even if it runs

- A probability that came from a model's memory or from prose.
- A desk tilted toward favourites, or toward upsets, on principle.
- Markets that contradict each other in one report.
- An adjustment nobody can trace to a fact.
- A run that reads an earlier run's score, or a worker that sees bookmaker odds or the line of `golazo gap`.
- A missing value printed as zero.

## 4. Evidence behind the design

Three studies from 2026 tested language models on football forecasting.

- **Four models against the bookmaker.** Four frontier models with web search each forecast all 104 matches of the 2026 World Cup as a win, draw and loss distribution. None beat the bookmaker's Brier score. The four gave the same top pick in 92% of matches. Betting against the market lost money for all four. ([arXiv 2607.17765](https://arxiv.org/abs/2607.17765))
- **Best case is a tie.** A second benchmark over 104 matches found the best model at a Brier score of 0.497 against 0.498 for closing odds, a difference that is not statistically significant. ([arXiv 2607.24573](https://arxiv.org/pdf/2607.24573))
- **Specialists against layers.** A study of 56 World Cup matches gave one model four roles: a specialist on structured statistics, a specialist on news (injuries, tactics, press conferences), a critic, and a synthesiser. The news specialist had the highest utility and matched the market on exact-score hits. The two specialists agreed on at least two of three scorelines in 50 of 56 matches. Adding the critic and the synthesiser did not improve on the best specialist. ([arXiv 2609.12495](https://arxiv.org/pdf/2609.12495))

What the design takes from them:

- Debate rounds do not buy accuracy. The probabilities come from a model, and debate moves them only within caps.
- The value a language model adds is fresh, unstructured information: who is out, who starts, what a substitution means. That is where the workers are spent.
- Workers that read the same sources agree. Disagreement by persona is manufactured. Workers are split by information and by assigned direction.
- The market is the hardest benchmark. It is the yardstick in scoring. It is never an input.

On upsets. The owner's instinct is that the unexpected is where the money is. A bet on an upset pays when his probability for it is higher than the price implies. A tool that argues for the upset in every match adds the same push to every match, and a number tilted that way cannot tell him when the price is wrong. Betting markets are known to overprice long shots because the public over-believes in them. So the wild card is built to find where a number on the sheet is thin, and it earns the right to move numbers only if the records later show it was right.

## 5. What carries over from the trading desk

The trading desk is thirteen subagents and a dispatch skill. Its design is `docs/superpowers/specs/2026-11-02-cursor-desk-design.md` in that repository.

| Trading desk | Golazo |
|---|---|
| Python prints prices and filings. A worker quotes the command's output, including a marker line the parent checks. | Python writes the numbers into the run folder itself. No worker retypes them. Marker lines stay, as the first line of every file the tool validates. |
| The parent only routes: it starts workers and passes paths. It never writes a section or pastes one file into the next worker. | The same. The parent also runs the Python commands. |
| Bull and bear write blind openings from the same notes. | Two blind pairs, one per question. |
| The judge is forbidden to split the difference. | The judge rules on each proposal separately and cannot originate one. |
| An omissions worker checks the openings against the notes, because the judge may not open the notes. | Cut. The judge reads the facts, and each advocate has an opponent. |
| Matched models for opposing writers, as a written rule. | One advocate definition serves all four briefs, so the match is structural. |
| One retry on a malformed file, then the run ends. Nothing is recorded. | The same. |
| The rating is recorded and scored later. Scores are never shown to a later run. | The same, with one record file per run. |
| A trader prices the ticket and three risk notes challenge its size. | Dropped. The owner sizes his own bets. |
| The output is one of five rating words. | The output is a distribution over scorelines and the markets read from it. |
| One run per ticker on the last closed session. | A run is stamped with the match state. The same match can be run more than once. |

The desk's model rule also carries over: low effort is a clerk, medium checks itself, high decides a conflict. High effort is reserved for the judge.

## 6. Data sources, as tested

Everything in this section was tested from a Claude Code cloud session on 2026-12-28, unless marked.

### Why not Google, FotMob, Sofascore or LiveScore

These services have an API layer. Their own apps run on one. It is private. They license match data from collectors such as Opta on terms that allow showing it to fans, not passing it on, so none sells public access. They differ in how hard they block outside clients.

| Source | Result | Notes |
|---|---|---|
| ESPN site feed | Answers, no key | Details below. Undocumented. Can change without notice. |
| football-data.co.uk | Answers, free files | Details below. |
| LiveScore app feed | Answers, no key | Scores for a date. Match detail not explored. Not used. |
| Sofascore | 403 | Refuses non-browser clients. |
| FotMob | No answer on the path tried | Third-party scrapers imitate a browser to get in. Treated as blocked. |
| Understat | Error page on every URL | Down or blocking this network. Not tested from elsewhere. |
| API-Football | 403 without a key | Free plan is reported as 100 requests a day with every endpoint. The named fallback. Not tested with a key. |
| football-data.org | 403 without a token | Third-party reports say the free tier has no lineups or substitutions. |
| ClubElo | Connection timeout | Not needed. |
| Google | Not tested | No public sports API exists. |
| FBref | Not tested | Removed its advanced statistics on 2026-01-20 when its provider ended the arrangement. |

### ESPN

Base: `https://site.api.espn.com/apis/site/v2/sports/soccer/<league>`. League codes that answered: `eng.1`, `esp.1`, `ger.1`, `ita.1`, `fra.1`. For later phases: `uefa.champions`, `fifa.world`, `uefa.euro`, `uefa.nations`, `fifa.friendly`.

| Endpoint | Returns | Used for |
|---|---|---|
| `/scoreboard?dates=YYYYMMDD` | That date's matches: id, kickoff in UTC, status, score, team totals (possession, shots, shots on target, corners won, fouls), and `details`: every goal and card with minute, type, team id, player, and flags for penalty, own goal and red card. | Fixture resolution, including a match in play. Goal times for the season. Results newer than the CSV. |
| `/summary?event=<id>` | One match. See below. | Lineups, minutes, the live state. |
| `/teams/<id>/schedule` | The team's finished league matches this season with ids, dates and scores. No goal details. | The list of matches to fetch. |
| `/all/teams/<id>/schedule?fixture=true` | The team's upcoming fixtures across competitions, each with its status. League, FA Cup and Champions League fixtures were all present. | Fixture resolution, rest days, next opponents. |
| `/teams/<id>/roster` | The squad: listed position (`G`, `D`, `M`, `F`), season totals (appearances, substitute appearances, goals, assists, shots, shots on target, cards) and the coach. | The season columns, the squad shares and the two checks in Players. A substitute's position, which can be missing. The substitute appearances, the cards and the coach are not read. |
| `https://site.api.espn.com/apis/v2/sports/soccer/<league>/standings` | The table: played, wins, draws, losses, points, goals for and against, rank. A `note` on each entry marks the Champions League, Europa League and relegation zones. | The table and the gaps. |

Findings that shape the build:

- **A date range fails.** `dates=20261201-20261228` returns 400. One date per request.
- **Status.** `status.type.state` is `pre`, `in` or `post`. Names seen: `STATUS_SCHEDULED` before kickoff, `STATUS_FIRST_HALF` in the first half (`STATUS_IN_PROGRESS` in two early captures), `STATUS_HALFTIME` at the interval, `STATUS_SECOND_HALF` in the second half, and `STATUS_FULL_TIME`. The tool goes by `state`, the clock and the key events, and by none of these in-play names.
- **Before team sheets**, a summary is about 18 KB. `rosters` is present for both teams with an empty `roster` and no `formation`. `keyEvents` and `commentary` are empty.
- **After the match**, a summary is about 400 KB. Each `rosters` entry has the `formation` (for example `3-4-2-1`) and twenty players. Each player has `starter`, `subbedIn`, `subbedOut`, `formationPlace`, a `position` abbreviation (`G`, `CD`, `CD-L`, `CM-R`, `LM`, `F`, `CF-L` and so on) and match stats: `totalShots`, `shotsOnTarget`, `totalGoals`, `goalAssists`, `foulsCommitted`, `yellowCards`, `redCards`.
- **A substitute's position is the literal `SUB`.** What kind of player came on is not in the match feed. It comes from the roster endpoint (coarse) and from his earlier starts (precise).
- **A position can be missing.** In event `401874772` (`ita.1`, 2026-10-25) nine substitutes have no `position`. The tool reads a missing position as unknown, in a summary and on a roster, for a starter too: the sheet prints `N/A` and `live.md` prints `unknown`.
- **Minutes played are not in the feed.** They are derived: 90 for a starter who stays on, the substitution minute for a starter who goes off, 90 minus the minute for a substitute, and the minute of a red card for a player sent off.
- **`keyEvents`** has the minute (`71'`, `45'+1'`), a type (`Goal`, `Goal - Header`, `Substitution`, `Yellow Card`, `Halftime`), the team, and the players involved. For a substitution the players are the one coming on, then the one going off. For a goal they are the scorer, then the assister.
- **`commentary`** is minute-stamped text with a play type. One match had 104 lines: 49 fouls, 10 corners awarded, 9 substitutions, 6 shots on target, 4 shots blocked, 3 shots off target, 5 offsides, 5 yellow cards and 2 goals.
- **Team totals** in a summary include possession, shots, shots on target, corners won, passes and accuracy, crosses, long balls, tackles, interceptions, clearances and fouls.
- **In play.** One match was watched, event `401913213` in the Australian women's league on 2026-12-28, from kickoff to minute 48. `displayClock` was there throughout: `1'` to `44'`, then `45'+1'`, and frozen at `45'+2'` for the whole interval. At the interval `keyEvents` has a `halftime` entry, at `45'+3'`, and a `start-2nd-half` entry follows it at the restart. All 36 players had the six stats the tool reads: `totalShots`, `shotsOnTarget`, `totalGoals`, `goalAssists`, `yellowCards` and `redCards`. A goal, an assist and a yellow card look the same as after the match.
- **The commentary in play is uneven.** It is there from minute 1. A line can come a few minutes late, can come before its play type, and can be a minute ahead of the clock. The shots, the shots on target and the corners counted from it equalled the feed's own team totals in every capture.
- **Not yet seen in play:** a substitution, a sending-off, whether a red card or a substitution can reach `keyEvents` before `rosters`, and the commentary's play types for a saved or a missed penalty. Those for a penalty that is not scored have been seen in finished matches: `penalty---saved`, `penalty---missed` and `penalty---hit-woodwork`.
- **xG appears only for one leading shooter per team**, in `leaders`. It is not usable.
- **Every shot play in `commentary` has `fieldPositionX` and `fieldPositionY`**, each from 0 to 100, towards the goal attacked. Until 2025/26 both ran from 0 to 1, with `x` as the share of half the pitch from the goal line, and `0, 0` stood for no position. Seen in finished matches and in the one watched in play, which had 14 shots, all in the first half.
- **`lastFiveGames`** covers all competitions. One side's last five included a European match.
- **The `injuries` field on the roster was empty for every player.** It is not relied on.
- **The roster's `coach` field named a manager who left the club years ago.** It is not used. A manager is a `gatherer` fact.
- **No referee is listed before the match.**
- **The payload carries bookmaker odds and news** in `odds`, `pickcenter`, `news`, `article` and `videos`. A summary has them at more than one depth. `espn.summary` drops them at every depth before anything is read, and `scripts/capture_live.py` drops them from the summary it saves. The scoreboard and the team feeds are not stripped: their parsers read named fields only, and none of those is a betting key. The cache keeps each body as it was fetched, with its betting keys. It is git-ignored, and no worker is given its path. No betting key is written into a run folder. `espn.result_odds` is the one reader of a betting key, the result prices in `pickcenter`, and only `golazo gap` uses it.
- **The result prices stay after kickoff.** On 2027-01-01 every match looked at had them: upcoming, in play and finished. They come from one bookmaker, in American odds. The one match seen in play still had its closing price at minute 89, with the live odds marked `OFF`. Over 22 finished matches they were 0.5 points from the average closing odds of football-data on average, and 1.6 at most.

### football-data.co.uk

`https://www.football-data.co.uk/mmz4281/<season>/<code>.csv`. The season is four digits, `2627` for 2026/27. The codes are `E0`, `SP1`, `D1`, `I1`, `F1`. The `www` host answers 302 to the bare domain, so redirects are followed. The files are UTF-8 with a byte-order mark.

Columns used:

| Column | Meaning |
|---|---|
| `Date`, `HomeTeam`, `AwayTeam` | Date as `dd/mm/yyyy`. Team names differ from ESPN's. |
| `FTHG`, `FTAG`, `HTHG`, `HTAG` | Full-time and half-time goals. |
| `HS`, `AS`, `HST`, `AST` | Shots and shots on target. |
| `HC`, `AC` | Corners. |
| `HR`, `AR` | Red cards. |
| `HxG`, `AxG` | xG. In the 2026/27 files only, filled for every match. The 2025/26, 2024/25 and 2023/24 files do not have these columns. |
| `AvgCH`, `AvgCD`, `AvgCA` | Average closing odds for the result, from 2019/20 on. Used only by `score` and `backtest`. |
| `AvgC>2.5`, `AvgC<2.5` | Average closing odds for over and under 2.5, from 2019/20 on. Used only by `score` and `backtest`. |

- When a match has no complete closing set for a market, `score` and `backtest` use the average prices from before the close: `AvgH`, `AvgD` and `AvgA`, or `Avg>2.5` and `Avg<2.5`. A set is never mixed. Both commands print how many matches or runs that was, beside the closing figure.
- The files have no odds for both teams to score.
- `Referee` exists only in the English file. Unused.
- **The files lag.** On 28 December the English file ended on 21 December, with 160 matches. Results since the last row are topped up from ESPN scoreboards.

### Team news

Injuries, suspensions and expected lineups have no structured free source that answered. The `gatherer` finds them by web search and records each with its source.

### Lineup timing

Confirmed elevens are published about an hour before kickoff. A run earlier than that works from an expected eleven and says so in its state.

### Request budget

A first run in a fresh session makes about a hundred requests, most of them small: two season files, one standings call, and for each team a schedule, a fixtures list, a roster, ten match summaries and a scoreboard for each date it has played. Summaries and scoreboards from the day before yesterday back, and the files of finished seasons, no longer change and are cached on disk. A second run in the same session makes a handful.

## 7. Approaches considered

### Where the probabilities come from

1. **A debate produces them**, as in the trading desk. Fastest to build and the richest prose. The numbers cannot be audited, and the evidence above says it trails the market.
2. **Python produces them from a goal-rate model, and subagents argue for bounded adjustments to its inputs.** More Python and a need for historical data. Every number is traceable. A live run is the same maths over the minutes left. The records can show whether the adjustments helped.
3. **Bookmaker odds are the probabilities and subagents annotate them.** The most accurate on day one. It is commentary on someone else's number, and live odds cost money.

The owner chose 2. Odds from 3 are kept as the yardstick in scoring.

### What the subagents argue about

1. **Advocates for home win, draw and away win.** Reads like the trading desk. Nobody argues margin or totals. The judge has to turn prose about who wins into goal rates, and that translation is where guesswork gets in. "Arsenal win" could mean Arsenal's rate is higher or the opponent's is lower. Those give similar result odds and opposite answers on total goals.
2. **Two pairs.** One pair argues whether each side is stronger than the baseline says. The other argues whether the match is more open or tighter than the baseline says. Every argument is about something the model can be told. The draw has no voice of its own. It emerges when the tight case wins and neither side wins the strength argument.
3. **No advocates.** Fact workers propose adjustments and one challenger attacks them. The cheapest. The worker that found a fact also argues its importance, which the trading desk deliberately keeps apart.

The owner chose 2.

### How many workers

The first draft had ten runs from ten definitions, copied from the trading desk's shape. The owner asked whether that was too many.

The test applied: a separate worker is justified when it must be blind to another worker, must run in parallel, must keep bulky web pages out of the next worker's context, or produces a neutral reading that several partisans should share. The fourth reason was added after the owner objected to the first cut.

| Worker in the first draft | Outcome | Reason |
|---|---|---|
| Numbers | Replaced by Python | The sheet is written straight into the run folder. A worker restating it adds copying errors. |
| Context | Replaced by Python and the gatherer | Table, rest days and next fixtures are computed. Selection news comes from the gatherer. |
| News | Kept and renamed `gatherer` | It is the fact gatherer the owner described. It runs once per team so each side gets equal search effort. |
| Match so far | Kept as `match-reader` | A substitute's position is not in the feed, and what a change means is a reading four advocates should share. |
| Four advocates | Kept, as one definition | Blindness between opponents is the point. They run together, so the cost is tokens and not time. |
| Omissions | Cut | The judge reads the facts. Each advocate has an opponent with every reason to raise what was dropped. |
| Wild card | Added | The owner's proposal. No advocate is asked how the unlikely result happens. |
| Judge | Kept | |
| Reader | Merged into the judge | The judge rules, prices, then writes. |

The result is five definitions, eight runs before kickoff and seven in a live run.

### The wild card's power

1. **It argues for the upset and can move the numbers.** This is the owner's first description. It tilts every match the same way.
2. **It writes how the most likely result fails, flags where a number on the sheet is thin, and cannot move a number.** Its flags can cause the judge to shrink someone else's proposal.
3. **No wild card.** The advocates for the weaker side and for a tight match already carry the upset as a matter of rates. What they do not carry is the route.

The design uses 2. It is a call made here and listed for the owner at the end.

## 8. A run, end to end

```text
BEFORE KICKOFF
  open            resolve the fixture, create the run folder
  sheet           write sheet.md and baseline.json
  gatherer x2     notes-home.md, notes-away.md            (together)
  check
  advocate x4     case-home, case-away, case-open, case-tight   (together,
  wildcard x1     wildcard.md                                    one batch)
  check
  judge           rulings.md, then runs price, then read.md, then runs check on it
  check           what is left wrong in read.md is shown to the owner
  record          record.json
  gap             the distance to the market's price, shown to the owner

LIVE (half-time or a minute in play)
  open
  sheet           written fresh, so it carries the confirmed eleven
  live            write live.md and live.json
  match-reader    match-so-far.md
  check
  advocate x4 and wildcard x1                              (together)
  check
  judge           rulings.md, then runs price, then read.md, then runs check on it
  check           what is left wrong in read.md is shown to the owner
  record
  gap             the baseline against the last price before kickoff, shown to the owner
```

### The run folder

```text
runs/<league>/<YYYY-MM-DD>-<home>-v-<away>/<HHMMSS>-<state>/
```

- `<league>` is the ESPN league code.
- The date is the kickoff date in UTC. `<home>` and `<away>` are lower-case ASCII slugs of the ESPN names.
- `<HHMMSS>` is the UTC time the run was opened. If the folder exists, `-2` through `-99` is appended. An older run is never deleted.
- `<state>` is `pre-expected`, `pre-confirmed`, `half-time` or `live-<minute>`.

All runs of one match share the match folder, so a live run can find the earlier one.

| File | Written by | Read by | First line |
|---|---|---|---|
| `match.json` | `open` | Every command that takes a run folder, and the dispatcher | |
| `sheet.md` | `sheet` | Every worker | `SHEET` |
| `baseline.json` | `sheet` | `live`, `check`, `price`, `gap` | |
| `live.md` | `live` | `match-reader`, advocates, `wildcard`, `judge` | `LIVE` |
| `live.json` | `live` | `check`, `price` | |
| `notes-home.md`, `notes-away.md` | `gatherer` | `check`, advocates, `wildcard`, `judge`, and `match-reader` in a later live run | `NOTES` |
| `match-so-far.md` | `match-reader` | `check`, advocates, `wildcard`, `judge` | `SOFAR` |
| `case-home.md`, `case-away.md`, `case-open.md`, `case-tight.md` | `advocate` | `check`, `judge`, `price` | `CASE` |
| `wildcard.md` | `wildcard` | `check`, `judge`, `price` | `WILDCARD` |
| `rulings.md` | `judge` | `price`, and `judge` in a later live run | |
| `priced.md` | `price` | `judge`, `check`, and the dispatcher for its first lines | `PRICED` |
| `priced.json` | `price` | `record` | |
| `read.md` | `judge` | `check`, and the owner | |
| `record.json` | `record` | `gap`, `score` | |

In every machine line the field separator is space, vertical bar, space. A field never contains that sequence.

## 9. Commands

The console script is `golazo`. It uses the standard-library argument parser and never calls a model. Success prints to stdout and exits 0. Failure prints the reason to stderr, writes no output file, and exits 1. A usage error, such as a missing argument, exits 2. A value that cannot be fetched or computed is printed as `N/A`, and never as zero. A bare `N/A` means that the source does not have the figure, or that there is no match to take it from. Three uses have their reason beside them or in a note above them: the corners `flag`, `own goals for`, and the `league rank` of a club from outside the league.

Network access lives in one data package. All ESPN requests go through one client, so moving to a keyed provider is a change to one module. The client sends a generic client name and paces its requests. It tries a request up to three times, two seconds apart, on a connection error, a timeout, HTTP 429 or 5xx, and once on any other failure. A connection that breaks off in the TLS handshake is a connection error. A refused certificate and a proxy fault each have their own message, which names the setting to check. A 403 or a 404 says what was asked for.

An error says what to do next where there is something to do: open a new run, run the command again in a minute, or correct a named file.

### `golazo open HOME AWAY [--date YYYY-MM-DD]`

Resolves the fixture, creates the run folder, writes `match.json`, and prints the folder's absolute path on one line.

- Each name is matched against the name mapping (see Repository). No match exits 1 with the nearest names and the leagues covered. More than one exits 1 and lists them.
- When the names were typed away side first, the run is still opened with the real home side, and a line on stderr that begins with `note:` says so. stdout has the path alone.
- The fixture is looked for first on the scoreboards for yesterday, today and tomorrow in UTC, which include a match in play. If it is not there, it is the next league match between the two on the fixtures list. When those scoreboards have the match as finished or called off, `open` exits 1 with its status and says to pass `--date` for a later meeting.
- `--date` looks at that one day. It takes `YYYY-MM-DD` and no other form: anything else is a usage error. With no fixture found, the message says to pass a date, or to leave it out.
- The state comes from the match summary:

| Summary | State |
|---|---|
| `state` is `pre`, and either team's roster has fewer than eleven starters | `pre-expected` |
| `state` is `pre`, and both rosters have eleven starters | `pre-confirmed` |
| `state` is `in`, and the events show a half-time whistle with no second-half start after it | `half-time` |
| `state` is `in`, in play | `live-<minute>` |
| `state` is `in`, not at half-time, and the feed has no clock | Exit 1 |
| `state` is `post`, or the match is postponed, cancelled or abandoned | Exit 1 with the status |
| The match is delayed or suspended | Exit 1 with the status. The message says that it can be opened after the restart |

`match.json` holds the event id, the league, both teams' ESPN ids and names, the kickoff in UTC, the venue, the state, and the time the run was opened. An `open` that fails leaves no folder.

### `golazo sheet RUN_DIR`

Writes `sheet.md` and `baseline.json`. The first line of `sheet.md` is:

```text
SHEET <event_id> <as-of YYYY-MM-DD> <home> <away>
```

Section 10 lists the contents. `baseline.json` is the machine copy. It has these keys:

| Key | Value | Read by a command |
|---|---|---|
| `event_id` | The match | Yes |
| `rates` | The two goal rates, `home` and `away` | Yes |
| `rho` | The low-score correction parameter | Yes |
| `timing` | The share of goals in each of the six bands | Yes |
| `red` | The two red-card factors, `own` and `opp` | Yes |
| `players` | For each side, every squad player: `id`, `name`, `listed_position`, `usual_position` and the scoring `figure`, null with no minutes in the window | Yes |
| `eleven` | For each side, the confirmed eleven, or null | Yes |
| `corners` | For each side, `won`, `conceded`, `rank_won`, `rank_conceded` and `flag`. Too few matches for a flag is `false` here | Yes |
| `most_likely` | `home`, `draw` or `away` | Yes |
| `fit` | `half_life_days`, `goal_weight`, `xg_weight` and `version` | Yes |
| `reasons_in_the_rates` | The codes of a warning's reasons that the goal rates already allow for: `opponents`, and `goals-vs-xg` when the sheet's list names xG. A file from before this key has none: `live`, `check` and `gap` read it, and `price` refuses it | Yes |
| `league`, `state`, `as_of` | The league, the run's state and the date the sheet was written | No |
| `home`, `away` | Each side's `id` and `name` | No |
| `goals_per_sot` | The league's goals per shot on target, from the fit | No |
| `probabilities` | The baseline's `home`, `draw`, `away`, `over25` and `btts` | No |

`live`, `check` and `price` take only the keys marked Yes. The other keys are for a reader who goes back over a run.

It exits 1 and writes nothing when:

- the folder already has a file that rests on the sheet: `priced.md`, `live.md`, `rulings.md` or any worker's file. Until then the sheet can be written again
- a team name in the current season file has no mapping. The message names the script that drafts one
- football-data has no file for the current season yet. The message says that the tool works again once it is published
- a required ESPN field is absent. The message names the field

A team with no matches yet still gets a sheet. Its rate rests on the prior for promoted sides, and its averages are `N/A`.

### `golazo live RUN_DIR`

For a match at half-time or in play. Writes `live.md`, and `live.json` as the machine copy of the state. The first line of `live.md` is:

```text
LIVE <event_id> <minute> <home_goals>-<away_goals>
```

The minute is 45 at half-time and never more than 90. Contents:

- **State**: score, minute, period (`first half`, `half-time` or `second half`), and the clock shown, such as `45'+2'`.
- **Events**: goals, yellow cards, red cards and substitutions in order, each as `<minute>' <team>: <kind>: <the feed's text>`.
- **Substitutions**: for each, `<minute>' <team>: <on> (<position>) for <off> (<position>)`. The player off has the position he started in. The player on has his usual position from earlier starts, or his roster position. Either position is `unknown` when the feed has none.
- **On the pitch**: the eleven or fewer for each side now, with positions.
- **Sent off**: players and minutes.
- **By period**: for each 15-minute band so far and each side, shots, shots on target and corners, counted from the commentary's play types, and `shot xG`. A penalty that is not scored is a shot. `shot xG` is golazo's own figure, from where each shot was taken (`golazo/shotxg.py`). A band with no shot reads `0.00`, and a band whose shots have no value reads `N/A`. The total follows the same rule. A line under the table says that the commentary can arrive late, so these counts can run below Totals. Under it are `shot xG so far` with each side's total, summed before rounding, a line that says what the figure is, and, for a side with a shot of no value, a line that begins `shot xG leaves out` and gives the number.
- **Totals**: possession, shots, shots on target, corners, from the feed's own team totals.
- **Last 15 minutes**: the commentary lines, verbatim.
- **Baseline from here**: `goals still expected in the time left` for each side, the probabilities for the final result, the most likely final result, and who is likelier to score next. All of it is at the baseline's rates, with no adjustment, and is read from the grid of final scores that the remainder function gives (section 12), low-score correction included. The most likely final result is the one the wild card argues against. In added time a last line says what is left out, as below.

The last line of Baseline from here, and of Rates in `priced.md`, in added time:

| Moment | Line |
|---|---|
| The second half's | `minute 90: added time is not modelled, so the score is taken as final` |
| The first half's, before the whistle | `minute 45: first-half added time is not modelled, so the half is priced as over` |

With no commentary, By period and Last 15 minutes read `commentary not available`. So does By period when the commentary has no play types, because a table of zeros would say that there were no shots. The rest is still written.

`live.json` has exactly seven keys: `minute`, `home_goals`, `away_goals`, `reds`, `sent_off`, `substitutions` and `on_pitch`. `price` compares the match with it, and `check` compares the first line of `match-so-far.md`.

The command exits 1 and writes nothing when:

- the run is not a live one, or the match is not in play
- the folder already has `live.md`. A second live file would hide from `price` what happened after the workers read the first. A new run is opened with `golazo open`
- `baseline.json` is missing, is not as `golazo sheet` writes it, at any depth, or is for another match
- the feed has no clock during play, or no score or no line-up for a side
- the feed has not settled: a red card has no minute yet, the events list a red card for a player whom the line-up still has on the pitch, or a substitution has no team or not two players. The command reads the feed again after 20 seconds, and once more after another 20. If it has not settled by then, the message says to run the command again in a minute. A card for a member of staff, for a player on the bench or for one already substituted takes nobody off the pitch and is not refused

### `golazo check RUN_DIR`

Validates whichever worker files exist in the folder against their formats: the first line, every machine line, the limit of three proposals in a case, the one `KILL` line every case needs, the allowed direction for each brief, and the kinds and the sources a proposal may use in the run's state (section 13). It also refuses:

- notes with no `FACT` and no `QUIET` line for `availability`, `selection`, `manager` or `player-xg`. A fact whose statement begins with the opponent's name does not count
- a first line for another match, team or brief
- a `SOFAR` line whose minute or score is not that of `live.json`
- a `CHANGE` line whose first field is not, word for word, a line under Substitutions in `live.md`, a second line for one substitution, and a substitution with no line
- a `FRAGILE` line whose second field does not end with `likely to rise`, `likely to fall` or `could go either way`
- a `FRAGILE` line with no reason in its third field, with an unknown one before `other:`, or with `other:` and neither text nor a code after it. The message names the codes, also when the field is missing
- a wild card against a result that is not the most likely one: the baseline's before kickoff, and the most likely final result of `live.md` in a live run

It tests `read.md` when the folder has one:

| Test | Runs | Refused when |
|---|---|---|
| Headings | Always | The first line does not begin with `# `, the `## ` headings are not the sections of section 14 in their order, `State now` in a live run only, or the `### ` headings of The match are not its topics in their order. `Style` may be left out |
| Prices | Always | In the Headline, or in a row of the branch table, a number with a decimal point, a whole number before a `%` or `percent`, or a whole number alone in a table's cell is not one of the decimals in `priced.md` |
| Lines on the baseline | Always | The sentence and the lines on the baseline under The wild card are not those under Fragile in `priced.md`, each on a line of its own and in the same order. One left out, added, changed or moved is a fault. A line of The wild card counts when it is that sentence or begins with `in the baseline:`, `not in the baseline:` or `not checked:`. Capitals, bullets, quote marks, bold, backticks, typographic marks and a full stop at the end make no difference. Which warning the lines stand under is not tested |
| Figures in a paragraph | Before kickoff | A paragraph of a counted topic has more than 4 |
| Figures in all | Before kickoff | The counted topics have more than 60 between them |

The counted topics are Where they stand and how they come in, How each side scores and concedes and Style. A figure is a number in digits that stands on its own. A match score is one figure, and so is a record in the words `won 6, drawn 3, lost 0`. A date written YYYY-MM-DD, a band as Timing names it, the marker of a numbered list, and a number in the name of a club in the five leagues are none.

| Case | Output | Exit |
|---|---|---|
| Nothing wrong | `OK checked` and the names of the files it read, on one line | 0 |
| No worker file yet | `OK no worker file in the folder yet, so nothing was checked` | 0 |
| A bad line | On stderr, one line for each: the file's name, the line's number and the rule it breaks | 1 |
| `baseline.json`, `live.json` or `live.md` is missing or damaged, and a worker's file is compared with it | On stderr, a line that begins with that file's name | 1 |
| `read.md` is there and `priced.md` cannot be read | On stderr, a line that begins with `priced.md` | 1 |
| `match.json` is missing or damaged | On stderr, a line that begins with the run folder | 1 |

It reads only. The dispatcher runs it after each batch so a malformed file is caught while its worker can still be sent back. The judge runs it on its own read, and the dispatcher once more at the end (section 15). It does not read `rulings.md`, which `price` checks.

### `golazo price RUN_DIR`

Reads `baseline.json`, the four case files, `rulings.md` and `wildcard.md`, and in a live run `live.json`. Writes `priced.md`, and `priced.json` as its machine copy. The first two lines of `priced.md` are:

```text
PRICED <event_id> <state> <home%> <draw%> <away%>
PRICED_AT <time in UTC> [minute <minute> score <home>-<away>]
```

The second line carries the minute and score in a live run. The read takes its time, minute and score from it.

A run opened before kickoff and priced after the kickoff time has a third line. The prices are still those from before kickoff:

```text
PRICED_LATE the kickoff time, <YYYY-MM-DD HH:MM> UTC, has passed: these are prices from before kickoff
```

- If `priced.md` already exists in that folder, the command exits 1. A run is priced once. A failed attempt writes nothing, so it can be repeated.
- It refuses a `baseline.json` that is not as `golazo sheet` writes it, at any depth, or is of another match, and in a live run a `live.json` that is not as `golazo live` writes it. The rates must be above 0 and at most 10, the red-card factors above 0 and at most 1 (`own`) and 1.4 (`opp`), a player's figure from 0 to 10, `rho` within the fit's bound, and the six timing shares from 0 to 1 with a sum of 1. The state in `live.json` must have a minute from 0 to 90, no goals below zero, from 0 to 10 players sent off on each side, and no substitution of a team that is not playing.
- It refuses a case or a wild card of another match, a wild card that `check` refuses, and one against a result that is not the most likely one.
- It refuses a `baseline.json` without `reasons_in_the_rates`, which an older `golazo` wrote, and says to start a new run. `golazo gap` still reads such a file. So a run that is open when this key arrives is finished before it, or started again.
- It validates the rulings (section 13). A failure prints the line and the rule, and exits 1. Nothing is clamped silently.
- In a live run it fetches the match state again at that moment and prices from it. It refuses a feed that `live` would refuse, after the same two waits for one that has not settled. `priced.md` is stamped with that minute and score. If the score, the players sent off or the substitutions differ from `live.json`, `priced.md` has one `CHANGED` line for each difference, directly under the `PRICED_AT` line. The rulings are still applied. The run is not repeated automatically.

The `CHANGED` lines go in both directions, because the feed can take something back:

| Line | Meaning |
|---|---|
| `CHANGED score <home>-<away> to <home>-<away>` | A goal, or a goal that did not stand |
| `CHANGED sent off: <team> <player> <minute>'` | A sending-off since `live.json` |
| `CHANGED no longer sent off: <team> <player>` | A sending-off in `live.json` that did not stand |
| `CHANGED substitution: <team> <on> for <off> <minute>'` | A substitution since `live.json` |
| `CHANGED substitution no longer listed: <team> <on> for <off>` | A substitution in `live.json` that did not stand |

A sending-off is matched by team and player, and a substitution by team and both players. A minute that the feed corrects is no difference and prints nothing.

`priced.md` shows the baseline and the adjusted numbers side by side. Section 12 lists the markets. It repeats every ruling with its verdict, the `FRAGILE` lines, and the fit's parameters.

Above the `FRAGILE` lines stands one sentence, and under each line what the baseline allows for:

```text
What follows says whether the baseline allows for a reason. It does not say that the baseline rests on the flagged number.
FRAGILE <the worker's line, as it was written>
- in the baseline: <the printed words of each ticked reason that the goal rates hold>
- not in the baseline: <the printed words of each other ticked reason>
- not checked: <the text after other:>
```

A line that would be empty is left out, and with no warning there is no sentence. The sentence is there because about half of the warnings are on a last-six or a venue figure: `not in the baseline: a small sample` could be read as a price that is too high because of six matches, and the baseline is fitted on two seasons. Which reasons the rates hold comes from `reasons_in_the_rates` in `baseline.json`, and section 14 has the codes and their words.

Python adds `goals-vs-xg` to the ticks of a warning whose second field sets goals beside xG. It first takes off the ending of the field, which is a last clause with no digit, a phrase such as `'s goals against are likely to fall`, or the direction words alone. In what is left it looks for `xG` or `xGA`, together with a form of `goal`, `score` or `concede`. It goes by the words, so `1.33 goals from 1.35 xG` counts although there is no gap, and goals or xG named only in that last clause are missed. `wildcard.md` keeps the worker's own ticks.

### `golazo record RUN_DIR`

Writes `record.json` into the run folder, atomically. It exits 1 if the file exists. It reads `match.json` and `priced.json`, not `rulings.md`. It exits 1 unless `priced.md` and `read.md` exist. Section 17 has the fields.

### `golazo gap RUN_DIR`

Compares a recorded run with the market's price for the result, and prints one line. It writes nothing. It exits 1 without `record.json`, before it asks for the odds, and when the feed cannot be read.

```text
GAP WARNING Leeds United: market 54.0%, baseline 35.2% (18.8 points), adjusted 38.7% (15.3 points)
GAP Liverpool: market 37.5%, baseline 32.8% (4.7 points), adjusted 33.0% (4.5 points)
GAP N/A: ESPN has no usable odds for this match
```

The side is the one, home or away, where either of our prices is furthest from the market's. From 12 points the line is a warning. In a live run the line has the baseline only, from the full-match rates, against the last price before kickoff: the adjusted price is for the rest of the match. That price knows the line-ups and the baseline does not. The design is `docs/superpowers/specs/2027-01-01-market-gap-design.md`.

### `golazo score`

Reads every `runs/**/record.json` and the season files, and prints a report. It writes nothing. In a folder with no `runs/` it exits 1 and says to go to the repository. Section 17 has the report.

### `golazo backtest LEAGUE SEASON`

`golazo backtest LEAGUE SEASON [--half-life DAYS] [--goal-weight W] [--xg-weight W]`. Walks one past season in date order. For each match day it fits the baseline on earlier matches only, prices that day's matches, and accumulates the log loss. It prints one line for the result market and one for over 2.5. Each has the number of matches, three figures (the closing odds, the baseline, and the league's base rates as a floor) and the gap between the first two. When some matches had no closing prices, `(earlier prices for 3 of 380)` stands after the closing figure. The last line, `fits=98 rho_at_bound=20 xg_rows=170/170 xg_rows_before=0/380`, has the number of match days fitted, how many of those fits had `rho` at the end of its search range, and how many of the matches behind the last fit have xG, in the season itself and in the one before it. In a season before 2026/27 both are none, and `--xg-weight` then changes nothing. The season before is needed for the fit, so the first season of the files, 1993/94, is refused. A season before 2019/20 is refused too, because its file does not have the odds columns of section 6. Both messages name 2019/20. Section 11 has the pass mark.

## 10. The sheet

The sheet is the shared fact file. Every section has a fixed heading, so a worker cites `sheet: <heading>`. Each team has its own block for every section except Match and Baseline.

| Section | Contents | Source |
|---|---|---|
| Match | Competition, kickoff in UTC, venue, state, the size of the minutes window. | ESPN summary |
| Baseline | What the fit uses: the weights of goals and shots on target, the half-life, and the weight of xG and how many of the matches of each season have it. League average goals home and away. Each team's attack and defence strength. Home advantage. The two rates. Baseline probabilities for the result, over 2.5 and both teams to score. Last, the list of what is already in the goal rates, from the same fit, which the workers may not argue from. | The fit |
| Scoring | Matches played. Per match, for and against: goals, shots, shots on target, xG. Each for the season, the last six, and home or away only. Goals minus xG, for and against. The number of matches behind the xG figures, and a line `no xG for: <date> v <opponent>` for each match they leave out. Penalties scored and conceded. | Season file, scoreboards |
| Timing | Goals for and against in bands: 0 to 15, 16 to 30, 31 to 45 with added time, 46 to 60, 61 to 75, 76 to 90 with added time. Share of goals for and against after minute 75. | Scoreboards |
| Game state | Record after scoring first. Record after conceding first. Record by half-time position: leading, level, trailing. Matches where a lead was not converted into a win. `sent off`: the team's own players sent off this season, with the match and the minute. `opponent sent off`: the same for its opponents, without the player. Two lines under them say which matches they cover, and that the feed does not say whether a carded player was on the pitch, so a card shown on the bench or after a substitution is in them too. | Scoreboards, season file |
| Scoreline profile | Share of matches over 2.5, with both teams scoring, with a clean sheet, without scoring, drawn, and 0-0. Average total goals. Each for the season, and home or away only. | Season file |
| Style | Averages over the minutes window: possession, passes, crosses, long balls, tackles plus interceptions, clearances, fouls. | Summaries |
| Players | One row per player with minutes in the window: listed position, usual position, starts, share of the team's minutes, and per 90: goals, assists, shots, shots on target. Season totals. Shares of the squad's goals and of its shots on target: of those by the players on the roster, own goals not counted. A label says that the season columns and the squad shares come from the feed's roster and can be a match behind or ahead of the window columns. `season figures behind the window for:` names each player with more goals, assists, shots or shots on target in the window than in the season. `roster goals` and `on the roster with no minutes in the window:`, as below. | Summaries, roster, season file, scoreboards |
| Eleven | The usual eleven and its most-used formation. The confirmed eleven, formation and bench when published, otherwise `team sheet not published`. `MISSING`: each usual starter not in the confirmed eleven, with his share of minutes. `NEW`: each confirmed starter with under half the minutes. With nobody to name, or no team sheet yet, both read `none`. With a team sheet and no line-up in the window, both read `not available (no line-up in the window)`. The last two starting elevens in the window, as below. | Summaries |
| Schedule | The last matches the feed lists: date, competition, venue, opponent, result. The current league runs, as below. `still to be played before this match`: the fixtures between the run and the match, when there are any. Days since the last match and matches in the last 14 days, both counted at kickoff with those fixtures in them. The next two fixtures. Days until the next. Every opponent has its `league rank`, `N/A` for a club from outside the league. A postponed or cancelled fixture is left out. | ESPN, season file, standings |
| Table | Rank, played, points, goal difference, games left. The gap in points to first place. The Champions League places and the relegation zone, each worded for the side of the line the team is on, as below. | Standings |
| Corners | Corners won and conceded per match, the league rank of each, and `flag: yes` when either rank is in the league's top three or bottom three. A team with fewer than six league matches with corner figures has `flag: N/A (fewer than 6 league matches with corner figures)`. | Season file |

The **minutes window** is the team's last ten league matches this season, or all of them when fewer. The usual eleven and every player figure use it. A summer signing counts from his first match and a player who has left drops out. When fewer than three of its matches have a line-up, the Eleven section says the usual eleven is unreliable.

The season file is topped up from ESPN scoreboards for every date after its last row.

Each zone gap in the Table section is to the nearest team on the other side of the line, so a team inside a zone is never measured against itself:

| The team is | The line reads |
|---|---|
| In the Champions League places | `in the Champions League places; 10 points ahead of the first team outside them` |
| Outside them | `17 points behind the last Champions League place` |
| In the relegation zone | `in the relegation zone; 1 point from safety` |
| Above it | `25 points above the relegation zone` |
| In a table with no such zone marked | `Champions League places: N/A` or `relegation zone: N/A` |

### League runs

Two lines in Schedule, always printed:

```text
league runs, this season: wins 3, unbeaten 13, scored in 6, clean sheets 3
league runs at home, this season: unbeaten 7, scored in 3
```

The second reads `at home` for the home side and `away` for the away side, and covers its league matches at that venue only. Each line names every run of three or more matches that the latest match is part of, in this order: `wins`, `draws`, `defeats`, `unbeaten`, `winless`, `scored in`, `without scoring`, `clean sheets`, `conceded in`. `unbeaten` is left out when it is the same length as `wins`, and `winless` when it is the same length as `defeats` or `draws`, because the same matches under a second name say nothing new. With no such run the line ends in `none of three or more`. A run starts no earlier than this season's first match.

### The last two elevens

In Eleven, after `NEW`:

```text
last eleven (2026-12-26 v Leeds United, home, 4-2-3-1): <eleven names>
eleven before that (2026-12-21 v Chelsea, away, 4-2-3-1): <eleven names>
changes between them: 3
```

They come from the minutes window, so they are league matches only: a cup match in between is not seen, and the date is the only sign of it. A match counts only when the feed has eleven starters for the team. The formation is left out when the feed has none. With one such match only the first line prints. With none the line reads `last eleven: not available`. The changes are counted by player id.

### Two checks on the roster

Both stand under the Players table, and a note above the table explains each.

```text
roster goals 28, own goals for 0, team league goals 29: roster 1 short
on the roster with no minutes in the window: Emile Smith Rowe (4 appearances, 0 goals)
```

- **`roster goals`** prints only when the roster's goals and the own goals scored for the team do not add up to the team's league goals this season. `short` means that the roster has fewer. The cause is a roster that has not caught up with the latest match, or a scorer who is no longer on the roster, and the tool cannot tell which. `over` means that it has more, which can be a match the sheet's league rows leave out. `own goals for N/A` means that the scoreboards did not list every goal, so the own goals are unknown: the line then ends after the team's goals and gives no verdict. An empty roster prints no line, because its goals are unknown and not zero.
- **`on the roster with no minutes in the window:`** names each player on the roster who has an appearance this season and no minutes in the window, with the most appearances first. Substitute appearances are in the count. One is singular: `1 appearance`, `1 goal`. It does not say that a player is unavailable. Coming on in added time counts as no minutes. It does not print when there is no such player, or when no match in the window has a line-up. When only some have one, the line begins `on the roster with no minutes in the window (8 of its 10 matches have a line-up):`, and the note above the table says that a listed player may have played in one that has none.

## 11. The baseline

Each team has an attack strength and a defence strength. Each league has a home advantage. For home team *i* and away team *j*:

```text
home rate = attack[i] x defence[j] x home_advantage
away rate = attack[j] x defence[i]
```

- **Data.** This season and last season from the season files, topped up from ESPN.
- **Weighting.** Recent matches count more, by an exponential decay in days. The half-life is chosen by `backtest`.
- **What is fitted.** Goals, shots on target and xG. A match's base is a blend of its goals and its shots on target scaled by the league's goals per shot on target, and its goals alone when the shots on target are missing. The blend weight is chosen by `backtest`. When the row has xG for both sides, what the fit observes is `(1 - xg_weight) x base + xg_weight x xG`. When it does not, it is the base.
- **xG.** The season file's figure, not scaled to goals. A cell that is not a finite number from 0 up is read as missing. Its weight, 0.4, was chosen and judged on golazo's own `shot xG` over seven seasons, because the season files have xG from 2026/27 on only (`docs/baseline-xg.md`).
- **Promoted teams.** They start from the average strengths of promoted teams in earlier seasons and move with this season's matches.
- **Low scores.** The grid uses the Dixon and Coles correction for 0-0, 1-0, 0-1 and 1-1, with one parameter per league, `rho`, fitted on actual goals. It is searched from -0.20 to 0.20 in steps of 0.01.

### The pass mark

`backtest` prints the log loss of the result market for the closing odds, for the baseline, and for the league's base rates (the share of home wins, draws and away wins, applied to every match). A forecast that knows nothing scores 1.0986.

The baseline and `backtest` are built first. The decay and the blend weight are chosen on 2024/25, one pair of values for all five leagues, and stored in the package for `sheet` to use. The prior for promoted teams is computed from seasons up to 2024/25 only. The mark is then judged on 2025/26 with those values untouched, so the gate is not tuned on the season it is judged on. A new tuning computes the prior first, because the choice of the pair depends on it. If the baseline's result log loss is more than 5% worse than the closing odds' in any of the five leagues, the build stops and the owner is told before any worker is written. The base-rate line shows how much of that gap a know-nothing forecast would cover.

### The gap to the market

Measured on 2026-12-29 over 12,459 matches: the five leagues, 2019/20 to 2025/26, at the stored settings. The baseline's result log loss is 0.9882 and the closing odds' 0.9705, so the baseline is 1.8% behind. The scripts were not kept.

Every figure in this part is of the fit without xG. With xG the baseline does lean about 4 points low on favourites: on `shot xG` over the same seven seasons, the sides it puts at 60% or more won 72.5% against the 68.5% it gave them. That is with xG in the present season only. Once both seasons have it, from August 2027, it is about 4.6 points: 2,539 sides, 68.2% said and 72.8% won (`docs/baseline-xg.md`).

- **Without xG, the baseline knew less. It did not lean.** Take the favourites that the market puts at 60% or more, 3,350 matches: the baseline says 65.6%, the market 69.9%, and 72.2% won. Take the favourites that the baseline itself puts at 60% or more, 2,876 matches: it says 68.8%, and 70.9% won. Choosing the matches by one forecaster's view makes the other look timid, so the first comparison overstates the fault.
- **One band was low.** Where the baseline gives a favourite 60 to 70%, 1,808 matches, it says 64.3% and 67.8% won. Above 70% it is right: 74.1% against 73.8%, and 84.2% against 84.1%.
- **No setting corrected that band.** Widening the gap between the two rates by 5% is worth 0.0003, with an error of 0.0002. It makes `ger.1` worse, and it takes the favourites above 70% too high, 75.7% against 73.8%. Fitting goals alone is worse, 0.9926, and too sure: where it says 74.4%, 71.6% won. The shots on target in the blend hold the strengths together. The low-score correction is worth 0.0005 on the result, and a wider search for `rho` is worth less than nothing: with the bound at 0.40, `rho` changes in 324 matches, to -0.24 at the lowest, and there the result is worse by 0.0005, both teams to score by 0.0004 and the exact score by 0.0023.
- **Who starts explained a little.** Over 1,509 matches of 2025/26, each side's eleven was set against its last ten league line-ups, as the share of the usual eleven's minutes that today's eleven holds. The difference between the sides explains 13% of where the market and the baseline disagree. A weight of 0.6 on that difference was the best by goals and by the market's prices alike: one regular starter replaced by a fringe player takes about 2.5% off his side's rate and adds 2.5% to the opponent's. On leagues the weight was not chosen on, the result log loss moves by -0.0012, with an error of 0.0015, and the market's strong favourites move from 65.2% to 65.4% against 68.9%. It is not built. The gain cannot be told from zero on one season, and it exists only once a team sheet is out.
- **The yardstick is low on favourites as well.** Normalising the inverse odds puts a side at 64.7% where 68.0% won, and a long shot at 13.7% where 12.5% won. Shin's method gives 65.8% and 13.0%. It moves the closing odds' log loss by 0.0003, and the sign changes from season to season, so `score` and `backtest` use the simpler one.

Without xG, a read well under the market on a favourite was therefore missing information, not miscounting. With xG, part of the distance is the lean above.

## 12. Pricing

### The grid

The probability of each score from 0-0 to 10-10 is the product of two Poisson probabilities at the adjusted rates, times the low-score correction, renormalised. Every market except the scorers and the corners line is read from this one grid, and so are the branches, so they cannot contradict each other. The branches recombine to the headline exactly. In a live run the grid is the one the remainder function gives.

### Markets in `priced.md`

| Market | Definition |
|---|---|
| Result | Home, draw, away. |
| Margin | Home by two or more, home by one, draw, away by one, away by two or more. The five sum to one. |
| Totals | Over 1.5, over 2.5, over 3.5. |
| Both teams to score | Both sides at least one. |
| Likeliest scores | The five most probable scorelines. |
| Expected goals | The two goal rates. In a live run also the goals each side is still expected to score, as below. |
| Most likely result fails | One minus the largest of the three result probabilities. |
| Scorers | The three likeliest per side. Only in `pre-confirmed` and live runs. |
| Corners | One line, only when either team's sheet has `flag: yes`: both teams' averages and ranks. No probability. |
| Next goal | Live runs only: home, away, no further goal. |
| Branches | Below. |

Expected goals, result, margin, totals, both teams to score, the likeliest scores and the most-likely-fails figure are shown twice: baseline and adjusted. Scorers, the next goal and the branches are shown at the adjusted rates.

### Scorers

A player's expected goals in the match are his team's adjusted rate, times his share of the eleven's scoring, times his expected minutes over 90. His probability of scoring is one minus the exponential of minus that figure. His scoring figure is a blend of his goals per 90 and his shots on target per 90 scaled to goals. Own goals count for the team's rate and for no player.

In a `pre-expected` run the scorers line says to wait for the team sheets. A rate adjustment for a missing striker does not remove him from the shares, so a list before the team sheet could name a player who is out.

In a live run the list covers the players on the pitch. A player's expected goals are the goals his side is still expected to score, from the grid, times 0.9, times his share of the scoring figures of the rated players on the pitch. The other tenth is for substitutes still to come and for own goals. The formula treats those goals as a Poisson count. In play they are not quite one, because of the low-score correction, so a player with two fifths of his side's goals can be out by about a point, and by up to 1.3 for a strong side that trails.

### The remainder function

One function prices the rest of a match from a given minute, score and set of players sent off. It scales each adjusted rate by the share of scoring still to come and by the red-card factors, builds the grid for the remainder, and adds the current score. It then weights each final score by the low-score correction at the full-match rates, and renormalises. A state priced live therefore equals the pre-match grid given that state. This is exact with no sending-off, and an approximation after one.

- **Share of scoring still to come.** From the league's goals this season by minute band, on the scoreboards the sheet fetched. While those hold fewer than 100 goals, one typical spread is used for every league. At half-time it is the second half's share, a little over half.
- **Red cards.** A side with a player sent off scores at about two thirds of its rate, and its opponent at about one and a quarter. These are published estimates used as constants.
- **Next goal.** Read from the grid of final scores this function gives. With *i* home goals and *j* away goals still to come, the next goal is the home side's with chance `i / (i + j)` and the away side's with chance `j / (i + j)`. Each is summed over the grid. No further goal is the chance that the current score is final.
- **Goals still expected.** Read from the same grid: the mean of a side's final goals, minus its goals now. The low-score correction is in it.

In play the correction moves this figure away from the rate that is left. Before kickoff it does not: there the mean is the rate. An example, with the baseline of the Aston Villa v Liverpool run of 2026-12-28, whose `rho` is -0.14 (rates 1.5882 and 1.4268):

| State | Rates left, before the correction | Goals still expected | No further goal |
|---|---|---|---|
| 75', 0-0 | 0.3529 and 0.3171 | 0.2958 and 0.2632 | 61.4% |
| 75', 1-0 | 0.3529 and 0.3171 | 0.3834 and 0.3691 | 44.5% |
| 75', 2-1 | 0.3529 and 0.3171 | 0.3529 and 0.3171 | 51.2% |

At 2-1 the two pairs are equal, because the correction touches only 0-0, 1-0, 0-1 and 1-1.

The corrected goals are not a Poisson count. Turning the first row's two figures back into a chance of no further goal gives 57.2% and not 61.4%, so that chance is always read from the grid. The grid stops at ten goals a side, so the mean falls a little short for a strong side early in the match: by 0.0005 at 2.5 goals left and by 0.015 at 3.8.

One function gives the goals still expected, and `live.md`, `priced.md`, `priced.json`, the record and the live scorers all use it. A live `priced.md` has two tables under Rates, each with a baseline and an adjusted column:

| Heading | Figures |
|---|---|
| `goals still expected in the time left` | The goals still expected, from the grid |
| `full-match goal rate, sendings-off not counted` | The two rates for the whole match, before the remainder function |

Before kickoff there is one table, headed `goal rate`. In added time a line under the two live tables says what is not modelled (section 9).

The correction is a required input. It has no default, because a price without the headline's own correction would contradict the headline. Live pricing, the next goal and the live branches all use this function at the current state.

### Branches

| Run | Branches |
|---|---|
| Before kickoff | Home scores first. Away scores first. No goals. 0-0 at minute 60. |
| Live | Home scores next. Away scores next. No goal in the next 15 minutes. |

Each branch shows its own probability and the result probabilities given that it happens. Both are read from the headline's grid. Each final score is weighted by the chance of the event given the goals to come, *i* home and *j* away. The branch's probability is the sum of the weighted grid, and its results are that grid renormalised:

| Branch | Weight |
|---|---|
| Home scores first, or next | `i / (i + j)` |
| Away scores first, or next | `j / (i + j)` |
| No goals | 1 when *i* and *j* are both zero, otherwise 0 |
| 0-0 at minute 60, or no goal in the next 15 minutes | `(share of scoring left after the spell / share left now) ^ (i + j)` |

The weights of "home scores first", "away scores first" and "no goals" add up to one for every final score, which is why those branches recombine to the headline exactly. Live, the two "scores next" branches and the chance of no further goal do the same.

## 13. Adjustments

### Targets and kinds

| Target | Effect |
|---|---|
| `home_rate` | Multiplies the home side's rate. |
| `away_rate` | Multiplies the away side's rate. |
| `tempo` | Multiplies both rates. For facts that move both sides' scoring the same way: a style that makes a side's matches low or high scoring at both ends, the stakes, the weather, the state of the match. A fact that moves one side's scoring, such as a missing striker or goalkeeper, belongs to a rate. |

| Kind | Cap on one adjustment | Covers | Allowed in |
|---|---|---|---|
| `lineup` | 12% | Who plays: who starts, who is missing, who returns | Every run |
| `tactics` | 8% | How a side plays, and what its numbers say about its scoring or conceding: shape, style match-up, recent form | Every run |
| `context` | 4% | The schedule, the table and the occasion: rest days, rotation intent, stakes | Every run |
| `in-play` | 10% | What has happened in this match: momentum, substitutions, bookings. Not a sending-off, which `price` already applies | Live runs only |

The net move on `home_rate` and on `away_rate` is capped at 20% each. The net move on `tempo` is capped at 10%. The net is the product of the applied adjustments on that target. In the worst case one rate moves about 30% from its baseline. These are starting values.

`context` has the smallest cap for two reasons. The owner said the table matters less inside one match. And stories about motivation are where a language model over-reaches.

### The applied rates

```text
adjusted home rate = home rate x product(1 + s/100 for applied home_rate lines)
                               x product(1 + s/100 for applied tempo lines)
adjusted away rate = away rate x product(1 + s/100 for applied away_rate lines)
                               x product(1 + s/100 for applied tempo lines)
```

### The minutes rule

This is the guard against counting a fact twice.

- An absence counts only if the player had at least half of his team's minutes over the minutes window. Otherwise his absence is already in the baseline, or, for a player with no minutes in the window, there is no share to test him on.
- A return counts only if he had less than half, and is in the confirmed eleven or is reported to start.
- When a side's Players table has no rows, no share is known, and no absence or return of that side counts.

A published team sheet outranks the notes. A side's team sheet is published when the sheet's Eleven section shows a confirmed eleven. From then on a player who starts is not absent, and a player who does not start is not a starter, whatever the notes say. A player `live.md` shows on the pitch is not absent either. "Reported to start" counts only while the team sheet is not out.

The judge applies these rules from the sheet and `live.md`. `price` does not check them.

### A proposal

An advocate writes proposals in its case file:

```text
PROPOSE <target> <size> <kind> | <fact> | <source>
```

- `<size>` is a signed percentage with at most one decimal, with an explicit sign, and not zero.
- `<source>` is one section of the sheet or one file, from this list:

| Run | Sources |
|---|---|
| Every run | `sheet: <section>`, with a section name from section 10, `notes-home.md`, `notes-away.md` |
| Live runs, in addition | `live.md`, `match-so-far.md` |

`check` and `price` refuse any other source. They go by the name and the run's state, and do not test that the file exists, because a live run's notes are in an earlier run's folder. The source is the one the deciding figure comes from. For an absence or a return it is the notes file that reports it, or `sheet: Eleven` when a `MISSING` or `NEW` line shows it. When the fact also quotes a figure from a second section or file, the fact says in words where that figure is from.

Each brief may propose in one direction only:

| Brief | May propose |
|---|---|
| `home`: the home side is stronger than the baseline says | `home_rate` up, `away_rate` down |
| `away`: the away side is stronger than the baseline says | `away_rate` up, `home_rate` down |
| `open`: more open than the baseline says | `tempo` up |
| `tight`: tighter than the baseline says | `tempo` down |

A case has at most three proposals.

### A ruling

The judge writes one line per proposal in `rulings.md`:

```text
RULING <accept|shrink|reject> <target> <size> <kind> | <reason> | <case file>#<n>
```

`<n>` is the position of the proposal among the `PROPOSE` lines of that case file, counting from one. Lines that begin with `#` are comments.

`price` exits 1 unless all of these hold:

1. Every `RULING` line parses, and its reference names a real proposal with the same target and kind.
2. Every proposal in the four case files has exactly one ruling.
3. An `accept` has the proposed size. A `shrink` has the same sign and a smaller size, not zero. A `reject` repeats the proposed size, which is not applied.
4. A proposal in a direction its brief may not use, or of a kind the state does not allow, is rejected.
5. Every applied size is within its kind's cap.
6. The net move on each target is within its cap.

Rules 1 to 3 are what make "the judge cannot originate a proposal" a fact and not an instruction.

Example:

```text
RULING accept away_rate -6 lineup | first-choice striker out, 82% of minutes, 31% of shots on target | case-home.md#1
RULING shrink tempo -3 tactics | both sides' matches run low, but the proposed 5 leans on six matches | case-tight.md#1
RULING reject home_rate +5 context | "lifted by the derby win" has no figure behind it | case-home.md#2
```

## 14. Workers

Five definitions in `.claude/agents/`. Each reads only the paths it is given, writes only its own file, and replies with that path and nothing else. A reply that contains a report body is ignored. The file is what counts.

| Definition | Runs | Model, effort | Tools | Reads | Writes |
|---|---|---|---|---|---|
| `gatherer` | Once per team, together. Before kickoff only | sonnet, medium | Read, Write, WebSearch, WebFetch | The sheet, the web | `notes-home.md` or `notes-away.md` |
| `match-reader` | Once. Live runs only | sonnet, medium | Read, Write | The sheet, `live.md`, earlier notes if any | `match-so-far.md` |
| `advocate` | Four together, one brief each | sonnet, medium | Read, Write | The sheet, the notes when they exist, and the live files in a live run | One case file |
| `wildcard` | Once, in the advocates' batch | sonnet, medium | Read, Write | The same files as an advocate | `wildcard.md` |
| `judge` | Once | opus, high | Read, Write, Edit, Bash | Everything above | `rulings.md`, `read.md` |

The four advocates and the wild card use the same model and effort, so the judge does not rate the better writer. The judge is the one worker that decides a conflict, so it has the stronger model and high effort. No worker has the tool that starts another worker.

### `gatherer`

Collects what Python cannot see about one team, and passes on the team news about its opponent that it meets on the way. It makes no assumption and no decision.

| | |
|---|---|
| Given | The team, the sheet path, its output path. |
| Must find | Who is unavailable and why (injury, suspension, illness, other), and for a ban the card and the match it was shown in. Who is back. The expected eleven when the team sheet is not out. A predicted line-up on a preview or a line-up site counts as one, and is `reported`. At least two sites that do not carry the same article are tried before `QUIET selection`. Each different eleven is its own fact. One that two sites share is one fact that names both, unless the two pages carry one article. The statement says what the page calls it, such as a writer's prediction or a fan vote. It says so when the page is older than the team's last match, and says `undated page` when the page has no date. A change of manager this season. A stated selection decision, such as a confirmed rest. |
| May add | The season xG of the team's two or three players with the highest xG, and of its two leading scorers by the sheet, when an open page states it, labelled as that source's figure, with the competition when the page names it. Their goals may be quoted beside it when that page gives them, never copied from the sheet. |
| Must | Give every fact a source it actually opened, a date, and `confirmed` or `reported`. The date is the source's, never the event's. Prefer the club or the league over a rewrite. When two sources disagree about a player, report both, each on its own line. Use the player's name as the sheet spells it. Report what a page opened for its own team says about the opponent's absences, returns, rests or expected eleven, as an `availability` or `selection` fact whose statement begins with the opponent's name. Report a quote for what it was said about: when a player will train is not when he will play, and a quote about an earlier match names that match. Give a period, such as "three or four weeks", with the day it was said or is counted from, when the page gives it. Write the manager's quote and the page's own claim as two facts, `confirmed` and `reported`. Count two pages with one article as one source: the source is the page that was opened, and the statement says whose article it is. Look for a printed date at the top, under the headline and at the foot before calling a page undated. |
| Must not | Add a detail the source does not state, or drop a doubt it does. Say of each player what a page says of a group. Write from a page that no longer holds, or that is about another match and says nothing that still holds for this one, an old or undated expected eleven excepted. Retype a sheet number. Predict a result. Suggest an adjustment or a size. Describe mood. Fill a quiet topic with an older story. Search for the opponent's news. Carry a price, odds or a pick from a betting preview into the notes. Run `golazo`. |

A coach's press conference is a source for who is available and who is rested. It is not a source for how the team feels.

`confirmed` means that the club or the manager has said it in their own words, a direct quote included whoever printed it, or that an official source such as the club's or the league's site lists it. Everything else is `reported`.

Output:

```text
NOTES <team> <event_id>
FACT availability confirmed | <player> out, hamstring | <source name and URL> | <date>
FACT availability reported | <player> doubtful, ankle | <source name and URL> | <date>
FACT availability reported | <opponent>: <player> will not play, thigh | <source name and URL> | <date>
FACT selection reported | expected eleven, a writer's prediction: <names> | <source name and URL> | <date>
FACT manager confirmed | <name> appointed on <date> | <source name and URL> | <date>
FACT player-xg reported | <player> 7.4 xG and 5 goals in 15 matches, <competition> | <source name and URL> | <date>
QUIET selection | no expected eleven found
```

The categories are `availability`, `selection`, `manager`, `player-xg` and `other`. A topic with nothing found gets a `QUIET` line, which is about the gatherer's own team only. `golazo check` refuses a file with no line for one of the first four categories. The file contains nothing else. The recency rule is about news, not about states still in effect: a long-term absence whose expected return is after the match, a suspension still being served, or a manager appointed this season is reported with the date of its source however old that is. An older story that is no longer in effect, or was only ever a one-off report, never fills a quiet topic.

### `match-reader`

Describes the match so far. It decides nothing.

| | |
|---|---|
| Given | The sheet, `live.md`, earlier notes for this match when they exist, its output path. |
| Must describe | What each substitution changed in personnel and shape. Which side has had the chances in each period and in the last 15 minutes. Cards, and who is at risk of a second. An injury or a knock the commentary shows. |
| Must | Quote counts from `live.md`. Take positions from `live.md`. Say `unknown` when a position is unknown. Count the last 15 minutes from the lines under that heading, because `live.md` prints no totals for them. In that count a penalty that is not scored is a shot, a saved one on target, and an own goal is not a shot. Write one `CHANGE` line for each line under Substitutions in `live.md`, and begin it with that line, copied word for word. Write none when that section says `none`. When `live.md` says `commentary not available`, say that, and not none or zero. Read counts by period that are below Totals as late commentary, and not as an event. Quote `shot xG` and each side's total beside the counts, by that name. Say that `N/A` there is not available, and not none or zero. Say how many shots a `shot xG leaves out` line counts. |
| Must not | Predict. Suggest an adjustment or a size. Describe Baseline from here, which is a calculation. Write that the match or the half is over when `live.md` has an added-time line. Compare `shot xG` with the sheet's xG, subtract one from the other, or set this match's goals against it as a sign of what comes next. Work out `shot xG` for the last 15 minutes. Search the web. Run `golazo`. |

Output:

```text
SOFAR <event_id> <minute> <home_goals>-<away_goals>
CHANGE <the substitution's line in live.md, word for word> | <label> | <one sentence>
```

followed by four short prose sections: Chances by period, Last 15 minutes, Cards and risk, Knocks.

A `CHANGE` line quotes the line that Python printed, and does not restate it in a form of its own. The reading needs to say which substitution it is about, and a quote that `check` compares letter by letter cannot come to differ from `live.md`: the minute, the team, both players and both positions are Python's. A number for each substitution would be less to copy, but a reading under the wrong number could not be seen, and every later worker would have to look the number up.

The label on a `CHANGE` line is one of:

| Label | Meaning |
|---|---|
| `attack` | More attacking players or a more attacking shape than before. |
| `defend` | More defensive players or a deeper shape. |
| `control` | A midfielder or a possession player on, to hold the ball. |
| `like-for-like` | Same role, fresh legs. |
| `forced` | An injury, or a booked player withdrawn. |

### `advocate`

Argues one brief. It does not see the other three cases or the wild card.

| | |
|---|---|
| Given | Its brief, the sheet, the notes when they exist, and in a live run `live.md` and `match-so-far.md`, and its output path. It is never given an earlier run's rulings. |
| Must | Propose at most three adjustments in its allowed direction. Tie each to a fact with its source. For an absence or a return, give the player, his minutes share, and whether the news is `confirmed` or `reported`. End a fact from the sheet with the strongest figure against the proposal in the same section, from either team's block, in one clause and without answering it. In Scoring and Scoreline profile, look for it first in the venue column beside the figure quoted. When a proposal rests on recent results, give in the prose the `league rank` of the opponents that Schedule lists, and any sending-off in those matches. Name the strongest objection the facts support, and say why it does not win. End with the fact that would kill the case, in a thin case too. |
| Must not | Add a fact that is not in its inputs. Count two measures of the same thing as two reasons, such as the shots, the shots on target and `shot xG` for one period, or for periods that overlap. Compare `shot xG` with the sheet's xG, subtract one from the other, or set this match's goals against it as a sign of what comes next. Argue few chances from a figure that a `shot xG leaves out` line says is incomplete, or from `N/A`. Upgrade a `reported` fact to `confirmed`, or a `QUIET` topic to a fact. Call an absence from this match confirmed on a quote about an earlier one. Write that a side was a man short because of a `sent off` line. Argue from an added-time line that the result or the half is settled. Propose on a notes fact that the published team sheet or `live.md` contradicts. Say that a figure covers more than the sheet says it does. Search the web. Run `golazo`. State a probability or a result. Propose a change for a reason that is on the sheet's list of what is already in the goal rates. |

If the facts do not support the brief, it says the case is thin and proposes nothing. It does not manufacture a case.

In a live run an `in-play` proposal may rest on the shots, the shots on target or `shot xG`.

Each brief has its own guidance in the one definition:

- **`home` and `away`**: lineup (who is missing or back, against the minutes rule), recent scoring and conceding against the season, the style match-up, and schedule facts that touch one side.
- **`open`**: both sides' scoring and conceding, timing, both-teams-to-score and over 2.5 shares at this venue, a game state that forces a side forward, attacking changes.
- **`tight`**: draw, 0-0 and clean sheet shares at this venue, a low block, a side that protects a lead, defensive changes, stakes that make both sides careful.

Output:

```text
CASE <brief> <event_id>
PROPOSE <target> <size> <kind> | <fact> | <source>
```

then the argument in prose, then:

```text
KILL | <the fact that would kill this case>
```

A thin case has `PROPOSE NONE` in place of the proposals. It still has its prose and its `KILL` line: `golazo check` refuses a case with no `KILL` line, or with two.

### `wildcard`

The one voice that assumes the consensus is wrong. It writes how the most likely result fails to happen. In a live run that is how the current state flips. It cannot propose an adjustment.

| | |
|---|---|
| Given | The same files as an advocate, and its output path. |
| Target | The result with the highest baseline probability, from the sheet's Baseline section, or from `live.md` in a live run. |
| Must | Always write the route: the sequence by which the unlikely result happens, tied to sheet facts. Write zero to three `FRAGILE` lines, each naming any number on the sheet, a venue split included, which way that number is likely to move from here, the codes for why it is thin, and why it is thin in words. Tick every reason that the line gives, in its number or in its sentence. When it cannot tell which way, it writes `could go either way`. The second field ends with `likely to rise`, `likely to fall` or `could go either way`. Check each step of the route against the sheet's figure for that step, for both sides: a goal in a spell against that band in Timing, what follows a goal or a half-time score against Game state. Give both sides' figure in every step. When a step runs against its figure, say so in the step and give the figure. In added time, take the route through what is still to be played. Name a sign to watch for only when the sheet shows it is unusual for the favourite, or, when the target is a draw, for the side the sign is about. |
| Must not | Write a `FRAGILE` line with no sheet number behind it, or one on `shot xG`, or one because of the minute or a sending-off in this match, which the live baseline has. Compare `shot xG` with the sheet's xG, or set this match's goals against it as a sign of what comes next. Rest a flag or a step of the route on a doubt in the notes that the published team sheet or `live.md` has settled. Write as settled an absence that the notes report, doubt, or take from a quote about an earlier match. Write that a side was a man short because of a `sent off` line. Call a side weak that has no `league rank` on the sheet. Propose an adjustment or a size. State a probability. Say whether the baseline allows for a reason. Search the web. Run `golazo`. |

What counts as thin: goals far above or below xG, a small sample, a scoring record that rests on penalties, a record that collapses after conceding first, a run of weak opponents by their `league rank`, a key player just back.

The third field of a `FRAGILE` line has one or more of these codes, with a comma between them and `other:` last:

| Code | Tick it when the number is thin because | Printed as |
|---|---|---|
| `goals-vs-xg` | goals run far above or below xG | goals far from xG |
| `opponents` | the opponents were weak, or strong | the strength of the opponents |
| `small-sample` | it rests on a handful of matches, or on one big score | a small sample |
| `line-up` | a usual starter behind it is out or doubtful, or a player is only just back | who plays |
| `penalties` | it rests on penalties | penalties |
| `red-card` | a sending-off may explain one of the results | a sending-off in an earlier match |
| `recent-change` | the line argues that things are different now, as with a new manager or more chances allowed of late. When it only argues that six matches are few, it is `small-sample` | a recent change |
| `shots` | it is about the number of shots, or goals from shots. Not shots on target | shots |
| `other: <text>` | none of these fits | the text itself |

A code given twice counts once, and a code that stands between commas after `other:` is a tick like any other. A code is known by its letters alone, so `goals-vs-xG`, `lineup`, `**small-sample**` and `small sample` all count, because a refusal uses up the worker's one send-back. `line-up` is for a usual starter, because the minutes rule says that the baseline already has the absence of a player with less than half of the minutes. `red-card` is printed as a sending-off in an earlier match, because the live prices already have a sending-off of this match. Set pieces, a record after conceding first, goals against shots on target and the normal gain from playing at home have no code, and go under `other`. The baseline can hold two reasons: `opponents` always, and `goals-vs-xg` when the sheet's list names xG. The definition of the worker does not say which, because Python prints it (section 9).

Output:

```text
WILDCARD <event_id> against <home|draw|away>
FRAGILE <sheet section> | <the number>, <which way it is likely to move> | <reasons> | <why it is thin>
ROUTE
```

then up to 250 words of prose.

### `judge`

Rules, prices, and writes the read.

| | |
|---|---|
| Given | Every file in the run folder, and an earlier run's notes and rulings for the same match when they exist. |
| Rulings | One per proposal: accept, shrink or reject. It cannot originate one. |
| Must check | Every figure the fact quotes, each in the file it comes from. For an absence or a return, the player's minutes share in the Players section too. The minutes rule. That no proposal rests on a notes fact that the published team sheet or `live.md` contradicts. That a `tempo` proposal rests on a fact that moves both sides' scoring. That no proposal, whatever its kind, rests on a sending-off in this match. That shots, shots on target and `shot xG` for one period, or for periods that overlap, count as one fact. That no proposal's fact compares `shot xG` with the sheet's xG, subtracts one from the other, or sets this match's goals against it as a sign of what comes next. That no proposal argues few chances from a figure that a `shot xG leaves out` line says is incomplete, or from `N/A`. The figure against that the advocate gives, or one it finds itself when the fact has none. Every proposal with the same kind of evidence by the same test, whichever side it helps: a last-six figure against the season and against that side's split at this venue, and a `tempo` figure against the home side's home split and the away side's away split. When two proposals fail the same test by about the same share, they are cut by about the same share. The reason says what the check showed. That no proposal's reason is on the sheet's list of what is already in the goal rates. One that also has another reason is shrunk to what that one supports. The list does not stop a doubt about a figure, such as weak opponents behind a last-six figure. A reason that is on the list never makes a flag support for a proposal. |
| Must shrink | While the team sheet is not out, a proposal that rests on a `reported` selection. A proposal that relies on a number a `FRAGILE` line flags staying as it is. A flag is cited only against a proposal that rests on the flagged number. |
| Order | Write `rulings.md`. Run `golazo price` once. Write `read.md` from `priced.md`. Run `golazo check`, and correct `read.md` once. |
| Must not | Add a fact. Edit `rulings.md` after pricing. Put a probability or a goal rate for this match in `read.md` that is not in `priced.md`. Compute a new figure: no sum, difference, average, rate, share or percentage. It may count the rows a list shows. A figure quoted from the sheet, the notes or the live files is quoted as its file has it. Advise a bet, a stake or a price. Search the web. Run any command but `golazo price` and `golazo check`. |

If `price` exits 1, the judge reads the reason, corrects `rulings.md`, and runs it once more. A second failure ends the run.

If `check` prints a line about `read.md`, the judge corrects the read for every such line, with `Edit`, and runs it once more. It replaces a wrong price with the one in `priced.md`. It copies a missing or a changed line under The wild card from `priced.md` again, under the flag it belongs to, and moves a whole flag with its lines when only the order is wrong. It takes a `shot xG` out of the Headline and the branch table. Where there are too many figures it takes out those that carry least, and does not write one as a word or move it to a topic that is not counted. It splits a crowded paragraph only when each half has a point of its own. The rules for the read hold for what it changes. What is left after that stays, and the dispatcher shows it to the owner. A line about another file is not the judge's to mend.

A `FRAGILE` line is a reason to shrink or reject a proposal only when the proposal relies on the flagged number staying as it is. A flag that expects the number to move the way the proposal argues agrees with the proposal, and is not a reason to shrink it. A flag that says `could go either way` is a reason to shrink. `check` refuses a flag with no direction. A flag is never a reason to add a proposal or to enlarge one.

`read.md`, in this order:

1. **Title.** The match, the state, and when it was priced. With a `PRICED_LATE` line, that the kickoff time had passed and that these are prices from before kickoff.
2. **State now.** Live runs only: the minute and score from the `PRICED_AT` line, each goal and any sending-off so far, each side's `shot xG so far` with the minute of `live.md`, and every `CHANGED` line with the rulings it undercuts. With an added-time line under Rates, that the match or the first half is still being played. The read then nowhere calls the result certain or the half over.
3. **Headline.** A table of the result, margin, totals and both teams to score, then the likeliest scores and the two goal rates. Adjusted, with the baseline in brackets. In a live run the two figures are the goals still expected in the time left, called by that name. Then at most three sentences, below.
4. **How it plays out.** The script in a few sentences, then the branches as a table, then which way the result and the total goals moved from the baseline. A live run begins with who is likelier to score next.
5. **The match.** Five topics, each under its heading: Who is in and who is out, Where they stand and how they come in, How each side scores and concedes, What is around this match, and Style when there is a clear contrast. Where two figures are set side by side and the gap between them is on the sheet's list of what is already in the goal rates, it says once that the baseline already allows for this.
6. **Scorers and corners.** The scorers as `priced.md` has them, or that they wait for the team sheets. The corners line, or that neither side is flagged for corners. A side with too few matches for a flag is said to have too few.
7. **The wild card.** The route, the probability that the most likely result does not happen, and the `FRAGILE` lines, in the order of `priced.md` and without their codes. The sentence of `priced.md` on what follows stands on a line of its own, and under each flag its lines from there, word for word, each as a bullet of its own. The read does not say there in its own words what the baseline allows for, because these lines say it. They are about the baseline and not about the rulings. So when an applied ruling rests on the flagged figure, or on the reason of the flag, such as the same absence, the read says so, with the size. When `priced.md` has flags and no such lines, the read says that it is not known whether the baseline allows for them, because the code of this run is older than the workers' files.
8. **What would change this read.** Facts, such as the team sheet in a `pre-expected` run, a named substitution, or the first goal.
9. **What the numbers do with that.** One sentence for each applied ruling, one for the rejections together, one for the players who are not in the numbers, and at most one for a figure on the sheet that no case used. What is on the sheet's list is never that figure.

The order lets the owner stop at any point. The answer comes first, the football next, and the arithmetic of the rulings last. The match is the longest section.

**The three sentences after the headline.** Who is favourite, with the two sides' chances of winning next to each other and no difference worked out. What the first goal does, or in a live run the next one, from the branches. Who is missing, by the test below, each with `confirmed` or `reported` unless the team sheet has settled it. For a side with no rows in its Players table, that the sheet cannot show who its regular starters are.

**The branch table.** One row for each branch in `priced.md`: its chance, then the home, draw and away figures, under the teams' names. The script does not recite them. The read does not say which case carried or won, because a case can have its ruling applied while the figures move the other way.

**Who is missing, and who is not in the numbers.** Two tests decide, and not the judge's view of who matters. They cover the players the notes report as out, doubtful or back, and those on the `MISSING` line once the team sheet is out. A *regular* has at least half of his team's minutes in the window. A player *outside the window* is on the `on the roster with no minutes in the window` line. Being on that line never makes a player missing. When a side's Players table has no rows, nobody belongs to either group.

| Test | A player passes when |
|---|---|
| Missing starter | He is out or doubtful, and he is a regular or outside the window |
| Not in the numbers | No applied ruling is about him, and either he is a missing starter by the test above, or he is back and the minutes rule would count his return |

A player outside the window is not in the numbers although the minutes rule rejects a proposal on his absence, because the sheet has no minutes share to test him on.

Once the team sheet is out, a player on the `MISSING` line counts as out in both tests, whatever the notes say. So does any other player who does not start and whom a note calls out of this match or doubtful for it, unless a later `confirmed` fact says that he is available. Neither holds for a player whom `live.md` shows on the pitch. While the team sheet is not out, a player is out only when a source says so of this match, or of a period that covers it. A period is counted from the date the note gives for it, or else from the date of its source, and the read gives that date with it. The notes can disagree:

| The notes | The read |
|---|---|
| A `confirmed` fact says that he is out of this match, or for a period that covers it, and no `confirmed` fact of the same day or later says otherwise | He is out, even when another note calls him a doubt |
| A `confirmed` fact says that he is available for this match, and no note of the same day or later says otherwise | He is back, and neither out nor a doubt |
| Otherwise, when a note calls him a doubt, when they disagree about him, or when the only quote about him was about an earlier match | He is a doubt, with the status of the note that the doubt comes from. The match gives what each note says |

A side's long-term absentees, who have not played this season as far as the sheet shows, share one clause.

**Density.** Each paragraph of The match opens with its point in plain words and then gives the figures that carry it: two or three, and never more than four. They are the figures that separate the two sides, or that would surprise someone who knows the table. Where they stand and how they come in, How each side scores and concedes and Style have at most 60 between them. Before kickoff `check` holds the read to both limits, and section 9 says what counts as a figure. Team news and the schedule are not counted. The judge looks first for a long league run, a near-empty or crowded band in Timing, a one-sided record in Game state, a dated absence that lines up with a change in results, and many changes between the last two elevens.

**Qualifiers stay.** Who said it, that he only thinks so, that an eleven is a fan vote, or that a page dates from before the side's last match all stay in the read. When the notes give two reasons for one absence, the read gives both. Two sources that agree on an eleven are not stronger evidence than one when either is undated or older than the side's last match. A predicted eleven is compared with the last two elevens on the sheet. One that includes a player whom its own page marks as out is left out of the read.

**Season counts that differ.** A count in the notes is the later one only when the note names this league, its count is higher, and that side's `roster goals` line ends in `short`. A count for another competition, or for all of them, is a different count, and the read says what each covers. Otherwise the read gives both figures with their files, and says that they differ or that the note does not name its competition.

**The live files.** The prices are at the `PRICED_AT` line's minute and score, and `live.md` can be older.

- `shot xG` is given by that name, with the minute of `live.md`. It is not compared with the sheet's xG, and this match's goals are not set against it as a sign of what comes next. `N/A` means that the feed gave no position. A `shot xG leaves out` line is said once, where that side's figure is given.
- When the second score on a `CHANGED score` line has fewer goals for a side, a goal in `live.md` did not stand, and it is not listed as a goal. When the files do not say which goal went, the read says so and does not guess.
- After a `no longer sent off` line the prices are for that player still on the pitch. After a `substitution no longer listed` line the change did not stand. The read does not describe the match anywhere as if the earlier state held.
- The figure beside the wild card's route is for the result `priced.md` makes most likely. In a live run that can differ from the result on the first line of `wildcard.md`. The read then names the result the figure is for, and says that the route was written against the other one.

A published team sheet outranks the notes in the read too: the notes then give only why a player is absent and for how long.

No definition names a real side or player. An example in one is invented and called invented, so that a worker cannot take it for a fact about its own match.

A run's rulings stand alone. A live run may read an earlier run's notes and rulings for the same match. It does not inherit them.

## 15. Dispatch

`.claude/skills/match/SKILL.md` is the procedure. The owner starts it with `/match <home> v <away>`. The skill cannot be started by the model on its own. The main session is the dispatcher.

Claude Code allows a subagent to start further subagents. This design does not use that. One flat dispatcher is easier to follow and to debug, and the dispatcher is the only place a batch can be started together.

### What the dispatcher may do

- Run `golazo open`, `sheet`, `live`, `check` and `record`, and `gap` as the last command of a run.
- Start the workers named for the current step, with their input paths and their output path.
- Start a batch in one message, one call per worker, so the workers run together. The same definition is started more than once with a different brief or team.
- Wait for every worker in a batch to finish before the next step.
- Send a worker back once with the output of `check`.
- In a live run, pass the notes of an earlier run of the same match to the workers, and its rulings to the judge only.
- After `record`, commit that run's folder alone on the session's working branch and push it.

### What the dispatcher must not do

- Write or edit a note, a case, a ruling, a number or the read.
- Paste, quote or summarise one file into the next worker.
- Edit the output of a command.
- Ask one worker to cover for another that failed.
- Run `golazo price`, `score` or `backtest`.
- Give a worker a path outside its own match folder.
- Give a worker the line of `golazo gap`, or anything from it.
- Record a run that failed.

### Before kickoff

1. `golazo open`, then `golazo sheet`.
2. Two `gatherer` runs together, one per team.
3. `golazo check`.
4. Four `advocate` runs and `wildcard` together.
5. `golazo check`.
6. `judge`.
7. Confirm that `priced.md` begins with `PRICED` and that `read.md` exists. Run `golazo check`, then `golazo record`. Commit the run folder and push. Run `golazo gap`. Tell the owner the `PRICED` line, the `PRICED_LATE` line if there is one, any `CHANGED` lines, the `GAP` line, the path to `read.md`, and every problem that `check` printed. Do not recap the argument.

### Live

1. `golazo open`, then `golazo sheet`, then `golazo live`. The sheet is written fresh, so it carries the confirmed eleven. Finished matches come from the cache when the session has one.
2. `match-reader`.
3. `golazo check`.
4. Four `advocate` runs and `wildcard` together.
5. `golazo check`.
6. `judge`.
7. The same confirmation, check, record, commit, push and gap.

### Failure

- A failed `check` sends that worker back once with the bad lines. A second failure ends the run.
- A line from `check` that is not about a worker's file ends the run, because no worker can fix it: one about `baseline.json`, `live.json` or `match.json`.
- Neither holds for the last `check`, after the judge. Nothing it prints ends the run or sends a worker back.
- An error from `golazo gap` does not end the run. It is shown to the owner in place of the line.
- A worker that errors ends the run.
- Any other command that exits 1 ends the run, apart from the check of an earlier run's folder, and its stderr is shown to the owner. When the message says to run the command again in a minute, he is told to start `/match` again in a minute: the run itself is not continued.
- A run that ends early is not recorded. Its folder is left in place.

### Time

There is no hard time target for a live run. It does no web search. If it proves too slow for half-time in use, that is a later change.

### Keeping the run

Decided by the owner. After `record`, the dispatcher commits that run's folder alone on the session's working branch and pushes it. It never commits to `main`, and it never adds a file outside that folder. Run folders never share a file, so they merge without conflict.

## 16. Where each thing the owner asked for lives

| What he asked for | Where it lives |
|---|---|
| Form of both teams | Sheet: Scoring, for the season, the last six, and home or away. Sheet: Schedule, the league runs |
| Do they score a lot, concede a lot | Sheet: Scoring. The baseline strengths |
| Absences and injuries | `gatherer` availability facts. Sheet: Eleven, `MISSING`, once the team sheet is out. Sheet: Players, the roster players with no minutes in the window |
| The starting lineup | Sheet: Eleven, with the last two elevens. `gatherer` selection facts before it is published |
| Players who add to the numbers, creative players | Sheet: Players: shares of the squad's goals and shots on target, assists per 90 |
| Players running above or below their xG | Team level on the sheet: goals minus xG. Player level only as a `gatherer` fact. A known gap |
| Substitutions and what they indicate | `live.md` substitutions. `match-reader` `CHANGE` lines and labels |
| Momentum, who scores next | `live.md` by period and last 15 minutes. `in-play` proposals. The next-goal market |
| Possible futures | The branches. "How it plays out" in the read. The wild card's route |
| A late-scoring team | Sheet: Timing |
| A cautious team that would rather draw | Sheet: Scoreline profile, Game state, Style. The `tight` brief |
| The coach's style and mentality | Sheet: Style, as numbers. `gatherer` manager facts. The `tactics` kind |
| Rest players, or go all out | Sheet: Schedule. `gatherer` selection facts. The `context` kind |
| Importance next to the matches after it | Sheet: Schedule, the next two fixtures with their competition |
| The table | Sheet: Table. The `context` kind, with the smallest cap |
| The draw as a real outcome | The grid's diagonal and the low-score correction. The `tight` brief |
| Win by how much | The margin market |
| Total goals, high against low scoring | The totals. The `open` and `tight` pair |
| Both teams to score | Its own market |
| Who scores | The scorers, once the eleven is confirmed |
| Corners, when a team is an outlier | Sheet: Corners. One line in `priced.md` when flagged |
| The unexpected | `wildcard` |
| More than a bare triple | `read.md`, above all The match |

## 17. Recording and scoring

### `record.json`

| Field | Value |
|---|---|
| `schema` | 1 |
| `event_id`, `league`, `home`, `away`, `kickoff_utc` | From `match.json` |
| `state` | The run's state |
| `priced_at_utc` | When `price` ran |
| `minute`, `home_goals`, `away_goals` | At pricing. Null before kickoff |
| `changed` | True when `priced.md` has a `CHANGED` line |
| `baseline` | `p_home`, `p_draw`, `p_away`, `p_over25`, `p_btts`, `rate_home`, `rate_away`. In a live run the two rates are the goals still expected from `minute` on, read from the grid, as in the first Rates table of `priced.md` |
| `adjusted` | The same seven |
| `most_likely` | The baseline's most likely result |
| `rulings` | Each applied or rejected ruling: verdict, target, size, kind, reason, case reference |
| `fragile` | The number of `FRAGILE` lines |
| `fit` | The decay, the blend weight and the tool version that produced the baseline |

The file is never edited. There is no shared ledger, so two runs cannot conflict.

### The `score` report

For each record whose match appears in a season file, `score` computes the log loss of the baseline and of the adjusted numbers for the result, over 2.5 and both teams to score. For runs before kickoff it adds the closing odds' log loss for the result and for over 2.5, with the margin removed by normalising the inverse odds. When some of those runs had no closing prices in the file, `(earlier prices for 1 of 2)` stands after the figure. The files have no odds for both teams to score.

The report has these sections, in the order below, apart from the last, which prints second:

- **By state** (`pre-expected`, `pre-confirmed`, `half-time`, live): the count, and baseline, adjusted and market log loss for each market.
- **Largest gaps**: the ten matches where the baseline or the adjusted price was furthest from the closing odds, one row per match, from its last run before kickoff. It names the side, its chance in all three, the score, and who gave the actual result the higher chance.
- **Wild card**: runs with a `FRAGILE` line against runs without. The count, the adjusted log loss, the share of runs where the most likely result failed, and the share the model expected.
- **Pending**: recorded matches not yet in a season file, with the days since kickoff, `N/A` before it. A match moved by more than a day after its run is not recognised in the season file and stays here.
- **No closing odds**, printed only when there are some: runs left out of a market's comparison because the season file has no usable prices for it.

In every table with an `n` it counts runs, not matches: a match priced more than once appears more than once in a row. In the wild card table, read `failed` against `expected` within a row and not `adjusted` across rows, because the rows mix runs from different stages of a match and a late live run has a low log loss whatever was flagged.

Every table but Largest gaps and Pending shows its count. Differences over a few dozen matches are noise. A season of regular use gives a few hundred records, which is enough to see a large effect and not a small one.

### Rules

- No worker is given a path outside its own match folder.
- Bookmaker odds appear only in `score`, `backtest` and `gap`.
- `score` and `backtest` are run by the owner, never by the dispatcher. `gap` is run by the dispatcher, once the run is recorded, and by the owner.

## 18. Worked example

Crystal Palace against Arsenal, 27 December 2026. The events are real, from the ESPN feed. The rates and the absence are invented to show the mechanics. The numbers use plain Poisson rates with no low-score correction (`rho` 0) and even timing, so they double as a test fixture. The half-time table is the exception: it uses a 55% second-half share to show the scaling.

### Before kickoff

Baseline rates: Palace 0.95, Arsenal 1.70.

```text
CASE home 401878735
PROPOSE away_rate -6 lineup | first-choice striker out, 82% of minutes, 31% of shots on target | sheet: Eleven
PROPOSE home_rate +5 context | lifted by the derby win | notes-home.md
```

```text
CASE tight 401878735
PROPOSE tempo -5 tactics | Palace's home matches average 2.0 goals and Arsenal's away matches 2.2, against 2.9 for the league | sheet: Scoreline profile
```

```text
RULING accept away_rate -6 lineup | 82% of minutes, well over half | case-home.md#1
RULING reject home_rate +5 context | no figure behind it | case-home.md#2
RULING accept tempo -5 tactics | both sides' matches run low at both ends | case-tight.md#1
```

Adjusted rates: Palace 0.95 x 0.95 = 0.9025. Arsenal 1.70 x 0.94 x 0.95 = 1.5181.

| Market | Baseline | Adjusted |
|---|---|---|
| Palace win | 21.0% | 22.4% |
| Draw | 24.0% | 25.9% |
| Arsenal win | 55.0% | 51.7% |
| Palace by two or more | 7.2% | 7.5% |
| Palace by one | 13.8% | 14.9% |
| Arsenal by one | 24.7% | 25.1% |
| Arsenal by two or more | 30.3% | 26.6% |
| Over 1.5 | 74.2% | 69.6% |
| Over 2.5 | 49.4% | 43.6% |
| Over 3.5 | 27.5% | 22.6% |
| Both teams to score | 50.1% | 46.4% |
| Most likely result fails | 45.0% | 48.3% |
| Likeliest scores | 0-1, 1-1, 0-2, 1-2, 0-0 | 0-1, 1-1, 0-2, 1-2, 0-0 |

Branches at the adjusted rates:

| Branch | Chance | Palace | Draw | Arsenal |
|---|---|---|---|---|
| Palace score first | 34.0% | 57.1% | 25.1% | 17.9% |
| Arsenal score first | 57.1% | 5.3% | 14.9% | 79.8% |
| No goals | 8.9% | | 100% | |
| 0-0 at minute 60 | 19.9% | 16.8% | 51.7% | 31.5% |

The first three rows, weighted by their chances, give the adjusted result: 22.4%, 25.9% and 51.7%.

### At half-time

The real match was 0-0 at the interval. With the second half carrying 55% of scoring, the goals still expected in the time left are 0.496 and 0.835. This is computed with `rho` 0, as are both rows. With `rho` 0 the goals still expected are the rates left.

| | Palace | Draw | Arsenal |
|---|---|---|---|
| Final result | 20.4% | 38.5% | 41.0% |
| Next goal | 27.4% | none 26.4% | 46.2% |

### What happened

- 48' and 50': Ben White and Riccardo Calafiori booked.
- 56': Jurriën Timber for White, Piero Hincapié for Calafiori. A `match-reader` would label both `forced`: defenders withdrawn within ten minutes of a booking.
- 71': Kai Havertz scores, 0-1. From there, with even timing and `rho` 0, Arsenal win 87.0%, draw 11.8%, Palace 1.2%.
- 80': Axel Disasi equalises with a header, 1-1. That is how it finished.

The favourite scored first and still drew. Before kickoff the model gave that sequence about 57% times 15%, or one match in twelve. A read that showed the branch table would have shown it.

## 19. Edge cases

| Case | Behaviour |
|---|---|
| A name matches no team, or two | `open` exits 1 with the nearest names and the leagues covered, or with the names that match |
| The names are typed away side first | The run has the real home side. A `note:` line on stderr says so |
| Two fixtures between the same teams ahead | The earlier one, unless `--date` is given |
| Match postponed, cancelled, abandoned or finished | `open` exits 1 with the status |
| Match delayed or suspended | The same, and the message says that it can be opened after the restart |
| Team sheet published after `open` | The run stays `pre-expected`. A new run is `pre-confirmed` |
| Fewer than three matches with a line-up in the minutes window | The sheet says the usual eleven is unreliable |
| A team sheet, and no line-up in the minutes window | `MISSING` and `NEW` read `not available (no line-up in the window)` |
| Fewer than six league matches with corner figures | The corners flag is `N/A`, with that reason |
| Promoted team | Strengths start from earlier promoted teams' average |
| Season file behind | Topped up from ESPN scoreboards |
| The current season's file is not published yet | Exit 1, saying that the tool works again once it is |
| Season file has a team name with no mapping | Exit 1, naming it and `scripts/build_names.py` |
| A bad cell in a cached file of a finished season | Exit 1, naming the cached copy to delete once the source is corrected |
| `fit_settings.json` is missing, not JSON, or has a missing or unusable value | Exit 1, naming the file and the key |
| An ESPN field is missing or renamed | Exit 1, naming it. No default is substituted |
| ESPN gives a player or a shot no position | Unknown, and not an error. A player is `N/A` on the sheet and `unknown` in `live.md`. A shot that is not a penalty has no value, and `live.md` says how many `shot xG` leaves out |
| Connection error, one in the TLS handshake included, timeout, HTTP 429 or 5xx | Exit 1 after three attempts. No partial file |
| HTTP 403 or 404 | Exit 1 after one attempt, saying what was asked for |
| A refused certificate or a proxy fault | Exit 1 after one attempt, naming the setting to check |
| A substitute with no earlier start | Roster position, or `unknown` when the roster has none |
| A player with no minutes in the window in the eleven | Listed under `NEW` |
| Own goal | Counts for the team's rate, for no player |
| Minute in added time (`45'+2'`) | Treated as minute 45, or 90 in the second half. `live.md` and `priced.md` have a line saying that the time left is not modelled |
| Empty commentary in a live run | `live.md` says so. Pricing still runs |
| A goal, red card or substitution during the run | `CHANGED` lines. The read has them under State now, before any price |
| A goal, red card or substitution that the feed takes back during the run | `CHANGED` lines too. It is priced as if it had not happened |
| The feed corrects the minute of a red card or a substitution | No `CHANGED` line |
| A red card in the events for a player whom the line-up still has on the pitch, or one with no minute yet | `live` and `price` read the feed again after 20 seconds, twice. If it has not settled then, they exit 1 and say to run the command again in a minute |
| `golazo live` in a folder that has a live file | Exit 1. A new run is opened |
| `golazo sheet` in a folder where a worker has written, or that has `live.md`, `rulings.md` or `priced.md` | Exit 1. A new run is opened |
| `match.json`, `baseline.json` or `live.json` damaged, or a baseline of another match | Exit 1 in every command that reads it, naming the file and what is wrong |
| A `baseline.json` with no `reasons_in_the_rates` | `price` exits 1 and says to start a new run. `live`, `check` and `gap` read it |
| A checkout whose code is older than the workers' files, as in a desktop worktree | Its `check` refuses a warning with four fields and asks for three, and its `price` prints no lines on the baseline. The read then says that it is not known whether the baseline allows for the flags |
| A run opened before kickoff and priced after it | Priced as before kickoff, with a `PRICED_LATE` line |
| `golazo score` outside the repository | Exit 1, saying to go to the repository |
| A play in the commentary ahead of the clock | Counted, in the band of its own minute |
| A proposal over its cap | The judge may shrink it to the cap. Applied over the cap, `price` exits 1 |
| A proposal in the wrong direction or of a disallowed kind | Must be rejected, or `price` exits 1 |
| A cup tie between the two teams before their league match | Skipped. `open` finds league fixtures only |
| Full time arrives during a live run | `price` exits 1: the match is not in play |
| A worker writes no file | The dispatcher sends it back once. `check` reads only files that exist |
| A season file from an earlier season names a relegated team | Kept under its file name. Only the current season's file must map completely |
| The season file is empty | The top-up starts on 1 August |
| A manager changed mid-season | A `gatherer` fact. The sheet cannot know when |
| A sending-off | Priced by the remainder function. No proposal may rest on it |
| A live run with no earlier run of the match | The workers have the sheet and the live files only |

## 20. Known simplifications

Each one that lives in the code is marked there with a `ponytail:` comment naming its ceiling and the upgrade. The order and timing of goals is marked with a plain comment beside the branch weights.

| Simplification | Ceiling | Upgrade |
|---|---|---|
| The rates do not change with the score, in the branches or in a live price | Teams sit on a lead and chase a deficit | A factor for the game state, fitted from the league's goal times |
| Red-card factors are constants | The effect varies with minute and score | Fit them from the season files |
| The remainder functions spread goals evenly over the match when they are given no timing | Understates the second half. `live` and `price` always pass the weights from `baseline.json` | Pass the league's weights |
| The grid stops at ten goals a side | The goals still expected fall short for a strong side early in the match: by 0.0005 at 2.5 goals left, by 0.015 at 3.8 | A higher ceiling |
| Scorers use goals and shots on target, not xG | Rewards volume over chance quality | A player xG source |
| The starters share 85% of a side's goals, with the same minutes for each | A starter who usually goes off early is over-read | Each player's expected minutes |
| In a live run the players on the pitch share 90% of the goals still expected, whatever the minute | Too little late in the match, when few substitutions are left | A share that grows as the substitutions run out |
| Live scorers treat the goals still expected as a Poisson count | The low-score correction bends the count. A player with two fifths of his side's goals can be out by about a point, and by up to 1.3 for a strong side that trails | Sum `1 - (1 - share) ^ goals` over the grid |
| After a sending-off the low-score correction still uses the full-match rates | Approximate for the low scores of a match with a red card. Exact without one | Rates that join the part before the card to the part after it, from the minute of the card |
| Under the low-score correction the order and timing of goals within a match are an assumption: every order of a given final count is equally likely, and both sides share one timing shape | The "scores first", "next goal" and "0-0 at 60" figures rest on it, and so does "no goal in the next 15 minutes" | A model of goal times |
| League runs are counted within this season | A run that began last season is cut at the first match | Pass both seasons' rows, and say so in the label |
| The last two elevens are from league matches | The eleven of a cup match in between is not seen | Fetch the summaries of the other competitions too |
| One xG weight for the five leagues, chosen on `shot xG` | The season files' own xG has been tested on half a season only | Choose it again on two seasons of them |
| `shot xG` is one logistic fit for the five leagues, on the shots of the present season and the two before it, to 2026-12-21, with a penalty at 0.78 | What a shot is worth moves from season to season. The fit knows nothing of defenders, the goalkeeper or the kind of chance, and values a direct free kick as open play | Refit it once a season (`docs/shot-xg.md`), and back-test whether a half-time figure improves the price of the second half |
| The baseline does not know who starts | The market does. Line-ups explain 13% of its disagreement with the baseline, and are worth about 0.001 of result log loss, which one season cannot tell from zero (section 11) | Print each side's share of its usual eleven on the sheet once a team sheet is out, or apply it in `price` |
| A favourite that the baseline puts at 60 to 70% has won 3.5 points more often than it says | No setting corrects one band (section 11) | More information in the fit |
| The search for the low-score correction `rho` stops at 0.20 either way (`model.RHO_BOUND`) | A league that needs more is held at the bound: 20 of the 98 fits of `ger.1` 2024/25 are at -0.20, and none in the other nine league seasons of 2024/25 and 2025/26. `golazo backtest` prints how many fits sat on the bound | None known. A search twice as wide was a little worse in every market that `rho` touches (section 11) |
| One match that a value of `rho` makes impossible rules that value out, whatever the match's weight | An old match with an extreme rate can limit `rho` for the league. Not seen on real seasons | Leave out a match whose weight is negligible |
| A score whose chance the low-score correction would make negative is set to zero | Only at extreme rates, where the fitted `rho` is outside the range the correction is valid for | Bound `rho` for each match |
| The prior for promoted teams counts as six matches | The same in every league and at every half-life, and untested | Choose it with `backtest` |
| A prior of 0.85 and 1.15 stands in when no past season given shows a promoted team | A guess. The commands use the pair in `fit_settings.json`, which was computed from past seasons | More past seasons |
| With no shots on target in any match, a shot on target counts as 0.3 goals | One figure for every league | The league's own ratio from an earlier season |
| One spread of goals over the match for every league while the scoreboards hold fewer than 100 goals | The league's own spread is not in the first weeks' live prices, nor in the chance of 0-0 at minute 60 before kickoff | Each league's spread from its last full season |
| A player's scoring figure is pulled toward zero as if by six full matches without a goal or a shot on target | The same for every position. A single goal is over-read for a player with very few minutes | Shrink toward his season rate or the average of his position |
| The minutes rule is applied by the judge | A model can misread a table | Name players on proposals and check in `price` |
| Added time is folded into minutes 45 and 90 | Understates late scoring a little. At minute 90 the score is final however long is still to play, and in the first half's added time the half is priced as over. A line in `live.md` and `priced.md` says so | Model added time |
| Corners are a flag, not a model | No probability | A count model, if the owner comes to rely on corners |
| Teams level on corners all take the highest of their places | Four teams level at the bottom of 20 all rank 17th, and none is flagged | Rank from the bottom as well |
| A proposal line with neither its keyword nor a vertical bar reads as prose | It is lost without a message, because a sentence about a rate can look the same | Refuse a line that starts with a target, a signed number and a kind |
| In the notes, a fact about the opponent covers its topic for `check` unless its statement begins with the opponent's name | Nobody may have looked for the team's own news | A field in `FACT` for the team it is about |
| The corners and the fit's settings in `baseline.json` are checked for type and not for range | One edited by hand to -1 is printed | A range for each figure |
| A goal rate, and a player's figure, may be at most the ten goals a side that the grid counts (`grid.MAX_GOALS`) | A rate near ten is priced low, because many of its goals are outside the grid. The largest in any fit of the five leagues from 2024/25 to December 2026 is 5.1 | A higher `MAX_GOALS` |
| `check` does not count the figures of a live read | It can be as crowded as the third real read was, with 70 in the counted topics | Set the limits from the first real live read, and leave out a minute as `live.md` prints it and the score beside it |
| Only digits are counted | A figure written as a word passes. The second real read has a paragraph with no digit and 13 number words | Count number words |
| Figures are counted in three topics of the read | One moved to team news, to the script or to another section is not counted | Count the whole read |
| The prices of a read are tested in the Headline and the branch table | One written elsewhere, or rounded in the script, is not compared. Nor is a whole number in the Headline with neither a `%` nor a table's cell to itself, as in "41 to 38" | Every figure written with `%`, once the notes and the live files are known to carry none |
| A decimal in the read is compared with every decimal in `priced.md` | A figure of the sheet that a ruling's reason also quotes passes in the Headline | Compare with the sections above Rulings only |
| Nothing tests that a paragraph of the read opens with its point | It can open with a figure | Refuse a figure in a first sentence, if a run shows the need |
| The judgement rules for the read are held by the judge's definition alone | About 2,900 words of its Step 3, and everything that the audit of the third real run found wrong in the read | A writer of its own, Python writing the copied sections, or a second reader. Decide after a real run under the check |
| The wait for a feed to settle is 20 seconds, twice (`live.SETTLE_WAITS`) | A guess. No real feed has shown an unsettled card yet | Set it from the first one that is seen |
| `golazo gap` warns from 12 points in every league, however long before kickoff (`gap.WARN_FROM`) | Measured on closing odds. Prices from hours before are less settled | A threshold measured on prices from hours before |
| ESPN is undocumented | It can change without notice | The keyed fallback behind the same module |
| The gatherer relies on web search | It can miss a late injury | A structured injury source |

## 21. Repository and Claude Code setup

A suggested layout. The module split is the builder's.

```text
golazo/                 the package: cli, model, pricing, sheet, rulings, record, rundir
golazo/data/            the only place that makes a network request
golazo/names/           one mapping file per league
scripts/                   golazo (the launcher), build_names.py, capture_live.py for the test fixtures, fit_shot_xg.py with the shots it reads, and backtest_xg.py
.claude/agents/            gatherer.md, match-reader.md, advocate.md, wildcard.md, judge.md
.claude/skills/match/      SKILL.md
.claude/settings.json      pre-approved commands, and the hook that runs the write guard
.claude/hooks/             write_guard.py
.github/workflows/         ci.yml, the checks on each pull request
CLAUDE.md                  how to run, and the rules below
runs/                      committed
tests/                     with saved responses as fixtures
docs/superpowers/specs/    this document
```

- **Python** 3.11 or later. `requests` is the only runtime dependency. The fit and the grid are small enough for the standard library. `pytest`, `ruff` and `mypy` for development.
- **Cache.** Summaries and scoreboards from the day before yesterday back, and the files of finished seasons, are cached as fetched under a directory that is not committed: `.cache/golazo` in the folder the command runs in, or the one named in `GOLAZO_CACHE`.
- **Name mapping.** For each league, each team's ESPN id, ESPN name, season-file name and aliases the owner might type. `python scripts/build_names.py LEAGUE` drafts the file from the standings and the season file, and is run again when teams are promoted. It overwrites the aliases written by hand, so the result is compared with git before it is kept.
- **Network.** The session must be able to reach `site.api.espn.com` and `football-data.co.uk`. Both answered from the default cloud environment.

### Agent files

Each file in `.claude/agents/` has YAML frontmatter and the instructions as its body. The fields used:

```yaml
---
name: advocate
description: Argues one brief for a match. Use only when the match skill gives it a brief, input paths and an output path.
tools: Read, Write
model: sonnet
effort: medium
---
```

- `tools` lists exactly what the worker may use. A worker without `Bash` cannot run a command. A worker without `WebSearch` cannot search.
- `model` and `effort` are set on every definition, because a worker on a different model does not inherit the session's effort.
- A worker starts with its own instructions, the message from the dispatcher and the project's `CLAUDE.md`. It does not see the conversation.

### The skill

```yaml
---
name: match
description: Run the match desk on one fixture.
argument-hint: "<home> v <away>"
disable-model-invocation: true
---
```

The body reads the owner's input as `$ARGUMENTS`.

### Permissions

`.claude/settings.json` pre-approves the tool's own command, the web tools and writing under `runs/`, so a run stops to ask only before the commit and the push at its end. It also runs one hook before every file write:

```json
{
  "permissions": {"allow": ["Bash(golazo *)", "WebSearch", "WebFetch", "Edit(/runs/**)"]},
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR\"/.claude/hooks/write_guard.py",
            "onFailure": "block"
          }
        ]
      }
    ]
  }
}
```

Workers inherit these rules. A piped command needs every part allowed, so the dispatcher and the judge run `golazo` on its own.

An `Edit` rule covers every tool that writes a file. Its path is counted from the folder the session works in, so in a worktree it is that worktree's own `runs/`. The rule lets the main session write there without asking as well, so only the skill now keeps the dispatcher from writing a worker's file. The commit and the push are still asked about: they come after the read is written, and a rule for them would have to match the run folder's absolute path.

The hook, `.claude/hooks/write_guard.py`, holds each worker to the files it writes. Claude Code names the worker in the `agent_type` of the call. A worker's write is refused unless the file has one of that worker's names in the Writes column of the workers table, and is in a folder that exists under `runs/` in the folder the session works in, which the call gives as `cwd`. The script's own place is no guide to that folder: in the Claude desktop app a session in a git worktree reads settings, hooks and agents from the main checkout, while `golazo open` makes the run folder in the worktree. For the same reason a change to the hook, to the allow list or to a worker's definition holds in such a session only once the main checkout has it. The gatherer reads the open web and has the Write tool, so without the guard a page could send it to any file in the repository. A call from any other session or agent passes, because the same settings serve the sessions that work on the code. A permission rule cannot do this: it holds for the whole session, the dispatcher's included.

The guard knows a worker's file names and not the one output path the dispatcher gave it, because no field of the call carries that path. One advocate can therefore still write another's case file, and `check` catches that by the brief on the first line. The hook matches Write and Edit only. The judge also has a shell, where only `golazo` is pre-approved, and the guard does not see what a shell command writes.

The hook runs for every session of the repository, not only in a run. A call the script cannot read is refused with status 2. When the script is missing, `python3` itself ends with status 2, which refuses the write. When `python3` is missing, `"onFailure": "block"` refuses it, on Claude Code 2.1.295 or later. In each case every session loses Write and Edit until it is put right, not only a worker, so the settings entry and the script go into a checkout together. The script uses only the standard library and runs on the system's `python3`.

### `CLAUDE.md`

Short. It says how to install and run, that the dispatcher only routes, that no worker sees odds or scores, and that nothing is committed to `main` without the owner.

## 22. Tests

`pytest`, with no network. `ruff check .`, `ruff format --check .` and `mypy` are clean. CI holds each pull request to these, with the tests on the oldest and the newest Python, and coverage of `golazo/` to 98%. Fixtures are saved responses. The finished-match summary has its odds and news keys removed. The pre-match summary and the two dated scoreboards keep theirs, so the tests can show that a summary is stripped and that nothing is read from a scoreboard's. The one-event own-goal scoreboard and the two summaries of a match in play, one at the interval, have them removed. One test asserts that only the data package imports the HTTP client.

**Whole runs**

- One run before kickoff and one live run, from `open` to `score`, on the `baseline.json` that `sheet` wrote. Each checks its read before it is recorded, as the dispatcher does.
- A run with players for whom the feed gives no position.

**Pricing**

- The grid sums to one.
- At rates 0.95 and 1.70 with no correction, the markets match the baseline column in section 18. At 0.9025 and 1.5181 they match the adjusted column.
- Margin sums to one. Result equals the margin buckets combined.
- The remainder at minute 45, 0-0, with a 55% share and `rho` 0, gives the half-time row in section 18.
- The remainder with no sending-off equals the pre-match grid given the state, for several values of the correction.
- A red card lowers one rate and raises the other.
- The goals still expected are the mean of the grid, at a score that is level and at one that is not, with a correction that is not zero. `live.md`, `priced.md`, `priced.json` and `record.json` agree on them.
- An accepted `in-play` ruling moves only the adjusted column.
- The branches match section 18 to within 0.1 of a percentage point, with `rho` 0. With any correction they recombine to the headline.

**Rulings**

- Each of the six validation rules, broken one at a time, exits 1 and names the line.
- A ruling that references a proposal that does not exist exits 1.
- A proposal with no ruling exits 1.
- A shrink larger than the proposal exits 1.
- `price` exits 1 when `priced.md` exists, and can be run again after a failed attempt.

**Sheet and live**

- `open` finds a match in play from the scoreboard.
- A saved pre-match summary with empty rosters gives `pre-expected`. One with two elevens gives `pre-confirmed`.
- Minutes are derived correctly for a starter, a substituted starter, a substitute and a player sent off.
- A summer signing with five starts in a ten-match window has half the minutes.
- A substitute with earlier starts gets his usual position. One without gets his roster position. One with neither gets `unknown`.
- A season file that ends before the last match is topped up.
- An unmapped team name exits 1 and names it.
- A missing ESPN field exits 1 and names it. A missing position is unknown.
- A request is tried three times for a failure that can pass, and once for any other.
- The league runs of three or more, at all venues and at one, and a run that is only a second name for another is left out.
- The last two elevens and the changes between them, by player id.
- The `roster goals` line in each form: `short`, `over`, `own goals for N/A`, and absent when the goals add up.
- The players with no minutes in the window, with `1 appearance` and `1 goal` in the singular.
- A live fixture counts shots and corners into the right bands, and they equal the feed's totals.
- `shot xG` gives the values of its design. A position that is not a number from 0 to 100 is no position, and nor is one on the scale of earlier seasons. A penalty that is not scored is a shot. A band reads a value, `0.00` with no shot, and `N/A` with shots of no value.
- A state change between `live.md` and pricing prints a `CHANGED` line. So does a sending-off or a substitution that is taken back. A corrected minute prints none.
- `live` and `price` refuse a red card that the line-ups do not show yet.
- `sheet` refuses a folder with a file that rests on the sheet.
- `live` refuses a folder that has a live file, and `live.json` has its seven keys and no other.
- The labels of the sheet and of the live files that the definitions cite are the ones the code prints.
- No file written into a run folder contains a betting key, and no command but `gap` reads one from ESPN, on feeds that have all five keys in every object.

**Check, record, score, backtest**

- `check` flags a fourth proposal, a wrong direction, an `in-play` kind before kickoff, a source that is not on the list for the state, a missing first line, a case with no `KILL` line, notes that leave out a topic or have only the opponent's news for it, a `CHANGE` line that does not quote a substitution of `live.md` word for word, a substitution with no line, a `FRAGILE` line with no direction or no known reason, and a first line that differs from the run's own files.
- `check` flags a read with a heading missing, renamed or out of order, a price that `priced.md` does not have, a fifth figure in a paragraph, a sixty-first in all, and a line on the baseline left out, added, changed or moved, each alone. Each form of a figure is counted as section 9 says. On the third real read it prints the eight lines the design was measured on.
- `price`, `live` and `check` refuse a `baseline.json` with a key missing, apart from `reasons_in_the_rates`, which only `price` asks for, or a value of the wrong type at any depth, and one with a rate, `rho`, timing share or red-card factor out of range. `price` and `check` refuse a `live.json` with a minute, a number of goals or a number of players sent off out of range, and read every state that `live` writes from the two captured matches.
- `record` writes once and refuses to overwrite.
- `score` writes nothing and lists an unfinished match as pending.
- `score` and `backtest` count the matches compared with earlier prices.
- `backtest` on a fixture season uses only earlier matches for each fit.
- A `pre-expected` run prints no scorer probabilities.

## 23. Build order and done

1. The data package, the name mapping, and `backtest`.
2. The baseline. Run `backtest` on last season for all five leagues. Stop and report if any league misses the 5% mark.
3. `open`, `sheet`, `price` with the rulings validation, `check`, `record`, `score`.
4. Save a summary and a scoreboard from a match in play and from one at half-time as fixtures, and confirm the status names. Then `live` and the remainder function.
5. The five worker definitions and the skill.
6. One run before kickoff and one live run on real matches.

Done means:

- A fresh install exposes `golazo`, and the commands behave as specified under the tests.
- `backtest` output for each league is in the README beside the closing odds' figure, and each is within the mark.
- The status names ESPN uses during play and at half-time have been confirmed against a live match.
- The worker definitions, the skill, the settings file and `CLAUDE.md` are in the tree.
- One run before kickoff and one live run have completed and been recorded.

## 24. Phases

1. **This design.** League matches in the five leagues.
2. **Champions League.** ESPN answers for it with the same endpoints. Clubs from different leagues need a strength offset between leagues, fitted from European results. The season files do not cover it, so results and shots come from ESPN. Clubs from outside the five leagues need their own league's file or a results-only rating. Its own short design.
3. **National sides.** The owner's direction: fewer matches are accepted, and the rating may draw on each player's club output. Attack can be built that way from the players' club shots and goals. Defence cannot be attributed to players from the data available, so it would come from results. Its own design.

The workers, the adjustments and the dispatch do not change between phases. Only the baseline and the sheet's sources do.

## 25. Left to the builder

- The fitting method, the decay, the blend weight, the handling of promoted teams, and whether a maintained library is less code than a small fit of its own.
- The red-card constants and the timing table, with a fixed fallback while the scoreboards hold too few goals.
- The scorer formula's constants: the share carried by the starters, and expected minutes.
- Module layout, dependencies, the mapping file's format, the cache's location, and request pacing.
- The exact wording of each worker definition and of the skill.
- The layout of `sheet.md`, `live.md` and `priced.md` beyond the first lines and section headings given here.

## 26. Calls made in the design, for the owner to check

- **Data.** ESPN and football-data.co.uk, with web search for team news. No key and no cost. ESPN sits behind one module, with API-Football as the named fallback.
- **Numbers.** They reach the advocates as Python's own file. The gatherer adds to it and never retypes it.
- **Gatherer.** One definition, run once per team.
- **Wild card.** It always writes its route and cannot move a number. It can only cause a proposal to shrink. The records track whether the matches it flagged were less predictable. If they were, a later design gives it weight.
- **The fit.** It starts on goals and shots on target, the model that can be back-tested. From 2027-01 on xG is in it too (`docs/superpowers/specs/2027-01-01-xg-in-the-baseline-design.md`).
- **The mark.** The baseline must come within 5% of the closing odds' log loss on 2025/26, with its settings chosen on 2024/25, before any worker is built.
- **Scorers.** Only once the eleven is confirmed.
- **Records.** One `record.json` per run. No shared ledger.
- **Caps.** 12, 8, 4 and 10 percent by kind. 20 percent net on a rate and 10 percent net on tempo.
- **Machine checks.** `price` enforces that every ruling answers a real proposal and never enlarges it. `check` validates worker files after each batch, and the read after the judge.
- **Odds.** Only in `score`, `backtest` and `gap`, and never before the run is recorded. The data module strips them from ESPN's match summary, and reads named fields only from the other feeds.
- **Live runs.** No gatherers. Workers may reuse an earlier run's notes. Only the judge sees its rulings. A state change during the run is flagged, not rerun.
- **Dispatch.** The main session dispatches. Nested subagents are possible and not used.
- **Models.** Sonnet at medium effort for the gatherer, the match reader, the advocates and the wild card. Opus at high effort for the judge.
- **Order.** Leagues, then Champions League, then national sides.

## 27. Decided after the draft

- The repository is `golazo`, private, under the owner's account. The package and the command take the same name.
- Each run folder is committed on the session's working branch and pushed. Nothing is committed to `main`.
- The branches and the in-play prices come from the headline's grid, with the low-score correction. In the first real run (Fulham v Arsenal, before kickoff, priced on 2026-12-28) the branches recombined to a 25.1% draw against a headline of 28.4%.
- The sheet measures a zone gap to the nearest team across the line, labels the squad shares and the roster's lag, and names the matches with no xG. In the first real run Fulham, in 18th, had a relegation gap of 0, a share of goals left out own goals without saying so, and Arsenal's season columns were a match behind.
- `check` and `price` hold a proposal's source to a list of names. In the first real run a case cited `sheet: Arsenal`, which is not a section, and `check` passed it.
- The read has a section on the match, and one short section for the rulings. The first real read explained the rulings at length and never said where the two sides stood.
- A `FRAGILE` line says which way its number is likely to move, and shrinks only a proposal that relies on the number staying as it is. In the first real run two proposals were shrunk by flags that agreed with them.
- A published team sheet outranks the notes, for the read, the proposals and the wild card. The review of the changes from the first real run found that nothing said which of the two wins.
- The gatherer adds no detail its source does not state, dates a fact by its source, counts a predicted eleven, reports both sides of a conflict, and looks for the leading players' xG. The first real run's notes failed on each of these.
- Each ruling in `record.json` carries its reason. The first real run's audit found the field in the file and not in section 17.
- The sheet prints the current league runs and the last two starting elevens. In the second real run (Fulham v Arsenal, before kickoff, opened at 06:41 UTC on 2026-12-28) the sheet stopped at five results, while Fulham had not won in nine league matches and Arsenal had drawn their last four away. Each predicted eleven was an earlier eleven, or one change from it, and nothing said so.
- The sheet compares the roster's goals with the team's, and says `short` or `over` without giving one cause. In the second real run Havertz had 6 season goals on the sheet and 7 in fact, and the check on single players did not catch him. The review of that change counted 11 clubs in the five leagues whose roster was short that day: 5 rosters were a match behind, and 6 had lost a scorer.
- The sheet names the roster players who have played this season and have no minutes in the window. In the second real run Saka had no row, and the read never said that his absence was not in the numbers. In the third (Aston Villa v Liverpool, before kickoff, 2026-12-28) the line read `1 appearances`, so one is singular.
- The read gives the headline, three sentences and the branches first, then the match, and the rulings last. In the second real run about 1,000 words stood between the headline and the branches, and the goal rates were missing.
- Two written tests decide who is named as missing and who as not in the numbers. In the second real run the read named Sessegnon and Bobb as players who do not count, and not Saka.
- The read says which way the numbers moved, and not which case won. The second real read said that the tight case carried on tempo, while over 2.5 rose from 40.4 to 41.7.
- A paragraph of the read opens with its point and has two or three figures. In the second real run The match had 111 numbers in 997 words.
- The read keeps the qualifiers in the notes and gives both reasons for an absence. The second real read dropped the manager's "I think" about Bobb, one of the two reasons for Lewis-Skelly's absence, and that an Arsenal eleven was a fan pick.
- The judge holds like evidence to one standard, and a case ends its fact with the figure against it. In the second real run one last-six proposal was cut for a milder venue split and the other was accepted with the same weakness. The tempo cut was applied with no word on Fulham's home matches averaging 3.00 goals.
- The wild card checks each step of its route against the sheet. In the second real run two steps ran against it: a Fulham goal between minutes 16 and 30, where Arsenal had conceded none all season, and level at half-time as a warning sign, from where Arsenal had won 7, drawn 2 and lost none.
- A gatherer reports the opponent's team news that it meets, and says what a predicted eleven is and how old it is. In the second real run the page saying that Saka would not play was opened by the worker covering Fulham, who had no place to report it.
- No definition names a real side or player. The definitions took their examples from the first two real runs, and those were facts about a fixture they would be used on again.
- What the feed shows in play comes from one real match, Western Sydney v Canberra United on 2026-12-28. The tool reads the clock and the half-time whistle as built. The match had no substitution and no sending-off while it was watched, so those wait for the first live run.
- A folder takes one live file, and a `CHANGED` line can take something back. The review of the live command found that a sending-off that did not stand changed the price without a word. No real run has shown one yet.
- The goals still expected in a live run come from the grid. With the baseline of the third real run, at 75' and 0-0, the rates left were 0.353 and 0.317, beside a 61.4% chance of no further goal from a grid that expects 0.296 and 0.263.
- A live `priced.md` prints the goals still expected and the full-match rates in two tables, each with its own heading. The live path first printed one table, headed `goal rate from here`, which could be read as either. No live run on a league match has been made yet.
- In a live read the figure beside the wild card's route is named for the result it is about. The review of the live path priced a match at 3-1 whose wild card had been written at 0-1, and the figure was then for the other side.
- A request that fails for a reason that can pass is tried three times. The final review counted about a hundred requests in a first run, and one more inside `price` after six workers have finished: one dropped connection at half-time would have lost a live run.
- A certificate fault, a proxy fault, a 403 and a 404 are tried once, and each has its own message. The triage scan found the first two reported as a site that is down, and `golazo backtest eng.1 2030` ending in a bare `HTTP 404`.
- A connection that breaks off in the TLS handshake is tried three times, and only a refused certificate is called a certificate fault. The review of those messages found that both raise the same exception, so a dropped connection got one try and advice about the computer's clock.
- A name that matches no team is answered with the nearest names and the leagues covered. In the final review `Wolves` and `FC Barcelona` gave only `no team matches`.
- `--date` takes `YYYY-MM-DD` only, and `open` says when the names were typed away side first. The triage found that `20261230` was taken too, and the final review that only the folder's name showed the real home side.
- The rest days count the matches still to be played before this one, and a postponed fixture is left out. In the final review a side with a match on 26 December and fixtures on 2 and 5 January had 10 days of rest before the 5th, and not 3.
- The sheet gives each opponent's league rank. In the third real run the wild card called Leeds United weak while they were sixth.
- The sheet names the sendings-off of both sides, and says that the feed does not show whether the player was on the pitch. The final review found that they were fetched and printed nowhere.
- The Baseline section begins with what the fit uses. In the third real run a case gave as its `KILL` line that the baseline might already be built on xG.
- A corners flag needs six league matches with corner figures. The triage found that after one or two rounds the ranks say little, and that a flag was given all the same.
- With a team sheet and no line-up in the window, `MISSING` and `NEW` are not available. The triage got `MISSING none` in that case, from which the read could have said that nobody is missing.
- The no-minutes line says how many of the window's matches have a line-up when some have none. The review of that line found that it could name a player who had played in one of the others.
- A position that the feed does not give is unknown, and not an error. ESPN event `401874772` (Lecce v Juventus, 2026-10-25) has nine substitutes with no position, and `golazo sheet` stopped for either side while that match was in its window.
- Only the match summary is stripped of the betting keys. The triage found that the design said so of every feed. The scoreboard and the team parsers read named fields only, and the tests put all five keys into every feed to show that nothing is read from them.
- Notes must have a line for each of the four topics. In the final review a notes file with only its first line passed `check`, and the judge would then have written that no regular starter is reported missing.
- `check` compares the first lines that repeat a file with that file. In the final review a `SOFAR` line with minute 12 and 5-0 passed beside a `live.json` with minute 60 and 0-2, and a wild card against the draw passed where the away side was the most likely winner.
- Every case has one `KILL` line, a thin one too, and `check` refuses a case without it. The final review found that the definition asked for it and nothing tested it.
- `check` names the files it read. The triage scan got `OK` for a folder with no worker file in it.
- `sheet` refuses a folder once a file rests on its sheet. In the final review it rewrote the sheet of a priced run, and in the triage scan the sheet that a case had already quoted.
- `record` needs `priced.md`. The final review recorded a folder that had only `priced.json`, which is what a `price` that was cut off leaves.
- `match.json`, `baseline.json` and `live.json` are checked at every depth before they are used, and the figures that a price rests on for their range too. The final review priced a baseline of another match, and the triage ended `check` and `price` in a traceback with a null in `live.json`.
- The state in `live.json` has a range, and a kickoff with no UTC time is refused with `match.json`. The review of those checks got a division by zero from a `live.json` with 40 players sent off, and an overflow from a kickoff in the first hours of year 1.
- The rates, the red-card factors and the players' figures in `baseline.json` have an upper bound as well, and a substitution in `live.json` must be of one of the two teams. The review got a division by zero from a rate of 800, prices without a word from a rate of 100, and a `KeyError` from an unknown team.
- A run opened before kickoff and priced after it says so in a `PRICED_LATE` line. The final review found that only the time on the `PRICED_AT` line showed it.
- In added time `live.md` and `priced.md` say what is not modelled. The final review found that at minute 90 the current score is given 100%, and the triage scan that only `priced.md` said why, and that in first-half added time nothing did.
- `live` and `price` refuse a red card that the line-ups do not show yet, and say to run the command again in a minute. The triage reproduced a feed in which such a card was passed over and the price assumed eleven men. No real feed has shown one yet: of 111 red cards in 105 finished matches none was refused.
- By period says that its counts can run below Totals. In the match watched in play, commentary lines came minutes late.
- A price from before the close is counted wherever it stands in for a closing price. The triage found that `score` and `backtest` printed it as `closing` without a word.
- `backtest` prints how many fits had `rho` at its bound. The triage found 20 of the 98 fits of `ger.1` 2024/25 there. The bound stays at 0.20.
- `backtest` works from 2019/20 on, and its refusals name that season. The review of the documents ran 2018 and 2019 in all five leagues: no file of 2018/19 has the average odds columns, and every file of 2019/20 has them.
- A new tuning computes the prior for promoted teams first. The first tuning chose the pair with an interim prior. With the final one, 120 days and 0.4 is ahead of 240 days and 0.6 by 0.0002.
- `score` prints the days since kickoff for a pending match. The triage found that a match moved by more than a day after its run stays pending for ever, and nothing showed it.
- One fact has one speaker, and a quote about an earlier match names that match. In the third real run a writer's "don't expect" was passed on under the manager's `confirmed`, and the read called van Dijk out by one page, `confirmed`.
- The gatherer looks for a printed date, gives the reason for a ban, and counts two copies of one article as one source. In the third real run a page dated 26 December was called undated, the cause of a ban was on three opened pages and in neither notes file, and one article stood as two sources.
- A source is a page that was opened, and a page about another match may be used for what still holds. The re-review of the first wording found that it sent the gatherer to cite an original nobody had opened, and banned the club's own press conference after its last match.
- A player whom a `confirmed` fact rules out of this match is out, and a doubt carries the status of its note. The same re-review found that one site's doubt could undo the club's word, and that every doubt read `reported`.
- A `confirmed` fact that gives a period covering the match rules a player out as well, and a `confirmed` doubt of the same day leaves him a doubt. The review of the judge's rule found that it named neither, and that its wording could make a doubt of every other absence.
- A player whom the club has since called available is neither out nor a doubt, and no note makes a doubt of a player once the team sheet is out. The review of that wording found that both came out as `a doubt`.
- The wild card keeps an absence as the notes have it. The review of the definitions found that the gatherer, the advocate and the judge had that rule, and that the wild card could still write a reported absence as settled.
- A period such as "three or four weeks" is counted from the day it was said. The third real read gave one as if it began on the day of the run.
- An expected eleven that includes a player its own page marks as out is left out of the read, and long-term absentees share one clause. In the third real run team news was 519 of the 1,172 words of The match.
- A point about one side is checked against the same row for the other, in the read and in every step of the wild card's route. The third real read said that Liverpool start fast, while Aston Villa had as many goals in the same band.
- Proposals that fail the same test by about the same share are cut by about the same share. In the third real run one was cut by a third and another by three fifths.
- An advocate looks for the figure against a proposal first in the venue column. In the third real run the away case left it out twice.
- `live` and `price` read an unsettled feed again, after 20 seconds and once more after another 20, before they end the run. A wait in the dispatcher would have needed a permission to sleep and a rule in the skill, and would not have covered a card that lands while the workers run and stops `price` at the last step. No real feed has shown such a card yet, so the two waits are a guess.
- The baseline is not changed for strong favourites, and the bound on `rho` stays. The last review of the build found the baseline 4 points under the market on them. Measured again over 12,459 matches, most of that comes from choosing the matches by the market's view, and no setting corrects what is left (section 11). Since 2027-01 xG lowers them further (section 11, The gap to the market).
- Line-ups stay out of the baseline. A test on 1,509 matches found a real and small signal in who starts, which does nothing for the strong favourites (section 11). The owner chose to record it and to build nothing on it.
- Writing under `runs/` is pre-approved. Each worker's first write stopped the run to ask, and at half-time that is time. The commit and the push are still asked about, after the read is written.
- `check` reads `read.md`, and the judge corrects it once. The rule of two or three figures a paragraph stood in the judge's definition, and in the third real read 9 of the 20 paragraphs of The match had more. A worker of its own for the read was weighed. It would cost a start on every run, and a writer sent back starts with no memory of what it read. It stays open, for the rules that no program can test.
- The limits are 4 in a paragraph and 60 in all. The third real read has 70 in the counted topics, and 49 when each paragraph is cut to four. Without the second limit a paragraph of eight passes as two of four with every figure kept.
- Team news and the schedule are not counted, and nor is a live read. The review of the design found that the team news of the third real read counts none only because its numbers are words, and that three substitutions and two bookings in a live read are six figures by their minutes alone. No live read exists to set a limit from.
- The prices in the Headline and the branch table are looked up in `priced.md`. No read has broken that rule. It is the project's first, and the live path has never run. `priced.md` prints every price with a decimal, so a whole number is refused. The reviews found that a table of rounded prices had passed, with the `%` in its head, and after that one with its cells in bold.
- The rules for the read hold for a correction too, and the judge is told so. A reviewer took the judge's place and corrected the third real read by the fourth step. One round of edits made it pass, with 58 figures for 70. It also brought in "hard to beat at Villa Park", which no file says, and split a paragraph so that the note on the matches without xG stood only with the second side's figures.
- What the last `check` prints ends no run. `price` has read the cases, the rulings and the wild card again before it prices, so ending the run there would lose a priced run and guard very little.
- `live.md` gives each side a `shot xG`, golazo's own figure from where each shot was taken, and `price` works out no price from it: it can move a price only through an `in-play` proposal that cites it and that the judge accepts. Over the matches of 2026/27 in the five leagues, per side and match, it had a correlation of 0.91 with the season file's xG. A fit for each league did no better on matches it had not seen, and past seasons count for less the older they are. It has to be refitted once a season: `docs/shot-xg.md` says how, and what was tried. The design is `docs/superpowers/specs/2026-12-29-live-shot-xg-design.md`.
- A run ends by showing the owner how far its price is from the market's. For Hull City v Leeds United on 2026-12-29 the baseline was 18.8 points under the market on Leeds, and only the owner's own look at the odds showed it. He chose a command of its own, which the run starts by itself, over a part of `record`. The odds are read after the judge has finished and are written nowhere. The judge could still run the command on an earlier run, as it could run `score`: only its instructions keep it from both. The design is `docs/superpowers/specs/2027-01-01-market-gap-design.md`.
- The Baseline section ends with a list of what is already in the goal rates, and the workers' files point to it. Each had said by hand what the fit has, and eleven findings came from such a sentence that was out of date or missing (issue 15). Tests fail when something enters the fit and the list does not say so. They also catch most of what is put in between the fit and a price before kickoff.
- The wild card ticks fixed reasons for each warning, Python prints which of them the baseline has, and the read copies those lines. A caveat in the wild card's words, worded again by the judge, went wrong in eight findings (issue 16). The lines say `baseline` and not `price`, because a ruling can put a reason into the price that the baseline does not have. Python adds `goals-vs-xg` where goals stand beside xG, and `check` does not refuse a line without it, because a refusal uses up the one send-back. The design is `docs/superpowers/specs/2027-01-02-warning-reasons-design.md`.
