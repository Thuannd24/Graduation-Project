"""ĐO LẠI các tham số churn trước đây CHƯA có căn cứ (2026-12-16) — chạy trên dữ liệu REES46 thật trong DB.

Câu hỏi mỗi thí nghiệm trả lời: "đổi tham số này thì kết quả có đổi vượt nhiễu không?"
  E1  random_state          : AUC đổi bao nhiêu khi đổi seed chia fold (seed 42 nằm đâu trong phân phối)?
  E2  max_iter (LR)         : LR đã hội tụ chưa? max_iter nhỏ hơn có làm AUC đổi?
  E3  C / penalty (LR)      : C=1 (mặc định) so với lưới C, L1 vs L2
  E4  QuantileTransformer   : output_distribution / n_quantiles / seed -> K-Means (chênh lệch churn giữa cụm, ổn định)
  E5  giá trị 9999          : bao nhiêu dòng chạm 9999; 9999 vs chặn 150 vs chặn + cờ, trên dân số >=2 đơn VÀ mọi user
  E6  mốc cắt               : số mốc, khoảng cách giữa mốc; + kiểm tra nhãn train có chồng cửa sổ test không
  E7  CV_SPLITS / CALIBRATION_CV
  E8  grace 24h (cart abandon): đổi grace 1h..7 ngày thì tín hiệu bỏ giỏ + AUC đổi thế nào

Giao thức đánh giá = đúng `_evaluate_grouped_cv` của train.py (kiểm tra đối chiếu ở bước `sanity`).
Không ghi model, không sửa DB. Chạy trong container ai-forecast-service (sklearn 1.7.2 / pandas 2.3.3 / numpy 2.2.6
= môi trường production), xem lệnh ở docs/AI/churn-risk-log.md (mục 2026-12-16).
"""
from __future__ import annotations

import json
import os
import pickle
import sys
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.cluster import KMeans
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import adjusted_rand_score, brier_score_loss, f1_score, roc_auc_score, silhouette_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import MinMaxScaler, QuantileTransformer

ROOT = os.environ.get("REPO_ROOT", "/repo")
sys.path[:0] = [f"{ROOT}/AI/shared-common", f"{ROOT}/AI/forecast-service"]
os.environ.setdefault("DB_NAME", "ecommerce_order_db")

from shared_common.features import fast_compute as fc  # noqa: E402
from shared_common.features.assembler import FEATURE_COLUMNS  # noqa: E402
from shared_common.pool import get_engine  # noqa: E402

OUT_DIR = f"{ROOT}/data/experiment-results/behavior_patterns"
CACHE = f"{OUT_DIR}/_param_evidence_pool.pkl"
OUT = f"{OUT_DIR}/param_evidence.json"
LABEL_WINDOW = 60
GRID_STEP_DAYS = 5
BIG = 4_000_000_000  # tách user trong khoá ghép (user_id * BIG + giây)
SEEDS5 = [42, 0, 1, 2, 3]


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ----------------------------------------------------------------------------------------------------------
# Dựng "bể" feature: nhiều mốc cắt (lưới 5 ngày + 5 mốc đều của production) để các thí nghiệm chọn lại tập mốc.
# ----------------------------------------------------------------------------------------------------------
def _features_at(orders, events, obu, cutoff) -> pd.DataFrame:
    X = fc.rfm_features(orders, cutoff).join(fc.behavior_features(orders, events, cutoff, obu), how="outer")
    for c in FEATURE_COLUMNS:
        if c not in X:
            X[c] = 0.0
    return X.fillna(fc.FEATURE_DEFAULTS)[FEATURE_COLUMNS]


def _labels_at(orders, users: pd.Index, cutoff) -> np.ndarray:
    end = cutoff + pd.Timedelta(days=LABEL_WINDOW)
    active = set(orders.loc[(orders["created_at"] > cutoff) & (orders["created_at"] <= end), "user_id"])
    return np.fromiter((0 if u in active else 1 for u in users), dtype=np.int8, count=len(users))


CART_ACTIONS = ("ADD_TO_CART", "UPDATE_CART_QTY")
KEEP_ACTIONS = ("VIEW_PRODUCT",) + CART_ACTIONS


def _encode(series: pd.Series, table: dict) -> pd.Series:
    """Đổi giá trị chuỗi thành mã số nguyên (bảng `table` dùng chung) để tiết kiệm RAM."""
    for v in series.dropna().unique():
        if v not in table:
            table[v] = len(table)
    return series.map(table)


