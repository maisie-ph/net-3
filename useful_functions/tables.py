"""The columns of the two tables of the "Filters" box: the accounts of the PSP, and the pairs of the chosen account.

To add a column: add one line  "Column title": "SQL expression",  in the order you want it shown.
The expression can use any column of the table named above each list (build_db.py creates them):
    - an existing column, e.g.  "Party key": "party"
    - a calculation,      e.g.  "Average amount": "ROUND(amount / n_tx, 2)"
To show data that is not in the table yet, first add it in build_db.py (table `accounts` or `pair_list`), run
`python build_db.py`, then add the line here.
"""

# table `accounts`: one row per (PSP, account); columns: psp, account, name, party, n_tx, amount, first_date, last_date
ACCOUNT_COLUMNS = {
    "Name": "name",
    "Account number": "account",
    "Party key": "party",
    "Transactions": "n_tx",            # transactions of this PSP where the account is sender or receiver (3 months)
    "Amount": "ROUND(amount, 2)",
    "First": "first_date",
    "Last": "last_date",
}
ACCOUNT_SEARCH = ["account", "party", "name"]   # columns searched by the "Search account" box

# table `pair_list`: one row per (PSP, id_pair); columns: psp, id_pair, src_name, src_account, src_party,
#                    dst_name, dst_account, dst_party, n_tx, amount, first_date, last_date
PAIR_COLUMNS = {
    "ID pair": "id_pair",
    "Originator": "src_name",
    "Originator account": "src_account",
    "Originator party key": "src_party",
    "Beneficiary": "dst_name",
    "Beneficiary account": "dst_account",
    "Beneficiary party key": "dst_party",
    "Transactions": "n_tx",            # transactions of this PSP in this pair (3 months)
    "Amount": "ROUND(amount, 2)",
    "First": "first_date",
    "Last": "last_date",
}

ROW_HEIGHT, MAX_HEIGHT = 35, 300       # table height in pixels: grows with the rows, up to MAX_HEIGHT (then it scrolls)


def height(n_rows):
    return min(ROW_HEIGHT * n_rows + 52, MAX_HEIGHT)   # + header and scrollbar
