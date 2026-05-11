# dashboard/router.py
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

INTENT_KEYWORDS = {
    "battery": ["배터리", "충전", "전력", "battery", "charge"],
    "idle": ["미사용", "안 쓰", "대기", "idle", "unused"],
    "running": ["운행", "사용중", "운영", "running", "active"],
    "summary": ["상태", "현황", "요약", "전체", "overview"],
    "urgent": ["긴급", "위급", "문제", "urgent", "critical"],
    "violation": ["위반", "경고", "벌금", "헬멧", "2인", "넘어짐", "난폭", "violation", "alert", "penalty"],
    "sensor": ["센서", "감지", "탐지", "sensor", "detection"],
    "ride": ["탑승", "이용", "주행", "ride", "trip"],
}


def classify_intent(message: str) -> str:
    """
    메시지 의도 분류
    """
    msg = message.lower().strip()
    
    if not msg:
        return "general"
    
    scores = {}
    for intent, keywords in INTENT_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in msg)
        if score > 0:
            scores[intent] = score
    
    if scores:
        best = max(scores, key=scores.get)
        logger.info(f"의도 분류: {best}")
        return best
    
    return "general"


def build_context(intent: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """
    의도별 컨텍스트 구성 (status, urgent 제외)
    """
    total = data.get("total", 0)
    running = data.get("running", 0)
    idle = data.get("idle", 0)
    battery_low = data.get("battery_low", 0)
    
    if intent == "battery":
        return {"total": total, "battery_low": battery_low}
    
    elif intent == "idle":
        return {"total": total, "idle": idle, "running": running}
    
    elif intent == "running":
        return {"total": total, "running": running}
    
    elif intent == "violation":
        return {
            "total_violations": data.get("total_violations", 0),
            "helmet_violations": data.get("helmet_violations", 0),
            "dual_violations": data.get("dual_violations", 0),
            "fallen_violations": data.get("fallen_violations", 0),
            "reckless_violations": data.get("reckless_violations", 0),  # 난폭 운전 추가
            "most_common_violation": data.get("most_common_violation"),
            "active_alerts": data.get("active_alerts", 0),
            "unpaid_penalties": data.get("unpaid_penalties", 0),
        }
    
    elif intent == "sensor":
        return {
            "recent_helmet_detections": data.get("recent_helmet_detections", 0),
            "recent_fall_detections": data.get("recent_fall_detections", 0),
        }
    
    elif intent == "ride":
        return {
            "total": total,
            "active_rides": data.get("active_rides", 0),
            "completed_rides_today": data.get("completed_rides_today", 0),
            "avg_ride_minutes": data.get("avg_ride_minutes", 0),
        }
    
    else:  # summary, urgent, general
        return {
            "total": total,
            "running": running,
            "idle": idle,
            "battery_low": battery_low,
            "total_violations": data.get("total_violations", 0),
            "most_common_violation": data.get("most_common_violation"),
            "active_alerts": data.get("active_alerts", 0),
        }


def get_valid_keys_for_intent(intent: str) -> List[str]:
    """
    의도별 허용 키 목록
    """
    if intent == "battery":
        return ["battery_low_exists", "battery_all_normal", "battery_critical", "no_data"]
    
    elif intent == "idle":
        return ["high_idle_rate", "normal_idle_rate", "all_in_use", "no_data"]
    
    elif intent == "running":
        return ["high_utilization", "normal_utilization", "low_utilization", "no_data"]
    
    elif intent == "urgent":
        return ["critical_issues", "warnings_exist", "all_normal", "no_data"]
    
    elif intent == "violation":
        return [
            "high_violations",
            "helmet_most_common",
            "dual_most_common",
            "fallen_most_common",
            "reckless_most_common",  # 난폭 운전 추가
            "no_violations",
            "unpaid_penalties_exist",
            "no_data"
        ]
    
    elif intent == "sensor":
        return [
            "helmet_detections_high",
            "fall_detections_high",
            "sensors_normal",
            "no_data"
        ]
    
    elif intent == "ride":
        return [
            "high_usage",
            "normal_usage",
            "low_usage",
            "no_data"
        ]
    
    else:
        return ["operational_normal", "operational_warnings", "operational_critical", "no_data"]