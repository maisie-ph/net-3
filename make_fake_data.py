"""Creates fictitious transactions in data/transactions.csv, with the columns expected by build_db.py.
    python make_fake_data.py            (300,000 rows, a few seconds)
    python make_fake_data.py 2000000    (2 million rows)
"""
import os
import sys

import numpy as np
import polars as pl

N_TX = int(sys.argv[1]) if len(sys.argv) > 1 else 300_000
rng = np.random.default_rng(42)

PSPS = ["Alpha Pay", "Beta Transfer", "Gamma Money", "Delta Wallet", "Epsilon Pay",
        "Zeta Remit", "Eta Cash", "Theta Pay"]
WORDS = ["Nova", "Orion", "Atlas", "Lumen", "Vega", "Cedar", "Helix", "Pylon", "River", "Summit", "Harbor", "Quartz"]
KINDS = ["Trading", "Holding", "Services", "Logistics", "Consulting", "Capital", "Import", "Digital"]

# --- accounts, grouped in communities (each community mostly belongs to one PSP)
n_comm = max(20, N_TX // 6000)
sizes = rng.integers(25, 150, n_comm)
comm_psp = rng.integers(0, len(PSPS), n_comm)
comm_of = np.repeat(np.arange(n_comm), sizes)
n_acc = len(comm_of)
acc_id = np.array([f"FR76{rng.integers(10**10, 10**11):011d}{i:07d}" for i in range(n_acc)])
acc_name = np.array([f"{WORDS[rng.integers(len(WORDS))]} {KINDS[rng.integers(len(KINDS))]} {i}" for i in range(n_acc)], dtype=object)
party = np.array([f"PK{i:07d}" for i in range(n_acc)])
party[1::10] = party[0::10][:len(party[1::10])]          # some parties own two accounts
start = np.concatenate([[0], np.cumsum(sizes)])
weight = rng.zipf(1.7, n_acc).astype(float)           # a few hubs in each community

# --- transactions: 95 % inside a community, 5 % between communities
src = rng.choice(n_acc, N_TX, p=weight / weight.sum())
dst = np.empty(N_TX, dtype=int)
inside = rng.random(N_TX) < 0.95
for c in range(n_comm):
    m = inside & (comm_of[src] == c)
    w = weight[start[c]:start[c + 1]]
    dst[m] = start[c] + rng.choice(len(w), m.sum(), p=w / w.sum())
dst[~inside] = rng.choice(n_acc, (~inside).sum(), p=weight / weight.sum())
same = dst == src
dst[same] = (dst[same] + 1) % n_acc

# --- each PSP has 2 accounts of its own (the busiest accounts); a transaction has a PSP when one of them is a side of it
own = np.full(n_acc, -1)
busiest = np.argsort(-weight)[:2 * len(PSPS)]
own[busiest] = np.arange(len(busiest)) % len(PSPS)
acc_name[busiest] = [f"{PSPS[k].upper()} {['SA', 'PAYMENTS EUROPE'][i // len(PSPS)]}" for i, k in enumerate(own[busiest])]   # named after the PSP
src_own, dst_own = own[src], own[dst]
tx_psp = np.where(src_own >= 0, src_own, dst_own)                  # the sender's PSP first, else the receiver's
has_psp = tx_psp >= 0
orig_flag = has_psp & (src_own == tx_psp)                          # 1 = the sender is the PSP
dst_flag = has_psp & (dst_own == tx_psp)                           # 1 = the receiver is the PSP

days = pl.date_range(pl.date(2025, 10, 1), pl.date(2025, 12, 31), eager=True)   # 3 months
df = pl.DataFrame({
    "psp": [PSPS[p] if h else None for p, h in zip(tx_psp, has_psp)],   # PSP name, empty if no PSP
    "orig_psp": orig_flag.astype(int),                                     # 1 = the PSP is the sender's
    "dst_psp": dst_flag.astype(int),                                       # 1 = the PSP is the receiver's
    "src_account": acc_id[src], "src_name": acc_name[src],
    "dst_account": acc_id[dst], "dst_name": acc_name[dst],
    "orig_party_key": party[src], "bene_party_key": party[dst],
    "id_pair": [f"{a}{b}" for a, b in zip(party[src], party[dst])],          # orig_party_key + bene_party_key
    "amount": np.round(rng.lognormal(6, 1.2, N_TX), 2),
    "date": days.sample(N_TX, with_replacement=True, seed=1).cast(pl.String),
})
os.makedirs("data", exist_ok=True)
# sample: only last-month transactions, 20 % of them kept by the sampling (1 = in the sample)
df = df.with_columns(is_sample=((pl.col("date") >= "2025-12-01") & pl.Series(rng.random(N_TX) < 0.2)).cast(pl.Int8))
df.write_csv("data/transactions.csv")
print(f"{N_TX:,} transactions, {n_acc:,} accounts, {len(PSPS)} PSPs -> data/transactions.csv")
