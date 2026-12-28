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
| Purpose | Reading the match better. He bets on it. Betting decisions are his. The tool does not need the bookmaker's price at run time. |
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

- Bookmaker prices inside a run, stake sizing, and placing bets.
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
- A run that reads an earlier run's score, or a worker that sees bookmaker odds.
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

On upsets. The owner's instinct is that the unexpected is where the money is. A bet on an upset pays when his probability for it is higher than the price implies. A tool that argues for the upset in every match adds the same push to every match, and a number tilted that way cannot tell him when the price is wrong. Betting markets are known to overprice long shots because the public over-believes in them. So the wild card is built to find where the baseline is thin, and it earns the right to move numbers only if the records later show it was right.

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
| `/all/teams/<id>/schedule?fixture=true` | The team's upcoming fixtures across competitions. League, FA Cup and Champions League fixtures were all present. | Fixture resolution, rest days, next opponents. |
| `/teams/<id>/roster` | The squad: listed position (`G`, `D`, `M`, `F`), season totals (appearances, substitute appearances, goals, assists, shots, shots on target, cards) and the coach. | A substitute's position. Player name checks. |
| `https://site.api.espn.com/apis/v2/sports/soccer/<league>/standings` | The table: played, wins, draws, losses, points, goals for and against, rank. A `note` on each entry marks the Champions League, Europa League and relegation zones. | The table and the gaps. |

Findings that shape the build:

- **A date range fails.** `dates=20261201-20261228` returns 400. One date per request.
- **Status.** `status.type.state` is `pre`, `in` or `post`. Names seen: `STATUS_SCHEDULED` before kickoff, `STATUS_FIRST_HALF` in the first half (`STATUS_IN_PROGRESS` in two early captures), `STATUS_HALFTIME` at the interval, `STATUS_SECOND_HALF` in the second half, and `STATUS_FULL_TIME`. The tool goes by `state`, the clock and the key events, and by none of these in-play names.
- **Before team sheets**, a summary is about 18 KB. `rosters` is present for both teams with an empty `roster` and no `formation`. `keyEvents` and `commentary` are empty.
- **After the match**, a summary is about 400 KB. Each `rosters` entry has the `formation` (for example `3-4-2-1`) and twenty players. Each player has `starter`, `subbedIn`, `subbedOut`, `formationPlace`, a `position` abbreviation (`G`, `CD`, `CD-L`, `CM-R`, `LM`, `F`, `CF-L` and so on) and match stats: `totalShots`, `shotsOnTarget`, `totalGoals`, `goalAssists`, `foulsCommitted`, `yellowCards`, `redCards`.
- **A substitute's position is the literal `SUB`.** What kind of player came on is not in the match feed. It comes from the roster endpoint (coarse) and from his earlier starts (precise).
- **Minutes played are not in the feed.** They are derived: 90 for a starter who stays on, the substitution minute for a starter who goes off, 90 minus the minute for a substitute, and the minute of a red card for a player sent off.
- **`keyEvents`** has the minute (`71'`, `45'+1'`), a type (`Goal`, `Goal - Header`, `Substitution`, `Yellow Card`, `Halftime`), the team, and the players involved. For a substitution the players are the one coming on, then the one going off. For a goal they are the scorer, then the assister.
- **`commentary`** is minute-stamped text with a play type. One match had 104 lines: 49 fouls, 10 corners awarded, 9 substitutions, 6 shots on target, 4 shots blocked, 3 shots off target, 5 offsides, 5 yellow cards and 2 goals.
- **Team totals** in a summary include possession, shots, shots on target, corners won, passes and accuracy, crosses, long balls, tackles, interceptions, clearances and fouls.
- **In play.** One match was watched, event `401913213` in the Australian women's league on 2026-12-28, from kickoff to minute 48. `displayClock` was there throughout: `1'` to `44'`, then `45'+1'`, and frozen at `45'+2'` for the whole interval. At the interval `keyEvents` has a `halftime` entry, at `45'+3'`, and a `start-2nd-half` entry follows it at the restart. All 36 players had the six stats the tool reads: `totalShots`, `shotsOnTarget`, `totalGoals`, `goalAssists`, `yellowCards` and `redCards`. A goal, an assist and a yellow card look the same as after the match.
- **The commentary in play is uneven.** It is there from minute 1. A line can come a few minutes late, can come before its play type, and can be a minute ahead of the clock. The shots, the shots on target and the corners counted from it equalled the feed's own team totals in every capture.
- **Not yet seen in play:** a substitution, a sending-off, whether a red card or a substitution can reach `keyEvents` before `rosters`, and the commentary's play types for a saved or a missed penalty.
- **xG appears only for one leading shooter per team**, in `leaders`. It is not usable.
- **`lastFiveGames`** covers all competitions. One side's last five included a European match.
- **The `injuries` field on the roster was empty for every player.** It is not relied on.
- **The roster's `coach` field named a manager who left the club years ago.** It is not used. A manager is a `gatherer` fact.
- **No referee is listed before the match.**
- **The payload carries bookmaker odds and news** in `odds`, `pickcenter`, `news`, `article` and `videos`. The data module drops these keys. They are never written into a run folder.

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
| `AvgCH`, `AvgCD`, `AvgCA` | Average closing odds for the result. Used only by `score` and `backtest`. |
| `AvgC>2.5`, `AvgC<2.5` | Average closing odds for over and under 2.5. Used only by `score` and `backtest`. |

