"""./run.sh   (or: python -m streamlit run app.py)"""
import os

import duckdb
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network

from useful_functions import colors, graph_style, tables, timeline

MAX_NODES = 500     # the graph stops growing beyond this, so the browser never gets overloaded
MAX_HOPS = 2        # routes from the pair to the PSP, when the time window is a single month
EXPLORE_MAX = 20000 # safety limit on the accounts explored to find the routes

APP_NAME = "Network"   # name of the website, at the top of the sidebar
TITLE = "Network analysis for {psp}"   # title of the green box; {psp} = the PSP chosen in the sidebar
INTRO = ("Explore the transaction network around a payment service provider (PSP). "
         "Choose the PSP and the transactions to look at below, then a pair (search it directly, or through one of its accounts): "
         "the graph shows the pair's transactions and the shortest routes that link it to the PSP.")

st.set_page_config(page_title=APP_NAME, layout="wide", initial_sidebar_state="expanded")

# look of the sidebar (website name, PSP, transactions) and of the green "Filters" box (account, pair): colours come from
# useful_functions/colors.py. Both get the same white labels and buttons on green.
SB, FB = '[data-testid="stSidebar"]', ".st-key-filters"


def green_panel(P, bg, text, label_size):
    return f"""
{P} h3, {P} label, {P} label p, {P} [data-testid="stWidgetLabel"] p, {P} [data-testid="stMarkdownContainer"] p,
{P} [data-testid="stSliderThumbValue"], {P} [data-testid="stSliderTickBar"] div {{ color: {text}; }}
{P} [data-testid="stWidgetLabel"] p, {P} .label p {{ font-size: {label_size}; font-weight: 600; }}
{P} [data-testid="stCaptionContainer"], {P} [data-testid="stCaptionContainer"] p {{ color: {text}; opacity: .8; }}
{P} [data-testid="stBaseButton-segmented_control"] {{ background: transparent; color: {text}; border-color: {text}; }}
{P} [data-testid="stBaseButton-segmented_controlActive"] {{ background: {text}; color: {bg}; border-color: {text}; font-weight: 600; }}
{P} [data-testid^="stBaseButton-segmented_control"] p {{ color: inherit; }}
{P} [data-testid="stBaseButton-secondary"] p {{ color: {bg}; }}"""


st.markdown(f"""<style>
{SB}, {SB} [data-testid="stSidebarContent"] {{ background-color: {colors.SIDEBAR_BG}; }}
{SB} h1 {{ color: {colors.SIDEBAR_TEXT}; font-size: {colors.SIDEBAR_TITLE_SIZE}; }}
{SB} [data-testid="stSidebarCollapseButton"] * {{ color: {colors.SIDEBAR_TEXT}; fill: {colors.SIDEBAR_TEXT}; }}
{green_panel(SB, colors.SIDEBAR_BG, colors.SIDEBAR_TEXT, colors.SIDEBAR_LABEL_SIZE)}
{FB} {{ background-color: {colors.FILTERS_BG}; border-radius: 12px; }}
{FB} h3 {{ font-size: {colors.FILTERS_TITLE_SIZE}; padding: 0; }}
{green_panel(FB, colors.FILTERS_BG, colors.FILTERS_TEXT, colors.FILTERS_LABEL_SIZE)}
</style>""", unsafe_allow_html=True)
st.sidebar.title(APP_NAME)   # website name, the sentence explaining the page, then the PSP and transactions filters
st.sidebar.markdown(f'<p style="font-size:{colors.INTRO_SIZE};line-height:1.45;opacity:.9;margin-bottom:18px">{INTRO}</p>',
                    unsafe_allow_html=True)



DB = "network.duckdb"


@st.cache_resource
def _db():
    return {"version": None, "con": None}


def con(version):
    """One open connection. When build_db.py replaces the file (new `version` = file date), close the old one
    first: DuckDB would otherwise hand back the database that is already open."""
    db = _db()
    if db["version"] != version:
        if db["con"] is not None:
            db["con"].close()
        db.update(version=version, con=duckdb.connect(DB, read_only=True))
    return db["con"]


@st.cache_data(show_spinner=False, max_entries=5000)
def _sql(version, query, params):
    return con(version).execute(query, list(params)).fetchall()


def sql(query, params=()):
    return _sql(os.path.getmtime(DB), query, tuple(params))



missing = {"pair_list", "accounts", "edges", "psp_accounts", "pair_accounts"} - {r[0] for r in sql("SELECT table_name FROM information_schema.tables")}
if missing:
    st.error(f"The database is out of date (missing: {', '.join(sorted(missing))}). Run  python build_db.py  then reload this page.")
    st.stop()


