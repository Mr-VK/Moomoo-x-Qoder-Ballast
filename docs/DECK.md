# Deck map — `deck/Ballast_Submission.pdf` (10 slides, light theme)

Built page by page in Qoder with the Presentations plugin. Story order: **summary → approach → results →
how others run it**. Every number below is the deck's own; they are all reproduced in `docs/RESULTS.md` and
`reports/deck_data.json`, and the judge-facing index is `SUBMISSION.md`.

| # | Slide | Says | Source of the numbers |
|---|---|---|---|
| 1 | Cover / summary | Third on the leaderboard by returns; 4 agents on the clock, 107 fills, 14 cloud deployments (9 scheduled), 1 dashboard per session, 122 tests, 5 skills, 1,808 Qoder credits | `docs/RESULTS.md`, `qoder/desk.yaml`, `tests/` |
| 2 | Playbooks and limits | 7 playbooks; 6 positions, 25% cap, R:R ≥ 2:1 (2.5:1 leveraged), soft −2% / daily kill −3% / drawdown kill −6%, 40 orders/day, 3% band, no margin, flat by 15:10 ET, score ≥ 70 | `config/active.yaml`, `ballast/risk.py` |
| 3 | Screening funnel | moomoo screens + quotes + news → idea score ≥ 70 → R:R ≥ 2:1 → Risk Officer shrink/veto → owner gate → Executor. 19 symbols, 51 of 158 orders killed at the gate, ≤ 25% ceiling, both directions | `state/journal/orders.jsonl`, broker order list |
| 4 | Sources | moomoo is the only source that could move an order; Finnhub and yfinance proven but unable to trade; EDGAR / Massive-Polygon / CBOE / Finviz / social researched, never wired | `docs/SOURCES.md` |
| 5 | Dashboard | one static file rebuilt after every session, broker-anchored, plain-language why, kill state on the face; live render is the 28 Nov broker read $153,901.02 (+53.90%) | `reports/dashboard.html`, `reports/status.json` |
| 6 | The options call | built for it (playbook, 2.5:1 floor, score gate, Forward-mode analyst) and declined it (no multi-leg field, no quote-grade chain, unverifiable leverage); 0 options executed | `config/active.yaml`, `docs/DECISIONS.md` |
| 7 | Per-session broker marks | 8 sessions, 6 green; bars are `total_asset` at each close: 100,000.00 / 99,136.06 / 107,910.25 / 111,083.84 / 115,212.86 / 148,129.99 / 149,456.85 / 154,350.67; +54.35% window, best +28.57%, worst −0.86%, SPY −0.56%, Calmar 18.1× | `reports/deck_data.json` |
| 8 | Iteration | 4 rewrites inside the window, 0 new market predictions: D28 sizing, D31 exits to the human, D32 entry location, D35 correlated-bet cap, D37 written approval gate, D38 whole-book visibility | `docs/DECISIONS.md` |
| 9 | Risk model | risk-first, fixed fraction, 2:1 by design, three hard kills; backtest tail on one basis (same 2,245 eight-session windows, desk vs SPY: −6% drawdown kill 12.4% vs 30.6% = **0.4×**, p05 DD −3.6% vs −6.1%, 49.4% vs 63.4% positive); the loss-cap breach on 25 Nov | `reports/backtest/gate_active.json`, `docs/RESULTS.md` |
| 10 | Run it | clone → seed-bars → backtest → bind-account → plan / risk-check / eod; `config/active.yaml` is the only file to edit | `QUICKSTART.md`, `docs/PORTING.md` |

The notes below are the deck's speaker notes, timed for a five-minute talk. In the working `.pptx` (kept
locally, not shipped) `put_page` replaces a page and clears its notes, so notes are written last with
`setNotes`; `findReplace` does not reach notes slides.

## Speaker notes, per slide

The deck ships as a PDF, so the narration that timed the five-minute talk is transcribed here. Each block is
the speaker note on that slide.

**1.** Returns are the scoreboard — moomoo can compute those itself. This deck is about the machine that produced them: four Qoder agents running a paper desk, a human approving every order in writing. In five minutes: what Qoder ran, how trades got picked, how the strategy was iterated mid-contest, the options decision, and the risk model. One promise up front: every figure here was read from the broker, and the return is published on two bases — the broker's own marks and a fill-verified series that spends nothing it cannot defend.