- The files have no odds for both teams to score.
- `Referee` exists only in the English file. Unused.
- **The files lag.** On 28 December the English file ended on 21 December, with 160 matches. Results since the last row are topped up from ESPN scoreboards.

### Team news

Injuries, suspensions and expected lineups have no structured free source that answered. The `gatherer` finds them by web search and records each with its source.

### Lineup timing

Confirmed elevens are published about an hour before kickoff. A run earlier than that works from an expected eleven and says so in its state.

### Request budget

A first run in a fresh session makes about a hundred requests, most of them small: two season files, one standings call, and for each team a schedule, a fixtures list, a roster, ten match summaries and a scoreboard for each date it has played. Responses for finished matches never change and are cached on disk. A second run in the same session makes a handful.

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
2. **It writes how the most likely result fails, flags where the baseline is thin, and cannot move a number.** Its flags can cause the judge to shrink someone else's proposal.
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
  judge           rulings.md, then runs price, then read.md
  record          record.json

LIVE (half-time or a minute in play)
  open
  sheet           written fresh, so it carries the confirmed eleven
  live            write live.md and live.json
  match-reader    match-so-far.md
  check
  advocate x4 and wildcard x1                              (together)
  check
  judge           rulings.md, then runs price, then read.md
  record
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
| `match.json` | `open` | Every command | |
| `sheet.md` | `sheet` | Every worker | `SHEET` |
| `baseline.json` | `sheet` | `live`, `price` | |
| `live.md` | `live` | `match-reader`, advocates, `wildcard`, `judge` | `LIVE` |
| `live.json` | `live` | `price` | |
| `notes-home.md`, `notes-away.md` | `gatherer` | `match-reader`, advocates, `wildcard`, `judge` | `NOTES` |
| `match-so-far.md` | `match-reader` | Advocates, `wildcard`, `judge` | `SOFAR` |
| `case-home.md`, `case-away.md`, `case-open.md`, `case-tight.md` | `advocate` | `judge`, `price` | `CASE` |
| `wildcard.md` | `wildcard` | `judge`, `price` | `WILDCARD` |
| `rulings.md` | `judge` | `price` | |
| `priced.md` | `price` | `judge` | `PRICED` |
| `priced.json` | `price` | `record` | |
| `read.md` | `judge` | The owner | |
| `record.json` | `record` | `score` | |

In every machine line the field separator is space, vertical bar, space. A field never contains that sequence.

## 9. Commands

The console script is `golazo`. It uses the standard-library argument parser and never calls a model. Success prints to stdout and exits 0. Failure prints the reason to stderr, writes no output file, and exits 1. A usage error, such as a missing argument, exits 2. A value that cannot be fetched or computed is printed as `N/A` with the reason. It is never printed as zero.

Network access lives in one data package. All ESPN requests go through one client, so moving to a keyed provider is a change to one module. The client sends a generic client name and paces its requests.

### `golazo open HOME AWAY [--date YYYY-MM-DD]`

Resolves the fixture, creates the run folder, writes `match.json`, and prints the folder's absolute path on one line.

- Each name is matched against the name mapping (see Repository). No match, or more than one, exits 1 and lists the candidates.
- The fixture is looked for first on the scoreboards for yesterday, today and tomorrow in UTC, which include a match in play. If it is not there, it is the home team's next match against that opponent on the fixtures list. `--date` picks between two.
- The state comes from the match summary:

| Summary | State |
|---|---|
| `state` is `pre`, and either team's roster has fewer than eleven starters | `pre-expected` |
| `state` is `pre`, and both rosters have eleven starters | `pre-confirmed` |
| `state` is `in`, and the events show a half-time whistle with no second-half start after it | `half-time` |
| `state` is `in`, in play | `live-<minute>` |
| `state` is `post`, or the match is postponed, cancelled or abandoned | Exit 1 with the status |

`match.json` holds the event id, the league, both teams' ESPN ids and names, the kickoff in UTC, the venue, the state, and the time the run was opened.

### `golazo sheet RUN_DIR`

Writes `sheet.md` and `baseline.json`. The first line of `sheet.md` is:

```text
SHEET <event_id> <as-of YYYY-MM-DD> <home> <away>
```

Section 10 lists the contents. `baseline.json` is the machine copy of what `price` needs: the two rates, the correction parameter, the timing weights, the red-card factors, every squad player's scoring figure, the confirmed eleven when published, the corners figures and ranks, the baseline probabilities, and the fit's parameters.

It exits 1 when either team has no matches in the season file and no prior for a promoted side can be formed, when a team name has no mapping, or when a required ESPN field is absent. The message names the field.

### `golazo live RUN_DIR`

For a match at half-time or in play. Writes `live.md`, and `live.json` as the machine copy of the state. The first line of `live.md` is:

```text
LIVE <event_id> <minute> <home_goals>-<away_goals>
```

The minute is 45 at half-time and never more than 90. Contents:

- **State**: score, minute, period (`first half`, `half-time` or `second half`), and the clock shown, such as `45'+2'`.
- **Events**: goals, yellow cards, red cards and substitutions in order, each as `<minute>' <team>: <kind>: <the feed's text>`.
- **Substitutions**: for each, `<minute>' <team>: <on> (<position>) for <off> (<position>)`. The player off has the position he started in. The player on has his usual position from earlier starts, or his roster position, or `unknown`.
- **On the pitch**: the eleven or fewer for each side now, with positions.
- **Sent off**: players and minutes.
- **By period**: for each 15-minute band so far and each side, shots, shots on target and corners, counted from the commentary's play types.
- **Totals**: possession, shots, shots on target, corners, from the feed's own team totals.
- **Last 15 minutes**: the commentary lines, verbatim.
- **Baseline from here**: `goals still expected in the time left` for each side, the probabilities for the final result, the most likely final result, and who is likelier to score next. All of it is at the baseline's rates, with no adjustment, and is read from the grid of final scores that the remainder function gives (section 12), low-score correction included. The most likely final result is the one the wild card argues against.

With no commentary, By period and Last 15 minutes read `commentary not available`. So does By period when the commentary has no play types, because a table of zeros would say that there were no shots. The rest is still written.

`live.json` has exactly seven keys: `minute`, `home_goals`, `away_goals`, `reds`, `sent_off`, `substitutions` and `on_pitch`. `price` compares the match with it.

The command exits 1 and writes nothing when:

- the run is not a live one, or the match is not in play
- the folder already has `live.md`. A second live file would hide from `price` what happened after the workers read the first. A new run is opened with `golazo open`
- the feed has no clock during play, no score or no line-up for a side, no minute for a sending-off, or a substitution without a team and two players

### `golazo check RUN_DIR`

Validates whichever worker files exist in the folder against their formats: the first line, every machine line, the limit of three proposals in a case, the allowed direction for each brief, and the kinds and the sources a proposal may use in the run's state (section 13). It prints `OK`, or each bad line with the rule it breaks, and exits 1. It reads only. The dispatcher runs it after each batch so a malformed file is caught while its worker can still be sent back.

### `golazo price RUN_DIR`

Reads `baseline.json`, the four case files, `rulings.md` and `wildcard.md`, and in a live run `live.json`. Writes `priced.md`, and `priced.json` as its machine copy. The first line of `priced.md` is:

```text
PRICED <event_id> <state> <home%> <draw%> <away%>
PRICED_AT <time in UTC> [minute <minute> score <home>-<away>]
```

The second line carries the minute and score in a live run. The read takes its time, minute and score from it.

- If `priced.md` already exists in that folder, the command exits 1. A run is priced once. A failed attempt writes nothing, so it can be repeated.
- It validates the rulings (section 13). A failure prints the line and the rule, and exits 1. Nothing is clamped silently.
- In a live run it fetches the match state again at that moment and prices from it. `priced.md` is stamped with that minute and score. If the score, the players sent off or the substitutions differ from `live.json`, `priced.md` has one `CHANGED` line for each difference, directly under the `PRICED_AT` line. The rulings are still applied. The run is not repeated automatically.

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

### `golazo record RUN_DIR`

Writes `record.json` into the run folder, atomically. It exits 1 if the file exists. It reads `match.json` and `priced.json`, not `rulings.md`. It exits 1 unless `read.md` exists. Section 17 has the fields.

### `golazo score`

Reads every `runs/**/record.json` and the season files, and prints a report. It writes nothing. Section 17 has the report.

### `golazo backtest LEAGUE SEASON`

`golazo backtest LEAGUE SEASON [--half-life DAYS] [--goal-weight W]`. Walks one past season in date order. For each match day it fits the baseline on earlier matches only, prices that day's matches, and accumulates the log loss. It prints one line for the result market and one for over 2.5. Each has three figures: the closing odds, the baseline, and the league's base rates as a floor. Section 11 has the pass mark.

## 10. The sheet

The sheet is the shared fact file. Every section has a fixed heading, so a worker cites `sheet: <heading>`. Each team has its own block for every section except Match and Baseline.

| Section | Contents | Source |
|---|---|---|
| Match | Competition, kickoff in UTC, venue, state, the size of the minutes window. | ESPN summary |
| Baseline | League average goals home and away. Each team's attack and defence strength. Home advantage. The two rates. Baseline probabilities for the result, over 2.5 and both teams to score. | The fit |
| Scoring | Matches played. Per match, for and against: goals, shots, shots on target, xG. Each for the season, the last six, and home or away only. Goals minus xG, for and against. The number of matches behind the xG figures, and a line `no xG for: <date> v <opponent>` for each match they leave out. Penalties scored and conceded. | Season file, scoreboards |
| Timing | Goals for and against in bands: 0 to 15, 16 to 30, 31 to 45 with added time, 46 to 60, 61 to 75, 76 to 90 with added time. Share of goals for and against after minute 75. | Scoreboards |
| Game state | Record after scoring first. Record after conceding first. Record by half-time position: leading, level, trailing. Matches where a lead was not converted into a win. | Scoreboards, season file |
| Scoreline profile | Share of matches over 2.5, with both teams scoring, with a clean sheet, without scoring, drawn, and 0-0. Average total goals. Each for the season, and home or away only. | Season file |
| Style | Averages over the minutes window: possession, passes, crosses, long balls, tackles plus interceptions, clearances, fouls. | Summaries |
| Players | One row per player with minutes in the window: listed position, usual position, starts, share of the team's minutes, and per 90: goals, assists, shots, shots on target. Season totals. Shares of the squad's goals and of its shots on target: of those by the players on the roster, own goals not counted. A label says that the season columns and the squad shares come from the feed's roster and can be a match behind or ahead of the window columns. `season figures behind the window for:` names each player with more goals, assists, shots or shots on target in the window than in the season. `roster goals` and `on the roster with no minutes in the window:`, as below. | Summaries, roster, season file, scoreboards |
| Eleven | The usual eleven and its most-used formation. The confirmed eleven, formation and bench when published, otherwise `team sheet not published`. `MISSING`: each usual starter not in the confirmed eleven, with his share of minutes. `NEW`: each confirmed starter with under half the minutes. The last two starting elevens in the window, as below. | Summaries |
| Schedule | The last matches the feed lists: date, competition, opponent, result. The current league runs, as below. Days since. Matches in the last 14 days. The next two fixtures: date, competition, opponent. Days until the next. | ESPN, season file |
| Table | Rank, played, points, goal difference, games left. The gap in points to first place. The Champions League places and the relegation zone, each worded for the side of the line the team is on, as below. | Standings |
| Corners | Corners won and conceded per match, the league rank of each, and `flag: yes` when either rank is in the league's top three or bottom three. | Season file |

