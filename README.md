# frelec

Polling data for the 2027 French presidential election, scraped from
[French Wikipedia](https://fr.wikipedia.org/wiki/Liste_de_sondages_sur_l%27%C3%A9lection_pr%C3%A9sidentielle_fran%C3%A7aise_de_2027)
into `polls_2027_presidential_first_round.csv` (first round) and
`polls_2027_second_round.csv` (runoff match-ups), plus trend
visualizations for each. See "The dataset" below for conventions.

## How to run

### Visualization

Requires [uv](https://docs.astral.sh/uv/) (dependencies: matplotlib, declared
in `pyproject.toml`):

```
# First round: overall trend, recent-period trend, and per-pollster comparison
uv run python visualize_polls.py            # france-first_round[_recent|_pollsters].png
uv run python visualize_polls.py --sigma 10 -o custom.png
uv run python visualize_polls.py --recent-days 30

# Second round: runoff trend by challenger, and latest-poll-per-matchup snapshot
uv run python visualize_second_round.py            # france-second_round_trend.png, …_snapshot.png
```

Both scripts still take `--dark`, but nothing uses its output any more: the
poll site renders each chart inside its own themed viewer page rather than
serving a separately generated dark PNG, so as of 2026-07-29 the five
`…_dark.png` files are gone from this repo and from the server, and the daily
update no longer regenerates them. `--dark` is kept for one-off local use; if
you run it, do not commit or deploy the result.

First-round scenarios are averaged within each poll, then each candidate's
series is smoothed with a Gaussian kernel over time (`--sigma` days, default
15). Faint dots show raw per-scenario values. The pollster-comparison chart
shows each institute's latest poll, ordered by poll date, plus a
smoothed-average row. The
second-round trend chart plots each challenger's own share against the RN
candidate (Bardella or Le Pen) over time; the snapshot chart shows the most
recent poll for each hypothetical match-up **against Le Pen**. Bardella's
match-ups are left out of the snapshot — he stopped being the RN candidate
when Le Pen declared on 2026-07-07, and the snapshot is a picture of the race
as it stands. They stay in the CSV and on the trend chart, where each point
is read against whoever the RN candidate was at the time. The set is
`SNAPSHOT_RN_CANDIDATES` in `visualize_second_round.py`.

### Parser (stdlib only, no uv needed)

Fetch the raw wikitext and regenerate the CSVs:

```
curl -s "https://fr.wikipedia.org/w/index.php?title=Liste_de_sondages_sur_l%27%C3%A9lection_pr%C3%A9sidentielle_fran%C3%A7aise_de_2027&action=raw" -o /tmp/frelec_raw.wiki
python3 parse_polls.py /tmp/frelec_raw.wiki polls_2027_presidential_first_round.csv
python3 parse_polls.py /tmp/frelec_raw.wiki polls_2027_second_round.csv --second-round
```

## The dataset

### `polls_2027_presidential_first_round.csv`

First-round voting-intention polls, January–December 2026, scraped from the French
Wikipedia article
["Liste de sondages sur l'élection présidentielle française de 2027"](https://fr.wikipedia.org/wiki/Liste_de_sondages_sur_l%27%C3%A9lection_pr%C3%A9sidentielle_fran%C3%A7aise_de_2027)
(pulled 2026-12-17).

Judoka Teddy Riner (running as an independent) gained his own `Riner_SE`
column with the 14–16 December 2026 Ifop poll's sub-table ("Octobre-décembre
2026"). Earlier mentions of Riner inside "Autre" notes are routed into
`Riner_SE` the same way Villepin's and Lisnard's are (see below), so their
series is continuous back to their first poll appearance (the 9–10 November
Cluster17 poll) rather than starting only once they had a column of their
own. Riner's average is well under 4%, so (like Villepin, Roussel,
Dupont-Aignan and Arthaud) he isn't plotted as his own line on the
first-round charts.

On 2026-12-17 (Wikipedia revision 242391019) the "Octobre-décembre 2026"
sub-table was split into separate "Décembre 2026" and "Octobre-novembre
2026" sub-tables, and the new Octobre-novembre one does not carry a
`Riner_SE` column; a follow-up edit the same day (revision 242391289) added
Riner back into that sub-table's "Autre" notes instead. The seven affected
rows (Cluster17 9–10 and 24–26 November, Elabe 12–13 November, Ifop 13–16
and 27–30 November, OpinionWay 10–12 November, OpinionWay-1 25–26 November)
now carry his share inside `Autre` rather than in `Riner_SE`; the combined
total for each row is unchanged.

Dominique de Villepin gained his own `Villepin_LFH` column in the
"Octobre-décembre 2026" sub-table on 2026-11-26 (Wikipedia revision
241704906), retroactively splitting his share out of "Autre" for every row
in that sub-table, including polls fielded before his 2026-11-20 candidacy
announcement.

David Lisnard (Nouvelle Énergie) gained their own column starting with the
17–19 October 2026 Ifop poll's sub-table ("Octobre-décembre 2026"). Earlier
mentions of Lisnard inside "Autre" notes are routed into `Lisnard_NE` the
same way Villepin's are (see below), so their series is continuous back to
their first poll appearance rather than starting only once they had a column
of their own.

As of 2026-11-28 Lisnard is also a plotted series on all three first-round
charts (same color as on the runoff charts). Each smoothed trend line starts
at that candidate's own first poll, so Lisnard's starts at the 22–24 June
Ifop poll instead of being extrapolated back to March.

Starting with the 7–8 July 2026 polls (Wikipedia's "Second semestre 2026"
sub-table), the table switched the RN column from a hypothetical "candidate"
placeholder to Marine Le Pen by name and dropped the Dominique de Villepin
column — Le Pen officially declared her candidacy on 2026-07-07, her period of
ineligibility having been reduced on appeal. Both tables' columns are read
from their own headers, so the RN series continues unbroken across the
rename, and the `Villepin_LFH` column is simply blank in the rows where the
sub-table has no Villepin column.

Pollsters kept testing Villepin after he lost his column, and Wikipedia
reports him inside the "Autre" cell with a small note naming him. The parser
routes those values back into `Villepin_LFH` rather than leaving them in
`Autre`, so his series doesn't break in two on 7 July. An "Autre" value whose
note names somebody who never had a column of their own — Ruffin, in the
9–10 July Elabe scenarios — stays in `Autre`, with the name kept in `notes`.
When one "Autre" cell stacks several names with a share each (Villepin
alongside Ruffin, Lisnard, Bertrand…), the whole cell stays in `Autre`,
Villepin included, with every name and share listed in `notes`.

Each poll is published with several "scenarios" (different hypothetical candidate
line-ups, e.g. Attal vs. Philippe running, or Le Pen vs. Bardella as the RN
candidate) — one CSV row per scenario, grouped by `pollster`/`date`/`sample`. When one
institute publishes two distinct polls with the same fieldwork dates and
sample size, the parser tags them `OpinionWay-1`, `OpinionWay-2`, … numbered
oldest-listed first, so they stay two polls instead of being averaged into
one. Precedent: OpinionWay's Présitrack for Les Echos and its CNews poll,
both 13–14 October, were initially both recorded at n=1043 and tagged this
way; a 2026-10-23 Wikipedia correction fixed Présitrack's sample to n=1001,
which removed the collision and dropped the tags.
Values are vote-share percentages; blank means that candidate wasn't tested in
that scenario. The `notes` column records scenario-specific substitutions
(e.g. Hollande or Faure standing in for the PS line, Ruffin, Knafo, Darmanin,
Lecornu, etc.). A share Wikipedia reports only as an upper bound (e.g. `<1`)
is encoded as the midpoint of that bound (`0.5`), with the original reading
kept in `notes`.

Latest polls: YouGov (n=1045, 9–15 December, six scenarios) — RN (Le Pen)
31–39%, Mélenchon 13–16%, Glucksmann 12–15%, Lisnard 14–20% (five
scenarios), Philippe 5–12% (three scenarios), Villepin 2–5%, Zemmour 3–5%,
Roussel 2–3%, DupontAignan 2–4%, Arthaud 1–2%, Tondelier 2–3% (four
scenarios); Attal was tested in three scenarios (3–5%); Retailleau was
tested in one scenario (4%); judoka Teddy Riner was tested in one scenario
(1%); journalist Natacha Polony was tested as an independent in that same
scenario, folded into `Autre` (1%); second-round match-ups have Le Pen
leading all five challengers tested: Mélenchon (67–33), Attal (60–40),
Philippe (58–42), Glucksmann (56–44) and Lisnard (53–47), and Philippe
beating Mélenchon in a direct match-up (62–38); Ifop (n=1605, 14–16 December, four scenarios) — RN (Le Pen)
31.5–35.5%, Mélenchon 19–21.5%, Glucksmann 11.5–15.5%, Lisnard 17–23% (three
scenarios), Philippe 6–16.5% (three scenarios), Zemmour 2.5–5%, Roussel 2–3%,
DupontAignan 1–2.5%, Arthaud 0–0.5%, Villepin 1.5–2% (two scenarios); Attal
3% and Retailleau 2.5% were each tested in one scenario; Tondelier was not
tested (she withdrew in favour of Mélenchon on 2026-12-13); judoka Teddy
Riner gained his own `Riner_SE` column with this poll and was tested in one
scenario (1%), alongside journalist Natacha Polony, folded into `Autre`
(1%); second-round match-ups have Le Pen leading all four challengers
tested: Mélenchon (66–34), Philippe (57–43), Glucksmann (55–45) and Lisnard
(51–49); OpinionWay (n=1032, 14–15 December, one scenario, for CNews) —
RN (Le Pen) 32%, Mélenchon 19%, Lisnard 18%, Glucksmann 12%, Philippe 7%,
Retailleau 3%, Attal 2%, Villepin 2%, Zemmour 2%, Roussel 1%, DupontAignan
1%; Arthaud was tested at <1% (recorded as 0.5); Tondelier was not tested
(she withdrew in favour of Mélenchon on 2026-12-13); judoka Teddy Riner was
tested as an independent, folded into `Autre` (1%); second-round match-ups
have Le Pen leading Mélenchon (68–32) and Glucksmann (55–45), but trailing
Lisnard (49–51); Elabe (n=1420, 10–11 December, five scenarios) — RN (Le Pen)
30–38.5%, Mélenchon 17–20%, Lisnard 14.5–21% (four scenarios), Glucksmann
8–17% (one scenario a Hollande-for-Glucksmann substitution), Philippe
6.5–15.5% (four scenarios), Zemmour 3–4%, Roussel 1.5–3%, Arthaud 1–1.5%,
Attal 3% (one scenario), Retailleau 2.5% (one scenario), Villepin 2% (one
scenario), Tondelier 1.5% (one scenario); journalist Natacha Polony and
judoka Teddy Riner were tested as independents in one scenario, folded into
`Autre` (3.0%); second-round match-ups have Le Pen leading Mélenchon
(67.5–32.5), Philippe (56–44) and Glucksmann (56–44), but trailing Lisnard
(49.5–50.5); OpinionWay (n=945, 8–9 December, three scenarios) — RN (Le Pen)
34–35%, Mélenchon 17–18%, Lisnard 16–18%, Glucksmann 12%, Philippe 7–9%,
Retailleau 3% (two scenarios), Villepin 1–2%, Zemmour 3%, Roussel 1–2%,
Tondelier 1% (two scenarios), Arthaud 1%; Attal was tested in one scenario
(2%); judoka Teddy Riner was tested as an independent in every scenario,
folded into `Autre` (0.5–1%, reported as <1 in two scenarios); Ifop (n=1884,
7–9 December, five scenarios) — RN (Le Pen) 31–35%, Mélenchon 18–21%,
Lisnard 17–23% (four scenarios), Glucksmann 10–15.5%, Philippe 7–17% (four
scenarios), Roussel 2–3.5%, Zemmour 3–5%, Villepin 1.5–3% (three
scenarios), Attal 3% (two scenarios), Retailleau 2% (two scenarios),
Tondelier 1.5% (one scenario), Arthaud 0–1%; journalist Natacha Polony and
judoka Teddy Riner were tested as independents in one scenario, folded into
`Autre` (2.5%); second-round match-ups have Le Pen leading Mélenchon
(67–33), Philippe (57–43) and Glucksmann (56–44), and tied with Lisnard
(50–50); Odoxa (n=1032, 2–3 December, three scenarios) — RN (Le Pen)
30.5–37%, Mélenchon 19.5–21%, Glucksmann 11.5–14%, Lisnard 17.5–20% (two
scenarios), Philippe 9–15.5% (two scenarios), Zemmour 3.5–5%, Roussel 1%,
Tondelier 1.5–2%, Arthaud 0.5–1%; Attal, Retailleau and Villepin were not
tested; judoka Teddy Riner was tested as an independent in every scenario,
folded into `Autre` (3–3.5%); second-round match-ups have Le Pen leading
Mélenchon (64–36), Glucksmann (54–46) and Philippe (53.5–46.5), but trailing
Lisnard (47–53); Harris (n=2103, 2–3 December, six scenarios) — RN (Le Pen)
31–33%, Mélenchon 17–18%, Lisnard 16–18%, Glucksmann 9–11%, Philippe 6–8%
(four scenarios), Attal 5–6% (four scenarios), Retailleau 3–5%, Zemmour
4–5%, Villepin 2%, Roussel 1–2%, Tondelier 1% (three scenarios); judoka
Teddy Riner was tested as an independent in every scenario, folded into
`Autre` (1%); second-round match-ups have Le Pen leading Mélenchon (69–31)
and tied with Lisnard (50–50); Ipsos (n=12490, 26 November–3 December, five
scenarios) — RN (Le Pen) 29.5–34%, Mélenchon 17.5%, Glucksmann 11–14%,
Lisnard 13.5–17% (three scenarios), Philippe 7.5–12% (three scenarios),
Attal 3–7.5% (three scenarios), Retailleau 3–9% (three scenarios), Villepin
2.5–4%, Zemmour 3–3.5%, Roussel 2%, Tondelier 2.5–3%; journalist Natacha
Polony was tested as an independent alongside judoka Teddy Riner in one
scenario, folded into `Autre` (2.5%); Riner alone was tested as an
independent in the other four scenarios, folded into `Autre` (2–3%); Ifop (n=1694, 27–30 November, seven scenarios) — RN (Le Pen)
34–39%, Mélenchon 17–21%, Glucksmann 8–17%, Lisnard 15–22% (four scenarios),
Philippe 8–19% (four scenarios), Attal 3–13% (three scenarios), Retailleau
3–13% (three scenarios), Villepin 2% (three scenarios); judoka Teddy Riner,
journalist Natacha Polony and Karim Bouamrane were tested as independents in
one scenario, folded into `Autre` (2.5%); second-round match-ups have Le Pen
leading all six challengers tested: Mélenchon (68–32), Retailleau (61–39),
Attal (60–40), Glucksmann (59–41), Philippe (57–43) and Lisnard (53–47);
Cluster17 (n=1534, 24–26 November, five scenarios) — RN (Le Pen)
28.5–35%, Mélenchon 20–22%, Glucksmann 9–15%, Philippe 8–15.5% (four
scenarios), Lisnard 10–18% (four scenarios), Retailleau 5–5.5%, Attal 2.5% and
Villepin 3% (two scenarios each); Teddy Riner, Natacha Polony and François
Asselineau were tested in one scenario, folded into `Autre` (5.5%);
OpinionWay-2 (n=912, 25–26 November, one scenario, Baromètre de l'élection
vague 1 for RCF/La Vie) — RN (Le Pen) 33%, Mélenchon 16%, Glucksmann 10%,
Lisnard 11%, Philippe 7%, Retailleau 4%, Villepin 3%, Attal 5%; judoka Teddy
Riner was tested as an independent, folded into `Autre` (2%); OpinionWay-1 (n=912,
25–26 November, one scenario) — RN (Le Pen)
33%, Mélenchon 16%, Glucksmann 10%, Lisnard 12%, Philippe 8%, Attal 4%,
Retailleau 4%; judoka Teddy Riner and Karim Bouamrane were tested as
independents, folded into `Autre` (2.5%); second-round match-ups for this
poll have Le Pen leading Glucksmann, Mélenchon and Philippe, and a new
Lisnard–Le Pen hypothesis (45–55); Harris (n=2088, 18–19 November, three
scenarios) — RN (Le Pen) 30–31%, Mélenchon 18–19%, Glucksmann 11%, Lisnard
11–12%, Philippe 9–10% (two scenarios), Attal 4–7% (two scenarios), Retailleau
4–5%, Villepin 1–2%; judoka Teddy Riner was tested as an independent in every
scenario, folded into `Autre` (4–5%); YouGov (n=952, 12–17 November, five scenarios) — RN (Le Pen)
32–40%, Mélenchon 17–22%, Glucksmann 9–12%, Philippe 7–16% (four scenarios),
Lisnard 9–10% (four scenarios), Retailleau 6–8% (four scenarios), Attal 4–7%
(three scenarios); judoka Teddy Riner was tested as an independent alongside
Villepin in one scenario, folded into `Autre` (5%); Ifop (n=1690, 13–16
November, six scenarios) — RN (Le Pen) 32–36%, Mélenchon 17–19.5%, Glucksmann
8–11.5%, Philippe 10–15% (four scenarios), Lisnard 8–12% (four scenarios),
Retailleau 4–7% (four scenarios), Attal 4–9% (three scenarios); journalist
Natacha Polony, judoka Teddy Riner, François Ruffin and Dominique de Villepin
were tested as independents in one scenario, folded into `Autre` (8.5%);
Elabe (n=1500, 12–13 November, six scenarios) — RN (Le Pen)
31–33%, Mélenchon 17–18.5%, Glucksmann 10.5–14%, Philippe 9.5–15% (three
scenarios), Attal 4–10% (four scenarios), Lisnard 8–10.5% (three scenarios),
Retailleau 4–9%, Villepin 2.5–3% (two scenarios); journalist Natacha Polony
and judoka Teddy Riner were tested as independents in one scenario, folded
into `Autre` (6%); François Ruffin was tested as an independent in another
scenario, folded into `Autre` (3%); OpinionWay (n=964, 10–12 November, two
scenarios) — RN (Le Pen)
31–32%, Mélenchon 16%, Glucksmann 10–11%, Philippe 12%, Lisnard 9–10%,
Retailleau 4–5%, Attal 3–4%; judoka Teddy Riner was tested as an independent
candidate in one scenario, folded into `Autre` (4%), alongside Karim
Bouamrane in both scenarios (≤1%); OpinionWay (n=982, 9–10 November, three scenarios) — RN (Le Pen)
34%, Mélenchon 16–17%, Glucksmann 11–13%, Philippe 11–12% (two scenarios),
Lisnard 10–12%, Retailleau 4–6%, Attal 4–10% (two scenarios); Cluster17
(n=1164, 9–10 November, four scenarios) — RN (Le Pen)
27–31%, Mélenchon 19–20.5%, Glucksmann 8–11.5%, Philippe 8–13.5% (two
scenarios), Lisnard 8–10%, Retailleau 5–6%, Attal 2–11% (two scenarios);
Christine Lagarde was tested as an independent candidate, folded into
`Autre`, in two scenarios (8–14%); Harris (n=2101, 3–5 November, five scenarios) — RN (Le Pen)
34–36%, Mélenchon 18–19%, Glucksmann 11–13%, Philippe 11–12% (two
scenarios), Attal 6–10% (three scenarios), Retailleau 5–10%, Lisnard 9%
(two scenarios), Villepin 2% (two scenarios); Ifop (n=1834, 2–4 November, four scenarios) — RN (Le Pen)
37–38%, Mélenchon 17–18%, Glucksmann 13–18%, Philippe 19% (one scenario),
Retailleau 14% (one scenario), Lisnard 14% (one scenario), Attal 13% (one
scenario); Ifop (n=1501, 27–29 October, four scenarios) — RN (Le Pen)
35–37%, Mélenchon 17.5–18%, Glucksmann 10–13%, Philippe 9.5–15% (three
scenarios), Attal 5–9% (two scenarios), Retailleau 4–7% (three scenarios),
Lisnard 7–9% (three scenarios); Ipsos (n=1500, 21–22 October, four scenarios) — RN (Le Pen)
32–33.5%, Mélenchon 17%, Glucksmann 13–15.5%, Philippe 13–15% (three
scenarios), Attal 4–9.5% (two scenarios), Retailleau 5.5–11.5%, Lisnard 6.5%
(one scenario); OpinionWay (n=973, 21–22 October, one scenario) — RN (Le Pen)
36%, Mélenchon 16%, Glucksmann 13%, Philippe 12%, Retailleau 6%, Lisnard 6%,
Attal 4%; Cluster17 (n=2817, 19–22 October, three scenarios) — RN (Le Pen)
30.5–33%, Mélenchon 18.5–19.5%, Glucksmann 6.5–14% (one scenario a
Hollande-for-Glucksmann substitution), Philippe 16–17% (two scenarios), Attal
12% (one scenario), Retailleau 7–10%, Lisnard 8% (one scenario); Harris (n=2094, 19–21 October) — RN (Le Pen) 33–35%, Mélenchon
17–19%, Glucksmann 12–14%, Philippe 13–16% (three scenarios), Attal 5–11%,
Retailleau 4–9%, Lisnard 7–8% (two scenarios), Villepin 1–2% (two
scenarios); Ifop (n=1928, 17–19 October) — RN (Le Pen) 34–38%, Mélenchon
15–20%, Glucksmann 10–16%, Philippe 12–16%, Attal 4–13%, Retailleau 5–7.5%,
Lisnard 5.5–7% (two scenarios); Elabe (n=1701, 14–16 October) — RN (Le Pen)
31–33.5%, Mélenchon 15–16%, Glucksmann 15–16.5%, Philippe 13.5–16.5%, Attal 4.5–10.5%,
Retailleau 6.5–9.5%; Cluster17 (n=1263, 14–15 October) — RN (Le Pen) 31–35.5%,
Mélenchon 18–20.5%, Glucksmann 11–16%, Philippe 17–20%, Attal 17% (one
scenario), Retailleau 7–17.5%; YouGov (n=1094, 12–15 October) — RN (Le Pen)
35–37%, Mélenchon 13–16%, Glucksmann 9–14%, Philippe 8–15%, Attal 6–10%,
Retailleau 5–9%; OpinionWay (Présitrack for Les Echos/Radio Classique,
n=1001, 13–14 October) — RN (Le Pen) 35–37%, Mélenchon 14–15%, Philippe
12–15%, Attal 7–11%, Glucksmann 13–16%, Retailleau 7–9%; and OpinionWay
(CNews, same dates, n=1043, one scenario) — RN (Le Pen) 35%, Mélenchon
15%, Glucksmann 13%, Philippe 12%, Retailleau 6%, Attal 5%.

Caveat (per Wikipedia, citing Le Monde): polls taken a year-plus before a French
presidential election have historically been poor predictors — in 2022 LFI
polled ~9% a year out and scored 22%; RN polled ~29% and scored 23%.

Older first-round polls (2023–2025) are on the same Wikipedia page but weren't
included in this CSV — ask if you want those pulled too.

### `polls_2027_second_round.csv`

Second-round (runoff) hypothetical match-up polls, January 2024 – December 2026,
scraped from the same Wikipedia page's "Sondages concernant le second tour"
section (pulled 2026-12-16). Each subsection there ("Hypothèse X – Y") polls
one specific pairing — Attal, Mélenchon, Philippe, Glucksmann and Retailleau
each against the RN candidate (Bardella through early 2026, Le Pen from her
2026-07-07 candidacy onward), and, from Ifop's 24–25 August 2026 poll, a first
Hollande–Le Pen match-up. (A single early Ruffin–Le Pen poll, Cluster 17's
2024 50-50, is excluded as spurious — see `EXCLUDED_SECOND_ROUND_ROWS` in
`parse_polls.py`.) YouGov's
17–21 September 2026 poll adds the dataset's first non-RN pairing,
Mélenchon–Philippe; the trend chart (`visualize_second_round.py`), which
plots each challenger's share specifically against the RN candidate, filters
that match-up out rather than folding it into either candidate's RN trend
line, though the row itself stays in the CSV.

One CSV row per poll: `matchup` (`candidate_a-candidate_b`, e.g.
`Attal_RE-Bardella_RN`), `candidate_a`/`candidate_b` (the two contenders,
`candidate_a` is always the non-RN challenger), `pollster`, `date`, `sample`,
and `pct_a`/`pct_b` (the two runoff vote shares, which sum to 100).

Two events reshape these match-ups and are worth keeping in mind when reading
the trend: Marine Le Pen's five-year ineligibility sentence with provisional
execution (2025-03-31, on appeal at the time) and her declared candidacy
following that appeal (2026-07-07) — the RN candidate in these polls is
Bardella throughout that window and Le Pen herself before and after it.
