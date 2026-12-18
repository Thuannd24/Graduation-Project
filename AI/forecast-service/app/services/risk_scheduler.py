"""TÓM TẮT (luồng B — chạy thật):
- Vai trò: mỗi giờ chọn ra khách cần giữ chân rồi gửi sự kiện sang promotion-service.
- Phễu: refresh feature store -> predict -> tầng 0 (>= 2 đơn) -> tầng 1 (At Risk & P >= ngưỡng)
  -> tầng 2 (bỏ giỏ trong 24h) -> tầng 3 (xếp theo expected_loss, cắt ngân sách) -> Kafka.
- Đầu ra: sự kiện ChurnRiskDetectedEvent (topic user-risk-events) + dict số khách còn lại sau từng tầng.
- Ai gọi: lịch APScheduler (bật trong app/main.py lifespan) và POST /risk/trigger-scan (chạy tay).
- KHÔNG đọc chiến dịch: promotion-service tự tìm chiến dịch đang bật khi nhận sự kiện.

Chạy risk-scan định kỳ: predict (không refit) → lọc user "At Risk" + xác suất churn vượt
ngưỡng → CHỈ publish cho user nào thực sự vừa bỏ giỏ hàng gần đây (rule tầng 2, xem Context trong
docs/AI/churn-risk-implementation-plan.md — AI quyết định segment/xác suất, rule quyết định
thời điểm). `max_instances=1` bắt buộc để tránh 2 lần scan chồng nhau nếu 1 lần chạy > interval.
"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from starlette.concurrency import run_in_threadpool

from app.core.config import forecast_settings
from app.kafka.risk_producer import RiskEventProducer
from app.services.risk_scoring import ModelNotTrainedError, effective_threshold, risk_scoring_service
from app.training.labels import MIN_DELIVERED_ORDERS_FOR_CHURN
from shared_common.config import shared_settings
from shared_common.features import feature_store
from shared_common.features.behavior import has_recent_abandoned_cart
from shared_common.logger import get_logger
from shared_common.pool import get_engine

logger = get_logger(__name__)

# Phải trùng tên nhãn train.py gán cho cụm rủi ro nhất (AT_RISK_LABEL); lệch là tầng 1 không còn ai.
AT_RISK_SEGMENT = "At Risk"


class RiskScheduler:
    def __init__(self, risk_producer: RiskEventProducer):
        self._scheduler = AsyncIOScheduler()
        self._risk_producer = risk_producer

    def start(self):
        """Đăng ký job quét lặp lại mỗi RISK_SCAN_INTERVAL_HOURS giờ (mặc định 1). Gọi 1 lần lúc service khởi động."""
        self._scheduler.add_job(
            self.run_risk_scan,
            "interval",
            hours=forecast_settings.RISK_SCAN_INTERVAL_HOURS,
            id="risk_scan_job",
            max_instances=1,  # lần quét trước chưa xong thì không chạy chồng lần mới
        )
        self._scheduler.start()
        logger.info(
            f"RiskScheduler started, interval={forecast_settings.RISK_SCAN_INTERVAL_HOURS}h"
        )

    def shutdown(self):
        self._scheduler.shutdown(wait=False)

    def _compute_selection(self) -> dict:
        """Làm gì: refresh đặc trưng + predict + lọc 4 tầng. Trả dict gồm `selected` (DataFrame khách
        được chọn, đã xếp hạng) và số khách còn lại sau từng tầng; chưa có model thì status=SKIPPED.

        Toàn bộ phần ĐỒNG BỘ (DB/pandas, có thể mất vài phút trên dữ liệu thật) — tách riêng để
        chạy qua `run_in_threadpool`, KHÔNG được gọi trực tiếp trong coroutine. Lý do: hàm async gốc
        chạy code đồng bộ kéo dài chặn luôn asyncio event loop, khiến consumer Kafka nền
        (`behavior_consumer`, chạy trên cùng loop) bỏ lỡ heartbeat và văng lỗi nội bộ của aiokafka
        (`'<' not supported between instances of 'int' and 'Timestamp'`) — lỗi này không liên quan gì
        tới logic risk-scan, đã xác nhận bằng cách tái hiện y hệt luồng tính toán trong 1 script độc
        lập (không có event loop/Kafka song song) thì chạy sạch, không lỗi. Xem churn-risk-log.md
        mục 2026-10-06.

        Thứ tự BẮT BUỘC: lọc đủ điều kiện -> XẾP HẠNG theo tổn thất kỳ vọng -> cắt theo ngân sách.
        Không được cắt ngân sách trước khi lọc: cắt trước thì các suất voucher rơi vào user rồi bị
        rule thời điểm loại, lãng phí ngân sách. Lọc trước rồi mới xếp hạng thì N suất luôn về đúng
        N người đáng cứu nhất trong số thực sự đủ điều kiện.
        """
        try:
            # Tính lại feature store TRƯỚC khi chấm điểm, đúng chu kỳ scan — đây là nơi "làm mới
            # dữ liệu" cho toàn bộ chu kỳ tiếp theo (admin endpoint gọi predict() giữa 2 lần scan
            # sẽ đọc lại đúng bản vừa refresh ở đây, không tự tính SQL chậm). Xem feature_store.py.
            engine = get_engine(shared_settings.DB_NAME)
            feature_store.refresh(engine)
            df = risk_scoring_service.predict()  # mọi khách + segment, churn_probability, expected_loss
        except ModelNotTrainedError as e:
            # Chưa train model -> bỏ qua lần quét này, không báo lỗi.
            return {"status": "SKIPPED", "reason": str(e)}

        if df.empty:
            return {
                "status": "SUCCESS", "selected": None,
                "scored_users": 0, "in_population": 0, "at_risk_candidates": 0, "eligible": 0,
            }

        # Tầng 0 — dân số hợp lệ: phải KHỚP dân số đã huấn luyện (>= MIN_DELIVERED_ORDERS_FOR_CHURN
        # đơn DELIVERED). Model chỉ học trên nhóm này, chấm điểm nhóm khác là NGOẠI SUY. Cũng đúng về
        # nghĩa kinh doanh: chỉ "cứu" được khách từng mua; khách chưa mua thuộc bài toán onboarding.
        population = df[df["frequency"] >= MIN_DELIVERED_ORDERS_FOR_CHURN]

        # Tầng 1 — AI: segment (KMeans) + xác suất churn (Logistic Regression) vượt ngưỡng.
        # Ngưỡng lấy qua effective_threshold() chứ KHÔNG đọc thẳng config: ngưỡng cấu hình được tune
        # trên thang xác suất đã hiệu chỉnh, gặp model cũ chưa hiệu chỉnh thì phải tự lùi về legacy.
        # Vì tầng này bắt buộc segment == "At Risk", mọi sự kiện gửi đi đều mang segment "At Risk".
        threshold, calibrated = effective_threshold()
        candidates = population[
            (population["segment"] == AT_RISK_SEGMENT)
            & (population["churn_probability"] >= threshold)
        ]

        # Tầng 2 — rule: chỉ đúng thời điểm (vừa bỏ giỏ hàng gần đây).
        # Mỗi ứng viên 1 truy vấn SQL: có thêm giỏ trong 24h gần đây mà chưa đặt đơn không. Mốc là NOW()
        # thật -> dữ liệu đã đóng băng (REES46 trong DB dời ngày về 2026-05-03..2026-10-01) sẽ ra 0 khách ở tầng này.
        engine = get_engine(shared_settings.DB_NAME)
        eligible_ids = [
            user_id
            for user_id in candidates.index
            if has_recent_abandoned_cart(
                engine, user_id, within_hours=forecast_settings.RISK_ABANDON_GRACE_HOURS
            )
        ]
        eligible = candidates.loc[eligible_ids]

        # Tầng 3 — xếp hạng theo TỔN THẤT KỲ VỌNG rồi cắt theo ngân sách.
        ranked = eligible.sort_values("expected_loss", ascending=False)
        budget = forecast_settings.RISK_MAX_VOUCHERS_PER_SCAN  # mặc định 50; 0 = không giới hạn
        selected = ranked.head(budget) if budget > 0 else ranked

        return {
            "status": "SUCCESS", "selected": selected,
            "scored_users": int(len(df)), "in_population": int(len(population)),
            "at_risk_candidates": int(len(candidates)), "eligible": int(len(eligible)),
            "ranked_count": int(len(ranked)), "threshold": threshold, "calibrated": calibrated,
            "budget": budget,
        }

    async def run_risk_scan(self) -> dict:
        """Làm gì: chạy _compute_selection rồi gửi 1 sự kiện Kafka cho mỗi khách được chọn. Trả dict
        thống kê; `published` = số sự kiện đã gửi, KHÔNG phải số voucher thật (chiến dịch bên
        promotion-service mới quyết định phát gì, không có chiến dịch đang bật thì không ai nhận)."""
        # Phần tính toán đồng bộ và lâu -> chạy trong thread riêng để không chặn event loop
        # (consumer Kafka hành vi chạy chung loop này).
        computed = await run_in_threadpool(self._compute_selection)
        if computed["status"] == "SKIPPED":
            logger.warning(f"Risk scan skipped: {computed['reason']}")
            return computed

        if computed["selected"] is None:  # không có khách nào để chấm
            return {
                "status": "SUCCESS",
                "scored_users": 0,
                "in_population": 0,
                "at_risk_candidates": 0,
                "eligible": 0,
                "published": 0,
            }

        selected = computed["selected"]
        threshold, calibrated = computed["threshold"], computed["calibrated"]
        budget = computed["budget"]
        published = 0
        # rank = thứ hạng theo expected_loss (1 = đáng giữ nhất), gửi kèm thành riskRank.
        for rank, (user_id, row) in enumerate(selected.iterrows(), start=1):
            await self._risk_producer.publish_churn_risk(
                user_id,
                row["segment"],
                {
                    "churnProbability": float(row["churn_probability"]),
                    "daysSinceLastActivity": float(row["days_since_last_activity"]),
                    "cartAbandonCount": float(row["cart_abandon_count"]),
                    # 3 field dưới để BPMN phân nhánh được theo GIÁ TRỊ khách hàng, không chỉ theo
                    # xác suất (vd tổn thất kỳ vọng cao -> voucher lớn, thấp -> chỉ email nhắc).
                    "monetary": float(row["monetary"]),
                    "expectedLoss": float(row["expected_loss"]),
                    "riskRank": rank,
                },
            )
            published += 1

        # Số khách đủ điều kiện nhưng bị cắt vì vượt ngân sách.
        skipped_by_budget = int(computed["ranked_count"] - len(selected))
        logger.info(
            f"Risk scan done: {computed['scored_users']} user chấm điểm -> {computed['in_population']} "
            f"trong dân số hợp lệ (>= {MIN_DELIVERED_ORDERS_FOR_CHURN} đơn DELIVERED) -> "
            f"{computed['at_risk_candidates']} at-risk -> {computed['eligible']} đủ điều kiện "
            f"(có bỏ giỏ hàng trong {forecast_settings.RISK_ABANDON_GRACE_HOURS}h) -> {published} published "
            f"(ngân sách {budget or 'không giới hạn'}, bỏ qua {skipped_by_budget} người xếp sau) "
            f"[ngưỡng={threshold}, model đã hiệu chỉnh={calibrated}]"
        )
        return {
            "status": "SUCCESS",
            "scored_users": computed["scored_users"],
            "in_population": computed["in_population"],
            "at_risk_candidates": computed["at_risk_candidates"],
            "eligible": computed["eligible"],
            "published": published,
            "skipped_by_budget": skipped_by_budget,
            "threshold_used": threshold,
            "model_calibrated": calibrated,
        }
