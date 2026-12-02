import os
import re
import math
import html
from pathlib import Path
from urllib.parse import unquote, quote

import requests
import pandas as pd
import streamlit as st
import plotly.express as px
from dotenv import load_dotenv


# ==========================================
# 1. 페이지 기본 설정
# ==========================================

st.set_page_config(
    page_title="K-TRAVEL | 대한민국 여행 가이드",
    page_icon="🌏",
    layout="wide"
)

load_dotenv(Path(__file__).resolve().parent / ".env")

API_KEY = os.getenv("datakey")

if not API_KEY:
    try:
        API_KEY = st.secrets["datakey"]
    except Exception:
        API_KEY = None

BASE_URL = "https://apis.data.go.kr/B551011/KorService2"


# ==========================================
# 2. 지역 및 관광 유형 설정
# ==========================================

AREAS = {
    "전국": "",
    "서울": "1",
    "인천": "2",
    "대전": "3",
    "대구": "4",
    "광주": "5",
    "부산": "6",
    "울산": "7",
    "세종": "8",
    "경기도": "31",
    "강원특별자치도": "32",
    "충청북도": "33",
    "충청남도": "34",
    "경상북도": "35",
    "경상남도": "36",
    "전북특별자치도": "37",
    "전라남도": "38",
    "제주특별자치도": "39"
}

TYPES = {
    "전체": "",
    "관광명소": "12",
    "문화시설": "14",
    "축제·행사": "15",
    "여행코스": "25",
    "레포츠": "28",
    "숙박": "32",
    "쇼핑": "38",
    "맛집": "39"
}

AREA_NAMES = {
    v: k for k, v in AREAS.items() if v
}

TYPE_NAMES = {
    v: k for k, v in TYPES.items() if v
}


# ==========================================
# 3. 웹사이트 디자인 CSS
# ==========================================