**2.** Seven playbooks, one config file. Rule dip slots at 15%; catalyst ideas at half a percent risk and only above a score of 70. Hard limits underneath: six positions, 25% cap, 2-to-1 reward-to-risk, kill levels at −2, −3 and −6%. (~30s)

**3.** Where did the trades come from? Not from a human picking tickers. Moomoo screens and quote feeds feed an idea scorer; anything under seventy is dead. Survivors need reward-to-risk of at least two to one before the risk officer sees them — and the risk officer can shrink or veto. Only then does an order reach the human gate and the executor. Nineteen symbols made it through the whole funnel; fifty-one of one hundred fifty-eight orders were killed at the gate. That kill rate is the product working, not noise. (~40s)

**4.** Judges ask what fed the desk, and this page answers it in three tiers. Top: moomoo is the only source that was ever allowed to move an order — quotes, fills, positions and equity all come from that one account, so the scoreboard and the story cannot disagree. Middle: Finnhub for live quotes and news on the local dashboard, and yfinance for the ten-year local backtest — both proven, neither able to trade. Bottom, in red: the names people expect to see on a trading deck — SEC EDGAR, Polygon now Massive, CBOE, Finviz, Reddit, X and StockTwits — researched, written down with their limits, and never wired to a trade. Full inventory in docs/SOURCES.md. (~45s)

**5.** Judges can watch this desk work in one file: reports/dashboard.html, rebuilt from the broker read. Equity, cash, positions and orders are broker-anchored — we never let our own arithmetic outrank the broker. Desk actions and the watch list are written in plain language, because the human reading it is not an engineer. The page on this slide is a live render of it: the broker read at 04:01 ET on 28 Nov puts equity at $153,901.02, and the window itself closed on 27 Nov at $154,350.67, which is what slide seven reports.

**6.** Judges ask about options, so here is the full answer. The desk built for them: a playbook with five-to-nine-day puts, half a percent risk, a two-and-a-half-to-one floor, and an options-capable Forward-mode analyst. Then it said no three ways: the moomoo SIM order API has no multi-leg field, covered legs come back blocked, and there was no quote-grade chain to price from honestly. Every option idea stayed on the watch list with its score. Zero options traded — and the same gate said no to fifty-one stock orders. Discipline is the product. (~45s)

**7.** Eight sessions, six green, and every bar is moomoo's own total_asset read at the session close — the desk adds no marks. Seventeen November opens the book at one hundred thousand. Eighteen November is the only red close: minus zero point eight six percent. Then it compounded — plus eight point eight five on the nineteenth, plus two point nine four, plus three point seven two. The twenty-fourth bar is the one to question: plus twenty-eight point five seven percent as the broker marked it. Twenty-fifth November plus zero point nine zero, twenty-sixth closed for the holiday, and the final half session on the twenty-seventh plus three point two seven. Window on broker marks: plus fifty-four point three five percent against SPY minus zero point five six. (~60s)

**8.** This is the slide we would run the desk again for. While the desk was winning, we rebuilt it four times — sizing, entry location, who controls the exit. D28 brought in size discipline. D31 moved exits to the human, because a limit order nobody watches is a profit target, not protection. D32 fixed entry location. D35 capped correlated bets. D37 made written approval a hard gate. D38 forced the whole book into view. Zero new market predictions — the forecast never changed; the machine did.

**9.** Risk was decided before the first entry: risk-first approval, fixed fractions, two-to-one by design, three hard kills. The backtest is the honest witness. Same twenty-two hundred forty-five eight-session windows, desk against SPY: the minus-six-percent drawdown kill fires in twelve point four percent of the desk's windows against thirty point six percent of SPY's — zero point four times — and the fifth-percentile drawdown is minus three point six against minus six point one. Forty-nine point four percent of the desk's windows end positive against sixty-three point four for SPY. We claim no directional edge; the claim is engineered losses. And one loss-cap breach on the twenty-fifth: two percent of the day's floor, deepest at four thousand three hundred thirty-eight at eleven twelve, back inside by twelve oh eight, closed green.

**10.** The whole desk is a clone away: seed bars, backtest, bind your paper account, first plan in fifteen minutes, one hundred twenty-two tests green. Why should this desk win? One hundred seven real fills through moomoo MCP, longs and shorts. Governance you can audit — risk agent, human gate, approvals ledger. Both bases of the return are published: the broker's marks and a fill-verified series. And it is portable. Third on the leaderboard by returns. First in everything returns can't show. Thank you. (~50s)
