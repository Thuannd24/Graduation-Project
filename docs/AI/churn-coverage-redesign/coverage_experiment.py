"""Thí nghiệm đo (KHÔNG sửa repo): model churn huấn luyện trên MỌI user có phân biệt được churn BÊN TRONG
từng nhóm 0 / 1 / >=2 đơn không?

- Dữ liệu: data/transformed/rees46_multi_dec_apr_f0.025 (đúng bộ đã nạp DB).
- Feature: dùng nguyên hàm production `shared_common.features.fast_compute` (rfm_features, behavior_features).
- Nhãn/mốc cắt: giống model đang chạy — không đặt đơn trong 60 ngày sau mốc, cutoffs [137,118,99,80,61] ngày trước cuối.
- Giao thức: grouped CV tách user, test = mốc gần nhất, train = user KHÁC ở các mốc CŨ HƠN (giống train.py).
- 3 cách huấn luyện: A = chỉ >=2 đơn (production hiện tại), B = mọi user (1 model), D = 1 model riêng cho từng nhóm.
"""
import sys, time, json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import MinMaxScaler

sys.path.insert(0, "D:/JAVA/Graduation-Project/AI/shared-common")
from shared_common.features import fast_compute as fc  # noqa: E402
from shared_common.features.assembler import FEATURE_COLUMNS  # noqa: E402

DATA = "D:/JAVA/Graduation-Project/data/transformed/rees46_multi_dec_apr_f0.025/"
CUTOFFS_DAYS = [137, 118, 99, 80, 61]
WINDOW = 60
GROUPS = ["0 don", "1 don", ">=2 don"]
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:6.0f}s]", *a, flush=True)

orders = pd.read_csv(DATA + "orders.csv", usecols=["user_id", "status", "created_at", "total_amount", "coupon_code"],
                     parse_dates=["created_at"])
users = pd.read_csv(DATA + "users.csv", usecols=["keycloak_user_id", "created_at"], parse_dates=["created_at"])
events = pd.read_csv(DATA + "user_events.csv", usecols=["user_id", "action_type", "created_at", "category_id"],
                     parse_dates=["created_at"])
orders["user_id"] = orders["user_id"].astype("string")
events["user_id"] = events["user_id"].astype("string")
events["action_type"] = events["action_type"].astype("category")
orders = orders.sort_values(["user_id", "created_at"]).reset_index(drop=True)
events = events.sort_values(["user_id", "created_at"]).reset_index(drop=True)
users["keycloak_user_id"] = users["keycloak_user_id"].astype("string")
end = events["created_at"].max()
log("loaded", len(orders), "orders", len(events), "events", len(users), "users | end =", end)

orders_by_user = {u: g["created_at"].sort_values().to_numpy() for u, g in orders.groupby("user_id")}

frames = []
for d in CUTOFFS_DAYS:
    cut = end - pd.Timedelta(days=d)
    win_end = cut + pd.Timedelta(days=WINDOW)
    alive = users[users["created_at"] <= cut]["keycloak_user_id"]
    rfm = fc.rfm_features(orders, cut)
    beh = fc.behavior_features(orders, events, cut, orders_by_user)
    X = rfm.join(beh, how="outer")
    for c in FEATURE_COLUMNS:
        if c not in X:
            X[c] = 0.0
    X = X.reindex(alive.values)
    X = X.fillna(fc.FEATURE_DEFAULTS)[FEATURE_COLUMNS]
    ordered = set(orders[(orders["created_at"] > cut) & (orders["created_at"] <= win_end)]["user_id"])
    X["y"] = (~X.index.to_series().isin(ordered)).astype(int).values
    X["cutoff_days"] = d
    X["grp"] = pd.cut(X["frequency"], [-1, 0, 1, 10**9], labels=GROUPS)
    frames.append(X)
    log(f"cutoff {d}d: rows={len(X)} | " + ", ".join(f"{g}: n={int((X.grp==g).sum())} churn={X.loc[X.grp==g,'y'].mean():.3f}" for g in GROUPS))

panel = pd.concat(frames)
panel.index.name = "user"
log("panel", panel.shape)

test_d = min(CUTOFFS_DAYS)  # mốc gần nhất = mốc test
test_pool = panel[panel["cutoff_days"] == test_d]
train_pool = panel[panel["cutoff_days"] != test_d]
strat = test_pool["grp"].astype(str) + "_" + test_pool["y"].astype(str)
skf = StratifiedKFold(5, shuffle=True, random_state=42)
uidx = test_pool.index.to_numpy()