st.markdown("""
<style>

.block-container {
    max-width: 1350px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}

.hero {
    background: linear-gradient(
        120deg,
        #103F46,
        #168AAD,
        #52B69A
    );
    padding: 65px 25px;
    border-radius: 22px;
    text-align: center;
    color: white;
    margin-bottom: 25px;
}

.hero h1 {
    font-size: 46px;
    font-weight: 800;
    color: white;
    margin-bottom: 10px;
}

.hero p {
    font-size: 19px;
    color: #E8FFFF;
}

.brand {
    font-size: 30px;
    color: #168AAD;
    font-weight: 800;
}

div.stButton > button {
    border-radius: 10px;
    min-height: 42px;
    font-weight: 600;
}

div[data-testid="stMetric"] {
    border: 1px solid #B8D8D8;
    padding: 15px;
    border-radius: 15px;
}

div[data-testid="stImage"] img {
    border-radius: 12px;
}

div[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 16px;
}

.footer {
    text-align: center;
    color: #888888;
    font-size: 13px;
    padding: 30px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# 4. 세션 상태 설정
# ==========================================

DEFAULT_STATE = {
    "page": "홈",
    "region": "전국",
    "category": "관광명소",
    "keyword": "",
    "favorites": {},
    "selected_place": None
}

for name, value in DEFAULT_STATE.items():
    if name not in st.session_state:
        st.session_state[name] = value


# ==========================================
# 5. 공통 함수
# ==========================================

def clean_text(value):
    if value is None:
        return ""

    text = str(value)

    text = re.sub(
        r"<br\s*/?>",
        "\n",
        text,
        flags=re.IGNORECASE
    )

    text = re.sub(r"<[^>]+>", "", text)

    return html.unescape(text).strip()


def change_page(page):
    st.session_state["page"] = page


def open_region(region):
    st.session_state["region"] = region
    st.session_state["category"] = "관광명소"
    st.session_state["keyword"] = ""
    change_page("여행 검색")


def open_category(category):
    st.session_state["category"] = category
    st.session_state["keyword"] = ""
    change_page("여행 검색")


def open_detail(place):
    st.session_state["selected_place"] = place
    change_page("상세 정보")


def toggle_favorite(place):

    place_id = str(place.get("contentid", ""))

    if not place_id:
        return

    favorites = st.session_state["favorites"]

    if place_id in favorites:
        del favorites[place_id]
    else:
        favorites[place_id] = place


# ==========================================
# 6. 관광공사 Open API 호출
# ==========================================

@st.cache_data(ttl=1800, show_spinner=False)
def request_api(service, params, api_key):

    url = f"{BASE_URL}/{service}"

    query = {
        "serviceKey": unquote(api_key),
        "MobileOS": "ETC",
        "MobileApp": "KTRAVEL",
        "_type": "json"
    }

    query.update(params)

    try:

        response = requests.get(
            url,
            params=query,
            timeout=20
        )

        if response.status_code != 200:
            return [], 0, (
                f"API 연결 오류: HTTP "
                f"{response.status_code}"
            )

        try:
            result = response.json()

        except ValueError:
            return [], 0, (
                "JSON 응답 오류입니다. "
                "API 인증키와 활용신청 상태를 확인하세요."
            )

        data = result.get("response", {})
        header = data.get("header", {})

        result_code = str(
            header.get("resultCode", "")
        )

        if result_code not in ("0000", "00", "0"):
            return [], 0, header.get(
                "resultMsg",
                "API 응답 오류"
            )

        body = data.get("body", {})

        items = body.get("items") or {}

        total_count = int(
            body.get("totalCount", 0) or 0
        )

        if not isinstance(items, dict):
            return [], total_count, None

        records = items.get("item", [])

        if isinstance(records, dict):
            records = [records]

        if not isinstance(records, list):
            records = []

        return records, total_count, None

    except requests.exceptions.Timeout:
        return [], 0, "API 응답 시간이 초과되었습니다."

    except requests.exceptions.RequestException:
        return [], 0, "API 서버 연결에 실패했습니다."

    except (ValueError, TypeError):
        return [], 0, "API 데이터 형식 오류입니다."


# ==========================================
# 7. 지역 및 키워드 검색
# ==========================================

def search_places(region, category,
                  keyword="", page=1, rows=12):

    params = {
        "numOfRows": rows,
        "pageNo": page,
        "arrange": "A"
    }

    area_code = AREAS.get(region, "")
    type_code = TYPES.get(category, "")

    if area_code:
        params["areaCode"] = area_code

    if type_code:
        params["contentTypeId"] = type_code

    if keyword.strip():

        service = "searchKeyword2"
        params["keyword"] = keyword.strip()

    else:
        service = "areaBasedList2"

    return request_api(
        service,
        params,
        API_KEY
    )


# ==========================================
# 8. 관광지 이미지 표시
# ==========================================

def show_image(place):

    image_url = (
        place.get("firstimage")
        or place.get("firstimage2")
        or ""
    )

    if str(image_url).startswith(
        ("https://", "http://")
    ):

        st.image(
            image_url,
            use_container_width=True
        )

    else:

        st.markdown("""
        <div style="
            background:#E7F2F2;
            padding:45px 10px;
            border-radius:12px;
            text-align:center;
            color:#52796F;
            font-size:17px;">
            🌿 등록된 이미지 없음
        </div>
        """, unsafe_allow_html=True)


# ==========================================
# 9. 관광지 카드
# ==========================================

def place_card(place, prefix="card"):

    place_id = str(
        place.get("contentid", "")
    )

    title = clean_text(
        place.get("title", "관광정보")
    )

    category = TYPE_NAMES.get(
        str(place.get("contenttypeid", "")),
        "관광정보"
    )

    address = clean_text(
        place.get("addr1", "")
    )

    with st.container(border=True):

        show_image(place)

        st.subheader(title)

        st.caption(f"📍 {address or '주소 정보 없음'}")

        st.write(f"분류 : {category}")

        col1, col2 = st.columns([3, 1])

        with col1:

            st.button(
                "상세 정보 보기",
                key=f"{prefix}_detail_{place_id}",
                use_container_width=True,
                on_click=open_detail,
                args=(place,)
            )

        with col2:

            saved = (
                place_id
                in st.session_state["favorites"]
            )

            st.button(
                "❤️" if saved else "🤍",
                key=f"{prefix}_save_{place_id}",
                use_container_width=True,
                on_click=toggle_favorite,
                args=(place,)
            )


def show_cards(records, prefix="list"):

    if not records:
        st.info("표시할 관광정보가 없습니다.")
        return

    unique = {}

    for record in records:

        place_id = str(
            record.get("contentid", "")
        )

        if place_id:
            unique[place_id] = record

    records = list(unique.values())

    for start in range(0, len(records), 3):

        cols = st.columns(3)

        for col, record in zip(
            cols,
            records[start:start + 3]
        ):

            with col:
                place_card(record, prefix)


# ==========================================
# 10. 홈페이지
# ==========================================

def home_page():

    st.markdown("""
    <div class="hero">
        <h1>대한민국, 어디로 떠나볼까요?</h1>
        <p>당신만의 특별한 한국 여행을 시작하세요.</p>
        <p>Discover Your Korea</p>
    </div>
    """, unsafe_allow_html=True)

    with st.form("home_search"):

        col1, col2, col3 = st.columns([2, 1, 1])

        with col1:

            keyword = st.text_input(
                "여행지 검색",
                placeholder="예: 해운대, 경복궁, 제주"
            )

        with col2:

            region = st.selectbox(
                "여행 지역",
                list(AREAS.keys())
            )

        with col3:

            category = st.selectbox(
                "관광 유형",
                list(TYPES.keys())
            )

        submitted = st.form_submit_button(
            "🔍 여행 정보 검색",
            use_container_width=True,
            type="primary"
        )

        if submitted:

            st.session_state["keyword"] = keyword
            st.session_state["region"] = region
            st.session_state["category"] = category

            change_page("여행 검색")
            st.rerun()

    st.divider()

    st.subheader("어떤 여행을 원하시나요?")

    categories = [
        ("🏛️ 관광명소", "관광명소"),
        ("🍜 맛집", "맛집"),
        ("🏨 숙박", "숙박"),
        ("🛍️ 쇼핑", "쇼핑"),
        ("🎉 축제·행사", "축제·행사"),
        ("🗺️ 여행코스", "여행코스")
    ]

    cols = st.columns(6)

    for col, (label, value) in zip(cols, categories):

        with col:

            st.button(
                label,
                key=f"home_category_{value}",
                use_container_width=True,
                on_click=open_category,
                args=(value,)
            )

    st.divider()

    st.subheader("어디로 떠나고 싶으세요?")
    st.caption("대한민국 대표 여행 지역")

    featured_regions = [
        (
            "서울",
            "SEOUL",
            "전통과 현대가 공존하는 도시"
        ),
        (
            "부산",
            "BUSAN",
            "아름다운 바다와 미식 여행"
        ),
        (
            "제주특별자치도",
            "JEJU",
            "자연 속에서 즐기는 힐링 여행"
        ),
        (
            "강원특별자치도",
            "GANGWON",
            "산과 바다가 함께하는 여행"
        ),
        (
            "경상북도",
            "GYEONGBUK",
            "한국의 역사와 문화유산"
        ),
        (
            "전북특별자치도",
            "JEONBUK",
            "전통문화와 특별한 미식 여행"
        )
    ]

    for start in range(0, len(featured_regions), 3):

        cols = st.columns(3)

        for col, info in zip(
            cols,
            featured_regions[start:start + 3]
        ):

            region, english, description = info

            with col:

                with st.container(border=True):

                    records, _, error = search_places(
                        region,
                        "관광명소",
                        rows=10
                    )

                    photo = next(
                        (
                            item for item in records
                            if item.get("firstimage")
                            or item.get("firstimage2")
                        ),
                        {}
                    )

                    show_image(photo)

                    st.markdown(
                        f"### {region} | {english}"
                    )

                    st.write(description)

                    st.button(
                        f"{region} 여행하기 →",
                        key=f"region_{region}",
                        use_container_width=True,
                        on_click=open_region,
                        args=(region,)
                    )

    st.divider()

    st.subheader("✨ 전국 관광명소 둘러보기")

    records, _, error = search_places(
        "전국",
        "관광명소",
        rows=6
    )

    if error:
        st.warning(error)
    else:
        show_cards(records, "home_featured")

    st.divider()

    st.subheader("나만의 특별한 여행을 계획하세요")

    st.write(
        "마음에 드는 관광지를 저장하고 "
        "나만의 여행 일정을 만들어보세요."
    )

    st.button(
        "🗓️ 나의 여행 계획 만들기",
        use_container_width=True,
        type="primary",
        on_click=change_page,
        args=("나의 여행",)
    )


# ==========================================
# 11. 여행 검색 페이지
# ==========================================

def search_page():

    st.title("🔍 전국 여행 정보 검색")

    with st.form("tour_search"):

        col1, col2, col3 = st.columns([1, 1, 2])

        with col1:

            area_list = list(AREAS.keys())

            region = st.selectbox(
                "여행 지역",
                area_list,
                index=area_list.index(
                    st.session_state["region"]
                )
            )

        with col2:

            type_list = list(TYPES.keys())

            category = st.selectbox(
                "관광 유형",
                type_list,
                index=type_list.index(
                    st.session_state["category"]
                )
            )

        with col3:

            keyword = st.text_input(
                "검색어",
                value=st.session_state["keyword"],
                placeholder="관광지 또는 음식점 이름"
            )

        submitted = st.form_submit_button(
            "검색하기",
            use_container_width=True,
            type="primary"
        )

        if submitted:

            st.session_state["region"] = region
            st.session_state["category"] = category
            st.session_state["keyword"] = keyword

    region = st.session_state["region"]
    category = st.session_state["category"]
    keyword = st.session_state["keyword"]

    records, total, error = search_places(
        region,
        category,
        keyword,
        page=1,
        rows=12
    )

    if error:
        st.error(error)
        return

    if not records:
        st.warning("검색 결과가 없습니다.")
        return

    st.success(
        f"{region} / {category} : "
        f"총 {total:,}개의 여행 정보를 찾았습니다."
    )

    max_page = max(1, math.ceil(total / 12))

    page = st.number_input(
        "페이지 선택",
        min_value=1,
        max_value=max_page,
        value=1,
        step=1,
        key=f"page_{region}_{category}_{keyword}"
    )

    if page != 1:

        records, _, error = search_places(
            region,
            category,
            keyword,
            page=int(page),
            rows=12
        )

        if error:
            st.error(error)
            return

    st.caption(f"현재 페이지 : {page} / {max_page}")

    show_cards(records, "search")

    st.divider()

    st.subheader("검색 결과 지도")
    show_map(records)


# ==========================================
# 12. 관광지 상세 정보
# ==========================================

INTRO_FIELDS = {
    "usetime": "이용시간",
    "restdate": "쉬는 날",
    "infocenter": "문의 및 안내",
    "parking": "주차시설",
    "expguide": "체험 안내",
    "useseason": "이용시기",
    "usefee": "이용요금",
    "usetimeculture": "이용시간",
    "restdateculture": "쉬는 날",
    "infocenterculture": "문의 및 안내",
    "parkingculture": "주차시설",
    "opentimefood": "영업시간",
    "restdatefood": "휴무일",
    "firstmenu": "대표 메뉴",
    "treatmenu": "취급 메뉴",
    "parkingfood": "주차시설",
    "infocenterfood": "문의전화",
    "checkintime": "체크인",
    "checkouttime": "체크아웃",
    "roomcount": "객실 수",
    "parkinglodging": "주차시설",
    "reservationlodging": "예약 안내",
    "infocenterlodging": "문의전화",
    "eventstartdate": "행사 시작일",
    "eventenddate": "행사 종료일",
    "eventplace": "행사 장소",
    "playtime": "공연시간",
    "usetimefestival": "이용요금",
    "opentime": "영업시간",
    "restDateshopping": "휴무일",
    "restdateshopping": "휴무일",
    "saleitem": "판매 품목",
    "infocentershopping": "문의전화"
}


def detail_page():

    place = st.session_state["selected_place"]

    if not place:
        st.info("먼저 관광지를 선택해주세요.")
        return

    st.button(
        "← 여행 검색으로 돌아가기",
        on_click=change_page,
        args=("여행 검색",)
    )

    content_id = str(
        place.get("contentid", "")
    )

    type_id = str(
        place.get("contenttypeid", "")
    )

    common, _, common_error = request_api(
        "detailCommon2",
        {
            "contentId": content_id
        },
        API_KEY
    )

    intro = []
    intro_error = None

    if type_id:

        intro, _, intro_error = request_api(
            "detailIntro2",
            {
                "contentId": content_id,
                "contentTypeId": type_id
            },
            API_KEY
        )

    detail = place.copy()

    if common:
        detail.update(common[0])

    if common_error:
        st.warning(
            "상세 정보 조회: " + common_error
        )

    st.title(
        clean_text(detail.get("title", "관광정보"))
    )

    col1, col2 = st.columns([1, 1])

    with col1:
        show_image(detail)

    with col2:

        st.subheader("관광지 기본 정보")

        st.write(
            "📍 주소 : "
            + clean_text(detail.get("addr1", "정보 없음"))
        )

        st.write(
            "📞 전화번호 : "
            + (
                clean_text(detail.get("tel"))
                or "등록된 정보 없음"
            )
        )

        category = TYPE_NAMES.get(
            type_id,
            "관광정보"
        )

        st.write(f"🏷️ 관광 유형 : {category}")

        address = clean_text(
            detail.get("addr1", "")
        )

        map_keyword = quote(
            clean_text(detail.get("title", ""))
            + " "
            + address
        )

        st.link_button(
            "📍 네이버 지도에서 보기",
            f"https://map.naver.com/p/search/{map_keyword}",
            use_container_width=True
        )

        saved = (
            content_id
            in st.session_state["favorites"]
        )

        st.button(
            "❤️ 저장 취소" if saved
            else "🤍 나의 여행에 저장",
            use_container_width=True,
            key=f"detail_save_{content_id}",
            on_click=toggle_favorite,
            args=(place,)
        )

    st.divider()

    st.subheader("관광지 소개")

    overview = clean_text(
        detail.get("overview", "")
    )

    st.write(
        overview or "등록된 소개 정보가 없습니다."
    )

    st.divider()

    st.subheader("이용 안내")

    if intro_error:
        st.warning(intro_error)

    if intro:

        info = intro[0]

        rows = []

        for field, label in INTRO_FIELDS.items():

            value = clean_text(
                info.get(field, "")
            )

            if value:
                rows.append({
                    "항목": label,
                    "상세 내용": value
                })

        if rows:

            st.dataframe(
                pd.DataFrame(rows),
                hide_index=True,
                use_container_width=True
            )

        else:
            st.info("등록된 이용 안내가 없습니다.")

    else:
        st.info("추가 이용 정보가 없습니다.")

    st.divider()

    st.subheader("관광지 사진")

    if st.button("📷 사진 더 보기"):

        images, _, error = request_api(
            "detailImage2",
            {
                "contentId": content_id,
                "imageYN": "Y",
                "numOfRows": 9,
                "pageNo": 1
            },
            API_KEY
        )

        if error:
            st.warning(error)

        elif not images:
            st.info("추가 사진이 없습니다.")

        else:

            for start in range(0, len(images), 3):

                cols = st.columns(3)

                for col, item in zip(
                    cols,
                    images[start:start + 3]
                ):

                    image_url = (
                        item.get("originimgurl")
                        or item.get("smallimageurl")
                        or ""
                    )

                    with col:

                        if image_url.startswith(
                            ("http://", "https://")
                        ):

                            st.image(
                                image_url,
                                use_container_width=True
                            )

    st.divider()

    st.subheader("관광지 위치")
    show_map([detail])

    st.divider()

    nearby_page(detail)


# ==========================================
# 13. 주변 관광정보
# ==========================================

def nearby_page(place):

    st.subheader("📍 주변 여행 정보")

    try:

        x = float(place.get("mapx", ""))
        y = float(place.get("mapy", ""))

        if not (124 <= x <= 132 and 32 <= y <= 39):
            raise ValueError

    except (ValueError, TypeError):

        st.info(
            "위치 정보가 없어 주변 검색을 "
            "이용할 수 없습니다."
        )

        return

    categories = {
        "🍜 주변 맛집": "39",
        "🏨 주변 숙박": "32",
        "🏛️ 주변 관광지": "12"
    }

    selected = st.radio(
        "주변 관광 유형",
        list(categories.keys()),
        horizontal=True
    )

    radius = st.selectbox(
        "검색 반경",
        [1000, 3000, 5000, 10000],
        index=1,
        format_func=lambda value:
            f"{value / 1000:g} km"
    )

    if st.button(
        "주변 정보 검색",
        type="primary",
        use_container_width=True
    ):

        params = {
            "mapX": x,
            "mapY": y,
            "radius": radius,
            "contentTypeId": categories[selected],
            "numOfRows": 6,
            "pageNo": 1,
            "arrange": "E"
        }

        records, _, error = request_api(
            "locationBasedList2",
            params,
            API_KEY
        )

        st.session_state["nearby_result"] = {
            "id": str(place.get("contentid")),
            "records": records,
            "error": error,
            "category": selected
        }

    result = st.session_state.get(
        "nearby_result", {}
    )

    if result.get("id") == str(
        place.get("contentid")
    ):

        if result.get("error"):
            st.error(result["error"])

        else:

            st.caption(
                f"검색 결과 : {result['category']}"
            )

            records = [
                item for item in result["records"]
                if str(item.get("contentid"))
                != str(place.get("contentid"))
            ]

            show_cards(records, "nearby")
            show_map(records)


# ==========================================
# 14. 지도 표시
# ==========================================

def show_map(records):

    if not records:
        return

    df = pd.DataFrame(records)

    if not {"mapx", "mapy"}.issubset(df.columns):
        st.info("위치 정보가 없습니다.")
        return

    map_df = pd.DataFrame({

        "lat": pd.to_numeric(
            df["mapy"], errors="coerce"
        ),

        "lon": pd.to_numeric(
            df["mapx"], errors="coerce"
        )
    })

    map_df = map_df.dropna()

    map_df = map_df[
        map_df["lat"].between(32, 39)
        & map_df["lon"].between(124, 132)
    ]

    if map_df.empty:
        st.info("유효한 지도 좌표가 없습니다.")
        return

    st.map(
        map_df,
        use_container_width=True
    )

    st.caption(
        f"총 {len(map_df)}개의 위치가 표시되었습니다."
    )


# ==========================================
# 15. 전국 관광 지도 페이지
# ==========================================

def map_page():

    st.title("🗺️ 대한민국 관광 지도")

    col1, col2 = st.columns(2)

    with col1:

        region = st.selectbox(
            "지역 선택",
            list(AREAS.keys()),
            key="map_region"
        )

    with col2:

        category = st.selectbox(
            "관광 유형",
            list(TYPES.keys()),
            key="map_category"
        )

    records, total, error = search_places(
        region,
        category,
        rows=100
    )

    if error:
        st.error(error)
        return

    st.write(f"전체 검색 결과 : {total:,}개")

    st.caption("최대 100개의 관광정보를 표시합니다.")

    show_map(records)

    st.subheader("지도 속 여행지")

    if records:

        df = pd.DataFrame(records)

        columns = [
            col for col in ["title", "addr1", "tel"]
            if col in df.columns
        ]

        st.dataframe(
            df[columns].rename(columns={
                "title": "관광지명",
                "addr1": "주소",
                "tel": "전화번호"
            }),
            hide_index=True,
            use_container_width=True
        )


# ==========================================
# 16. 나의 여행 및 여행 일정
# ==========================================

def my_trip_page():

    st.title("❤️ 나의 여행")

    favorites = list(
        st.session_state["favorites"].values()
    )

    st.metric(
        "저장된 여행지",
        f"{len(favorites)}개"
    )

    if not favorites:

        st.info(
            "관광정보에서 하트 버튼을 눌러 "
            "여행지를 저장해주세요."
        )

        st.button(
            "여행지 찾으러 가기",
            on_click=change_page,
            args=("여행 검색",)
        )

        return

    show_cards(favorites, "favorites")

    st.divider()

    st.subheader("나만의 여행 일정 만들기")

    days = st.selectbox(
        "여행 기간",
        [1, 2, 3, 4, 5, 6, 7],
        index=2,
        format_func=lambda day:
            "당일치기" if day == 1
            else f"{day - 1}박 {day}일"
    )

    place_dict = {
        str(item["contentid"]): item
        for item in favorites
    }

    selected_ids = st.multiselect(
        "여행 일정에 포함할 장소",
        list(place_dict.keys()),
        default=list(place_dict.keys()),
        format_func=lambda value:
            clean_text(
                place_dict[value].get("title", "")
            )
    )

    if st.button(
        "🗓️ 여행 일정 생성",
        type="primary",
        use_container_width=True
    ):

        if not selected_ids:

            st.warning("여행지를 선택해주세요.")

        else:

            plan = []

            per_day = math.ceil(
                len(selected_ids) / days
            )

            for i, place_id in enumerate(selected_ids):

                item = place_dict[place_id]

                day = min(
                    i // per_day + 1,
                    days
                )

                plan.append({
                    "일차": f"DAY {day}",
                    "여행지": clean_text(
                        item.get("title")
                    ),
                    "주소": clean_text(
                        item.get("addr1")
                    )
                })

            st.session_state["travel_plan"] = plan

    plan = st.session_state.get("travel_plan", [])

    if plan:

        df = pd.DataFrame(plan)

        for day, group in df.groupby(
            "일차",
            sort=False
        ):

            with st.container(border=True):

                st.subheader(day)

                for i, (_, row) in enumerate(
                    group.iterrows(), start=1
                ):

                    st.write(
                        f"{i}. {row['여행지']}"
                    )

                    st.caption(row["주소"])

        st.download_button(
            "여행 일정 다운로드",
            data=df.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="my_travel_plan.csv",
            mime="text/csv"
        )

    st.caption(
        "여행 일정은 선택한 관광지를 순서대로 "
        "날짜별로 배분한 추천 일정입니다. "
        "실제 이동시간 및 운영시간은 별도로 확인하세요."
    )

    st.divider()

    st.subheader("저장된 여행지 지도")
    show_map(favorites)

    st.caption(
        "저장 정보는 현재 브라우저 세션에서 유지됩니다."
    )


# ==========================================
# 17. 관광 데이터 분석
# ==========================================

def analysis_page():

    st.title("📊 전국 관광 데이터 분석")

    col1, col2 = st.columns(2)

    with col1:

        region = st.selectbox(
            "분석 지역",
            list(AREAS.keys()),
            key="analysis_region"
        )

    with col2:

        limit = st.selectbox(
            "최대 수집 데이터 수",
            [100, 300, 500, 1000],
            index=1
        )

    if st.button(
        "데이터 수집 및 분석",
        type="primary",
        use_container_width=True
    ):

        records = []
        total = 0
        error = None

        with st.spinner("관광 데이터를 수집하고 있습니다."):

            for page in range(
                1,
                math.ceil(limit / 100) + 1
            ):

                items, total, error = search_places(
                    region,
                    "전체",
                    page=page,
                    rows=100
                )

                if error or not items:
                    break

                records.extend(items)

                if len(records) >= total:
                    break

        if error:

            st.error(error)

        elif records:

            st.session_state["analysis_data"] = records[:limit]
            st.session_state["analysis_total"] = total
            st.session_state["analysis_area"] = region

        else:
            st.warning("분석할 데이터가 없습니다.")

    records = st.session_state.get(
        "analysis_data", []
    )

    if not records:

        st.info(
            "분석 버튼을 눌러 관광 데이터를 수집하세요."
        )

        return

    df = pd.DataFrame(records)

    required = [
        "contentid",
        "title",
        "areacode",
        "contenttypeid",
        "addr1",
        "firstimage"
    ]

    for column in required:

        if column not in df.columns:
            df[column] = ""

    missing_count = int(
        df[required]
        .replace("", pd.NA)
        .isna()
        .sum()
        .sum()
    )

    duplicate_count = int(
        df.duplicated(
            subset=["contentid"]
        ).sum()
    )

    df = df.drop_duplicates(
        subset=["contentid"]
    ).copy()

    df["지역"] = (
        df["areacode"]
        .astype(str)
        .map(AREA_NAMES)
        .fillna("기타")
    )

    df["관광 유형"] = (
        df["contenttypeid"]
        .astype(str)
        .map(TYPE_NAMES)
        .fillna("기타")
    )

    st.caption(
        "분석 지역 : "
        + st.session_state.get("analysis_area", "")
    )

    st.subheader("데이터 기본 정보")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("수집된 데이터", len(df))
    c2.metric("결측값", missing_count)
    c3.metric("중복 데이터", duplicate_count)
    c4.metric("관광 유형 수", df["관광 유형"].nunique())

    st.subheader("관광 데이터 시각화")

    col1, col2 = st.columns(2)

    with col1:

        st.markdown("#### 지역별 관광정보 분포")

        st.bar_chart(
            df["지역"].value_counts()
        )

    with col2:

        st.markdown("#### 관광 유형별 분포")

        st.bar_chart(
            df["관광 유형"].value_counts()
        )

    st.subheader("지역별 관광 유형 교차 분석")

    summary = pd.crosstab(
        df["지역"],
        df["관광 유형"]
    )

    st.dataframe(
        summary,
        use_container_width=True
    )

    st.subheader("전체 수집 데이터")

    table = df[
        ["title", "지역", "관광 유형", "addr1"]
    ].rename(columns={
        "title": "관광지명",
        "addr1": "주소"
    })

    st.dataframe(
        table,
        hide_index=True,
        use_container_width=True
    )

    st.download_button(
        "CSV 데이터 다운로드",
        data=table.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="korea_tourism_analysis.csv",
        mime="text/csv"
    )

    st.caption(
        "본 통계는 API에서 수집한 일부 데이터를 "
        "기준으로 하며 전국 전체 관광시설 수 또는 "
        "관광객 수를 의미하지 않습니다."
    )

# ==========================================
# 여행 예산 계산 및 분석
# ==========================================

def budget_page():

    st.title("💰 여행 예산 계산 및 분석")

    st.write(
        "여행 기간과 인원에 따른 "
        "예상 여행 비용을 계산합니다."
    )

    # 여행 유형별 기본 예상 단가
    travel_prices = {
        "절약형": {
            "hotel": 50000,
            "food": 25000,
            "tour": 10000
        },

        "일반형": {
            "hotel": 90000,
            "food": 40000,
            "tour": 20000
        },

        "프리미엄형": {
            "hotel": 150000,
            "food": 60000,
            "tour": 30000
        }
    }

    col1, col2 = st.columns(2)

    with col1:

        people = st.number_input(
            "여행 인원",
            min_value=1,
            max_value=30,
            value=2,
            step=1
        )

        days = st.slider(
            "여행 기간 (일)",
            min_value=1,
            max_value=14,
            value=3
        )

        budget = st.number_input(
            "전체 여행 예산 (원)",
            min_value=0,
            value=600000,
            step=50000
        )

    with col2:

        travel_type = st.selectbox(
            "여행 유형",
            [
                "절약형",
                "일반형",
                "프리미엄형"
            ],
            index=1
        )

        transport = st.selectbox(
            "교통수단",
            [
                "대중교통",
                "택시",
                "렌터카"
            ]
        )

        rooms = st.number_input(
            "숙박 객실 수",
            min_value=1,
            max_value=30,
            value=math.ceil(people / 2),
            step=1,
            key=f"budget_rooms_{people}"
        )

    nights = days - 1

    st.caption(
        f"여행 일정 : {nights}박 {days}일 / "
        f"{people}명 / 객실 {rooms}개"
    )

    # 교통수단별 하루 예상 비용
    transport_prices = {
        "대중교통": people * 10000,
        "택시": math.ceil(people / 4) * 60000,
        "렌터카": math.ceil(people / 5) * 100000
    }

    prices = travel_prices[travel_type]

    st.divider()

    # ======================================
    # 예상 단가 설정
    # ======================================

    st.subheader("예상 단가 설정")

    st.caption(
        "여행 유형에 따른 기본 단가입니다. "
        "실제 여행 계획에 맞게 수정할 수 있습니다."
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        hotel_price = st.number_input(
            "1박 객실비",
            min_value=0,
            value=prices["hotel"],
            step=10000,
            key=f"hotel_{travel_type}"
        )

    with c2:

        food_price = st.number_input(
            "1인 하루 식비",
            min_value=0,
            value=prices["food"],
            step=5000,
            key=f"food_{travel_type}"
        )

    with c3:

        tour_price = st.number_input(
            "1인 하루 관광비",
            min_value=0,
            value=prices["tour"],
            step=5000,
            key=f"tour_{travel_type}"
        )

    with c4:

        transport_price = st.number_input(
            "전체 하루 교통비",
            min_value=0,
            value=transport_prices[transport],
            step=5000,
            key=f"transport_{transport}_{people}"
        )

    # ======================================
    # 여행 예상 비용 계산
    # ======================================

    hotel_cost = hotel_price * rooms * nights

    food_cost = food_price * people * days

    tour_cost = tour_price * people * days

    transport_cost = transport_price * days

    total_cost = (
        hotel_cost
        + food_cost
        + tour_cost
        + transport_cost
    )

    cost_per_person = total_cost / people

    remaining_budget = budget - total_cost

    st.divider()

    # ======================================
    # 여행 예산 결과 표시
    # ======================================

    m1, m2, m3 = st.columns(3)

    m1.metric(
        "예상 총비용",
        f"₩{total_cost:,.0f}"
    )

    m2.metric(
        "1인당 예상 비용",
        f"₩{cost_per_person:,.0f}"
    )

    m3.metric(
        "남은 예산",
        f"₩{remaining_budget:,.0f}"
    )

    if remaining_budget > 0:

        st.success(
            f"예산이 "
            f"{remaining_budget:,.0f}원 "
            f"남았습니다."
        )

    elif remaining_budget == 0:

        st.info(
            "예상 비용과 여행 예산이 같습니다."
        )

    else:

        st.error(
            f"예산이 "
            f"{abs(remaining_budget):,.0f}원 "
            f"부족합니다."
        )

    # ======================================
    # Pandas 데이터프레임 생성
    # ======================================

    cost_df = pd.DataFrame({

        "항목": [
            "숙박비",
            "식비",
            "교통비",
            "관광비"
        ],

        "비용": [
            hotel_cost,
            food_cost,
            transport_cost,
            tour_cost
        ]
    })

    if total_cost > 0:

        cost_df["비율(%)"] = (
            cost_df["비용"]
            / total_cost
            * 100
        ).round(2)

    else:

        cost_df["비율(%)"] = 0.0

    # ======================================
    # 여행 비용 시각화
    # ======================================

    st.divider()

    graph1, graph2 = st.columns(2)

    colors = {
        "숙박비": "#96C7EF",
        "식비": "#2962B8",
        "교통비": "#F3ADAD",
        "관광비": "#EF4035"
    }

    with graph1:

        st.subheader("여행 비용 구성")

        if total_cost > 0:

            pie_fig = px.pie(
                cost_df,
                names="항목",
                values="비용",
                hole=0.5,
                color="항목",
                color_discrete_map=colors
            )

            pie_fig.update_traces(
                textposition="inside",
                textinfo="percent"
            )

            pie_fig.update_layout(
                height=400,
                margin=dict(
                    t=20,
                    b=20,
                    l=20,
                    r=20
                ),
                legend_title_text=""
            )

            pie_fig.add_annotation(
                text=f"₩{total_cost:,.0f}",
                x=0.5,
                y=0.5,
                showarrow=False,
                font_size=16
            )

            st.plotly_chart(
                pie_fig,
                use_container_width=True
            )

        else:

            st.info(
                "표시할 여행 비용이 없습니다."
            )

    with graph2:

        st.subheader("항목별 예상 비용")

        bar_fig = px.bar(
            cost_df,
            x="항목",
            y="비용",
            color="항목",
            color_discrete_map=colors,
            text_auto=",.0f"
        )

        bar_fig.update_layout(
            height=400,
            xaxis_title="비용 항목",
            yaxis_title="예상 비용 (원)",
            showlegend=False,
            margin=dict(
                t=20,
                b=20,
                l=20,
                r=20
            )
        )

        bar_fig.update_yaxes(
            tickformat=","
        )

        st.plotly_chart(
            bar_fig,
            use_container_width=True
        )

    # ======================================
    # 상세 비용 분석표
    # ======================================

    st.divider()

    st.subheader("상세 여행 비용 분석")

    detail_df = pd.DataFrame({

        "항목": [
            "숙박비",
            "식비",
            "교통비",
            "관광비"
        ],

        "계산 방법": [
            f"{hotel_price:,}원 × "
            f"{rooms}객실 × {nights}박",

            f"{food_price:,}원 × "
            f"{people}명 × {days}일",

            f"{transport_price:,}원 × "
            f"{days}일",

            f"{tour_price:,}원 × "
            f"{people}명 × {days}일"
        ],

        "예상 비용 (원)": [
            hotel_cost,
            food_cost,
            transport_cost,
            tour_cost
        ],

        "비율(%)": cost_df["비율(%)"]
    })

    st.dataframe(
        detail_df,
        use_container_width=True,
        hide_index=True
    )

    # ======================================
    # 예산 절약 추천
    # ======================================

    st.subheader("💡 여행 예산 추천")

    if remaining_budget < 0:

        st.warning(
            "현재 설정한 여행 예산을 "
            "초과하였습니다."
        )

        st.write(
            "- 숙박시설의 객실 단가를 낮춰보세요."
        )

        st.write(
            "- 택시 대신 대중교통을 이용해보세요."
        )

        st.write(
            "- 무료 관광명소를 방문해보세요."
        )

        st.write(
            "- 여행 기간 또는 식비를 조정해보세요."
        )

    else:

        st.success(
            "현재 예산으로 여행 계획을 "
            "진행할 수 있습니다."
        )

        st.write(
            "남은 예산은 쇼핑, 기념품, "
            "추가 체험활동 등에 활용할 수 있습니다."
        )

    # ======================================
    # CSV 다운로드
    # ======================================

    st.download_button(

        label="📥 여행 예산 분석 다운로드",

        data=detail_df.to_csv(
            index=False
        ).encode("utf-8-sig"),

        file_name="travel_budget.csv",

        mime="text/csv",

        use_container_width=True
    )

    st.caption(
        "※ 비용은 사용자가 설정한 예상 단가를 "
        "기준으로 계산됩니다. "
        "실시간 예약 가격이 아니며 "
        "항공료, 장거리 이동비, 쇼핑비 등은 "
        "별도로 계산해야 합니다."
    )

    

# ==========================================
# 18. 프로젝트 설명
# ==========================================

def about_page():

    st.title("프로젝트 소개")

    st.markdown("""
    ### K-TRAVEL 대한민국 여행 가이드

    본 프로젝트는 한국관광공사의 공공데이터
    Open API를 활용하여 국내외 관광객에게
    대한민국의 관광정보를 제공하기 위해
    제작되었습니다.

    #### 주요 기능

    - 전국 지역별 관광정보 검색
    - 관광명소, 음식점, 숙박시설 조회
    - 관광지 상세 정보 제공
    - 주변 관광시설 및 지도 검색
    - 관심 여행지 저장
    - 개인 여행 일정 생성
    - 관광 데이터 통계 분석 및 시각화

    #### 사용 기술

    - Python
    - Streamlit
    - Pandas
    - Requests
    - Open API
    - GitHub

    #### 데이터 출처

    한국관광공사 국문 관광정보 서비스
    """)

    st.link_button(
        "공공데이터포털",
        "https://www.data.go.kr/data/15101578/openapi.do"
    )

    st.link_button(
        "대한민국 구석구석",
        "https://korean.visitkorea.or.kr/"
    )


# ==========================================
# 19. 메인 페이지 및 메뉴
# ==========================================

def main():

    st.markdown(
        '<div class="brand">🌏 K-TRAVEL</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "대한민국 전국 관광정보 및 여행 가이드"
    )

    if not API_KEY:

        st.error(
            "API 인증키를 찾을 수 없습니다. "
            ".env 파일의 datakey를 확인해주세요."
        )

        st.stop()

    with st.sidebar:

        st.title("🌏 K-TRAVEL")

        st.caption("대한민국 여행 가이드")

        
        menu = [
            ("🏠 홈", "홈"),
            ("🔍 여행 검색", "여행 검색"),
            ("🏛️ 관광명소", "관광명소"),
            ("🍜 맛집", "맛집"),
            ("🏨 숙박", "숙박"),
            ("🎉 축제·행사", "축제·행사"),
            ("🗺️ 관광 지도", "관광 지도"),
            ("❤️ 나의 여행", "나의 여행"),
            ("💰 여행 예산 계산", "여행 예산 계산"),
            ("📊 데이터 분석", "데이터 분석"),
            ("ℹ️ 프로젝트 소개", "프로젝트 소개")
        ]


        for label, page in menu:

            if page in [
                "관광명소",
                "맛집",
                "숙박",
                "축제·행사"
            ]:

                st.button(
                    label,
                    key=f"menu_{page}",
                    use_container_width=True,
                    on_click=open_category,
                    args=(page,)
                )

            else:

                st.button(
                    label,
                    key=f"menu_{page}",
                    use_container_width=True,
                    on_click=change_page,
                    args=(page,)
                )

        st.divider()

        st.write(
            f"❤️ 저장된 여행지 : "
            f"{len(st.session_state['favorites'])}개"
        )

        st.info(
            "데이터 제공\n\n"
            "한국관광공사 Open API"
        )

    page = st.session_state["page"]

    if page == "홈":
        home_page()

    elif page == "여행 검색":
        search_page()

    elif page == "상세 정보":
        detail_page()

    
    elif page == "나의 여행":
        my_trip_page()

    elif page == "여행 예산 계산":
        budget_page()

    elif page == "데이터 분석":
        analysis_page()

    elif page == "프로젝트 소개":
        about_page()


    elif page == "프로젝트 소개":
        about_page()

    st.divider()

    st.markdown("""
    <div class="footer">
        K-TRAVEL | 대한민국 여행 가이드<br>
        Data Source : 한국관광공사 TourAPI<br>
        Python · Streamlit · Pandas · Open API
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