The **minutes window** is the team's last ten league matches this season, or all of them when fewer. The usual eleven and every player figure use it. A summer signing counts from his first match and a player who has left drops out. When the window has fewer than three matches, the Eleven section says the usual eleven is unreliable.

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
- **`on the roster with no minutes in the window:`** names each player on the roster who has an appearance this season and no minutes in the window, with the most appearances first. Substitute appearances are in the count. One is singular: `1 appearance`, `1 goal`. It does not say that a player is unavailable. Coming on in added time counts as no minutes. It does not print when there is no such player, or when no match in the window has a line-up.

## 11. The baseline

Each team has an attack strength and a defence strength. Each league has a home advantage. For home team *i* and away team *j*:

```text
home rate = attack[i] x defence[j] x home_advantage
away rate = attack[j] x defence[i]
```

- **Data.** This season and last season from the season files, topped up from ESPN.
- **Weighting.** Recent matches count more, by an exponential decay in days. The half-life is chosen by `backtest`.
- **What is fitted.** Goals and shots on target, which is what `backtest` can test over full seasons. A match's observation is a blend of its goals and its shots on target scaled by the league's goals per shot on target. The blend weight is chosen by `backtest`.
- **xG.** Printed on the sheet as a fact the advocates and the wild card argue from. It enters the fit only if a backtest over this season's matches shows it does no worse. A full back-test of xG has to wait for a second season of it.
- **Promoted teams.** They start from the average strengths of promoted teams in earlier seasons and move with this season's matches.
- **Low scores.** The grid uses the Dixon and Coles correction for 0-0, 1-0, 0-1 and 1-1, with one parameter per league fitted on actual goals.

### The pass mark

`backtest` prints the log loss of the result market for the closing odds, for the baseline, and for the league's base rates (the share of home wins, draws and away wins, applied to every match). A forecast that knows nothing scores 1.0986.

The baseline and `backtest` are built first. The decay and the blend weight are chosen on 2024/25, one pair of values for all five leagues, and stored in the package for `sheet` to use. The prior for promoted teams is computed from seasons up to 2024/25 only. The mark is then judged on 2025/26 with those values untouched, so the gate is not tuned on the season it is judged on. If the baseline's result log loss is more than 5% worse than the closing odds' in any of the five leagues, the build stops and the owner is told before any worker is written. The base-rate line shows how much of that gap a know-nothing forecast would cover.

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

In a live run the list covers the players on the pitch. A player's expected goals are the goals his side is still expected to score, from the grid, times 0.9, times his share of the scoring figures of the rated players on the pitch. The other tenth is for substitutes still to come and for own goals. The formula treats those goals as a Poisson count. In play they are not quite one, because of the low-score correction, so a player with two fifths of his side's goals can be out by up to about a point.

### The remainder function

One function prices the rest of a match from a given minute, score and set of players sent off. It scales each adjusted rate by the share of scoring still to come and by the red-card factors, builds the grid for the remainder, and adds the current score. It then weights each final score by the low-score correction at the full-match rates, and renormalises. A state priced live therefore equals the pre-match grid given that state. This is exact with no sending-off, and an approximation after one.

- **Share of scoring still to come.** From the league's goals this season by minute band. At half-time it is the second half's share, a little over half.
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

Before kickoff there is one table, headed `goal rate`.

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
| `tactics` | 8% | How a side plays, and what its numbers say about its scoring or conceding: shape, style match-up, finishing against xG, recent form | Every run |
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

- An absence counts only if the player had at least half of his team's minutes over the minutes window. Otherwise his absence is already in the baseline.
- A return counts only if he had less than half, and is in the confirmed eleven or is reported to start.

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
| `judge` | Once | opus, high | Read, Write, Bash | Everything above | `rulings.md`, `read.md` |

The four advocates and the wild card use the same model and effort, so the judge does not rate the better writer. The judge is the one worker that decides a conflict, so it has the stronger model and high effort. No worker has the tool that starts another worker.

### `gatherer`

Collects what Python cannot see about one team, and passes on the team news about its opponent that it meets on the way. It makes no assumption and no decision.