# Biến thể "chặn giá trị đệm": recency/days_since 9999 (sentinel) làm MinMaxScaler giãn sai -> chặn ở 150 ngày
# (bằng độ dài dữ liệu) và thêm 2 cờ nhị phân thay cho thông tin mà sentinel mang.
CAP = 150
for df_ in (panel,):
    df_["recency_c"] = df_["recency"].clip(upper=CAP)
    df_["days_c"] = df_["days_since_last_activity"].clip(upper=CAP)
    df_["no_orders"] = (df_["recency"] >= 9999).astype(int)
    df_["no_events"] = (df_["days_since_last_activity"] >= 360).astype(int)
FEAT2 = [("recency_c" if c == "recency" else "days_c" if c == "days_since_last_activity" else c)
         for c in FEATURE_COLUMNS] + ["no_orders", "no_events"]
test_pool = panel[panel["cutoff_days"] == test_d]
train_pool = panel[panel["cutoff_days"] != test_d]

def fit(df, cols=None):
    cols = cols or FEATURE_COLUMNS
    sc = MinMaxScaler().fit(df[cols])
    lr = LogisticRegression(class_weight="balanced", max_iter=1000).fit(sc.transform(df[cols]), df["y"])
    return sc, lr, cols

def predict(m, df):
    sc, lr, cols = m
    return lr.predict_proba(sc.transform(df[cols]))[:, 1]

def auc(y, p):
    return float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else np.nan

res = {k: {g: [] for g in GROUPS + ["ALL"]} for k in ("A_only_ge2", "B_all_users", "D_per_group", "B2_all_capped", "E2_0plus1_capped", "D2_per_group_capped")}
sat = {g: [] for g in GROUPS}   # mô hình A: tỉ lệ user có p>=0.9 (kiểm ngoại suy)
meanp = {g: [] for g in GROUPS}
for fold, (_, hold) in enumerate(skf.split(uidx, strat), start=1):
    hold_users = set(uidx[hold])
    te = test_pool[test_pool.index.isin(hold_users)]
    tr = train_pool[~train_pool.index.isin(hold_users)]
    mA = fit(tr[tr["grp"] == ">=2 don"])
    mB = fit(tr)
    mD = {g: fit(tr[tr["grp"] == g]) for g in GROUPS}
    pA, pB = predict(mA, te), predict(mB, te)
    mB2 = fit(tr, FEAT2)
    mE2 = fit(tr[tr["grp"] != ">=2 don"], FEAT2)
    mD2 = {g: fit(tr[tr["grp"] == g], FEAT2) for g in GROUPS}
    pB2 = predict(mB2, te)
    pE2 = np.full(len(te), np.nan)
    pD2 = np.zeros(len(te))
    lo = (te["grp"] != ">=2 don").to_numpy()
    pE2[lo] = predict(mE2, te[lo])
    for g in GROUPS:
        m = (te["grp"] == g).to_numpy()
        pD2[m] = predict(mD2[g], te[m])
    pD = np.zeros(len(te))
    for g in GROUPS:
        m = (te["grp"] == g).to_numpy()
        pD[m] = predict(mD[g], te[m])
    for name, p in (("A_only_ge2", pA), ("B_all_users", pB), ("D_per_group", pD),
                    ("B2_all_capped", pB2), ("E2_0plus1_capped", pE2), ("D2_per_group_capped", pD2)):
        for g in GROUPS:
            m = (te["grp"] == g).to_numpy()
            res[name][g].append(auc(te["y"].to_numpy()[m], p[m]) if not np.isnan(p[m]).any() else np.nan)
        res[name]["ALL"].append(auc(te["y"].to_numpy(), p) if not np.isnan(p).any() else np.nan)
    for g in GROUPS:
        m = (te["grp"] == g).to_numpy()
        sat[g].append(float((pA[m] >= 0.9).mean()))
        meanp[g].append(float(pA[m].mean()))
    log(f"fold {fold} xong | test_users={len(te)} train_rows={len(tr)}")

print("\n=== AUC trong từng nhóm (mean ± std qua 5 fold, mốc test = %dd) ===" % test_d)
print(f"{'mô hình':<14}" + "".join(f"{g:>16}" for g in GROUPS + ['ALL']))
for name in res:
    print(f"{name:<14}" + "".join(f"{np.nanmean(res[name][g]):>9.4f}±{np.nanstd(res[name][g]):.3f}" for g in GROUPS + ["ALL"]))
print("\nChẩn đoán ngoại suy của A (model production hiện tại chấm nhóm khác):")
print(f"{'':<10}{'churn thực':>12}{'p TB (A)':>12}{'% p>=0.9':>12}")
for g in GROUPS:
    m = test_pool["grp"] == g
    print(f"{g:<10}{test_pool.loc[m,'y'].mean():>12.3f}{np.mean(meanp[g]):>12.3f}{np.mean(sat[g]):>12.3f}")
log("DONE")
