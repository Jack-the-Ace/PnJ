"""공개 숙소 안내 → 앱별 근거와 출처. 합성 후기 분류는 오프라인 검사 전용이다.
[수업 기반] 01/01_basic.py 56~95행 목록·집합, 06/07 BERT 문맥기반 검색 의도 분석 셀 2.
[변경 이유] 문장 관련성이 높아도 시설을 보장할 수 없어서 출처·주체·긍정/부정을 별도로 검사한다.
"""
import re
from datetime import date


# 지점별로 대조한 169의 근거만 포함한다. 'OTT 8종'은 앱 종류를 알 수 없다.
NETFLIX = {
    "stay:mercure-magok": ("conditional", "호텔 FAQ", "개인 계정 로그인이 필요할 수 있어요.", None),
    "stay:infini": ("conditional", "NOL 객실 안내", "NOL은 개인 계정 사용을 안내해요.",
                    "https://nol.yanolja.com/stay/domestic/3001533"),
}
LABELS = {"official":"공식 안내", "conditional":"객실·조건별 안내", "experience":"시청 후기",
          "unknown":"호텔 문의 필요", "unavailable":"이용 불가 안내", "conflict":"안내가 달라 확인 필요"}


def citation(hotel):
    """169에서 객실 안내와 주소 출처가 다른 경우, 식음료·앱 정보의 출처만 따로 찾는다."""
    if hotel.id not in NETFLIX:
        return None, None
    _, source, _, url = NETFLIX[hotel.id]
    return source, url or hotel.source_url


def food_policy(hotel, label):
    """허가 범위가 다른 두 지점의 검토한 안내만 쓴다. 불가·변경 문구를 빈칸이 아니라서 통과시키지 않는다."""
    pickup = label == "배달 수령"
    text = hotel.delivery if pickup else hotel.dining
    if not text:
        return None
    if hotel.id == "stay:mercure-magok":
        if pickup and text == "배달 주문 후 로비나 지정 장소에서 직접 받아요. 객실 앞 전달은 제한될 수 있어요.":
            return text, "Collect deliveries at the lobby or designated area. Door delivery may be restricted."
        if not pickup and text == "호텔은 배달 음식 이용 시 냄새와 객실 오염에 유의하고 포장재를 정리해 달라고 안내해요.":
            return text, "The hotel asks guests to avoid odors and stains and clear away delivery packaging."
    if hotel.id == "stay:infini":
        if pickup and text == "NOL 안내에 따르면 배달 음식은 호텔 로비에서 직접 받아요.":
            return text, "NOL lists lobby pickup for deliveries."
        if not pickup and text == "NOL은 배달·포장 음식 취식을 허용하고 객실 내 조리는 금지한다고 안내해요.":
            return text, "NOL allows delivery and takeout meals but prohibits cooking in the room."
    return None


def facility(hotel):
    """169의 항목을 읽어 화면에 표시할 메타데이터만 돌려준다. 후기 자동 반영과 예약 확정은 하지 않는다."""
    status, source, account, url = NETFLIX.get(hotel.id, ("unknown", None, None, None))
    # 자료가 바뀌어 지원 중단·부정으로 바뀌었다면 과거의 긍정 판단을 유지하지 않는다.
    if not hotel.ott or "넷플릭스" not in hotel.ott or re.search(r"불가|종료|중단|미지원|않|안\s*됨|없음|미확인", hotel.ott):
        status, source, account, url = "unknown", None, None, None
    # 앱 안내와 계정 안내는 독립된 근거다. 예전 메타데이터가 원천 변경 후에도 남지 않게 한다.
    if hotel.account != account:
        account = None
    return {"status":status, "label":LABELS[status], "source":source,
            "url":(url or hotel.source_url) if source else None, "account":account,
            "checked":hotel.retrieved_at[:10] if source else None,
            "description":hotel.ott if source else "넷플릭스 이용 가능 여부는 호텔에 문의해 주세요."}


def review_signal(text):
    """연구용 한국어 예문 한 건 → 검토할 내용. 실제 고객 후기 수집·저장·자동 출시는 하지 않는다."""
    text = re.sub(r"\s+", "", text)
    if "넷플릭스" not in text:
        return "unrelated"
    if re.search(r"[?？]|되나요|있나요|가능한가|될까요|궁금", text):
        return "question"
    if re.search(r"대신|말고|유튜브만|안봤|보지않", text):
        return "unused"
    if re.search(r"안[됐되돼]|못[봤보]|안나|불가|없었|되지않", text):
        return "negative"
    if re.search(r"업그레이드|방을바|객실을바|특정객실", text):
        return "room_only"
    if re.search(r"봤|보았|시청했|보며|보고잤", text):
        return "personal" if re.search("아이디|계정|로그인", text) else "experience"
    return "unconfirmed"


def review_status(rows, hotel_id, room, since, official=None):
    """[추가 개념] 미래 검토용 필터. 허용 출처·지점·객실·날짜가 모두 맞는 근거만 후보로 둔다.
    since는 비교 실험에서 명시한 기준일이다. 후기 몇 건을 호텔 전체의 지원 또는 미지원으로 확대하지 않는다.
    """
    signals = set()
    for row in rows:
        if not room or row.get("permitted") is not True or row.get("hotel") != hotel_id or row.get("room") != room:
            continue
        try:
            written = date.fromisoformat(row["date"])
        except (KeyError, ValueError, TypeError):
            continue
        if since <= written <= date.today():
            signals.add(review_signal(row["text"]))
    seen = bool(signals.intersection({"personal", "experience"}))
    refused = "negative" in signals
    if (refused and (seen or official in {"official","conditional"})) or (seen and official == "unavailable"):
        return "conflict"
    if official in LABELS and official != "unknown":
        return official
    return "experience" if seen else "unknown"
