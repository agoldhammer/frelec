import re, csv, sys, unicodedata
from collections import defaultdict

# Canonical CSV column order, and the registry of candidates we already know
# about. This is NOT a positional map onto any one wikitable: each sub-table's
# real column list is read from its own header row (see `table_columns`),
# because Wikipedia splits a year into dated sub-tables with different columns
# whenever a candidate enters or leaves the race. CANDIDATES only decides what
# order the columns come out in, and lets an "Autre" cell that names a dropped
# candidate find the column that candidate used to have.
CANDIDATES = ['Arthaud_LO','Melenchon_LFI','Roussel_PCF','Tondelier_LE','Glucksmann_PP',
              'Attal_RE','Philippe_HOR','Lisnard_NE','Villepin_LFH','Retailleau_LR',
              'DupontAignan_DLF','RN','Zemmour_REC','Riner_SE','Autre']

# Leading columns of a first-round table that describe the poll, not a
# candidate. Compared slugified, so accents and markup don't matter.
META_HEADERS = {'Sondeur', 'Date', 'Echantillon'}

# The RN column is a party slot rather than a person: Wikipedia wrote it as a
# "Candidat RN" placeholder until Le Pen declared on 2026-07-07, and as
# [[Marine Le Pen|Le Pen]] (RN) from the following table onward. Both are the
# same series -- the CSV column and visualize_polls.py's SERIES both call it
# RN -- so the named forms collapse onto it. The second-round tables
# deliberately keep LePen_RN and Bardella_RN apart: there, which RN candidate
# was polled is the whole point of the match-up. 'Autres' folds onto 'Autre':
# Wikipedia re-wrote the catch-all header from singular to plural sometime
# after 2026-08-20 with no change of meaning, and it stays one series rather
# than fragmenting into a second catch-all column.
FIRST_ROUND_ALIASES = {'LePen_RN': 'RN', 'Bardella_RN': 'RN', 'Autres': 'Autre'}

# The catch-all column. A note inside it names who the "other" candidate was;
# a note inside a candidate's own column names a substitute for that
# candidate. Only the former is re-routed (see `route_other`).
OTHER_COLUMN = 'Autre'

# Pollster names as Wikipedia spells them -> as the CSVs spell them. Editors
# write one institute several ways; without this a spelling change splits an
# institute into two series and makes every run diff against the committed
# CSV. "OpinonWay" is a standing typo on the 25-26 novembre 2026 poll
# (hand-corrected in deb2c53); "Cluster 17" is how Wikipedia writes the
# institute from 24-26 novembre 2026, after months of "Cluster17".
POLLSTER_ALIASES = {'OpinonWay': 'OpinionWay', 'Cluster 17': 'Cluster17'}

def canonical_pollster(name):
    return POLLSTER_ALIASES.get(name, name)

def clean_meta_cell(cell):
    """A pollster/date/sample cell's plain text. The pollster cell can carry
    a trailing presentational note, e.g. "Ifop<br><small>''pour LCI, Le
    Figaro et Sud Radio''</small>" naming who commissioned the poll -- that's
    not part of the institute's name or the poll key, so drop anything from
    the first <br> onward (date/sample cells never contain one)."""
    text = clean_text(strip_attrs(cell))
    return re.split(r'<br\s*/?>', text, maxsplit=1)[0].strip()

# A poll's whole-panel sample size, for polls whose scenarios Wikipedia lists
# with a separate sub-sample each. Keyed by (pollster, date) as the
# first-round CSV spells them (no year).
#
# `(pollster, date, sample)` is what identifies one poll downstream:
# visualize_polls.py averages every row sharing it. Per-scenario sub-samples
# would turn one poll into one "poll" per scenario. The owner's rule
# (2026-12-01): record the size of the whole panel the poll was fielded on,
# in every scenario and in its second-round rows too. That is the figure the
# institute and the commission des sondages publish as the poll's sample, and
# what we recorded before Wikipedia switched to sub-samples. Malopedia's
# revisions 241812377 and 241814894 (2026-11-30) made that switch for the
# first two polls below; Harris's second-round rows changed the same way.
#
# A poll with per-scenario samples and no entry here is reported on stderr
# and parsed with its largest sub-sample as a stand-in, which keeps the poll
# together but is not its real sample: add the real figure here before
# committing it.
POOLED_SAMPLES = {
    ('YouGov', '12-17 novembre'): '952',   # sub-samples 626/630/640/590/644
    ('Elabe', '12-13 novembre'): '1500',   # sub-samples 1050/1028/1046/1046/1048/1076
    ('Harris', '18-19 novembre'): '2088',  # second round only: 1208
}

