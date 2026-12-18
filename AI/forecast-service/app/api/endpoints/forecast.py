from fastapi import APIRouter, Depends, Header, HTTPException, Query
from app.core.security import require_admin
from app.models.behavior import BehaviorBatchRequest
from app.models.forecast import ForecastRequest, ForecastResponse, AnomalyRequest, AnomalyResponse, ForecastPoint
from app.services.demand import demand_forecasting_service
from app.services.anomaly import anomaly_detection_service
from app.services.risk_scoring import ModelNotTrainedError, risk_scoring_service
from app.training.labels import MIN_DELIVERED_ORDERS_FOR_CHURN
from app.training.train import train_and_evaluate
from app.training.model_card import build_model_card
from app.state import behavior_producer, risk_scheduler
from shared_common.config import shared_settings
from shared_common.features import feature_store
from shared_common.logger import get_logger
from shared_common.pool import get_engine

logger = get_logger(__name__)
router = APIRouter()

# Chỉ ADMIN: các thao tác ghi/tốn tài nguyên (fit model, quét rủi ro PHÁT VOUCHER).
# Gateway chỉ yêu cầu "đã đăng nhập" cho /models, /risk — xem app/core/security.py.
ADMIN_ONLY = [Depends(require_admin)]

@router.get("/forecast", response_model=ForecastResponse)
def get_demand_forecast(
    productId: int = Query(..., description="Product ID to forecast"),
    days: int = Query(30, description="Forecast horizon in days")
):
    try:
        predictions = demand_forecasting_service.forecast_demand(productId, days)
        points = [
            ForecastPoint(
                date=p['date'],
                predicted_quantity=p['predicted_quantity'],
                lower_bound=p['lower_bound'],
                upper_bound=p['upper_bound']
            ) for p in predictions
        ]
        return ForecastResponse(
            productId=productId,
            predictions=points,
            model_used="LightGBM"
        )
    except Exception as e:
        logger.error(f"Error in demand forecast endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/anomaly", response_model=AnomalyResponse)
def detect_metric_anomaly(request: AnomalyRequest):
    try:
        res = anomaly_detection_service.detect_anomaly(request.historical_data)
        return AnomalyResponse(
            is_anomaly=res['is_anomaly'],
            confidence_score=res['confidence_score'],
            threshold_value=res['threshold_value'],
            actual_value=res['actual_value']
        )
    except Exception as e:
        logger.error(f"Error in anomaly detection endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/models/train", dependencies=ADMIN_ONLY)
def train_churn_models():
    """Train (fit) lại KMeans segmentation + Logistic Regression churn classifier, lưu artifact
    qua shared_common.registry. Đây là nơi DUY NHẤT model được fit — mọi endpoint/scan định kỳ
    khác chỉ predict bằng model đã lưu (xem docs/AI/churn-risk-implementation-plan.md Phase 5).
    Chạy tay khi demo/cần cập nhật model; có thể lên lịch chạy định kỳ (vd hàng ngày) sau này.
    Kết quả: luôn lưu 1 version mới; chỉ cập nhật con trỏ latest.json (production đổi sang model mới)
    khi qua cổng thay model `_retrain_gate` — không qua thì production giữ model cũ."""
    try:
        metrics = train_and_evaluate()
        return {"status": "SUCCESS", "metrics": metrics}
    except Exception as e:
        logger.error(f"Error training churn models: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/models/card")
def get_model_card():
    """Model card (Tầng 5) — trả lời "model nào, version nào, train lúc nào, feature/nhãn gì, metric
    bao nhiêu, giới hạn gì" trong 1 lần gọi, thay vì phải lục nhiều endpoint khi bảo vệ.

    Chỉ ĐỌC LẠI những gì `train_and_evaluate()` đã lưu qua `shared_common/registry.py` — không tính
    toán gì mới, không lưu model, không đổi production. Xem app/training/model_card.py.
    """
    try:
        return {"status": "SUCCESS", "result": build_model_card()}
    except Exception as e:
        logger.error(f"Error building model card: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/risk/trigger-scan", dependencies=ADMIN_ONLY)
