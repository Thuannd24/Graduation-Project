"""TÓM TẮT (luồng B — chạy thật):
- Vai trò: gửi 1 sự kiện ChurnRiskDetectedEvent cho mỗi khách mà risk_scheduler đã chọn.
- Đầu vào: user_id, segment, dict `extra` (churnProbability, monetary, expectedLoss, riskRank...).
- Đầu ra: message JSON trên topic `user-risk-events`, key = user_id.
- Ai gọi: risk_scheduler.run_risk_scan. Ai nhận: PromotionKafkaConsumer.consumeUserRiskEvent (Java).

Publish sự kiện "phát hiện nguy cơ rời bỏ" lên Kafka để promotion-service tự kích hoạt
campaign (xem docs/AI/churn-risk-implementation-plan.md Phase 6-7). Consumer:
BE/promotion-service/.../event/consumer/PromotionKafkaConsumer.java.
"""
import json
import uuid
from datetime import datetime, timezone

from aiokafka import AIOKafkaProducer

from shared_common.config import shared_settings
from shared_common.contracts import TOPIC_USER_RISK_EVENTS
from shared_common.logger import get_logger

logger = get_logger(__name__)


class RiskEventProducer:
    def __init__(self):
        self._producer: AIOKafkaProducer | None = None

    async def start(self):
        # Gọi 1 lần lúc service khởi động (app/main.py lifespan).
        self._producer = AIOKafkaProducer(bootstrap_servers=shared_settings.KAFKA_BOOTSTRAP_SERVERS)
        await self._producer.start()
        logger.info(f"RiskEventProducer started, topic={TOPIC_USER_RISK_EVENTS}")

    async def stop(self):
        if self._producer:
            await self._producer.stop()
        logger.info("RiskEventProducer stopped")

    async def publish_churn_risk(self, user_id: str, segment: str, extra: dict) -> None:
        """Gửi 1 sự kiện và CHỜ Kafka xác nhận đã nhận (send_and_wait).

        `eventUniqueId = "{user_id}:{yyyyMMdd}"` — tận dụng cơ chế dedupe theo businessKey
        đã có sẵn ở CampaignTriggerService.java (bên Java), tránh trigger trùng trong cùng ngày
        nếu risk-scan chạy nhiều lần/ngày."""
        # Kết quả: mỗi khách tối đa 1 lần/ngày cho MỖI chiến dịch (khoá chống trùng bên Java gồm cả id chiến dịch).
        today = datetime.now(timezone.utc).strftime("%Y%m%d")  # ngày theo UTC (đổi ngày lúc 7h sáng giờ VN)
        event_unique_id = f"{user_id}:{today}"

        payload = {
            "eventId": str(uuid.uuid4()),
            "eventType": "ChurnRiskDetectedEvent",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "userId": str(user_id),
            "segment": segment,  # luôn là "At Risk" (tầng 1 của risk_scheduler đã lọc)
            "eventUniqueId": event_unique_id,
            **extra,  # churnProbability, daysSinceLastActivity, cartAbandonCount, monetary, expectedLoss, riskRank
        }

        await self._producer.send_and_wait(
            TOPIC_USER_RISK_EVENTS,
            key=str(user_id).encode("utf-8"),  # cùng khách -> cùng partition -> giữ thứ tự sự kiện
            value=json.dumps(payload).encode("utf-8"),
        )
        logger.info(f"Published ChurnRiskDetectedEvent userId={user_id} segment={segment} eventUniqueId={event_unique_id}")