def pooled_sample(pollster, date):
    """The whole-panel sample for a poll in POOLED_SAMPLES, else None. Takes
    either CSV's date form: the second round's carries a trailing year."""
    date = re.sub(r'\s+\d{4}$', '', date or '')
    return POOLED_SAMPLES.get((pollster, date))

def clean_sample(raw):
    sample = clean_text(strip_attrs(raw)).replace('\xa0', ' ')
    return re.sub(r'(?<=\d)\s(?=\d)', '', sample)

def get_attr_int(s, name):
    m = re.search(rf'{name}\s*=\s*"?(\d+)"?', s)
    return int(m.group(1)) if m else None

def strip_attrs(s):
    """Strip a single leading wikitable cell attribute segment (rowspan=.. style=.. |)
    respecting {{ }} / [[ ]] nesting, returning the remaining cell content."""
    s = s.strip()
    depth = 0
    i = 0
    while i < len(s):
        if s[i:i+2] in ('{{', '[['):
            depth += 1
            i += 2
            continue
        if s[i:i+2] in ('}}', ']]'):
            depth -= 1
            i += 2
            continue
        if s[i] == '|' and depth == 0:
            return s[i+1:].strip()
        i += 1
    return s

def strip_refs(s):
    """Drop <ref>…</ref> footnote markers. Header cells carry them between the
    candidate's name and their party ("SaufPrécision" and friends), which
    would otherwise break the name/party pattern."""
    s = re.sub(r'<ref[^>]*/>', '', s)
    s = re.sub(r'<ref[^>]*>.*?</ref>', '', s, flags=re.DOTALL)
    return s