def pick_table(key_column, columns, table, where, params, key):
    """Clickable table: the `columns` of tables.py (title -> SQL expression). Returns the key of the clicked row (or None)
    and the number of rows."""
    rows = sql(f"SELECT {key_column}, {', '.join(columns.values())} FROM {table} WHERE {where} ORDER BY 2, 1", params)
    if not rows:
        return None, 0
    data = {title: [r[i + 1] for r in rows] for i, title in enumerate(columns)}
    out = st.dataframe(data, on_select="rerun", selection_mode="single-row", hide_index=True, key=key,
                       height=tables.height(len(rows)))
    return (rows[out.selection.rows[0]][0] if out.selection.rows else None), len(rows)


with st.sidebar:
    # 1. PSP
    psp = st.selectbox("PSP", [r[0] for r in sql("SELECT DISTINCT psp FROM accounts ORDER BY 1")],
                       index=None, placeholder="Choose a PSP")   # starts empty: nothing is shown before a choice

    # 2. time: Sample = last month's sample only; All transactions = a time window (two handles) over the months
    all_months = [r[0] for r in sql("SELECT DISTINCT month FROM edges ORDER BY 1")]
    last = all_months[-1]
    sample_only = timeline.sample_buttons()
    if sample_only:
        timeline.sample_note(last)
        start, end = last, last
    else:
        start, end = timeline.window_slider(all_months)
view = f"{last:%b %Y}, sample" if sample_only else \
       (f"{start:%b} to {end:%b %Y}" if start < end else f"{end:%b %Y}") + ", all transactions"
max_hops = MAX_HOPS if start == end else None    # one month: routes of at most MAX_HOPS; wider window: no limit
if psp is None:
    st.info("Choose a PSP in the sidebar to start.")
    st.stop()

box = st.container(border=True, key="filters")   # account and pair, in a green box above the graph; messages appear below it
with box:
    st.subheader(TITLE.format(psp=psp))
    col_account = st.container()   # top: accounts of the PSP
    st.markdown('<hr style="margin:6px 0 2px;border:none;border-top:1px solid rgba(255,255,255,.35)">', unsafe_allow_html=True)
    col_pair = st.container()      # below: pairs (searched directly, or of the chosen account)

# 3. TOP - accounts of the PSP (sender or receiver of one of its transactions), as a table: click a row to choose one.
#    The search box narrows it down by account number, party key or name (also: the magnifier at the top right of the table).
with col_account:
    text = st.text_input("Search account", placeholder="Account number, party key or name (or part of it), then Enter").strip()
    account = None
    if text:   # the table opens only once something is typed
        search = " OR ".join(f"CAST({c} AS VARCHAR) ILIKE ?" for c in tables.ACCOUNT_SEARCH)
        st.markdown(f"**Accounts of {psp} matching \"{text}\"** - click a row to see its pairs below")
        account, n_accounts = pick_table("account", tables.ACCOUNT_COLUMNS, "accounts", f"psp = ? AND ({search})",
                                         (psp, *[f"%{text}%"] * len(tables.ACCOUNT_SEARCH)), key=f"accounts|{psp}|{text}")
        if not n_accounts:
            st.caption(f"No account of {psp} matches \"{text}\".")

# 4. BELOW - pairs of the PSP, independent from the accounts: either searched by ID pair (all the PSP's pairs, whatever the account),
#    or, when the search is empty, the pairs of the account clicked above. Click a row to draw the graph.
with col_pair:
    pair_text = st.text_input("Search ID pair", placeholder="ID pair (or part of it), then Enter").strip()
    pair_search = " OR ".join(f"CAST({c} AS VARCHAR) ILIKE ?" for c in tables.PAIR_SEARCH)
    if pair_text:
        st.markdown(f"**Pairs of {psp} matching \"{pair_text}\"** - click a row to draw the graph")
        pair, n_pairs = pick_table("id_pair", tables.PAIR_COLUMNS, "pair_list", f"psp = ? AND ({pair_search})",
                                   (psp, *[f"%{pair_text}%"] * len(tables.PAIR_SEARCH)), key=f"pairs|{psp}|search|{pair_text}")
        if not n_pairs:
            st.caption(f"No pair of {psp} matches \"{pair_text}\".")
    elif account is not None:
        st.markdown("**Pairs of the account chosen above** - click a row to draw the graph")
        pair, n_pairs = pick_table("id_pair", tables.PAIR_COLUMNS, "pair_list",
                                   "psp = ? AND id_pair IN (SELECT id_pair FROM pair_accounts WHERE psp = ? AND account = ?)",
                                   (psp, psp, account), key=f"pairs|{psp}|account|{account}")   # no row chosen for a new account
        if not n_pairs:
            st.caption("This account does not appear in any pair of this PSP.")
    else:
        pair = None
        st.caption("Type an ID pair above (or search and click an account above) to open the table of pairs.")
