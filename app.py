from urllib.parse import unquote
import requests
import streamlit as st

# 1. 페이지 기본 설정
st.set_page_config(
    page_title="대한민국 지역별 관광정보 뷰어",
    page_icon="🗺️",
    layout="wide",
)

# 지역 코드 매핑 (한국관광공사 KorService2 기준)
AREA_CODES = {
    "서울": "1",
    "인천": "2",
    "대전": "3",
    "대구": "4",
    "광주": "5",
    "부산": "6",
    "울산": "7",
    "세종": "8",
    "경기": "31",
    "강원": "32",
    "충북": "33",
    "충남": "34",
    "경북": "35",
    "경남": "36",
    "전북": "37",
    "전남": "38",
    "제주": "39",
}

# 관광 타입 코드 매핑
CONTENT_TYPES = {
    "전체": "",
    "관광지": "12",
    "문화시설": "14",
    "축제/공연/행사": "15",
    "레포츠": "28",
    "숙박": "32",
    "쇼핑": "38",
    "음식점": "39",
}

# 정렬 기준 (O, Q는 대표 이미지가 있는 항목 우선 정렬)
SORT_OPTIONS = {
    "수정일순 (이미지 우선)": "Q",
    "제목순 (이미지 우선)": "O",
    "수정일순 (전체)": "C",
    "제목순 (전체)": "A",
}

API_URL = "https://apis.data.go.kr/B551011/KorService2/areaBasedList2"


def get_api_key() -> str:
    """st.secrets에서 API Key를 안전하게 불러옵니다."""
    try:
        raw_key = st.secrets["DATA_GO_KR_API_KEY"]
        return unquote(raw_key.strip())
    except KeyError:
        st.error(
            "API Key가 설정되지 않았습니다. "
            "로컬은 `.streamlit/secrets.toml`, 배포 환경은 Streamlit Cloud의 Secrets 설정에 "
            "`DATA_GO_KR_API_KEY`를 등록해 주세요."
        )
        st.stop()


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_tour_list(area_code: str, content_type_id: str, arrange: str, num_of_rows: int, page_no: int):
    """한국관광공사 지역기반 관광정보 API를 호출합니다."""
    params = {
        "serviceKey": get_api_key(),
        "MobileOS": "ETC",
        "MobileApp": "TourViewerApp",
        "_type": "json",
        "areaCode": area_code,
        "arrange": arrange,
        "numOfRows": num_of_rows,
        "pageNo": page_no,
    }
    if content_type_id:
        params["contentTypeId"] = content_type_id

    response = requests.get(API_URL, params=params, timeout=15)
    response.raise_for_status()

    data = response.json()
    header = data.get("response", {}).get("header", {})
    if header.get("resultCode") != "0000":
        raise ValueError(f"API 오류 ({header.get('resultCode')}): {header.get('resultMsg')}")

    body = data.get("response", {}).get("body", {})
    total_count = body.get("totalCount", 0)
    items_wrapper = body.get("items", "")

    if not items_wrapper or not isinstance(items_wrapper, dict):
        return [], total_count

    items = items_wrapper.get("item", [])
    if isinstance(items, dict):
        items = [items]

    return items, total_count


def to_https(url: str) -> str:
    """HTTPS 배포 환경에서 이미지가 깨지지 않도록 프로토콜을 변환합니다."""
    if not url:
        return ""
    return url.replace("http://", "https://")


# 2. 상단 헤더 및 필터 UI
st.title("🗺️ 지역별 관광정보 이미지 뷰어")
st.caption("공공데이터포털 · 한국관광공사 국문 관광정보 서비스(KorService2) 연동")

with st.container(border=True):
    col1, col2, col3, col4 = st.columns([1.2, 1.2, 1.4, 1])

    with col1:
        selected_area = st.selectbox("지역 선택", list(AREA_CODES.keys()), index=0)
    with col2:
        selected_type = st.selectbox("관광 유형", list(CONTENT_TYPES.keys()), index=0)
    with col3:
        selected_sort = st.selectbox("정렬 기준", list(SORT_OPTIONS.keys()), index=0)
    with col4:
        num_of_rows = st.selectbox("표시 개수", [9, 12, 18, 24], index=1)

    opt_col1, opt_col2 = st.columns([1, 2])
    with opt_col1:
        only_with_image = st.checkbox("이미지가 있는 항목만 표시", value=True)
    with opt_col2:
        page_no = st.number_input("페이지 번호", min_value=1, value=1, step=1)

# 3. API 호출 및 하단 시각화 목록 뷰 표출
try:
    with st.spinner(f"'{selected_area}' 관광정보를 불러오는 중..."):
        items, total_count = fetch_tour_list(
            area_code=AREA_CODES[selected_area],
            content_type_id=CONTENT_TYPES[selected_type],
            arrange=SORT_OPTIONS[selected_sort],
            num_of_rows=num_of_rows,
            page_no=int(page_no),
        )

    if only_with_image:
        items = [item for item in items if item.get("firstimage") or item.get("firstimage2")]

    st.divider()
    st.subheader(f"📍 {selected_area} 관광정보 목록 (전체 {total_count:,}건 중 {len(items)}건 표시)")

    if not items:
        st.info("조건에 맞는 관광정보가 없습니다. 필터를 변경하거나 다른 페이지를 선택해 보세요.")
    else:
        # 3열 카드 그리드 뷰 구성
        cols_per_row = 3
        for idx in range(0, len(items), cols_per_row):
            row_items = items[idx : idx + cols_per_row]
            cols = st.columns(cols_per_row)

            for col, item in zip(cols, row_items):
                with col:
                    with st.container(border=True):
                        img_url = to_https(item.get("firstimage") or item.get("firstimage2") or "")
                        title = item.get("title", "제목 없음")
                        addr1 = item.get("addr1", "주소 정보 없음")
                        addr2 = item.get("addr2", "")
                        tel = item.get("tel", "")

                        if img_url:
                            st.image(img_url, use_container_width=True)
                        else:
                            st.markdown(
                                "<div style='height:180px; display:flex; align-items:center; "
                                "justify-content:center; background-color:#f0f2f6; color:#888; "
                                "border-radius:6px; margin-bottom:8px;'>이미지 없음</div>",
                                unsafe_allow_html=True,
                            )

                        st.markdown(f"**{title}**")
                        st.caption(f"📌 {addr1} {addr2}".strip())
                        if tel:
                            st.caption(f"📞 {tel}")

except requests.exceptions.RequestException as e:
    st.error(f"네트워크 통신 오류가 발생했습니다: {e}")
except Exception as e:
    st.error(f"데이터를 불러오는 중 오류가 발생했습니다: {e}")