| | |
|---|---|
| Given | The team, the sheet path, its output path. |
| Must find | Who is unavailable and why (injury, suspension, illness, other). The expected eleven when the team sheet is not out. A predicted line-up on a preview or a line-up site counts as one, and is `reported`. At least two sites are tried before `QUIET selection`. Each different eleven is its own fact, and one that two sites share is one fact that names both. The statement says what the page calls it, such as a writer's prediction or a fan vote. It says so when the page is older than the team's last match, and says `undated page` when the page has no date. A change of manager this season. A stated selection decision, such as a confirmed rest. |
| May add | The season xG of the team's two or three players with the highest xG, when an open page states it, labelled as that source's figure, with the competition when the page names it. Their goals may be quoted beside it when that page gives them, never copied from the sheet. |
| Must | Give every fact a source it actually opened, a date, and `confirmed` or `reported`. The date is the source's, never the event's. Prefer the club or the league over a rewrite. When two sources disagree about a player, report both, each on its own line. Use the player's name as the sheet spells it. Report what a page opened for its own team says about the opponent's absences, returns, rests or expected eleven, as an `availability` or `selection` fact that names the opponent. Report a quote for what it was said about: when a player will train is not when he will play. |
| Must not | Add a detail the source does not state, or drop a doubt it does. Retype a sheet number. Predict a result. Suggest an adjustment or a size. Describe mood. Fill a quiet topic with an older story. Search for the opponent's news. Carry a price, odds or a pick from a betting preview into the notes. Run `golazo`. |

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

The categories are `availability`, `selection`, `manager`, `player-xg` and `other`. A topic with nothing found gets a `QUIET` line, which is about the gatherer's own team only. The file contains nothing else. The recency rule is about news, not about states still in effect: a long-term absence whose expected return is after the match, a suspension still being served, or a manager appointed this season is reported with the date of its source however old that is. An older story that is no longer in effect, or was only ever a one-off report, never fills a quiet topic.

### `match-reader`

Describes the match so far. It decides nothing.

| | |
|---|---|
| Given | The sheet, `live.md`, earlier notes for this match when they exist, its output path. |
| Must describe | What each substitution changed in personnel and shape. Which side has had the chances in each period and in the last 15 minutes. Cards, and who is at risk of a second. An injury or a knock the commentary shows. |
| Must | Quote counts from `live.md`. Take positions from `live.md`. Say `unknown` when a position is unknown. Count the last 15 minutes from the lines under that heading, because `live.md` prints no totals for them. Write minutes as whole numbers: `live.md` prints `45'+2'`, and that is `45`. When `live.md` says `commentary not available`, say that, and not none or zero. |
| Must not | Predict. Suggest an adjustment or a size. Search the web. Run `golazo`. |

Output:

```text
SOFAR <event_id> <minute> <home_goals>-<away_goals>
CHANGE <minute> <team> | <on> (<position>) for <off> (<position>) | <label> | <one sentence>
```

followed by four short prose sections: Chances by period, Last 15 minutes, Cards and risk, Knocks.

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
| Must | Propose at most three adjustments in its allowed direction. Tie each to a fact with its source. For an absence or a return, give the player, his minutes share, and whether the news is `confirmed` or `reported`. End a fact from the sheet with the strongest figure against the proposal in the same section, from either team's block, in one clause and without answering it. Name the strongest objection the facts support, and say why it does not win. End with the fact that would kill the case. |
| Must not | Add a fact that is not in its inputs. Count two measures of the same thing as two reasons. Upgrade a `reported` fact to `confirmed`, or a `QUIET` topic to a fact. Propose on a notes fact that the published team sheet or `live.md` contradicts. Say that a figure covers more than the sheet says it does. Search the web. Run `golazo`. State a probability or a result. |

If the facts do not support the brief, it says the case is thin and proposes nothing. It does not manufacture a case.

Each brief has its own guidance in the one definition:

- **`home` and `away`**: lineup (who is missing or back, against the minutes rule), recent scoring and conceding against the season, goals against xG, the style match-up, and schedule facts that touch one side.
- **`open`**: both sides' scoring and conceding, timing, both-teams-to-score and over 2.5 shares, a game state that forces a side forward, attacking changes.
- **`tight`**: draw and 0-0 shares, clean sheets, a low block, a side that protects a lead, defensive changes, stakes that make both sides careful.

Output:

```text
CASE <brief> <event_id>
PROPOSE <target> <size> <kind> | <fact> | <source>
```

then the argument in prose, then:

```text
KILL | <the fact that would kill this case>
```

A thin case has `PROPOSE NONE` in place of the proposals.

### `wildcard`

The one voice that assumes the consensus is wrong. It writes how the most likely result fails to happen. In a live run that is how the current state flips. It cannot propose an adjustment.

| | |
|---|---|
| Given | The same files as an advocate, and its output path. |
| Target | The result with the highest baseline probability, from the sheet's Baseline section, or from `live.md` in a live run. |
| Must | Always write the route: the sequence by which the unlikely result happens, tied to sheet facts. Write zero to three `FRAGILE` lines, each naming any number on the sheet, a venue split included, which way that number is likely to move from here, and why it is thin. When it cannot tell which way, it writes `could go either way`. Check each step of the route against the sheet's figure for that step, for both sides: a goal in a spell against that band in Timing, what follows a goal or a half-time score against Game state. When a step runs against its figure, say so in the step and give the figure. Name a sign to watch for only when the sheet shows it is unusual for the favourite, or, when the target is a draw, for the side the sign is about. |
| Must not | Write a `FRAGILE` line with no sheet number behind it. Rest a flag or a step of the route on a doubt in the notes that the published team sheet or `live.md` has settled. Propose an adjustment or a size. State a probability. Search the web. Run `golazo`. |