if pair is None:
    st.info("Search an ID pair or choose an account, then click a pair to draw the graph.")
    st.stop()

# sample only filters the last month (earlier months were not sampled); `has_sample` = the connection has sample transactions (drawn green)
EDGE_SQL = ("SELECT src_account, ANY_VALUE(src_name), dst_account, ANY_VALUE(dst_name), SUM(n_tx), SUM(amount), "
            "BOOL_OR(month = ? AND sample) "
            "FROM edges WHERE month BETWEEN ? AND ? AND (sample OR NOT ? OR month < ?) AND {where} GROUP BY src_account, dst_account")
STEP = (last, start, end, sample_only, last)

# 5. graph: the pair, and the shortest routes from the pair to the other accounts of the PSP
seeds = dict(sql("SELECT p.account, ANY_VALUE(a.name) FROM pair_accounts p LEFT JOIN accounts a ON a.account = p.account AND a.psp = p.psp "
                 "WHERE p.psp = ? AND p.id_pair = ? GROUP BY 1", (psp, pair)))
psp_accounts = {r[0] for r in sql("SELECT account FROM psp_accounts WHERE psp = ? AND name_match", (psp,))}   # the chosen PSP (red dots)
dist, parents, names = {a: 0 for a in seeds}, {}, dict(seeds)
frontier, depth = set(seeds), 0
while frontier and (max_hops is None or depth < max_hops) and len(dist) < EXPLORE_MAX:
    marks = ",".join("?" * len(frontier))
    rows = sql(EDGE_SQL.format(where=f"(src_account IN ({marks}) OR dst_account IN ({marks}))"),
               (*STEP, *sorted(frontier), *sorted(frontier)))
    depth, nxt = depth + 1, set()
    for s, sn, d, dn, *_ in rows:
        names.setdefault(s, sn); names.setdefault(d, dn)
        for x, y in ((s, d), (d, s)):              # walk the connection in both directions
            if x in frontier:
                if y not in dist:
                    dist[y], parents[y] = depth, {x}
                    nxt.add(y)
                elif dist[y] == depth:
                    parents[y].add(x)
    frontier = nxt
targets = sorted((a for a in dist if a in psp_accounts and a not in seeds), key=lambda a: (dist[a], a))
nodes, capped = set(seeds), False
for t in targets:                                  # nearest PSP accounts first, each with every shortest route to it
    route, todo = set(), [t]
    while todo:
        x = todo.pop()
        if x not in route and x not in nodes:
            route.add(x)
            todo.extend(parents.get(x, ()))
    if len(nodes) + len(route) > MAX_NODES:
        capped = True
        break
    nodes |= route
marks = ",".join("?" * len(nodes))
edges = {(s, d): (sn, dn, n, amt, has_sample) for s, sn, d, dn, n, amt, has_sample in sql(
    EDGE_SQL.format(where=f"src_account IN ({marks}) AND dst_account IN ({marks})"), (*STEP, *sorted(nodes), *sorted(nodes)))}
hops_text = f"up to {max_hops} hops" if max_hops else "no hop limit"
if not edges:
    hints = ["choose \"All transactions\""] if sample_only else (["widen the time window"] if (start, end) != (all_months[0], last) else [])
    st.info(f"This pair has no transaction in: {view}." + (f" To see more, {' or '.join(hints)}." if hints else ""))
    st.stop()
in_pair = sorted(names.get(a, a) for a in seeds if a in psp_accounts)          # the chosen PSP may itself be one side of the pair
if not targets:
    st.info(f"The pair includes {psp} itself ({', '.join(in_pair)}); no other {psp} account is connected to it ({hops_text}, {view})."
            if in_pair else f"No {psp} account is connected to this pair ({hops_text}, {view}). Only the pair is shown.")
if capped:
    st.warning(f"More than {MAX_NODES} accounts on the routes to {psp}: the nearest ones are shown.")

# what the colour rules need to know about each account
marks = ",".join("?" * len(nodes))
psps, flagged = {}, set()
for acc, p, name_match in sql(f"SELECT account, psp, name_match FROM psp_accounts WHERE account IN ({marks})", tuple(sorted(nodes))):
    flagged.add(acc)                                   # flagged as a PSP in at least one transaction
    if name_match:
        psps.setdefault(acc, set()).add(p)             # ... and its name matches the PSP in the column