def load_raw_lean(engine) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Giống fc.load_raw nhưng đọc theo lô + mã hoá user_id/category_id thành số: 7,4 triệu sự kiện dạng chuỗi
    làm container 2,8 GiB bị OOM (đã đo 2026-12-16). Chỉ giữ cột feature cần; chỉ giữ 3 loại sự kiện feature dùng."""
    users: dict = {}
    cats: dict = {}
    with engine.connect().execution_options(stream_results=True) as conn:
        orders = pd.read_sql(
            "SELECT user_id, status, created_at, total_amount, coupon_code FROM orders", conn, parse_dates=["created_at"]
        )
        orders["user_id"] = _encode(orders["user_id"], users).astype("int32")
        parts = []
        sql = ("SELECT user_id, action_type, created_at, category_id FROM user_events "
               "WHERE user_id IS NOT NULL AND action_type IN ('VIEW_PRODUCT','ADD_TO_CART','UPDATE_CART_QTY')")
        for chunk in pd.read_sql(sql, conn, chunksize=500_000, parse_dates=["created_at"]):
            chunk["user_id"] = _encode(chunk["user_id"], users).astype("int32")
            chunk["category_id"] = _encode(chunk["category_id"], cats).astype("float32")
            chunk["action_type"] = pd.Categorical(chunk["action_type"], categories=list(KEEP_ACTIONS))
            parts.append(chunk)
    events = pd.concat(parts, ignore_index=True)
    orders = orders.sort_values(["user_id", "created_at"]).reset_index(drop=True)
    events = events.sort_values(["user_id", "created_at"]).reset_index(drop=True)
    return orders, events


def build_pool() -> dict:
    engine = get_engine(os.environ["DB_NAME"])
    t0 = time.time()
    orders, events = load_raw_lean(engine)
    log(f"đọc {len(orders):,} orders, {len(events):,} events ({time.time() - t0:.0f}s)")
    obu = {u: g["created_at"].sort_values().to_numpy() for u, g in orders.groupby("user_id")}
    data_start, data_end = orders["created_at"].min(), orders["created_at"].max()
    latest = data_end - pd.Timedelta(days=LABEL_WINDOW)
    earliest = data_start + pd.Timedelta(days=15)
    base = list(pd.date_range(earliest, latest, periods=5))  # đúng cách retrain_on_real_rees46.py chọn 5 mốc
    grid = []
    k = 0
    while latest - pd.Timedelta(days=GRID_STEP_DAYS * k) >= earliest:
        grid.append(latest - pd.Timedelta(days=GRID_STEP_DAYS * k))
        k += 1
    cutoffs = sorted(set(base) | set(grid))
    frames_f2: dict = {}  # chỉ user >= 2 đơn DELIVERED (dân số production)
    frames_all: dict = {}  # mọi user, chỉ ở 5 mốc production (thí nghiệm 9999)
    for c in cutoffs:
        t1 = time.time()
        X = _features_at(orders, events, obu, c)
        X["churn_label"] = _labels_at(orders, X.index, c)
        X["cutoff"] = c
        frames_f2[c] = X[X["frequency"] >= 2].copy()
        if c in base:
            frames_all[c] = X.astype({col: "float32" for col in FEATURE_COLUMNS})
        log(f"mốc {c:%Y-%m-%d %H:%M}: {len(X):,} user, {len(frames_f2[c]):,} dòng >=2 đơn ({time.time() - t1:.0f}s)")
    pool = {
        "data_range": [str(data_start), str(data_end)], "latest": latest, "earliest": earliest,
        "base": base, "f2": frames_f2, "all": frames_all,
        "orders": orders[["user_id", "created_at"]], "events_cart": None,
    }
    # Dữ liệu thô cho E8 (grace bỏ giỏ): chỉ cần sự kiện thêm giỏ + thời điểm đơn.
    pool["events_cart"] = events.loc[events["action_type"].isin(CART_ACTIONS), ["user_id", "created_at"]].copy()
    del events
    with open(CACHE, "wb") as fh:
        pickle.dump(pool, fh)
    log(f"đã lưu bể feature -> {CACHE}")
    return pool


# ----------------------------------------------------------------------------------------------------------
# Giao thức đánh giá: sao đúng `_evaluate_grouped_cv` (train.py:422) nhưng cho phép đổi tham số.
# ----------------------------------------------------------------------------------------------------------
def make_lr(**kw) -> LogisticRegression:
    params = {"class_weight": "balanced", "max_iter": 1000}
    params.update(kw)
    return LogisticRegression(**params)


def ece_10bin(y, p) -> float:
    bins = np.minimum((p * 10).astype(int), 9)
    total = 0.0
    for b in range(10):
        m = bins == b
        if m.any():
            total += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(total)


def cv_eval(panel, *, columns=None, seed=42, n_splits=5, lr_kw=None, calib_cv=None, record_warnings=False) -> dict:
    columns = columns or FEATURE_COLUMNS
    test_cutoff = panel["cutoff"].max()
    test_pool = panel[panel["cutoff"] == test_cutoff]
    train_pool = panel[panel["cutoff"] != test_cutoff]
    users = test_pool.index.to_numpy()
    strat = test_pool["churn_label"].to_numpy()
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    aucs, oof_y, oof_p, oof_idx = [], [], [], []
    n_warn = 0
    for _, hold in skf.split(users, strat):
        hold_users = set(users[hold].tolist())
        fold_test = test_pool[test_pool.index.isin(hold_users)]
        fold_train = train_pool[~train_pool.index.isin(hold_users)]
        scaler = MinMaxScaler()
        Xtr = scaler.fit_transform(fold_train[columns])
        model = make_lr(**(lr_kw or {}))
        if calib_cv:
            model = CalibratedClassifierCV(model, method="isotonic", cv=calib_cv)
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always", ConvergenceWarning)
            model.fit(Xtr, fold_train["churn_label"])
            n_warn += sum(issubclass(x.category, ConvergenceWarning) for x in w)
        proba = model.predict_proba(scaler.transform(fold_test[columns]))[:, 1]
        y = fold_test["churn_label"].to_numpy()
        aucs.append(float(roc_auc_score(y, proba)))
        oof_y.append(y)
        oof_p.append(proba)
        oof_idx.append(fold_test.index.to_numpy())
    y_all, p_all = np.concatenate(oof_y), np.concatenate(oof_p)
    res = {
        "auc_mean": round(float(np.mean(aucs)), 4), "auc_std": round(float(np.std(aucs)), 4),
        "auc_pooled": round(float(roc_auc_score(y_all, p_all)), 4), "n_test": int(len(y_all)),
        "_y": y_all, "_p": p_all, "_idx": np.concatenate(oof_idx),
    }
    if record_warnings:
        res["convergence_warnings"] = n_warn
    return res


def clean(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def base_panel(pool) -> pd.DataFrame:
    return pd.concat([pool["f2"][c] for c in pool["base"]])


# ----------------------------------------------------------------------------------------------------------
def sanity(pool, panel) -> dict:
    from app.training import train as T  # production code, chỉ để đối chiếu

    ref = T._evaluate_grouped_cv(panel, panel["cutoff"].max())
    mine = cv_eval(panel)
    out = {
        "panel_rows": int(len(panel)), "panel_users": int(panel.index.nunique()),
        "churn_rate": round(float(panel["churn_label"].mean()), 4),
        "production_auc": [ref["auc_mean"], ref["auc_std"]],
        "my_auc": [mine["auc_mean"], mine["auc_std"]],
        "match": abs(ref["auc_mean"] - mine["auc_mean"]) < 1e-4,
    }
    log(f"SANITY panel={out['panel_rows']:,} dòng/{out['panel_users']:,} user churn={out['churn_rate']} | "
        f"production AUC {out['production_auc']} vs script {out['my_auc']} -> khớp={out['match']}")
    return out


def e1_seed(panel) -> dict:
    runs = [cv_eval(panel, seed=s) for s in range(20)]
    aucs = [x["auc_mean"] for x in runs]
    stds = [x["auc_std"] for x in runs]  # độ lệch chuẩn QUA 5 FOLD của từng seed (số "±" báo cáo)
    r = {"fold_std_by_seed": stds, "fold_std_range": [min(stds), max(stds)], "fold_std_mean": round(float(np.mean(stds)), 4),
         "auc_by_seed": aucs, "mean": round(float(np.mean(aucs)), 4), "std": round(float(np.std(aucs)), 4),
         "min": min(aucs), "max": max(aucs), "seed42": cv_eval(panel, seed=42)["auc_mean"]}
    log(f"E1 seed 0..19: AUC {r['mean']} ± {r['std']} (min {r['min']}, max {r['max']}) | seed 42 = {r['seed42']} | "
        f"'±' qua 5 fold đổi theo seed: {r['fold_std_range']} (TB {r['fold_std_mean']})")
    return r


def e2_max_iter(panel) -> dict:
    out = {}
    for mi in [5, 10, 20, 50, 100, 200, 1000, 5000]:
        r = cv_eval(panel, lr_kw={"max_iter": mi}, record_warnings=True)
        out[str(mi)] = {**clean(r)}
        log(f"E2 max_iter={mi}: AUC {r['auc_mean']} ± {r['auc_std']} | cảnh báo chưa hội tụ: {r['convergence_warnings']}/5 fold")
    X = MinMaxScaler().fit_transform(panel[FEATURE_COLUMNS])
    lr = make_lr().fit(X, panel["churn_label"])
    out["n_iter_used_at_cap1000"] = [int(i) for i in np.ravel(lr.n_iter_)]
    log(f"E2 LR fit toàn panel với trần 1000: thực dùng {out['n_iter_used_at_cap1000']} vòng")
    return out


def e3_c_penalty(panel) -> dict:
    out = {}
    for C in [0.001, 0.01, 0.1, 1, 10, 100, 1000]:
        for pen, kw in (("l2", {}), ("l1", {"penalty": "l1", "solver": "liblinear"})):
            r = cv_eval(panel, lr_kw={"C": C, **kw})
            out[f"{pen}_C{C}"] = clean(r)
            log(f"E3 {pen} C={C}: AUC {r['auc_mean']} ± {r['auc_std']}")
    return out


def _km(X, k_seed, n_clusters=4):
    return KMeans(n_clusters=n_clusters, random_state=k_seed, n_init="auto").fit_predict(X)


def _km_metrics(X, labels, churn, ref_labels, sil_idx) -> dict:
    rates = pd.Series(churn).groupby(labels).mean()
    shares = pd.Series(labels).value_counts(normalize=True)
    ar, ar_ref = rates.idxmax(), pd.Series(churn).groupby(ref_labels).mean().idxmax()
    a, b = set(np.where(labels == ar)[0]), set(np.where(ref_labels == ar_ref)[0])
    return {
        "churn_spread": round(float(rates.max() - rates.min()), 4),
        "min_cluster_share": round(float(shares.min()), 4),
        "silhouette_sample": round(float(silhouette_score(X[sil_idx], labels[sil_idx])), 4),
        "ari_vs_reference": round(float(adjusted_rand_score(ref_labels, labels)), 4),
        "at_risk_jaccard_vs_reference": round(len(a & b) / max(len(a | b), 1), 4),
    }


def e4_quantile(panel) -> dict:
    F = panel[FEATURE_COLUMNS]
    churn = panel["churn_label"].to_numpy()
    n = len(panel)
    rng = np.random.RandomState(0)
    sil_idx = rng.choice(n, size=min(8000, n), replace=False)

    def qt(dist, nq, seed=42, subsample=10_000):
        return QuantileTransformer(n_quantiles=min(nq, n, subsample), output_distribution=dist, random_state=seed,
                                   subsample=subsample).fit_transform(F)

    ref_X = qt("normal", 1000)
    ref_lab = _km(ref_X, 42)
    out = {"n_rows": n, "configs": {}, "kmeans_seed": {}, "quantile_seed": {}}
    for dist in ("normal", "uniform"):
        for nq in (10, 50, 100, 500, 1000, 10_000):
            X = qt(dist, nq)
            m = _km_metrics(X, _km(X, 42), churn, ref_lab, sil_idx)
            out["configs"][f"{dist}_nq{nq}"] = m
            log(f"E4 {dist:8s} n_quantiles={nq:>6}: spread {m['churn_spread']} minshare {m['min_cluster_share']} "
                f"sil {m['silhouette_sample']} ARI {m['ari_vs_reference']} AtRiskJaccard {m['at_risk_jaccard_vs_reference']}")
    X = qt("normal", 1000, subsample=10**9)  # không lấy mẫu con 10.000 dòng khi học phân vị
    m = _km_metrics(X, _km(X, 42), churn, ref_lab, sil_idx)
    out["configs"]["normal_nq1000_no_subsample"] = m
    log(f"E4 normal nq=1000 subsample=toàn bộ: {m}")
    for s in range(10):
        m = _km_metrics(ref_X, _km(ref_X, s), churn, ref_lab, sil_idx)
        out["kmeans_seed"][str(s)] = m
    for s in range(10):
        X = qt("normal", 1000, seed=s)
        m = _km_metrics(X, _km(X, 42), churn, ref_lab, sil_idx)
        out["quantile_seed"][str(s)] = m
    for key in ("kmeans_seed", "quantile_seed"):
        sp = [v["churn_spread"] for v in out[key].values()]
        ar = [v["ari_vs_reference"] for v in out[key].values()]
        j = [v["at_risk_jaccard_vs_reference"] for v in out[key].values()]
        log(f"E4 đổi {key} 0..9: spread {min(sp)}..{max(sp)} | ARI vs seed42 {min(ar)}..{max(ar)} | AtRisk Jaccard {min(j)}..{max(j)}")
    return out


def e5_sentinel(pool, panel) -> dict:
    out = {"f2_population": {}, "all_population": {}}
    for col in ("recency", "days_since_last_activity"):
        out["f2_population"][col] = {
            "rows_9999": int((panel[col] == 9999).sum()), "rows_360": int((panel[col] == 360).sum()),
            "max_excluding_sentinels": float(panel.loc[~panel[col].isin([9999, 360]), col].max()),
        }
    log(f"E5 dân số >=2 đơn ({len(panel):,} dòng): {out['f2_population']}")

    def variants(df):
        a = df.copy()
        b = df.copy()
        for col in ("recency", "days_since_last_activity"):
            b[col] = b[col].clip(upper=150)
        c = b.copy()
        c["no_orders"] = (df["recency"] == 9999).astype(float)
        c["no_activity"] = (df["days_since_last_activity"] == 9999).astype(float)
        return {"sentinel_9999": (a, FEATURE_COLUMNS), "cap150": (b, FEATURE_COLUMNS),
                "cap150_plus_flags": (c, FEATURE_COLUMNS + ["no_orders", "no_activity"])}

    # dân số >=2 đơn
    for name, (df, cols) in variants(panel).items():
        r = cv_eval(df, columns=cols)
        out["f2_population"][name] = clean(r)
        log(f"E5 [>=2 đơn] {name}: AUC {r['auc_mean']} ± {r['auc_std']}")

    # mọi user (đối chiếu PLAN.md:54: 0,704 -> 0,722)
    allp = pd.concat([pool["all"][c] for c in pool["base"]])
    out["all_population"]["rows"] = int(len(allp))
    out["all_population"]["rows_recency_9999"] = int((allp["recency"] == 9999).sum())
    out["all_population"]["share_recency_9999"] = round(float((allp["recency"] == 9999).mean()), 4)
    log(f"E5 mọi user: {len(allp):,} dòng, {out['all_population']['share_recency_9999']:.1%} có recency=9999")
    for name, (df, cols) in variants(allp).items():
        r = cv_eval(df, columns=cols)
        # AUC riêng nhóm >=2 đơn trong tập kiểm tra (model học trên MỌI user)
        test = df[df["cutoff"] == df["cutoff"].max()]
        freq = test["frequency"].to_numpy()[pd.Index(test.index).get_indexer(r["_idx"])]
        sub = freq >= 2
        r["auc_pooled_only_ge2_orders"] = round(float(roc_auc_score(r["_y"][sub], r["_p"][sub])), 4)
        out["all_population"][name] = clean(r)
        log(f"E5 [mọi user] {name}: AUC {r['auc_mean']} ± {r['auc_std']} | AUC riêng nhóm >=2 đơn {r['auc_pooled_only_ge2_orders']}")
    return out


def e6_cutoffs(pool, panel) -> dict:
    L = pool["latest"]
    pf = pool["f2"]
    grid = sorted(c for c in pf if (L - c).days % GRID_STEP_DAYS == 0 and (L - c).seconds == 0)
    out = {"grid_cutoffs": [str(c) for c in grid], "by_spacing": {}, "strict_causal": {}}

    def avg(df):
        rs = [cv_eval(df, seed=s) for s in SEEDS5]
        return {"auc_mean_over_5seeds": round(float(np.mean([r["auc_mean"] for r in rs])), 4),
                "auc_std_over_seeds": round(float(np.std([r["auc_mean"] for r in rs])), 4),
                "train_rows": int(len(df[df["cutoff"] != L])), "test_rows": int((df["cutoff"] == L).sum())}

    r = avg(panel)
    out["production_5_even_cutoffs"] = r
    log(f"E6 production (5 mốc đều ~19 ngày): {r}")
    for s in (10, 15, 30):
        for n_train in range(1, 8):
            cs = [L - pd.Timedelta(days=s * k) for k in range(1, n_train + 1)]
            if any(c not in pf for c in cs):
                continue
            df = pd.concat([pf[L]] + [pf[c] for c in cs])
            r = avg(df)
            out["by_spacing"][f"spacing{s}_ntrain{n_train}"] = r
            log(f"E6 khoảng cách {s} ngày, {n_train + 1} mốc (1 test + {n_train} train): AUC {r['auc_mean_over_5seeds']} ± {r['auc_std_over_seeds']} (train {r['train_rows']:,})")
    # nhãn train có chồng cửa sổ test không: train cutoff c có cửa sổ (c, c+60]; mốc test L; c > L-60 thì cửa sổ nhãn train
    # đã chứa dữ liệu SAU L (tương lai của test)
    strict = [c for c in grid if (L - c).days >= LABEL_WINDOW]
    if strict:
        df = pd.concat([pf[L]] + [pf[c] for c in strict])
        r = avg(df)
        r["train_cutoffs"] = [str(c) for c in strict]
        out["strict_causal"] = r
        log(f"E6 TRAIN CHỈ Ở MỐC <= L-60 ngày (nhãn train không chạm quá mốc test): {r}")
    overlap = [round((L - c).days) for c in pool["base"] if c != L]
    out["production_train_cutoffs_days_before_test"] = overlap
    out["production_overlap_days_with_test_window"] = [max(LABEL_WINDOW - d, 0) for d in overlap]
    log(f"E6 production: mốc train cách test {overlap} ngày -> cửa sổ nhãn train chồng sang tương lai test {out['production_overlap_days_with_test_window']} ngày")
    return out


def e7_cv_calib(panel) -> dict:
    out = {"cv_splits": {}, "calibration_cv": {}}
    for k in (3, 5, 10):
        r = cv_eval(panel, n_splits=k)
        out["cv_splits"][str(k)] = clean(r)
        log(f"E7 CV_SPLITS={k}: AUC {r['auc_mean']} ± {r['auc_std']} | pooled {r['auc_pooled']}")
    raw = cv_eval(panel)
    out["calibration_cv"]["raw_uncalibrated"] = {
        **clean(raw), "ece": round(ece_10bin(raw["_y"], raw["_p"]), 4), "brier": round(brier_score_loss(raw["_y"], raw["_p"]), 4),
        "mean_p": round(float(raw["_p"].mean()), 4), "actual": round(float(raw["_y"].mean()), 4)}
    log(f"E7 thô: ECE {out['calibration_cv']['raw_uncalibrated']['ece']} brier {out['calibration_cv']['raw_uncalibrated']['brier']}")
    for k in (2, 3, 5, 10):
        r = cv_eval(panel, calib_cv=k)
        best = max(((t, f1_score(r["_y"], (r["_p"] >= t).astype(int))) for t in np.arange(0.05, 0.96, 0.01)), key=lambda x: x[1])
        out["calibration_cv"][str(k)] = {**clean(r), "ece": round(ece_10bin(r["_y"], r["_p"]), 4),
                                         "brier": round(brier_score_loss(r["_y"], r["_p"]), 4),
                                         "mean_p": round(float(r["_p"].mean()), 4), "actual": round(float(r["_y"].mean()), 4),
                                         "best_f1_threshold": round(float(best[0]), 2), "best_f1": round(float(best[1]), 4)}
        log(f"E7 CALIBRATION_CV={k}: ECE {out['calibration_cv'][str(k)]['ece']} brier {out['calibration_cv'][str(k)]['brier']} "
            f"AUC {r['auc_mean']} ngưỡng F1 {out['calibration_cv'][str(k)]['best_f1_threshold']}")
    return out


def _abandon_counts(cart, order_keys, cutoff, grace_h):
    """Số lần thêm giỏ trong 30 ngày trước `cutoff` mà không có đơn trong `grace_h` giờ sau — vector hoá, cùng
    nghĩa với fast_compute._cart_abandon_count (đã đối chiếu ở E8). Trả (đếm theo user, tỉ lệ bỏ giỏ, số lượt thêm giỏ)."""
    win = cart[(cart["created_at"] <= cutoff) & (cart["created_at"] >= cutoff - pd.Timedelta(days=30))]
    t = win["created_at"].astype("datetime64[s]").astype("int64").to_numpy()
    uid = win["user_id"].to_numpy().astype("int64")
    lo = np.searchsorted(order_keys, uid * BIG + t, side="left")
    hi = np.searchsorted(order_keys, uid * BIG + t + grace_h * 3600, side="right")
    abandoned = (hi - lo) == 0
    return win.loc[abandoned].groupby("user_id").size(), float(abandoned.mean()), len(win)


def e8_grace(pool, panel) -> dict:
    orders = pool["orders"]
    ot = orders["created_at"].astype("datetime64[s]").astype("int64").to_numpy()
    ok = np.sort(orders["user_id"].to_numpy().astype("int64") * BIG + ot)
    cart = pool["events_cart"]
    out = {"by_grace_hours": {}}
    # đối chiếu với bản production ở grace 24h trên 1 mốc
    c0 = pool["base"][-1]
    obu = {u: g["created_at"].sort_values().to_numpy() for u, g in orders.groupby("user_id")}
    win = cart[(cart["created_at"] <= c0) & (cart["created_at"] >= c0 - pd.Timedelta(days=30))]
    prod = fc._cart_abandon_count(win[["user_id", "created_at"]], obu)
    mine, _, _ = _abandon_counts(cart, ok, c0, 24)
    out["verify_equals_production_at_24h"] = bool(int(prod.sum()) == int(mine.sum()))
    log(f"E8 đối chiếu hàm vector hoá với fast_compute ở 24h: tổng bỏ giỏ production {int(prod.sum())} vs mình {int(mine.sum())}")
    for g in (1, 6, 12, 24, 48, 72, 168):
        frames = []
        share = None
        for c in pool["base"]:
            f = pool["f2"][c].copy()
            cnt, share_c, n_c = _abandon_counts(cart, ok, c, g)
            f["cart_abandon_count"] = cnt.reindex(f.index).fillna(0).to_numpy(dtype=float)
            frames.append(f)
            if c == pool["base"][-1]:
                share = share_c
        df = pd.concat(frames)
        r = cv_eval(df)
        test = df[df["cutoff"] == pool["base"][-1]]
        uni = float(roc_auc_score(test["churn_label"], test["cart_abandon_count"]))
        out["by_grace_hours"][str(g)] = {**clean(r), "univariate_auc_of_feature": round(uni, 4),
                                         "share_of_cart_adds_counted_abandoned_latest_cutoff": round(float(share), 4)}
        log(f"E8 grace={g:>3}h: AUC mô hình {r['auc_mean']} ± {r['auc_std']} | AUC riêng feature {uni:.4f} | "
            f"{share:.1%} lượt thêm giỏ bị tính là bỏ giỏ")
    return out


def _wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    """Khoảng tin cậy 95% (Wilson) cho tỉ lệ k/n — K nhỏ thì precision@K rất nhiễu."""
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(float(c - h), 4), round(float(c + h), 4)]


def e9_budget_k(panel) -> dict:
    """BUDGET_K_VALUES: precision@K / revenue_recall@K trên OOF ĐÃ hiệu chỉnh (đúng nguồn `_ranking_metrics`),
    quét K rộng hơn [25,50,100,200] để thấy đường cong, + precision theo từng dải hạng."""
    r = cv_eval(panel, calib_cv=5)
    test = panel[panel["cutoff"] == panel["cutoff"].max()]
    mon = test["monetary"].to_numpy()[pd.Index(test.index).get_indexer(r["_idx"])]
    f = pd.DataFrame({"y": r["_y"], "p": r["_p"], "monetary": mon})
    f["el"] = f["p"] * f["monetary"]
    base = float(f["y"].mean())
    total_rev = float((f["y"] * f["monetary"]).sum())
    out = {"pooled_users": int(len(f)), "base_rate": round(base, 4), "total_revenue_at_risk": round(total_rev, 2),
           "distinct_p_values": int(f["p"].nunique()), "users_tied_at_max_p": int((f["p"] == f["p"].max()).sum()),
           "by_k": {}, "bands_by_expected_loss": {}, "bands_by_probability": {}}
    for k in (10, 25, 50, 100, 200, 400, 800, 1600, 3200):
        entry = {}
        for name, col in (("by_probability", "p"), ("by_expected_loss", "el")):
            top = f.nlargest(k, col)
            hits = int(top["y"].sum())
            entry[name] = {"precision": round(hits / k, 4), "ci95": _wilson(hits, k),
                           "lift_vs_base_rate": round(hits / k / base, 3),
                           "revenue_recall": round(float((top["y"] * top["monetary"]).sum()) / total_rev, 4)}
        out["by_k"][str(k)] = entry
        log(f"E9 K={k:>4}: theo P: precision {entry['by_probability']['precision']} CI {entry['by_probability']['ci95']} "
            f"rev_recall {entry['by_probability']['revenue_recall']} | theo P×chi tiêu: precision {entry['by_expected_loss']['precision']} "
            f"CI {entry['by_expected_loss']['ci95']} rev_recall {entry['by_expected_loss']['revenue_recall']}")
    edges = [0, 25, 50, 100, 200, 400, 800, 1600]
    for name, col in (("bands_by_probability", "p"), ("bands_by_expected_loss", "el")):
        order = f.sort_values(col, ascending=False).reset_index(drop=True)
        for a, b in zip(edges[:-1], edges[1:]):
            band = order.iloc[a:b]
            out[name][f"{a + 1}-{b}"] = {"precision": round(float(band["y"].mean()), 4),
                                        "mean_monetary": round(float(band["monetary"].mean()), 2)}
        log(f"E9 dải hạng ({name}): " + " | ".join(f"{k} -> {v['precision']}" for k, v in out[name].items()))
    return out


def _cap_table(allr: pd.DataFrame, label: str) -> dict:
    """Với mỗi trần, mỗi lượt quét chọn top theo P×chi tiêu; đo phần doanh thu-mất (khách KHÔNG mua lại trong 7 ngày
    sau lượt quét) mà tập được chọn bao phủ, so với xếp theo P và chọn ngẫu nhiên."""
    if allr.empty:
        return {}
    allr = allr.copy()
    allr["el"] = allr["p"] * allr["monetary"]
    allr["loss"] = allr["monetary"] * (1 - allr["ordered7"])
    total_loss = float(allr["loss"].sum())
    res = {"rows": int(len(allr)), "unique_users": int(allr["user"].nunique()),
           "natural_return_rate_7d": round(float(allr["ordered7"].mean()), 4), "by_cap": {}}
    log(f"E10 [{label}] {len(allr):,} dòng-quét, {res['unique_users']:,} user riêng, {res['natural_return_rate_7d']:.1%} tự mua lại trong 7 ngày")
    for cap in (10, 25, 50, 100, 200, 0):
        sel_n = dropped = c_el = c_p = c_rand = 0.0
        for _, g in allr.groupby("scan"):
            n = len(g)
            k = n if cap == 0 else min(cap, n)
            sel_n += k
            dropped += n - k
            c_el += float(g.nlargest(k, "el")["loss"].sum())
            c_p += float(g.nlargest(k, "p")["loss"].sum())
            c_rand += float(g["loss"].sum()) * k / n
        res["by_cap"][str(cap or "unlimited")] = {
            "selected_total": int(sel_n), "dropped_total": int(dropped), "dropped_share": round(dropped / len(allr), 4),
            "loss_captured_by_expected_loss": round(c_el / total_loss, 4) if total_loss else None,
            "loss_captured_by_probability": round(c_p / total_loss, 4) if total_loss else None,
            "loss_captured_random_pick": round(c_rand / total_loss, 4) if total_loss else None}
        log(f"E10 [{label}] trần {cap or 'không giới hạn'}: chọn {int(sel_n)}, cắt {int(dropped)} ({dropped / len(allr):.1%}) | "
            f"giữ {c_el / total_loss:.1%} doanh thu-mất (xếp P×chi tiêu) / {c_p / total_loss:.1%} (xếp P) / {c_rand / total_loss:.1%} (ngẫu nhiên)")
    return res


def e10_voucher_cap(pool) -> dict:
    """RISK_MAX_VOUCHERS_PER_SCAN: mô phỏng từng lượt quét hằng ngày (23:54:18) bằng ĐÚNG model production trên đĩa
    + đúng 3 tầng của risk_scheduler._compute_selection, trên các ngày SAU mốc cắt huấn luyện muộn nhất, rồi xem
    trần 50 cắt bao nhiêu người/lượt và cắt đi thì mất bao nhiêu doanh thu-có-thể-cứu. Kết quả (đã mua lại hay chưa)
    đo trong 7 ngày sau lượt quét."""
    from shared_common.registry import load_model, load_metadata

    from app.services.risk_scoring import effective_threshold  # đúng hàm production dùng để lấy ngưỡng

    km, clf = load_model("churn_kmeans"), load_model("churn_classifier")
    thr, calibrated = effective_threshold()
    log(f"E10 model production: version {load_metadata('churn_classifier').get('version')} | ngưỡng {thr} | hiệu chỉnh {calibrated}")
    engine = get_engine(os.environ["DB_NAME"])
    orders, events = load_raw_lean(engine)
    obu = {u: g["created_at"].sort_values().to_numpy() for u, g in orders.groupby("user_id")}
    ot = orders["created_at"].astype("datetime64[s]").astype("int64").to_numpy()
    okeys = np.sort(orders["user_id"].to_numpy().astype("int64") * BIG + ot)
    cart = events[events["action_type"].isin(CART_ACTIONS)][["user_id", "created_at"]]
    data_end = pd.Timestamp(pool["data_range"][1])
    d = pool["latest"] + pd.Timedelta(days=1)
    rows, rows_c, per_scan = [], [], []
    while d <= data_end - pd.Timedelta(days=7):
        X = _features_at(orders, events, obu, d)
        X = X[X["frequency"] >= 2]
        P = clf["model"].predict_proba(clf["scaler"].transform(X[FEATURE_COLUMNS]))[:, 1]
        cid = km["kmeans"].predict(km["scaler"].transform(X[FEATURE_COLUMNS]))
        seg = np.array([km["cluster_labels"].get(int(c), "Unknown") for c in cid])
        cand = (seg == "At Risk") & (P >= thr)
        # tầng 2: có thêm giỏ trong 24h gần nhất và chưa có đơn nào từ lúc thêm giỏ tới lúc quét
        win = cart[(cart["created_at"] <= d) & (cart["created_at"] >= d - pd.Timedelta(hours=24))]
        t = win["created_at"].astype("datetime64[s]").astype("int64").to_numpy()
        uid = win["user_id"].to_numpy().astype("int64")
        d_sec = int(pd.Timestamp(d).to_datetime64().astype("datetime64[s]").astype("int64"))
        lo = np.searchsorted(okeys, uid * BIG + t, side="left")
        hi = np.searchsorted(okeys, uid * BIG + d_sec, side="right")
        abandon_users = set(win["user_id"].to_numpy()[(hi - lo) == 0].tolist())
        cand_ids = X.index[cand]
        elig_mask = np.array([u in abandon_users for u in cand_ids], dtype=bool)
        elig_ids = cand_ids[elig_mask]
        per_scan.append({"scan": str(d), "in_population": int(len(X)), "at_risk_candidates": int(cand.sum()),
                         "eligible": int(len(elig_ids))})
        nxt = orders[(orders["created_at"] > d) & (orders["created_at"] <= d + pd.Timedelta(days=7))]
        ordered7 = set(nxt["user_id"].tolist())
        pser = pd.Series(P, index=X.index)

        def frame(ids):
            return pd.DataFrame({"scan": str(d), "user": ids.to_numpy(), "p": pser.loc[ids].to_numpy(),
                                 "monetary": X.loc[ids, "monetary"].to_numpy(),
                                 "ordered7": [int(u in ordered7) for u in ids]})

        if len(elig_ids):
            rows.append(frame(elig_ids))
        rows_c.append(frame(cand_ids))  # kịch bản giả định: BỎ tầng 2, trần cắt thẳng trên at-risk
        d += pd.Timedelta(days=1)
    ps = pd.DataFrame(per_scan)
    allr = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    out = {"model_version": load_metadata("churn_classifier").get("version"), "threshold": thr, "calibrated": calibrated,
           "scan_dates": [per_scan[0]["scan"], per_scan[-1]["scan"]] if per_scan else None, "n_scans": len(ps),
           "per_scan_counts": {c: {"mean": round(float(ps[c].mean()), 1), "median": float(ps[c].median()),
                                   "p90": float(ps[c].quantile(0.9)), "max": int(ps[c].max())}
                               for c in ("in_population", "at_risk_candidates", "eligible")},
           "scans_with_eligible_over_50": int((ps["eligible"] > 50).sum()), "caps": {}}
    log(f"E10 {len(ps)} lượt quét, ngưỡng {thr}: {out['per_scan_counts']}; lượt có eligible > 50: {out['scans_with_eligible_over_50']}")
    out["caps"] = _cap_table(allr, "tầng 2 như production")
    out["caps_without_tier2"] = _cap_table(pd.concat(rows_c, ignore_index=True), "GIẢ ĐỊNH bỏ tầng 2 (mọi at-risk)")
    return out


def main() -> None:
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    only = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
    os.makedirs(OUT_DIR, exist_ok=True)
    if stage in ("build", "all") or not os.path.exists(CACHE):
        pool = build_pool()
    else:
        with open(CACHE, "rb") as fh:
            pool = pickle.load(fh)
        log("nạp bể feature từ cache")
    if stage == "build":
        return
    panel = base_panel(pool)
    results: dict = {}
    if only and os.path.exists(OUT):  # chạy lại vài bước thì giữ kết quả các bước khác
        with open(OUT, encoding="utf-8") as fh:
            results = json.load(fh)
    results.update({"data_range": pool["data_range"], "label_window_days": LABEL_WINDOW,
                    "base_cutoffs": [str(c) for c in pool["base"]]})
    results["sanity"] = sanity(pool, panel)
    steps = {
        "E1": lambda: e1_seed(panel), "E2": lambda: e2_max_iter(panel), "E3": lambda: e3_c_penalty(panel),
        "E4": lambda: e4_quantile(panel), "E5": lambda: e5_sentinel(pool, panel), "E6": lambda: e6_cutoffs(pool, panel),
        "E7": lambda: e7_cv_calib(panel), "E8": lambda: e8_grace(pool, panel),
        "E9": lambda: e9_budget_k(panel), "E10": lambda: e10_voucher_cap(pool),
    }
    for name, fn in steps.items():
        if only and name not in only:
            continue
        t0 = time.time()
        results[name] = fn()
        log(f"--- {name} xong ({time.time() - t0:.0f}s)")
        with open(OUT, "w", encoding="utf-8") as fh:
            json.dump(results, fh, ensure_ascii=False, indent=1, default=str)
    log(f"-> {OUT}")


if __name__ == "__main__":
    main()
