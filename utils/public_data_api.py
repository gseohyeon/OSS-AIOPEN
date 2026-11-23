from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote
import json
import xml.etree.ElementTree as ET

import requests


NUTRITION_URL = "https://api.data.go.kr/openapi/tn_pubr_public_nutri_info_api"
RESTAURANT_URL = "https://apis.data.go.kr/1741000/general_restaurants/info"


class PublicDataAPIError(RuntimeError):
    pass


@dataclass
class NutritionItem:
    food_name: str
    category: str
    serving_size: str
    energy_kcal: str
    carbohydrate_g: str
    protein_g: str
    fat_g: str
    sugar_g: str
    sodium_mg: str
    manufacturer: str
    source: str


@dataclass
class RestaurantItem:
    name: str
    road_address: str
    lot_address: str
    status: str
    business_type: str
    phone: str
    permit_date: str


def _normalize_service_key(service_key: str) -> str:
    """requests가 다시 URL 인코딩하므로 인코딩 키를 붙여넣어도 한 번 풀어 사용한다."""
    key = (service_key or "").strip()
    if "%" in key:
        try:
            key = unquote(key)
        except Exception:
            pass
    return key


def _xml_error_message(text: str) -> str | None:
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None

    candidates = [
        root.findtext(".//returnAuthMsg"),
        root.findtext(".//errMsg"),
        root.findtext(".//resultMsg"),
        root.findtext(".//cmmMsgHeader"),
    ]
    for value in candidates:
        if value and value.strip():
            return value.strip()
    return None


def _request_json(url: str, service_key: str, params: dict[str, Any], timeout: int = 10) -> dict:
    key = _normalize_service_key(service_key)
    if not key:
        raise PublicDataAPIError("공공데이터포털 인증키가 설정되지 않았습니다.")

    request_params = {"serviceKey": key, **params}
    try:
        response = requests.get(url, params=request_params, timeout=timeout)
    except requests.RequestException as exc:
        raise PublicDataAPIError(f"공공데이터 API 연결에 실패했습니다: {exc}") from exc

    if response.status_code != 200:
        detail = response.text[:400].strip()
        raise PublicDataAPIError(f"공공데이터 API HTTP 오류 ({response.status_code}): {detail}")

    try:
        data = response.json()
    except (json.JSONDecodeError, ValueError):
        message = _xml_error_message(response.text)
        if message:
            raise PublicDataAPIError(f"공공데이터 API 인증/요청 오류: {message}")
        raise PublicDataAPIError(
            "공공데이터 API가 JSON이 아닌 응답을 반환했습니다. 활용신청 승인 상태와 인증키를 확인해 주세요."
        )

    # 여러 공공데이터 API가 서로 다른 위치에 오류 코드를 둔다.
    header = data.get("response", {}).get("header") or data.get("header") or {}
    code = str(header.get("resultCode", header.get("resultCd", ""))).strip()
    message = str(header.get("resultMsg", header.get("resultMessage", ""))).strip()
    if code and code not in {"00", "0", "NORMAL_CODE", "INFO-000"}:
        raise PublicDataAPIError(f"공공데이터 API 오류 {code}: {message or '요청을 확인해 주세요.'}")

    return data


def _extract_items(data: dict) -> list[dict]:
    """공공데이터포털에서 자주 쓰는 JSON 구조들을 최대한 유연하게 처리한다."""
    roots: list[Any] = [data]
    if isinstance(data.get("response"), dict):
        roots.append(data["response"])
    if isinstance(data.get("body"), dict):
        roots.append(data["body"])
    if isinstance(data.get("response"), dict) and isinstance(data["response"].get("body"), dict):
        roots.append(data["response"]["body"])

    for root in roots:
        if not isinstance(root, dict):
            continue
        items = root.get("items")
        if isinstance(items, list):
            return [x for x in items if isinstance(x, dict)]
        if isinstance(items, dict):
            item = items.get("item")
            if isinstance(item, list):
                return [x for x in item if isinstance(x, dict)]
            if isinstance(item, dict):
                return [item]

        # 일부 표준 API는 item 키를 바로 반환한다.
        item = root.get("item")
        if isinstance(item, list):
            return [x for x in item if isinstance(x, dict)]
        if isinstance(item, dict):
            return [item]

    return []


def _first(row: dict, *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip() not in {"", "None", "nan"}:
            return str(value).strip()
    return ""


def search_nutrition(service_key: str, food_name: str, size: int = 10) -> list[NutritionItem]:
    food_name = (food_name or "").strip()
    if not food_name:
        raise PublicDataAPIError("검색할 음식명을 입력해 주세요.")

    size = max(1, min(int(size), 30))
    data = _request_json(
        NUTRITION_URL,
        service_key,
        {
            "pageNo": 1,
            "numOfRows": size,
            "type": "json",
            "foodNm": food_name,
        },
    )
    rows = _extract_items(data)

    results: list[NutritionItem] = []
    for row in rows:
        results.append(
            NutritionItem(
                food_name=_first(row, "foodNm", "FOOD_NM_KR", "food_name"),
                category=_first(row, "typeNm", "FOOD_CAT1_NM", "foodCategory"),
                serving_size=_first(row, "nutConSrtrQua", "SERVING_SIZE", "servingSize"),
                energy_kcal=_first(row, "enerc", "AMT_NUM1", "energy"),
                carbohydrate_g=_first(row, "chocdf", "AMT_NUM6", "carbohydrate"),
                protein_g=_first(row, "prot", "AMT_NUM3", "protein"),
                fat_g=_first(row, "fatce", "AMT_NUM4", "fat"),
                sugar_g=_first(row, "sugar", "AMT_NUM7", "sugars"),
                sodium_mg=_first(row, "nat", "AMT_NUM13", "sodium"),
                manufacturer=_first(row, "manufacNm", "MAKER_NM", "manufacturer"),
                source=_first(row, "srcNm", "SUB_REF_NAME", "sourceNm"),
            )
        )
    return results


def search_restaurants(
    service_key: str,
    address_keyword: str,
    business_name: str = "",
    size: int = 30,
) -> list[RestaurantItem]:
    address_keyword = (address_keyword or "").strip()
    business_name = (business_name or "").strip()
    if not address_keyword and not business_name:
        raise PublicDataAPIError("도로명주소 지역어 또는 음식점 이름 중 하나는 입력해 주세요.")

    size = max(1, min(int(size), 100))
    params: dict[str, Any] = {
        "pageNo": 1,
        "numOfRows": size,
        "returnType": "json",
    }
    if address_keyword:
        params["cond[ROAD_NM_ADDR::LIKE]"] = address_keyword
    if business_name:
        params["cond[BPLC_NM::LIKE]"] = business_name

    data = _request_json(RESTAURANT_URL, service_key, params)
    rows = _extract_items(data)

    results: list[RestaurantItem] = []
    for row in rows:
        results.append(
            RestaurantItem(
                name=_first(row, "BPLC_NM", "bplcNm", "businessName"),
                road_address=_first(row, "ROAD_NM_ADDR", "roadNmAddr", "roadAddress"),
                lot_address=_first(row, "LOTNO_ADDR", "LCTN_ADDR", "lotnoAddr", "address"),
                status=_first(row, "SALS_STTS_NM", "DTL_SALS_STTS_NM", "salsSttsNm", "status"),
                business_type=_first(row, "BZSTAT_SE_NM", "UPTAE_NM", "SNT_UPTAE_NM", "businessType"),
                phone=_first(row, "TELNO", "telno", "phone"),
                permit_date=_first(row, "LCPMT_YMD", "lcpmtymd", "permitDate"),
            )
        )
    return results