What counts as thin: goals far above or below xG, a small sample, a scoring record that rests on penalties, a record that collapses after conceding first, a run of weak opponents, a key player just back.

Output:

```text
WILDCARD <event_id> against <home|draw|away>
FRAGILE <sheet section> | <the number>, <which way it is likely to move> | <why it is thin>
ROUTE
```

then up to 250 words of prose.

### `judge`

Rules, prices, and writes the read.

| | |
|---|---|
| Given | Every file in the run folder, and an earlier run's notes and rulings for the same match when they exist. |
| Rulings | One per proposal: accept, shrink or reject. It cannot originate one. |
| Must check | Every figure the fact quotes, each in the file it comes from. For an absence or a return, the player's minutes share in the Players section too. The minutes rule. That no proposal rests on a notes fact that the published team sheet or `live.md` contradicts. That a `tempo` proposal rests on a fact that moves both sides' scoring. That no proposal, whatever its kind, rests on a sending-off in this match. The figure against that the advocate gives, or one it finds itself when the fact has none. Every proposal with the same kind of evidence by the same test, whichever side it helps: a last-six figure against the season and against that side's split at this venue, and a `tempo` figure against the home side's home split and the away side's away split. The reason says what the check showed. |
| Must shrink | While the team sheet is not out, a proposal that rests on a `reported` selection. A proposal that relies on a number a `FRAGILE` line flags staying as it is. A flag is cited only against a proposal that rests on the flagged number. |
| Order | Write `rulings.md`. Run `golazo price` once. Write `read.md` from `priced.md`. |
| Must not | Add a fact. Edit `rulings.md` after pricing. Put a probability or a goal rate for this match in `read.md` that is not in `priced.md`. Compute a new figure: no sum, difference, average, rate, share or percentage. It may count the rows a list shows. A figure quoted from the sheet, the notes or the live files is quoted as its file has it. Advise a bet, a stake or a price. Search the web. Run any command but `golazo price`. |

If `price` exits 1, the judge reads the reason, corrects `rulings.md`, and runs it once more. A second failure ends the run.

A `FRAGILE` line is a reason to shrink or reject a proposal only when the proposal relies on the flagged number staying as it is. A flag that expects the number to move the way the proposal argues agrees with the proposal, and is not a reason to shrink it. A flag that gives no direction is read as `could go either way`, which is a reason to shrink. A flag is never a reason to add a proposal or to enlarge one.

`read.md`, in this order:

1. **Title.** The match, the state, and when it was priced.
2. **State now.** Live runs only: the minute and score from the `PRICED_AT` line, each goal and any sending-off so far, and every `CHANGED` line with the rulings it undercuts.
3. **Headline.** A table of the result, margin, totals and both teams to score, then the likeliest scores and the two goal rates. Adjusted, with the baseline in brackets. In a live run the two figures are the goals still expected in the time left, called by that name. Then at most three sentences, below.
4. **How it plays out.** The script in a few sentences, then the branches as a table, then which way the result and the total goals moved from the baseline. A live run begins with who is likelier to score next.
5. **The match.** Who is in and who is out, where the sides stand and how they come in, how each scores and concedes, what is around this match, and style when there is a clear contrast.
6. **Scorers and corners.** The scorers as `priced.md` has them, or that they wait for the team sheets. The corners line, or that neither side is flagged for corners.
7. **The wild card.** The route, the probability that the most likely result does not happen, and the `FRAGILE` lines.
8. **What would change this read.** Facts, such as the team sheet in a `pre-expected` run, a named substitution, or the first goal.
9. **What the numbers do with that.** One sentence for each applied ruling, one for the rejections together, one for the players who are not in the numbers, and at most one for a figure on the sheet that no case used.

The order lets the owner stop at any point. The answer comes first, the football next, and the arithmetic of the rulings last. The match is the longest section.

**The three sentences after the headline.** Who is favourite, with the two sides' chances of winning next to each other and no difference worked out. What the first goal does, or in a live run the next one, from the branches. Who is missing, by the test below, each with `confirmed` or `reported` unless the team sheet has settled it.

**The branch table.** One row for each branch in `priced.md`: its chance, then the home, draw and away figures, under the teams' names. The script does not recite them. The read does not say which case carried or won, because a case can have its ruling applied while the figures move the other way.

**Who is missing, and who is not in the numbers.** Two tests decide, and not the judge's view of who matters. They cover the players the notes report as out, doubtful or back, and those on the `MISSING` line once the team sheet is out. A *regular* has at least half of his team's minutes in the window. A player *outside the window* is on the `on the roster with no minutes in the window` line. Being on that line never makes a player missing.

| Test | A player passes when |
|---|---|
| Missing starter | He is out or doubtful, and he is a regular or outside the window |
| Not in the numbers | No applied ruling is about him, and either he is a missing starter by the test above, or he is back and the minutes rule would count his return |

A player outside the window is not in the numbers although the minutes rule rejects a proposal on his absence, because the sheet has no minutes share to test him on.

**Density.** Each paragraph of The match opens with its point in plain words and then gives the two or three figures that carry it. They are the figures that separate the two sides, or that would surprise someone who knows the table. A record of wins, draws and defeats counts as one figure. The judge looks first for a long league run, a near-empty or crowded band in Timing, a one-sided record in Game state, a dated absence that lines up with a change in results, and many changes between the last two elevens.