samples = {r[0] for r in sql(f"SELECT account FROM samples WHERE account IN ({marks})", tuple(sorted(nodes)))}
parties = dict(sql(f"SELECT account, party FROM parties WHERE account IN ({marks})", tuple(sorted(nodes))))
info = {a: {"psp": psps.get(a, set()), "flagged": a in flagged, "sample": a in samples, "is_chosen": a in seeds} for a in nodes}
ctx = {"psp": psp}
colour = {a: colors.node_color(info[a], ctx) for a in nodes}

n_sample = sum(v[4] for v in edges.values())   # connections with sample transactions (drawn green)

# legend: a "Colour code" box with one row for the accounts (nodes) and one for the connections (edges)
count = {c: list(colour.values()).count(c) for c, _ in colors.LEGEND}
n_other = len(edges) - n_sample
item = '<span style="white-space:nowrap;margin-right:22px">{}{}</span>'
mark = '<span style="display:inline-block;{};margin-right:7px;vertical-align:middle"></span>'
dot = lambda style: mark.format("width:13px;height:13px;border-radius:50%;" + style)
line = lambda c: mark.format(f"width:22px;height:4px;border-radius:2px;background:{c}")
accounts = [item.format(dot(f"background:{c}"), f"{text} ({count[c]:,})") for c, text in colors.LEGEND]
accounts.append(item.format(dot("border:3px solid #000;width:9px;height:9px"), "selected pair"))
links = ([item.format(line(colors.SAMPLE_EDGE), f"sample transactions ({n_sample:,})")] if n_sample else []) + \
        ([item.format(line(graph_style.OPTIONS["edges"]["color"]["color"]), f"other transactions ({n_other:,})")] if n_other else [])
row = '<div style="margin-top:6px"><span style="display:inline-block;width:105px;font-weight:600">{}</span>{}</div>'
st.markdown(f"""<div style="border:1px solid {colors.LEGEND_BORDER};border-radius:10px;padding:12px 18px 14px;margin-bottom:10px">
<div style="font-weight:700;font-size:17px;color:{colors.LEGEND_TITLE}">Colour code</div>
{row.format("Accounts", "".join(accounts))}{row.format("Connections", "".join(links))}</div>""", unsafe_allow_html=True)
st.caption(f"{view}, routes to {psp} {hops_text}: {len(nodes):,} accounts ({sum(a in psp_accounts for a in nodes)} of {psp}{'' if not capped else ', nearest'}), "
           f"{len(edges):,} connections" + (f" ({n_sample:,} with sample transactions)" if n_sample else ""))

degree = {}
for s_, d_ in edges:
    degree[s_] = degree.get(s_, 0) + 1
    degree[d_] = degree.get(d_, 0) + 1
shown = graph_style.labelled(degree, account) | set(seeds)

net = Network(height=f"{graph_style.HEIGHT}px", width="100%", directed=True, cdn_resources="in_line", bgcolor="#ffffff")
net.set_options(graph_style.options_json())
for acc in nodes:
    name = names.get(acc, acc)
    net.add_node(acc, label=str(name) if acc in shown else " ", title=f"{name}\n{acc}\nparty key: {parties.get(acc, '-')}\nPSP: {', '.join(sorted(psps.get(acc, []))) or 'none'}"
                 f"\nsample: {'yes' if info[acc]['sample'] else 'no'}\nconnections: {degree.get(acc, 0)}"
                 + ("\nin the selected pair" if acc in seeds else f"\nhops from the pair: {dist[acc]}"),
                 color={"background": colour[acc], "border": "#000000" if acc in seeds else "#ffffff",
                        "highlight": {"background": colour[acc], "border": "#000000"},
                        "hover": {"background": colour[acc], "border": "#000000"}},
                 borderWidth=graph_style.PAIR_BORDER if acc in seeds else 1.5, value=degree.get(acc, 1),
                 **({"font": graph_style.PAIR_FONT} if acc in seeds else {}))
for (s, d), (sn, dn, n, amt, has_sample) in edges.items():
    net.add_edge(s, d, title=f"{n:,} transactions, {amt:,.0f}", value=graph_style.edge_value(amt),
                 color={"color": colors.SAMPLE_EDGE, "opacity": graph_style.EDGE_OPACITY} if has_sample else None, width=None)
TOOLTIP_CSS = ("<style>div.vis-tooltip{white-space:pre-line;font-family:Helvetica,Arial,sans-serif;font-size:13px;line-height:1.45;"
               "background:#fff;border:1px solid #ddd;border-radius:6px;padding:8px 10px;box-shadow:0 4px 14px rgba(0,0,0,.15)}</style>")
components.html(graph_style.add_freeze(net.generate_html().replace("</head>", TOOLTIP_CSS + "</head>", 1)), height=graph_style.HEIGHT + 20)