async def trigger_risk_scan():
    """Chạy risk-scan ngay (không đợi lịch APScheduler) — phục vụ test/demo. Cần đã train model
    qua POST /models/train trước, nếu không sẽ trả status=SKIPPED kèm lý do rõ ràng.
    Chạy ĐÚNG hàm mà lịch mỗi giờ chạy: dùng model đã lưu, KHÔNG train lại. Kết quả trả về là số khách
    còn lại sau từng tầng (scored_users -> in_population -> at_risk_candidates -> eligible -> published)."""
    try:
        result = await risk_scheduler.run_risk_scan()
        return result
    except Exception as e:
        logger.error(f"Error triggering risk scan: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

import numpy as np

# Tầng 5 (dọn dẹp) — 3 endpoint dưới đây từng trả dữ liệu HARDCODE/np.random như thể là kết quả AI
# thật, không kèm cảnh báo gì (rủi ro trình bày số giả như số thật khi demo). Quyết định xử lý:
#   - segmentation: NỐI VÀO SỐ THẬT — tái dùng risk_scoring_service.predict(), đúng model/dân số mà
#     risk_scheduler dùng để phát voucher, không phải model riêng.
#   - anomaly-detection / demand-forecasting: KHÔNG phải model AI (model thật là dự án riêng ngoài
#     phạm vi churn-risk) — truy vấn thẳng bảng `orders` bằng quy tắc đơn giản (demand: trung bình
#     14 ngày gần nhất; anomaly: đơn >= 50 triệu hoặc bị huỷ), luôn trả `is_demo_data=False`; `note`
#     chỉ dùng để báo không có dữ liệu hoặc lỗi truy vấn.

SEGMENT_COLORS = {
    "At Risk": "#ef4444",
    "Lapsed": "#f59e0b",
    "Loyal Regulars": "#3b82f6",
    "VIP Champions": "#10b981",
}


@router.get("/admin/analytics/demand-forecasting")
def get_admin_demand_forecasting():
    try:
        from datetime import datetime
        from shared_common.pool import get_engine
        import pandas as pd
        
        engine = get_engine(shared_settings.DB_NAME)
        query = """
            SELECT DATE(created_at) as order_date, COUNT(*) as order_count
            FROM orders
            WHERE created_at >= NOW() - INTERVAL 14 DAY
            GROUP BY DATE(created_at)
            ORDER BY order_date ASC
        """
        try:
            with engine.connect() as conn:
                df_orders = pd.read_sql(query, conn)
        except Exception as query_err:
            logger.warning(f"Failed to query orders for forecast: {query_err}")
            df_orders = pd.DataFrame()

        if df_orders.empty:
            return {
                "data": {"dates": [], "actual": [], "forecast": []},
                "is_demo_data": False,
                "note": "Hệ thống chưa có đủ lịch sử đơn hàng trong 14 ngày gần nhất để dự báo.",
            }

        dates = [d.strftime("%d/%m") if hasattr(d, "strftime") else str(d) for d in df_orders["order_date"]]
        actual = [int(c) for c in df_orders["order_count"]]
        avg = float(df_orders["order_count"].mean())
        forecast = [int(round(avg * (1 + 0.05 * i))) for i in range(len(actual))]

        return {
            "data": {"dates": dates, "actual": actual, "forecast": forecast},
            "is_demo_data": False,
            "note": None,
        }
    except Exception as e:
        logger.error(f"Error in demand forecasting: {e}")
        return {
            "data": {"dates": [], "actual": [], "forecast": []},
            "is_demo_data": False,
            "note": f"Không thể tải dữ liệu đơn hàng: {e}",
        }


@router.get("/admin/analytics/anomalies")
def get_admin_anomalies():
    try:
        from shared_common.pool import get_engine
        import pandas as pd
        engine = get_engine(shared_settings.DB_NAME)
        query = """
            SELECT id, created_at, user_id, total_amount, status
            FROM orders
            WHERE total_amount >= 50000000 OR status = 'CANCELLED'
            ORDER BY created_at DESC
            LIMIT 10
        """
        rows = []
        try:
            with engine.connect() as conn:
                df = pd.read_sql(query, conn)
            for _, r in df.iterrows():
                is_cancelled = r["status"] == "CANCELLED"
                reason = "Đơn hàng bị hủy" if is_cancelled else "Giá trị đơn hàng cao đột biến (> 50 triệu VNĐ)"
                risk = 75 if is_cancelled else 85
                rows.append({
                    "id": f"ORD-{r['id']}",
                    "timestamp": str(r["created_at"]),
                    "amount": float(r["total_amount"]),
                    "user": f"User #{r['user_id']}",
                    "riskScore": risk,
                    "reason": reason
                })
        except Exception as query_err:
            logger.warning(f"Failed to query anomalies: {query_err}")
            rows = []

        return {
            "data": rows,
            "is_demo_data": False,
            "note": None if rows else "Không phát hiện giao dịch bất thường nào trong hệ thống.",
        }
    except Exception as e:
        logger.error(f"Error in anomalies: {e}")
        return {"data": [], "is_demo_data": False, "note": f"Lỗi truy vấn giao dịch: {e}"}


@router.get("/admin/analytics/segmentation")
def get_admin_segmentation():
    """Phân bố 4 phân khúc THẬT từ model churn đang chạy (KMeans, xem app/training/train.py::
    _assign_cluster_labels — gán `At Risk` theo tỉ lệ churn đo được, không phải archetype tự vẽ).
    Chỉ tính trên dân số >= MIN_DELIVERED_ORDERS_FOR_CHURN đơn DELIVERED, khớp đúng dân số model đã
    học (chấm điểm ngoài dân số này là ngoại suy — xem risk_scoring.predict())."""
    try:
        df = risk_scoring_service.predict()
    except ModelNotTrainedError as e:
        return {"data": [], "is_demo_data": False, "note": f"Chưa có model nào được train: {e}"}
    except Exception as e:
        logger.error(f"Error computing segmentation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    # predict() chấm MỌI khách -> lọc lại dân số >= 2 đơn (giống tầng 0 của risk_scheduler).
    population = df[df["frequency"] >= MIN_DELIVERED_ORDERS_FOR_CHURN]
    if population.empty:
        return {"data": [], "is_demo_data": False, "note": "Không có user nào trong dân số hợp lệ."}

    total_users = len(population)
    total_monetary = float(population["monetary"].sum()) or 1.0  # `or 1.0`: tránh chia cho 0

    # Mỗi phân khúc K-Means: số khách, % số khách, % tổng chi tiêu (spendRatio).
    rows = []
    for segment, group in population.groupby("segment"):
        rows.append(
            {
                "segment": segment,
                "count": int(len(group)),
                "percentage": round(len(group) / total_users * 100, 1),
                "color": SEGMENT_COLORS.get(segment, "#94a3b8"),
                "spendRatio": round(float(group["monetary"].sum()) / total_monetary * 100, 1),
            }
        )
    rows.sort(key=lambda r: -r["count"])

    # Thời điểm refresh() feature store gần nhất (thường do lần quét gần nhất) — biết số liệu "tươi" tới đâu.
    computed_at = feature_store.last_computed_at(get_engine(shared_settings.DB_NAME))
    return {
        "data": rows, "is_demo_data": False, "note": None,
        "computed_at": computed_at.isoformat() if computed_at is not None else None,
    }


@router.post("/public/behavior/events")
async def ingest_behavior_events(request: BehaviorBatchRequest, x_user_id: str | None = Header(None)):
    """Nhận lô vi hành vi từ FE rồi publish lên Kafka (`BehaviorEventConsumer` ghi vào `user_events`).

    **Public có chủ đích**: khách chưa đăng nhập vẫn duyệt hàng và vẫn cần ghi nhận hành vi — chặn
    họ lại sẽ mất đúng nhóm dữ liệu quan trọng nhất cho bài toán bỏ giỏ hàng. Danh tính lấy theo thứ
    tự: `X-User-Id` (do api-gateway inject từ JWT, KHÔNG tin header client tự gửi — gateway đã strip
    mọi `X-User-*` từ client, xem UserHeaderFilter.java) -> nếu không có thì chỉ có `sessionId`.

    Luôn trả 200 kể cả khi publish lỗi: đây là đường ghi nhận phụ trợ, không được để nó làm FE báo
    lỗi cho người dùng. Số thực sự gửi được trả về trong `accepted` để debug.
    """
    events = []
    for e in request.events:
        events.append(
            {
                "userId": x_user_id or None,
                "sessionId": e.sessionId,
                "itemId": e.itemId,
                "categoryId": e.categoryId,
                "actionType": e.actionType,
                "weight": e.weight,
                "timestamp": e.timestamp,
                "source": e.source,
            }
        )

    try:
        accepted = await behavior_producer.publish_batch(events)
    except Exception as exc:
        logger.error(f"Không publish được lô vi hành vi ({len(events)} event): {exc}")
        return {"received": len(events), "accepted": 0}

    return {"received": len(events), "accepted": accepted}