**Qualifiers stay.** Who said it, that he only thinks so, that an eleven is a fan vote, or that a page dates from before the side's last match all stay in the read. When the notes give two reasons for one absence, the read gives both. Two sources that agree on an eleven are not stronger evidence than one when either is undated or older than the side's last match. A predicted eleven is compared with the last two elevens on the sheet.

**Season counts that differ.** A count in the notes is the later one only when the note names this league, its count is higher, and that side's `roster goals` line ends in `short`. A count for another competition, or for all of them, is a different count, and the read says what each covers. Otherwise the read gives both figures with their files, and says that they differ or that the note does not name its competition.

**The live files.** The prices are at the `PRICED_AT` line's minute and score, and `live.md` can be older.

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

- Run `golazo open`, `sheet`, `live`, `check` and `record`.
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
- Record a run that failed.

### Before kickoff

1. `golazo open`, then `golazo sheet`.
2. Two `gatherer` runs together, one per team.
3. `golazo check`.
4. Four `advocate` runs and `wildcard` together.
5. `golazo check`.
6. `judge`.
7. Confirm that `priced.md` begins with `PRICED` and that `read.md` exists. Run `golazo record`. Commit the run folder and push. Tell the owner the `PRICED` line and the path to `read.md`. Do not recap the argument.

### Live

1. `golazo open`, then `golazo sheet`, then `golazo live`. The sheet is written fresh, so it carries the confirmed eleven. Finished matches come from the cache when the session has one.
2. `match-reader`.
3. `golazo check`.
4. Four `advocate` runs and `wildcard` together.
5. `golazo check`.
6. `judge`.
7. The same confirmation, record, commit and push.

### Failure

- A failed `check` sends that worker back once with the bad lines. A second failure ends the run.
- A worker that errors ends the run.
- Any other command that exits 1 ends the run, and its stderr is shown to the owner.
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

For each record whose match appears in a season file, `score` computes the log loss of the baseline and of the adjusted numbers for the result, over 2.5 and both teams to score. For runs before kickoff it adds the closing odds' log loss for the result and for over 2.5, with the margin removed by normalising the inverse odds. The files have no odds for both teams to score.

The report has these sections, in the order below, apart from the last, which prints second:

- **By state** (`pre-expected`, `pre-confirmed`, `half-time`, live): the count, and baseline, adjusted and market log loss for each market.
- **Wild card**: runs with a `FRAGILE` line against runs without. The count, the adjusted log loss, the share of runs where the most likely result failed, and the share the model expected.
- **Pending**: recorded matches not yet in a season file.
- **No closing odds**, printed only when there are some: runs left out of a market's comparison because the season file has no usable prices for it.

In every table `n` counts runs, not matches: a match priced more than once appears more than once in a row. In the wild card table, read `failed` against `expected` within a row and not `adjusted` across rows, because the rows mix runs from different stages of a match and a late live run has a low log loss whatever was flagged.

Every table shows its count. Differences over a few dozen matches are noise. A season of regular use gives a few hundred records, which is enough to see a large effect and not a small one.

### Rules

- No worker is given a path outside its own match folder.
- Bookmaker odds appear only in `score` and `backtest`.
- `score` and `backtest` are run by the owner, never by the dispatcher.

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
| A name matches no team, or two | `open` exits 1 and lists the candidates |
| Two fixtures between the same teams ahead | The earlier one, unless `--date` is given |
| Match postponed, cancelled, abandoned or finished | `open` exits 1 with the status |
| Team sheet published after `open` | The run stays `pre-expected`. A new run is `pre-confirmed` |
| Fewer than three matches in the minutes window | The sheet says the usual eleven is unreliable |
| Promoted team | Strengths start from earlier promoted teams' average |
| Season file behind | Topped up from ESPN scoreboards |
| Season file has a team name with no mapping | Exit 1, naming it |
| An ESPN field is missing or renamed | Exit 1, naming it. No default is substituted |
| Network failure | Exit 1. No partial file |
| A substitute with no earlier start | Roster position, or `unknown` |
| A player with no minutes in the window in the eleven | Listed under `NEW` |
| Own goal | Counts for the team's rate, for no player |
| Minute in added time (`45'+2'`) | Treated as minute 45, or 90 in the second half |
| Empty commentary in a live run | `live.md` says so. Pricing still runs |
| A goal, red card or substitution during the run | `CHANGED` lines. The read has them under State now, before any price |
| A goal, red card or substitution that the feed takes back during the run | `CHANGED` lines too. It is priced as if it had not happened |
| The feed corrects the minute of a red card or a substitution | No `CHANGED` line |
| `golazo live` in a folder that has a live file | Exit 1. A new run is opened |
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
| Live scorers treat the goals still expected as a Poisson count | The low-score correction bends the count. A player with two fifths of his side's goals can be out by up to about a point | Sum `1 - (1 - share) ^ goals` over the grid |
| After a sending-off the low-score correction still uses the full-match rates | Approximate for the low scores of a match with a red card. Exact without one | Rates that join the part before the card to the part after it, from the minute of the card |
| Under the low-score correction the order and timing of goals within a match are an assumption: every order of a given final count is equally likely, and both sides share one timing shape | The "scores first", "next goal" and "0-0 at 60" figures rest on it, and so does "no goal in the next 15 minutes" | A model of goal times |
| League runs are counted within this season | A run that began last season is cut at the first match | Pass both seasons' rows, and say so in the label |
| The last two elevens are from league matches | The eleven of a cup match in between is not seen | Fetch the summaries of the other competitions too |
| The fit ignores xG | Slower to see a real change in chance creation | Add it after a full season can be back-tested |
| The minutes rule is applied by the judge | A model can misread a table | Name players on proposals and check in `price` |
| Added time is folded into minutes 45 and 90 | Understates late scoring a little | Model added time |
| Corners are a flag, not a model | No probability | A count model, if the owner comes to rely on corners |
| ESPN is undocumented | It can change without notice | The keyed fallback behind the same module |
| The gatherer relies on web search | It can miss a late injury | A structured injury source |

