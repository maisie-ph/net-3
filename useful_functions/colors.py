"""All colour rules of the graph. Edit the colours or the rules here; app.py only calls `node_color` and shows `LEGEND`.

Rules, checked from top to bottom (the first that matches wins):
    1. the account is the PSP chosen in the filter                                        -> red
       = in at least one transaction its side is flagged (orig_psp / dst_psp = 1) AND its name matches
         the psp column, and that psp is the one chosen (case, spaces and punctuation ignored)
       (e.g. Donald -> AMAZON EU with psp = Amazon and dst_psp = 1: AMAZON EU is red, Donald is not)
    2. any other account flagged as a PSP (another PSP, or a name that does not match)    -> yellow
    3. any other account, flagged as sample                                               -> dark blue
    4. any other account, not a sample                                                    -> light blue

Each account is described by `n`, a dict:
    n["psp"]        set of PSPs the account is: flagged side whose name matches the psp column (empty if none)
    n["flagged"]    True if the account is flagged as a PSP in at least one transaction (name matching or not)
    n["sample"]     True if the account is in at least one sample transaction (as sender or receiver)
    n["is_chosen"]  True for the searched account
and `ctx` = {"psp": the PSP chosen in the filter}.
"""

# --- page
SIDEBAR_BG = "#14532d"     # sidebar background (dark green)
SIDEBAR_TEXT = "#ffffff"   # sidebar text (white)
SIDEBAR_TITLE_SIZE = "40px"   # the website name in the sidebar
INTRO_SIZE = "14px"           # the sentence explaining the page, in the sidebar below the website name
SIDEBAR_LABEL_SIZE = "18px"   # titles above the sidebar filters (PSP, Transactions, time window)
FILTERS_BG = SIDEBAR_BG       # the account and pair box on the main page (same green as the sidebar)
FILTERS_TEXT = SIDEBAR_TEXT   # its titles and labels (white)
FILTERS_TITLE_SIZE = "30px"   # title at the top of the box ("Network analysis for ...")
FILTERS_LABEL_SIZE = "18px"   # titles above each filter (Search account, Account, Pair)
LEGEND_BORDER = "#d0d7d2"   # border of the "Colour code" box above the graph
LEGEND_TITLE = SIDEBAR_BG    # its title (same green as the sidebar)

# --- nodes
RED = "#e03b3b"
YELLOW = "#f5c518"
DARK_BLUE = "#1d4e89"
LIGHT_BLUE = "#9cc9ec"

# --- edges
SAMPLE_EDGE = "#2ca02c"   # connections with sample transactions (green); the others stay grey

LEGEND = [   # (colour, text) shown above the graph, in this order
    (RED, "selected PSP"),
    (YELLOW, "other PSP"),
    (DARK_BLUE, "other account, sample"),
    (LIGHT_BLUE, "other account, not sample"),
]


def node_color(n, ctx):
    if ctx["psp"] in n["psp"]:
        return RED
    if n["flagged"]:
        return YELLOW
    return DARK_BLUE if n["sample"] else LIGHT_BLUE