def clean_text(s):
    s = strip_refs(s)
    s = re.sub(r'\{\{blanc\|([^}]*)\}\}', r'\1', s)
    s = re.sub(r'\{\{noir\|([^}]*)\}\}', r'\1', s, flags=re.IGNORECASE)
    s = re.sub(r"'''(.*?)'''", r'\1', s)
    s = re.sub(r'\{\{formatnum[:|]([^}]*)\}\}', r'\1', s, flags=re.IGNORECASE)
    s = re.sub(r'\[\[[^|\]]*\|([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'\[\[([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'\[https?://\S+\s+([^\]]+)\]', r'\1', s)
    s = re.sub(r'\[https?://\S+\]', '', s)
    s = re.sub(r'\{\{note\|[^}]*\}\}', '', s)
    s = re.sub(r'\{\{1er\}\}', '1er', s, flags=re.IGNORECASE)
    return s.strip()

def parse_value_cell(raw):
    content = strip_attrs(raw)
    content = clean_text(content)
    # <small> is purely presentational and normally wraps the note *after*
    # the value/<br> split below -- but an editor can write it the other way
    # round, e.g. "1<small>'''<br>[[Polony]]'''</small>", with <br> nested
    # inside it ahead of the link. Strip it up front so the split on <br>
    # below always lands on the value boundary regardless of that ordering.
    content = re.sub(r'</?small>', '', content)
    colspan = get_attr_int(raw, 'colspan') or 1
    if '<hr' in content:
        # Rare shape: the cell stacks two named sub-values -- two different
        # substitutes for the same slot, each polled separately -- divided by
        # <hr>, rather than one value plus a note naming a single substitute.
        # Sum the values into the column's main figure, and record each
        # substitute as "Name (value)", semicolon-separated. route_other
        # leaves such a combined note where it is rather than re-routing it.
        total, parts = 0.0, []
        for seg in re.split(r'<hr\s*/?>', content):
            seg = seg.strip()
            if '<br' in seg:
                v_str, rest = re.split(r'<br\s*/?>', seg, maxsplit=1)
                name = re.sub(r'</?small>', '', rest).strip()
            else:
                v_str, name = seg, ''
            v_str = v_str.strip().replace(',', '.').replace(' ', '')
            num_str = v_str
            # Same upper-bound shape ("<1") the single-value path below
            # handles can turn up on one side of an <hr> split too; convert
            # it for the sum but keep the original reading in the label.
            m = re.fullmatch(r'<(\d+(?:\.\d+)?)', v_str)
            if m:
                num_str = str(float(m.group(1)) / 2)
            if num_str:
                total += float(num_str)
            parts.append(f"{name} ({v_str})" if name else v_str)
        return str(total), '; '.join(p for p in parts if p), colspan
    note = None
    if '<br' in content:
        parts = re.split(r'<br\s*/?>', content, maxsplit=1)
        main = parts[0].strip()
        if len(parts) > 1:
            note = re.sub(r'</?small>', '', parts[1])
            note = re.sub(r'<br\s*/?>', ' ', note).strip()
        else:
            note = None
    else:
        main = re.sub(r'</?small>', '', content).strip()
    main = main.strip()
    if main in ('—', '-', '', '–'):
        val = None
    else:
        val = main.replace(',', '.').replace(' ', '')
        # Wikipedia occasionally reports a share as an upper bound ("<1").
        # Encode it as the midpoint of [0, bound) and keep the original
        # reading in the notes column.
        m = re.fullmatch(r'<(\d+(?:\.\d+)?)', val)
        if m:
            val = str(float(m.group(1)) / 2)
            note = f"reported as {main}" if note is None else f"{note}; reported as {main}"
    return val, note, colspan

def slugify(text):
    """ASCII-only identifier fragment: strip accents, drop non-alnum."""
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^A-Za-z0-9]', '', text)

# A candidate's header cell, once refs are stripped:
#   [[Jean-Luc Mélenchon|Mélenchon]]<br><small>([[La France insoumise|LFI]])</small>
# The party is usually a wikilink, but not always: the "Octobre-décembre 2026"
# sub-table writes Villepin's as plain text, <small>(LFH)</small>, and later
# as the abbreviation template <small>({{abrd|LFH|La France humaniste}})</small>.
# Accept all three, or that column falls through to header_key's plain-text
# fallback and comes out as a garbled key instead of Villepin_LFH (seen
# 2026-12-01 and 2026-12-05).
HEADER_NAME_RE = re.compile(
    r'\[\[[^|\]]+\|([^\]]+)\]\]\s*<br\s*/?>\s*<small>\(\s*'
    r'(?:\[\[[^|\]]+\|([^\]]+)\]\]|\{\{abrd\|([^|}]+)\|[^}]*\}\}|([^\[\]()<>|]+?)\s*\))'
)

def header_name_party(m):
    """(name, party) from a HEADER_NAME_RE match, whichever party form hit."""
    return m.group(1), m.group(2) or m.group(3) or m.group(4)
# A party slot with nobody named in it yet:
#   Candidat<br>[[Rassemblement national|RN]]
HEADER_PLACEHOLDER_RE = re.compile(
    r'Candidat\s*<br\s*/?>\s*\[\[[^|\]]+\|([^\]]+)\]\]'
)

def header_key(cell):
    """Turn one header cell into its column key: Name_PARTY for a named
    candidate, PARTY alone for an un-named party slot, and the cleaned text
    itself (e.g. "Autre") for anything else."""
    cell = strip_refs(cell)
    m = HEADER_NAME_RE.search(cell)
    if m:
        name, party = header_name_party(m)
        key = f"{slugify(name)}_{slugify(party)}"
        return FIRST_ROUND_ALIASES.get(key, key)
    m = HEADER_PLACEHOLDER_RE.search(cell)
    if m:
        key = slugify(m.group(1))
        return FIRST_ROUND_ALIASES.get(key, key)
    key = slugify(clean_text(strip_attrs(cell)))
    return FIRST_ROUND_ALIASES.get(key, key)

def split_blocks(text):
    """Split a wikitable into its |- delimited row blocks, as lists of cell
    lines with the table's own {| / |} markers dropped.

    A cell's wikitext can itself wrap onto a further physical line without a
    leading '|' -- or, as a long citation template does, wrap in a way that
    *does* start with '|' even though it's a template parameter rather than a
    new cell -- whenever it's inside unclosed {{ }} / [[ ]] nesting. Track
    that nesting depth across physical lines and fold such continuations back
    onto the line that opened them, so a cell's content isn't split in two.
    """
    blocks = []
    for block in re.split(r'(?m)^\|-[^\n]*\n?', text):
        merged = []
        depth = 0
        for l in block.split('\n'):
            if merged and depth > 0:
                merged[-1] += '\n' + l
            else:
                merged.append(l)
            depth += l.count('{{') - l.count('}}') + l.count('[[') - l.count(']]')
            depth = max(depth, 0)
        lines = [l for l in merged if l.strip() and l.strip() != '|}']
        lines = [l for l in lines if not l.lstrip().startswith('{|')]
        if lines:
            blocks.append(lines)
    return blocks

def table_columns(blocks):
    """Read a first-round wikitable's candidate columns off its own header.

    The header is two stacked rows -- portraits above, names and parties below
    -- plus cells like "Autre" that rowspan across both, so the columns can't
    be read off either row alone. Reconstruct the little header grid honouring
    rowspan/colspan and take, for each column, the deepest header cell that
    covers it: that is the name row where there is one, and the spanning cell
    otherwise. Returns (candidate_keys, number_of_leading poll-metadata columns).
    """
    rows = []
    for lines in blocks:
        if not any(l.lstrip().startswith('!') for l in lines):
            break  # first non-header block ends the header
        rows.append([l.lstrip()[1:] for l in lines if l.lstrip().startswith('!')])
    if not rows:
        return None, 0

    grid = {}
    width = 0
    for r, cells in enumerate(rows):
        c = 0
        for cell in cells:
            while (r, c) in grid:
                c += 1
            for dr in range(get_attr_int(cell, 'rowspan') or 1):
                for dc in range(get_attr_int(cell, 'colspan') or 1):
                    grid[(r + dr, c + dc)] = cell
            c += get_attr_int(cell, 'colspan') or 1
            width = max(width, c)

    keys = []
    for c in range(width):
        cell = next((grid[(r, c)] for r in reversed(range(len(rows))) if (r, c) in grid), None)
        key = header_key(cell) if cell is not None else ''
        # One header cell can colspan several data columns (a party bloc
        # polled under two line-ups, say). They are separate columns, so give
        # the repeats distinct keys rather than letting the last one silently
        # overwrite the rest of the row.
        if key in keys:
            key = f"{key}_{sum(k.split('_')[0] == key.split('_')[0] for k in keys) + 1}"
        keys.append(key)

    n_meta = 0
    while n_meta < len(keys) and keys[n_meta] in META_HEADERS:
        n_meta += 1
    return keys[n_meta:], n_meta

def is_event_row(lines, n_candidates):
    """A full-width annotation row (a candidate declaring, say) rather than a
    poll. Wikipedia is loose with the colspan on these -- they have been seen
    both matching the table width and overshooting it -- so anything spanning
    at least the candidate columns counts, which no data cell ever does."""
    if len(lines) != 1:
        return False
    if 'bgcolor' in lines[0]:
        return True
    colspan = get_attr_int(lines[0], 'colspan')
    return colspan is not None and colspan >= n_candidates

def route_other(note, columns, known):
    """Decide where an "Autre" value really belongs.

    When a candidate loses their own column but pollsters keep testing them,
    Wikipedia folds them into "Autre" and names them in a <br><small> note.
    That value belongs in the column that candidate had while they had one,
    not in the catch-all -- otherwise the series breaks in two at the date the
    column was dropped. Returns (target_column, remaining_note), and leaves
    the value in "Autre" when the note names somebody with no column of their
    own (Ruffin, Hollande) or is not a name at all ("reported as <1").

    A stacked cell (several "Name (value)" segments, see parse_value_cell)
    is never re-routed: its value is the sum over every name in it, so
    moving it would carry the others' shares into one candidate's column.
    Villepin stays in "Autre" there alongside Ruffin, Lisnard and the rest
    (owner's decision, 2026-10-12).
    """
    segments = [s.strip() for s in note.split(';') if s.strip()]
    if len(segments) > 1:
        return OTHER_COLUMN, note
    for i, segment in enumerate(segments):
        # "Hollande (PS)" -> "Hollande"
        surname = slugify(re.sub(r'\(.*?\)', '', segment))
        target = known.get(surname)
        if target and target != OTHER_COLUMN and target not in columns:
            rest = '; '.join(segments[:i] + segments[i + 1:])
            return target, (rest or None)
    return OTHER_COLUMN, note

def known_candidate_columns(*column_lists):
    """Surname -> column key, over every candidate column we know of. Used to
    give an "Autre" note somewhere to go."""
    known = {}
    for columns in column_lists:
        for key in columns:
            if key == OTHER_COLUMN:
                continue
            known.setdefault(key.split('_')[0], key)
    return known

def parse_rows(text):
    """Parse every first-round wikitable in `text`. Returns (rows, columns),
    where `columns` is the CSV column order: CANDIDATES first, then any
    candidate the tables introduced that CANDIDATES has never seen."""
    tables = re.findall(r'(?m)^\{\|.*?^\|\}', text, re.DOTALL) or [text]
    parsed = [(blocks, *table_columns(blocks))
              for blocks in (split_blocks(t) for t in tables)]

    seen = [c for _, columns, _ in parsed if columns for c in columns]
    known = known_candidate_columns(CANDIDATES, seen)
    out_columns = CANDIDATES + [c for c in dict.fromkeys(seen) if c not in CANDIDATES]
    report_column_changes(parsed, seen)

    polls = []
    for blocks, columns, n_meta in parsed:
        if not columns:
            # No header of our shape: fall back to the canonical column list,
            # which is what the parser did for every table before it learned
            # to read headers.
            columns, n_meta = CANDIDATES, 3
        polls.extend(tag_colliding_polls(parse_table(blocks, columns, n_meta, known)))
    return polls, out_columns

def tag_colliding_polls(polls):
    """Give two distinct polls that share pollster, date and sample their own
    pollster names, `OpinionWay-1` and `OpinionWay-2`, numbered from the
    bottom of the table up (oldest listed first, since tables run newest at
    the top). `(pollster, date, sample)` is what identifies one poll
    downstream -- the visualizer averages every row sharing it -- so without a
    tag two unrelated polls fielded on the same days would be averaged into
    one. Works per table: the dates carry no year, and a sub-table is one
    period. Rows of a poll with no twin keep the bare pollster name."""
    groups = defaultdict(list)
    for row in polls:
        key = (row['pollster'], row['date'], row['sample'])
        if row['_poll'] not in groups[key]:
            groups[key].append(row['_poll'])
    for row in polls:
        ids = groups[(row['pollster'], row['date'], row['sample'])]
        if len(ids) > 1:
            row['pollster'] = f"{row['pollster']}-{len(ids) - ids.index(row['_poll'])}"
    for row in polls:
        del row['_poll']
    return polls

def report_column_changes(parsed, seen):
    """Say on stderr when a table's column set is not the canonical one. A
    candidate entering or leaving is exactly the event that used to make a
    re-parse silently disagree with the committed CSV, so it should be
    audible even though the parse itself now handles it."""
    for i, (_, columns, _) in enumerate(parsed, start=1):
        if columns is None:
            print(f"table {i}: no header row recognised, "
                  f"falling back to the canonical CANDIDATES order", file=sys.stderr)
            continue
        added = [c for c in columns if c not in CANDIDATES]
        dropped = [c for c in CANDIDATES if c not in columns]
        if added:
            print(f"table {i}: new candidate column(s) {', '.join(added)} "
                  f"-- add them to CANDIDATES to fix their place in the CSV",
                  file=sys.stderr)
        if dropped:
            print(f"table {i}: no column for {', '.join(dropped)}", file=sys.stderr)

def parse_table(blocks, columns, n_meta, known):
    polls = []
    pollster = date = sample = None
    per_scenario = False
    remaining = 0
    scenario_idx = 0
    poll_idx = 0

    for lines in blocks:
        if any(l.lstrip().startswith('!') for l in lines):
            continue  # header row
        if is_event_row(lines, len(columns)):
            continue  # full-width event annotation row
        cells = [l[1:] if l.startswith('|') else l for l in lines]

        if remaining == 0:
            # legend/style row: every cell strips to empty content
            if all(strip_attrs(c) == '' for c in cells):
                continue
            meta = [clean_meta_cell(c) for c in cells[:n_meta]]
            pollster, date, _ = (meta + [None] * 3)[:3]
            pollster = canonical_pollster(pollster)
            sample = clean_sample(cells[2]) if n_meta >= 3 else ''
            r = get_attr_int(cells[0], 'rowspan') or 1
            remaining = r
            scenario_idx = 0
            poll_idx += 1
            value_cells = cells[n_meta:]
            # Normally the sample cell rowspans the whole poll like the
            # pollster and date. When it doesn't, every further scenario row
            # opens with its own sample cell: the poll lists one sub-sample
            # per scenario (see POOLED_SAMPLES).
            per_scenario = (n_meta >= 3 and r > 1
                            and (get_attr_int(cells[2], 'rowspan') or 1) < r)
            if per_scenario:
                sub_samples = [sample]
                poll_start = len(polls)
        else:
            value_cells = cells
            if per_scenario:
                sub_samples.append(clean_sample(value_cells[0]))
                value_cells = value_cells[1:]

        scenario_idx += 1
        remaining -= 1

        row = {'pollster': pollster, 'date': date, 'sample': sample, 'scenario': scenario_idx,
               '_poll': poll_idx}
        notes = []
        ci = 0
        for raw_cell in value_cells:
            if ci >= len(columns):
                break
            val, note, colspan = parse_value_cell(raw_cell)
            column = columns[ci]
            if column == OTHER_COLUMN and val is not None and note:
                column, note = route_other(note, columns, known)
            row[column] = val
            if note:
                notes.append(f"{column}={float(val) if val is not None else ''} ({note})")
            for skip in range(1, colspan):
                if ci + skip < len(columns):
                    row[columns[ci + skip]] = None
            ci += colspan
        row['notes'] = '; '.join(notes)
        polls.append(row)
        if per_scenario and remaining == 0:
            settle_sample(polls[poll_start:], sub_samples)
    return polls

def settle_sample(rows, sub_samples):
    """Give every scenario of a poll listed with per-scenario sub-samples the
    poll's one whole-panel sample (owner's rule 2026-12-01, POOLED_SAMPLES)."""
    pollster, date = rows[0]['pollster'], rows[0]['date']
    sample = pooled_sample(pollster, date)
    if sample is None:
        sample = str(max(int(x) for x in sub_samples if x.isdigit()))
        print(f"per-scenario samples for {pollster} {date} "
              f"({', '.join(sub_samples)}) with no POOLED_SAMPLES entry: "
              f"using {sample} as a stand-in -- add the poll's real sample",
              file=sys.stderr)
    for row in rows:
        row['sample'] = sample

# --- second-round (runoff) matchup tables -----------------------------
#
# Each "== Sondages concernant le second tour ==" subsection is one
# "=== Hypothèse X – Y ===" heading followed by its own small wikitable:
# Sondeur | Dates | Échantillon | X% | Y%. Unlike the first-round table
# there's no rowspan grouping (one wiki row = one poll) and the two columns
# are the match-up itself, so this reuses strip_attrs/clean_text/
# parse_value_cell but neither parse_table's rowspan bookkeeping nor its
# header-derived column list.
#
# The heading depth is not stable: in July 2026 Wikipedia regrouped the
# Hypothèse subsections under "=== Impliquant Marine Le Pen ===" /
# "=== Impliquant Jordan Bardella ===" parents and demoted them from ===
# to ====. Accept either depth, and anchor the heading to its own line --
# with re.DOTALL an unanchored "(.+?) ===" happily runs past the end of
# the line looking for the next ===-terminated heading, which silently
# swallowed whole subsections (45 rows -> 4) rather than failing loudly.
HYPOTHESIS_RE = re.compile(
    r'(?m)^={3,4} Hypothèse ([^\n]+?) ={3,4}$\n(.*?\n\|\})', re.DOTALL
)

# Runoff rows the owner has ruled spurious. Keyed by (matchup, pollster, date)
# exactly as they appear in the CSV. The exclusion has to live here rather than
# as a hand-edit of the CSV: every update replaces that file with a fresh parse
# of the whole page, so a deleted row would come straight back the next morning.
EXCLUDED_SECOND_ROUND_ROWS = {
    # Cluster 17's 50-50 Ruffin - Le Pen of April 2024, commissioned by Ruffin's
    # own Picardie Debout and the only row in its Hypothèse table: two years
    # older than every other runoff poll in the dataset, and a party-commissioned
    # test of its own candidate. Dropped at the owner's request 2026-08-31.
    # This keys on the one row, not on the match-up, so a later genuine
    # Ruffin - Le Pen poll would still flow in and get its palette slot.
    # Wikitext date spacing changed from "2 - 5 avril 2024" to "2-5 avril 2024"
    # between 2026-10-05 and 2026-10-15 (part of a wider hyphen-spacing cleanup
    # across the second-round tables); key updated 2026-10-15 to match.
    # Pollster spelled "Cluster17" since POLLSTER_ALIASES (2026-12-01).
    ("Ruffin_D-LePen_RN", "Cluster17", "2-5 avril 2024"),
}

def is_second_round_event_row(lines):
    return len(lines) == 1 and 'colspan' in lines[0]

def parse_second_round_rows(text):
    m = re.search(r'== Sondages concernant le second tour ==(.*?)\n== ', text, re.DOTALL)
    section = m.group(1) if m else text

    rows = []
    for heading, table in HYPOTHESIS_RE.findall(section):
        header = '\n'.join(l for l in table.split('\n') if l.lstrip().startswith('!'))
        names = [header_name_party(m) for m in HEADER_NAME_RE.finditer(strip_refs(header))]
        if len(names) != 2:
            continue
        (name_a, party_a), (name_b, party_b) = names
        cand_a = f"{slugify(name_a)}_{slugify(party_a)}"
        cand_b = f"{slugify(name_b)}_{slugify(party_b)}"

        for lines in split_blocks(table):
            if any(l.lstrip().startswith('!') for l in lines):
                continue  # header row
            if is_second_round_event_row(lines):
                continue  # full-width event annotation row
            cells = [l[1:] if l.startswith('|') else l for l in lines]
            if len(cells) < 5:
                continue
            if all(strip_attrs(c) == '' for c in cells):
                continue  # legend/style row

            pollster = canonical_pollster(clean_meta_cell(cells[0]))
            date = clean_meta_cell(cells[1])
            sample = pooled_sample(pollster, date) or clean_sample(cells[2])
            pct_a, _, _ = parse_value_cell(cells[3])
            pct_b, _, _ = parse_value_cell(cells[4])

            matchup = f"{cand_a}-{cand_b}"
            if (matchup, pollster, date) in EXCLUDED_SECOND_ROUND_ROWS:
                continue

            rows.append({
                'matchup': matchup,
                'candidate_a': cand_a, 'candidate_b': cand_b,
                'pollster': pollster, 'date': date, 'sample': sample,
                'pct_a': pct_a, 'pct_b': pct_b,
            })
    return rows

if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf-8') as f:
        text = f.read()

    if '--second-round' in sys.argv:
        rows = parse_second_round_rows(text)
        with open(sys.argv[2], 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=[
                'matchup', 'candidate_a', 'candidate_b',
                'pollster', 'date', 'sample', 'pct_a', 'pct_b'])
            w.writeheader()
            for r in rows:
                w.writerow(r)
        print(f"Parsed {len(rows)} second-round matchup rows")
    else:
        polls, columns = parse_rows(text)
        with open(sys.argv[2], 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['pollster', 'date', 'sample', 'scenario'] + columns + ['notes'])
            w.writeheader()
            for p in polls:
                w.writerow(p)
        print(f"Parsed {len(polls)} scenario-rows")