## 21. Repository and Claude Code setup

A suggested layout. The module split is the builder's.

```text
golazo/                 the package: cli, model, pricing, sheet, rulings, record, rundir
golazo/data/            the only place that makes a network request
golazo/names/           one mapping file per league
.claude/agents/            gatherer.md, match-reader.md, advocate.md, wildcard.md, judge.md
.claude/skills/match/      SKILL.md
.claude/settings.json      pre-approved commands
CLAUDE.md                  how to run, and the rules below
runs/                      committed
tests/                     with saved responses as fixtures
docs/superpowers/specs/    this document
```

- **Python** 3.11 or later. `requests` is the only runtime dependency. The fit and the grid are small enough for the standard library. `pytest` and `ruff` for development.
- **Cache.** Responses for finished matches are cached under a directory that is not committed.
- **Name mapping.** For each league, each team's ESPN id, ESPN name, season-file name and aliases the owner might type. Built once from the standings and the season file, and updated when teams are promoted.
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

`.claude/settings.json` pre-approves the tool's own command and the web tools, so a run does not stop to ask:

```json
{ "permissions": { "allow": ["Bash(golazo *)", "WebSearch", "WebFetch"] } }
```

Workers inherit these rules. A piped command needs every part allowed, so the dispatcher and the judge run `golazo` on its own.

### `CLAUDE.md`

Short. It says how to install and run, that the dispatcher only routes, that no worker sees odds or scores, and that nothing is committed to `main` without the owner.

## 22. Tests

`pytest`, with no network. Fixtures are saved responses. The finished-match summary has its odds and news keys removed. The pre-match summary and the two dated scoreboards keep theirs, so the stripping can be tested. The one-event own-goal scoreboard and the two summaries of a match in play, one at the interval, have them removed. One test asserts that only the data package imports the HTTP client.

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
- A missing ESPN field exits 1 and names it.
- The league runs of three or more, at all venues and at one, and a run that is only a second name for another is left out.
- The last two elevens and the changes between them, by player id.
- The `roster goals` line in each form: `short`, `over`, `own goals for N/A`, and absent when the goals add up.
- The players with no minutes in the window, with `1 appearance` and `1 goal` in the singular.
- A live fixture counts shots and corners into the right bands, and they equal the feed's totals.
- A state change between `live.md` and pricing prints a `CHANGED` line. So does a sending-off or a substitution that is taken back. A corrected minute prints none.
- `live` refuses a folder that has a live file, and `live.json` has its seven keys and no other.
- The labels of the sheet and of the live files that the definitions cite are the ones the code prints.
- No file written into a run folder contains an odds key.

**Check, record, score, backtest**

- `check` flags a fourth proposal, a wrong direction, an `in-play` kind before kickoff, a source that is not on the list for the state, and a missing first line.
- `record` writes once and refuses to overwrite.
- `score` writes nothing and lists an unfinished match as pending.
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

- A fresh install exposes `golazo`, and the eight commands behave as specified under the tests.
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
- The red-card constants and the timing table, with a fixed fallback when the league's goal times are not cached.
- The scorer formula's constants: the share carried by the starters, and expected minutes.
- Module layout, dependencies, the mapping file's format, the cache's location, and request pacing.
- The exact wording of each worker definition and of the skill.
- The layout of `sheet.md`, `live.md` and `priced.md` beyond the first lines and section headings given here.

## 26. Calls made in the design, for the owner to check

- **Data.** ESPN and football-data.co.uk, with web search for team news. No key and no cost. ESPN sits behind one module, with API-Football as the named fallback.
- **Numbers.** They reach the advocates as Python's own file. The gatherer adds to it and never retypes it.
- **Gatherer.** One definition, run once per team.
- **Wild card.** It always writes its route and cannot move a number. It can only cause a proposal to shrink. The records track whether the matches it flagged were less predictable. If they were, a later design gives it weight.
- **The fit.** It starts on goals and shots on target, the model that can be back-tested. xG is on the sheet as a fact to argue from.
- **The mark.** The baseline must come within 5% of the closing odds' log loss on 2025/26, with its settings chosen on 2024/25, before any worker is built.
- **Scorers.** Only once the eleven is confirmed.
- **Records.** One `record.json` per run. No shared ledger.
- **Caps.** 12, 8, 4 and 10 percent by kind. 20 percent net on a rate and 10 percent net on tempo.
- **Machine checks.** `price` enforces that every ruling answers a real proposal and only shrinks it. `check` validates worker files after each batch.
- **Odds.** Only in `score` and `backtest`, never in a run. The data module strips them from ESPN's payload.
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
