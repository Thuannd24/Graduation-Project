"""TÓM TẮT
- Vai trò: tính 6 feature từ bảng `orders` cho từng user. Dùng ở luồng A (huấn luyện); luồng B
  (chạy thật mỗi giờ) dùng bản pandas cùng công thức ở `fast_compute.rfm_features`.
- Đầu vào: kết nối DB + mốc thời gian `as_of` (None = tính tới NOW()).
- Đầu ra: DataFrame index user_id, 6 cột recency/frequency/monetary/avg_order_value/cancel_rate/
  discount_dependency.
- Ai gọi: `assembler.build_feature_matrix` (từ `train.py:_build_training_panel`, và
  `risk_scoring.predict` khi có truyền `as_of`).

Feature tính từ bảng `orders` (recency/frequency/monetary + mở rộng).

Đây là nơi DUY NHẤT định nghĩa các feature này (trước đây `forecast-service/app/services/rfm.py`
tự viết SQL riêng; file đó đã bị xoá). Được gọi qua `assembler.build_feature_matrix`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy.engine import Engine


def fetch_order_features(engine: Engine, *, as_of: pd.Timestamp | None = None) -> pd.DataFrame:
    """Trả về DataFrame index theo user_id (String — Keycloak UUID, không phải số), các cột:
    - recency: số ngày từ đơn `DELIVERED` gần nhất
    - frequency: tổng số đơn `DELIVERED`
    - monetary: tổng `total_amount` các đơn `DELIVERED`
    - avg_order_value: monetary / frequency
    - cancel_rate: tỉ lệ đơn có status='CANCELLED' trên tổng số đơn (mọi status)
    - discount_dependency: tỉ lệ đơn có coupon_code trên tổng số đơn (mọi status)

    Chỉ tính trên dữ liệu có `created_at <= as_of` để phục vụ temporal split khi sinh nhãn train
    (Phase 5) — mặc định `as_of=None` nghĩa là tính tới hiện tại.
    """
    # Mốc so sánh trong SQL: không có as_of -> NOW(); có as_of -> truyền qua tham số %(as_of)s.
    as_of_clause = "NOW()" if as_of is None else "%(as_of)s"
    params = {} if as_of is None else {"as_of": as_of.to_pydatetime()}

    # Bước 1: SQL chỉ lấy đơn DELIVERED -> recency (ngày từ đơn giao gần nhất), frequency, monetary.
    delivered_sql = f"""
        SELECT user_id,
               DATEDIFF({as_of_clause}, MAX(created_at)) AS recency,
               COUNT(id) AS frequency,
               SUM(total_amount) AS monetary
        FROM orders
        WHERE status = 'DELIVERED'
          AND created_at <= {as_of_clause}
        GROUP BY user_id
    """

    # Bước 2: SQL trên MỌI đơn (mọi status) -> tổng số đơn, số đơn huỷ, số đơn có dùng coupon.
    all_orders_sql = f"""
        SELECT user_id,
               COUNT(id) AS total_order_count,
               SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_count,
               SUM(CASE WHEN coupon_code IS NOT NULL THEN 1 ELSE 0 END) AS coupon_used_count
        FROM orders
        WHERE created_at <= {as_of_clause}
        GROUP BY user_id
    """

    with engine.connect() as conn:
        delivered = pd.read_sql(delivered_sql, conn, params=params)
        all_orders = pd.read_sql(all_orders_sql, conn, params=params)

    # Bước 3: ghép 2 kết quả theo user_id. outer = giữ cả user chỉ có đơn huỷ/pending.
    df = delivered.set_index("user_id").join(all_orders.set_index("user_id"), how="outer")

    # Bước 4: điền giá trị cho ô trống, rồi tính 3 tỉ lệ.
    # user không có đơn DELIVERED nào (chỉ có đơn huỷ/pending) -> recency/frequency/monetary rỗng
    df["frequency"] = df["frequency"].fillna(0)
    df["monetary"] = df["monetary"].fillna(0.0)
    df["recency"] = df["recency"].fillna(9999)  # chưa từng nhận hàng -> coi như "rất lâu rồi"
    df["total_order_count"] = df["total_order_count"].fillna(0)
    df["cancelled_count"] = df["cancelled_count"].fillna(0)
    df["coupon_used_count"] = df["coupon_used_count"].fillna(0)

    # np.nan (KHÔNG phải pd.NA) làm mẫu số rỗng: pd.NA sinh dtype object sau phép chia, khiến
    # .fillna() phải "downcast" ngầm về float -> FutureWarning, và sẽ đổi hành vi ở pandas tương lai.
    # np.nan vốn đã là float nên chia xong dtype không đổi, .fillna() không cần downcast gì.
    df["avg_order_value"] = (df["monetary"] / df["frequency"].replace(0, np.nan)).fillna(0.0)
    df["cancel_rate"] = (
        df["cancelled_count"] / df["total_order_count"].replace(0, np.nan)
    ).fillna(0.0)
    df["discount_dependency"] = (
        df["coupon_used_count"] / df["total_order_count"].replace(0, np.nan)
    ).fillna(0.0)

    return df[[
        "recency",
        "frequency",
        "monetary",
        "avg_order_value",
        "cancel_rate",
        "discount_dependency",
    ]]
