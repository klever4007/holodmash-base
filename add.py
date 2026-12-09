# ==================== НАЧАЛО ЧАСТИ 1 ИЗ 5 ====================
import re
import uuid
import time
import sqlite3
import base64
from io import BytesIO
from datetime import datetime, date, timedelta
import streamlit as st
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment

DB_FILE = "storage.db"
LOCK_TIMEOUT = 600

STATUS_COLORS = {
    "Хороший / В работе": ("#E3EFE8", "E3EFE8"),
    "Надо позвонить": ("#F5EEDB", "F5EEDB"),
    "Плохой / Отказ": ("#F4E3E3", "F4E3E3"),
    "Непонятно / Новый": ("#ECEFF3", "ECEFF3"),
}

CATEGORIES = ["Чиллеры", "Спиральное оборудование", "Транспортеры", "Другое"]

def init_db():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False, timeout=15)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fio TEXT, city TEXT, company TEXT, phone TEXT, email TEXT,
            tkp TEXT, need TEXT, notes TEXT, status_color TEXT,
            category TEXT, call_date TEXT, image_url TEXT, created_at TEXT,
            locked_by TEXT, locked_at REAL
        )
    """)
    for col, ctype in [("phone", "TEXT"), ("tkp", "TEXT"), ("status_color", "TEXT"),
                       ("category", "TEXT"), ("call_date", "TEXT"), ("locked_by", "TEXT"), ("locked_at", "REAL")]:
        try:
            cursor.execute(f"ALTER TABLE contacts ADD COLUMN {col} {ctype}")
        except sqlite3.OperationalError:
            pass
    conn.commit()
    return conn, cursor

def normalize_phone(text):
    digits = re.sub(r"\D", "", str(text or ""))
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return digits[1:]
    return digits

def parse_call_date(val):
    s = str(val or "").strip()
    if not s or s.lower() in ("none", "nan"):
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    return None

def detect_status(notes_str, need_str, tkp_str):
    txt = f"{notes_str} {need_str}".lower()
    if any(w in txt for w in ["не сможем", "не делаем", "не надо", "китай", "неприятный", "забил", "не влазим"]):
        return "Плохой / Отказ"
    if any(w in txt for w in ["позвонить", "набрать", "январ", "весной", "не взял", "не дозвонился", "созвон", "вторник", "квартал"]):
        return "Надо позвонить"
    if any(w in txt for w in ["продали", "купили", "приобрел", "хороший", "ткп", "сделал", "меряют"]) or str(tkp_str).strip():
        return "Хороший / В работе"
    return "Непонятно / Новый"

def export_to_excel_bytes(df):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="База ХолодМаш")
        ws = writer.sheets["База ХолодМаш"]
        header_fill = PatternFill(start_color="2B547E", end_color="2B547E", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        for col_idx in range(1, len(df.columns) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
        status_col_idx = list(df.columns).index("Статус") + 1
        for r_idx in range(2, len(df) + 2):
            st_val = ws.cell(row=r_idx, column=status_col_idx).value
            hex_c = STATUS_COLORS.get(st_val, ("#FFFFFF", "FFFFFF"))[1]
            fill = PatternFill(start_color=hex_c, end_color=hex_c, fill_type="solid")
            for c_idx in range(1, len(df.columns) + 1):
                c = ws.cell(row=r_idx, column=c_idx)
                c.fill = fill
                c.alignment = Alignment(wrap_text=True, vertical="top")
    return output.getvalue()
# ==================== КОНЕЦ ЧАСТИ 1 ИЗ 5 ====================

# ==================== НАЧАЛО ЧАСТИ 2 ИЗ 7 ====================
from PIL import Image, ImageDraw

def make_favicon():
    img = Image.new("RGBA", (64, 64), (39, 56, 112, 255))
    draw = ImageDraw.Draw(img)
    draw.polygon([(6, 50), (21, 31), (29, 39), (44, 14), (58, 50)], fill=(255, 255, 255, 255))
    draw.polygon([(14, 50), (21, 39), (29, 46), (36, 38), (44, 26), (52, 50)], fill=(39, 56, 112, 255))
    return img

st.set_page_config(page_title="НПО • Холодмаш | База клиентов", page_icon=make_favicon(), layout="wide")

st.markdown("""
    <style>
    html, body, [class*="css"], .stMarkdown, button, input, textarea {
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif !important;
        box-sizing: border-box !important;
    }

    header[data-testid="stHeader"] {
        background: transparent !important;
    }
    .block-container {
        max-width: 1180px !important;
        margin: 0 auto !important;
        padding-top: 3.2rem !important;
        padding-bottom: 2.5rem !important;
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
    }

    div[data-baseweb="input"], div[data-baseweb="textarea"], div[data-baseweb="select"] > div {
        border-radius: 10px !important;
        border: 1.5px solid #94A3B8 !important;
        background-color: #FFFFFF !important;
        box-shadow: none !important;
    }
    div[data-baseweb="input"]:focus-within, div[data-baseweb="textarea"]:focus-within {
        border-color: #2B547E !important;
        box-shadow: 0 0 0 2px rgba(43, 84, 126, 0.12) !important;
    }
    .stTextInput input, .stTextArea textarea {
        border: none !important;
        box-shadow: none !important;
        background: transparent !important;
        font-size: 14.5px !important;
    }

    /* Окрашиваем выпадающий список статусов в те же матовые цвета */
    div[data-baseweb="popover"] ul[role="listbox"] li[role="option"] {
        margin: 4px 6px !important;
        border-radius: 8px !important;
        font-weight: 500 !important;
        color: #1E293B !important;
    }
    div[data-baseweb="popover"] ul[role="listbox"]:has(li:nth-child(4)) li[role="option"]:nth-child(1) {
        background-color: #E3EFE8 !important;
        border-left: 4px solid #5C8A70 !important;
    }
    div[data-baseweb="popover"] ul[role="listbox"]:has(li:nth-child(4)) li[role="option"]:nth-child(2) {
        background-color: #F5EEDB !important;
        border-left: 4px solid #B59B5A !important;
    }
    div[data-baseweb="popover"] ul[role="listbox"]:has(li:nth-child(4)) li[role="option"]:nth-child(3) {
        background-color: #F4E3E3 !important;
        border-left: 4px solid #B06A6A !important;
    }
    div[data-baseweb="popover"] ul[role="listbox"]:has(li:nth-child(4)) li[role="option"]:nth-child(4) {
        background-color: #ECEFF3 !important;
        border-left: 4px solid #7E8A9A !important;
    }

    .stButton>button {
        background-color: #2B547E !important;
        color: #FFFFFF !important;
        border-radius: 10px !important;
        border: 1.5px solid #234567 !important;
        font-weight: 600 !important;
        padding: 0.5rem 1rem !important;
        min-height: 40px !important;
        transition: all 0.15s ease !important;
    }
    .stButton>button:hover {
        background-color: #1E3F66 !important;
        transform: translateY(-1px);
    }

    div[data-testid="stElementContainer"]:has(.filter-row-marker),
    div[data-testid="stElementContainer"]:has(.row-marker),
    div[data-testid="stElementContainer"]:has(.call-btn-marker) {
        display: none !important;
    }

    div[data-testid="stHorizontalBlock"]:has(> div:first-child .filter-row-marker) button {
        width: 100% !important;
        border-radius: 10px !important;
        padding: 0.55rem 0.5rem !important;
        font-weight: 600 !important;
        font-size: 13.5px !important;
        color: #1E293B !important;
        border: 1.5px solid #CBD5E1 !important;
        margin-top: 0 !important;
        white-space: normal !important;
        line-height: 1.25 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(> div:first-child .filter-row-marker) > div:nth-child(1) button {
        background-color: #E3EFE8 !important;
        border-color: #8EB69F !important;
    }
    div[data-testid="stHorizontalBlock"]:has(> div:first-child .filter-row-marker) > div:nth-child(2) button {
        background-color: #F5EEDB !important;
        border-color: #D2C08E !important;
    }
    div[data-testid="stHorizontalBlock"]:has(> div:first-child .filter-row-marker) > div:nth-child(3) button {
        background-color: #F4E3E3 !important;
        border-color: #CE9999 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(> div:first-child .filter-row-marker) > div:nth-child(4) button {
        background-color: #ECEFF3 !important;
        border-color: #B0BAC7 !important;
    }

    div[data-testid="stElementContainer"]:has(.row-marker) + div[data-testid="stElementContainer"] button {
        width: 100% !important;
        display: flex !important;
        justify-content: flex-start !important;
        align-items: center !important;
        text-align: left !important;
        border-radius: 10px !important;
        border: 1.5px solid #CBD5E1 !important;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
        padding: 10px 16px !important;
        color: #1E293B !important;
        font-weight: 500 !important;
        font-size: 14px !important;
        margin-bottom: 3px !important;
        white-space: normal !important;
        word-break: break-word !important;
        height: auto !important;
        min-height: 44px !important;
        line-height: 1.4 !important;
    }
    div[data-testid="stElementContainer"]:has(.row-marker) + div[data-testid="stElementContainer"] button:hover {
        border-color: #64748B !important;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08) !important;
    }
    div[data-testid="stElementContainer"]:has(.row-marker) + div[data-testid="stElementContainer"] button > div,
    div[data-testid="stElementContainer"]:has(.row-marker) + div[data-testid="stElementContainer"] button p {
        width: 100% !important;
        text-align: left !important;
        justify-content: flex-start !important;
        margin: 0 !important;
    }
    div[data-testid="stElementContainer"]:has(.row-green) + div[data-testid="stElementContainer"] button {
        background-color: #E3EFE8 !important;
        border-left: 5px solid #5C8A70 !important;
    }
    div[data-testid="stElementContainer"]:has(.row-yellow) + div[data-testid="stElementContainer"] button {
        background-color: #F5EEDB !important;
        border-left: 5px solid #B59B5A !important;
    }
    div[data-testid="stElementContainer"]:has(.row-red) + div[data-testid="stElementContainer"] button {
        background-color: #F4E3E3 !important;
        border-left: 5px solid #B06A6A !important;
    }
    div[data-testid="stElementContainer"]:has(.row-gray) + div[data-testid="stElementContainer"] button {
        background-color: #ECEFF3 !important;
        border-left: 5px solid #7E8A9A !important;
    }

    div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button {
        width: 100% !important;
        background-color: #F8F5EC !important;
        color: #1E293B !important;
        border: 1.5px solid #D2C08E !important;
        border-radius: 9px !important;
        padding: 7px 12px !important;
        font-size: 13.5px !important;
        font-weight: 500 !important;
        justify-content: flex-end !important;
        text-align: right !important;
        margin-bottom: 4px !important;
        white-space: normal !important;
        height: auto !important;
    }
    div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button:hover {
        background-color: #EFE8D4 !important;
        border-color: #B59B5A !important;
    }
    div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button > div,
    div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button p {
        text-align: right !important;
        width: 100% !important;
        margin: 0 !important;
    }

    @media (max-width: 768px) {
        .block-container {
            padding-top: 2.5rem !important;
            padding-left: 0.65rem !important;
            padding-right: 0.65rem !important;
        }
        h1 { font-size: 1.35rem !important; }
        .stTextInput input, .stTextArea textarea, div[data-baseweb="select"] {
            font-size: 16px !important;
        }
        div[data-testid="stHorizontalBlock"]:has(> div:first-child .filter-row-marker) {
            display: grid !important;
            grid-template-columns: 1fr 1fr !important;
            gap: 6px !important;
        }
        div[data-testid="stHorizontalBlock"]:has(> div:first-child .filter-row-marker) > div {
            width: 100% !important;
            min-width: 0 !important;
        }
        div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button,
        div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button > div,
        div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button p {
            text-align: left !important;
            justify-content: flex-start !important;
        }
    }
    </style>
""", unsafe_allow_html=True)
# ==================== КОНЕЦ ЧАСТИ 2 ИЗ 7 ====================



# ==================== НАЧАЛО ЧАСТИ 3 ИЗ 7 ====================
ROW_MARKER_CLASS = {
    "Хороший / В работе": "row-green",
    "Надо позвонить": "row-yellow",
    "Плохой / Отказ": "row-red",
    "Непонятно / Новый": "row-gray",
}

def calc_textarea_height(text, min_h=110):
    if not text:
        return min_h
    lines = text.count("\n") + max(1, len(text) // 48) + 1
    return max(min_h, lines * 25 + 24)

if "session_token" not in st.session_state:
    st.session_state.session_token = str(uuid.uuid4())
if "active_status_filter" not in st.session_state:
    st.session_state.active_status_filter = None
if "editing_id" not in st.session_state:
    st.session_state.editing_id = None
if "confirm_exit_id" not in st.session_state:
    st.session_state.confirm_exit_id = None
if "saved_notice" not in st.session_state:
    st.session_state.saved_notice = ""
if "scroll_to_edit" not in st.session_state:
    st.session_state.scroll_to_edit = False

try:
    conn, cursor = init_db()
    cursor.execute("""
        SELECT id, created_at, fio, company, phone, email, city, tkp, need, notes, status_color, category, call_date, image_url, locked_by, locked_at
        FROM contacts ORDER BY id DESC
    """)
    ALL_ROWS = cursor.fetchall()
except Exception as db_err:
    st.error(f"❌ Не удалось загрузить базу данных! Реальная причина: {db_err}")
    st.stop()

today_dt = date.today()
tomorrow_dt = today_dt + timedelta(days=1)
now_ts = time.time()
my_token = st.session_state.session_token

parsed_calls = []
for r in ALL_ROWS:
    d_obj = parse_call_date(r[12])
    if d_obj:
        parsed_calls.append((d_obj, r))
parsed_calls.sort(key=lambda x: x[0])

top_l, top_r = st.columns([2.1, 1.6])
with top_l:
    st.markdown("""
        <div style="display:inline-flex; flex-direction:column; background:#273870; padding:12px 22px 11px 22px; border-radius:12px; box-shadow:0 2px 8px rgba(39,56,112,0.18); margin-bottom:6px;">
            <svg width="265" height="58" viewBox="0 0 320 70" fill="none" xmlns="http://w3.org">
                <path d="M122 62 L152 34 L164 46 L208 6 L246 42 L256 32 L286 62 Z" fill="#FFFFFF"/>
                <path d="M134 62 L152 44 L164 56 L176 45 L186 55 L208 24 L224 44 L234 36 L246 50 L256 41 L274 62 Z" fill="#273870"/>
            </svg>
            <div style="color:#FFFFFF; font-size:25px; font-weight:800; letter-spacing:0.3px; line-height:1.1; margin-top:-4px; text-align:center;">
                НПО • Холодмаш •
            </div>
            <div style="color:#E2E8F0; font-size:11.5px; font-weight:500; letter-spacing:0.2px; margin-top:4px; text-align:center;">
                спиральные транспортеры и холодные машины
            </div>
        </div>
    """, unsafe_allow_html=True)

with top_r:
    st.markdown("<div style='text-align:right; font-weight:700; font-size:14.5px; margin-bottom:6px; color:#1E293B;'>📅 Следующие звонки (нажмите, чтобы открыть):</div>", unsafe_allow_html=True)
    if parsed_calls:
        for d_obj, r in parsed_calls[:5]:
            c_id = r[0]
            c_st = r[10] if r[10] in STATUS_COLORS else "Непонятно / Новый"
            d_fmt = d_obj.strftime("%d.%m.%Y")
            if d_obj == today_dt:
                when_tag = " (сегодня)"
            elif d_obj == tomorrow_dt:
                when_tag = " (завтра)"
            elif d_obj < today_dt:
                when_tag = " (просрочено)"
            else:
                when_tag = ""
            c_name = r[2] or r[3] or "Клиент"
            c_phone = r[4] or "без номера"

            st.markdown("<span class='call-btn-marker'></span>", unsafe_allow_html=True)
            if st.button(f"📞 {d_fmt}{when_tag} — {c_name} ({c_phone})", key=f"top_call_{c_id}", use_container_width=True):
                cursor.execute("UPDATE contacts SET locked_by='', locked_at=0 WHERE locked_by=?", (my_token,))
                cursor.execute("UPDATE contacts SET locked_by=?, locked_at=? WHERE id=?", (my_token, now_ts, c_id))
                conn.commit()
                st.session_state.editing_id = c_id
                st.session_state.confirm_exit_id = None
                st.session_state.active_status_filter = None
                st.session_state.scroll_to_edit = True
                st.session_state[f"draft_st_{c_id}"] = c_st
                st.rerun()
    else:
        st.markdown("<div style='text-align:right; color:#64748B; font-size:14px;'>Запланированных звонков пока нет</div>", unsafe_allow_html=True)

tab2, tab1, tab4 = st.tabs([
    f"🔍 Поиск по направлениям ({len(ALL_ROWS)})",
    "➕ Внести нового клиента",
    "🔄 Скачать базу / Загрузить на сервер"
])

with tab1:
    _, form_center, _ = st.columns([0.4, 2.2, 0.4])
    with form_center:
        with st.container(border=True):
            st.markdown("### ➕ Новый клиент")

            left_box, right_box = st.columns([1.15, 1])
            with left_box:
                r1c1, r1c2 = st.columns(2)
                fio = r1c1.text_input("👤 ФИО", placeholder="Иван Иванович")
                phone = r1c2.text_input("📞 Телефон", placeholder="+7 (912) 441-00-22")

                r2c1, r2c2 = st.columns(2)
                company = r2c1.text_input("🏢 Компания", placeholder="ООО Завод")
                city = r2c2.text_input("🌆 Город", placeholder="Ижевск")

                r3c1, r3c2 = st.columns(2)
                email = r3c1.text_input("✉️ Email", placeholder="client@mail.ru")
                tkp = r3c2.text_input("📄 Номер ТКП", placeholder="205")

                r4c1, r4c2 = st.columns(2)
                category = r4c1.selectbox("⚙️ Направление", options=CATEGORIES, index=0)
                status_color = r4c2.selectbox("🎨 Цвет карточки", options=list(STATUS_COLORS.keys()), index=3)

                r5c1, r5c2 = st.columns(2)
                use_call_date = r5c1.checkbox("📅 Назначить звонок")
                call_date_val = r5c2.date_input("Дата звонка", value=tomorrow_dt, disabled=not use_call_date)

            with right_box:
                need = st.text_area("🎯 Потребность (ТЗ)", height=115, placeholder="Мощность кВт, температура, хладоноситель...")
                notes = st.text_area("📝 Важные рабочие заметки", height=115, placeholder="О чем договорились...")
                uploaded_file = st.file_uploader("📸 Скриншот переписки", type=["jpg", "jpeg", "png"])

            if st.button("🚀 Сохранить в базу", use_container_width=True):
                if not fio and not phone:
                    st.error("Ошибка: Заполните ФИО или телефон!")
                else:
                    image_data_url = "-"
                    if uploaded_file is not None:
                        b64 = base64.b64encode(uploaded_file.getvalue()).decode("utf-8")
                        ftype = uploaded_file.type if hasattr(uploaded_file, "type") else "image/png"
                        image_data_url = f"data:{ftype};base64,{b64}"
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                    c_date_str = call_date_val.isoformat() if use_call_date else ""
                    cursor.execute("""
                        INSERT INTO contacts (fio, city, company, phone, email, tkp, need, notes, status_color, category, call_date, image_url, created_at, locked_by, locked_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (fio.strip(), city.strip(), company.strip(), phone.strip(), email.strip(), tkp.strip(), need.strip(), notes.strip(), status_color, category, c_date_str, image_data_url, now_str, "", 0.0))
                    conn.commit()
                    st.session_state.saved_notice = f"✔️ Клиент «{fio or phone}» добавлен в раздел «{category}»!"
                    st.rerun()
# ==================== КОНЕЦ ЧАСТИ 3 ИЗ 7 ====================
# ==================== НАЧАЛО ЧАСТИ 4 ИЗ 5 ====================
with tab2:
    if st.session_state.saved_notice:
        st.success(st.session_state.saved_notice)
        st.session_state.saved_notice = ""

    s_col, _ = st.columns([2, 1])
    with s_col:
        search = st.text_input("🔎 Поиск по базе (ФИО, телефон, город, компания, кВт)", placeholder="Введите имя, номер или город...")

    status_keys = list(STATUS_COLORS.keys())
    btn_cols = st.columns(len(status_keys))
    for idx, st_name in enumerate(status_keys):
        with btn_cols[idx]:
            if idx == 0:
                st.markdown("<span class='filter-row-marker'></span>", unsafe_allow_html=True)
            is_active = (st.session_state.active_status_filter == st_name)
            btn_label = f"✓ {st_name}" if is_active else st_name
            if st.button(btn_label, key=f"fbtn_{idx}", use_container_width=True):
                st.session_state.active_status_filter = None if is_active else st_name
                st.rerun()

    if st.session_state.scroll_to_edit and st.session_state.editing_id:
        st.session_state.scroll_to_edit = False

    sub_tabs = st.tabs([f"{cat}" for cat in CATEGORIES])

    q_lower = search.lower().strip()
    q_phone = normalize_phone(search)
    active_flt = st.session_state.active_status_filter

    for i, cat in enumerate(CATEGORIES):
        with sub_tabs[i]:
            records = []
            for r in ALL_ROWS:
                r_cat = r[11] if r[11] in CATEGORIES else "Другое"
                if r_cat != cat:
                    continue
                r_st = r[10] if r[10] in STATUS_COLORS else "Непонятно / Новый"
                r_cdate = r[12] or ""

                if active_flt and r_st != active_flt:
                    continue
                if q_lower:
                    text_blob = " ".join(str(x or "") for x in r[2:10]).lower()
                    r_phone = normalize_phone(r[4])
                    phone_hit = bool(q_phone and len(q_phone) >= 3 and q_phone in r_phone)
                    if not (q_lower in text_blob or phone_hit):
                        continue
                records.append((r, r_st, r_cdate))

            if records:
                info_l, info_r = st.columns([2, 1])
                info_l.caption(f"Найдено клиентов: {len(records)}")
                exp_rows = [[r[2], r[3], r[4], r[5], r[8], cat, r[6], r[7], r[9], r_st, r_cdate] for r, r_st, r_cdate in records]
                df_excel = pd.DataFrame(exp_rows, columns=["ФИО", "Компания", "Телефон", "Почта", "Описание", "Деятельность", "Город", "ТКП", "В разговоре", "Статус", "Дата звонка"])
                with info_r:
                    st.download_button(
                        label=f"📥 Скачать Excel ({len(records)})",
                        data=export_to_excel_bytes(df_excel),
                        file_name=f"baza_{cat}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key=f"dl_{i}",
                        use_container_width=True
                    )

                for rec, r_st, r_cdate in records:
                    rec_id, created_at, fio_v, comp_v, phone_v, email_v, city_v, tkp_v, need_v, notes_v, _, _, _, img_v, lock_by, lock_at = rec
                    r_cls = ROW_MARKER_CLASS[r_st]
                    d_parsed = parse_call_date(r_cdate)

                    # Чистая, спокойная строка без лишних прочерков и нагромождения иконок
                    parts = [fio_v or "Без имени"]
                    if comp_v and comp_v != "-":
                        parts.append(comp_v)
                    if phone_v and phone_v != "-":
                        parts.append(phone_v)
                    if city_v and city_v != "-":
                        parts.append(city_v)
                    if tkp_v and tkp_v != "-":
                        parts.append(f"ТКП {tkp_v}")
                    if d_parsed:
                        parts.append(f"📅 {d_parsed.strftime('%d.%m.%Y')}")

                    raw_desc = (need_v or notes_v or "").replace("\n", " ").strip()
                    short_desc = (raw_desc[:85] + "...") if len(raw_desc) > 85 else raw_desc
                    desc_tag = f"  —  {short_desc}" if short_desc else ""

                    is_locked_by_other = bool(lock_by and lock_by != my_token and lock_at and (now_ts - float(lock_at) < LOCK_TIMEOUT))
                    is_open = (st.session_state.editing_id == rec_id)
                    prefix_icon = "🔒 [Занято] " if is_locked_by_other else ("▼ " if is_open else "")

                    row_label = f"{prefix_icon}{'  •  '.join(parts)}{desc_tag}"

                    st.markdown(f"<span class='row-marker {r_cls}'></span>", unsafe_allow_html=True)
                    row_clicked = st.button(row_label, key=f"row_btn_{rec_id}", disabled=is_locked_by_other, use_container_width=True)

                    if row_clicked and not is_locked_by_other:
                        if not is_open:
                            cursor.execute("UPDATE contacts SET locked_by='', locked_at=0 WHERE locked_by=?", (my_token,))
                            cursor.execute("UPDATE contacts SET locked_by=?, locked_at=? WHERE id=?", (my_token, now_ts, rec_id))
                            conn.commit()
                            st.session_state.editing_id = rec_id
                            st.session_state.confirm_exit_id = None
                            st.session_state[f"draft_st_{rec_id}"] = r_st
                            st.rerun()
# ==================== КОНЕЦ ЧАСТИ 4 ИЗ 5 ====================

# ==================== НАЧАЛО ЧАСТИ 5 ИЗ 6 ====================
                    if st.session_state.editing_id == rec_id and not is_locked_by_other:
                        cursor.execute("UPDATE contacts SET locked_at=? WHERE id=? AND locked_by=?", (now_ts, rec_id, my_token))
                        conn.commit()

                        draft_key = f"draft_st_{rec_id}"
                        if draft_key not in st.session_state:
                            st.session_state[draft_key] = r_st
                        cur_draft_st = st.session_state[draft_key]

                        _, edit_center, _ = st.columns([0.15, 2.7, 0.15])
                        with edit_center:
                            with st.container(border=True):
                                hdr_cols = st.columns([1.2, 1.2, 1.2, 1.2, 0.85])
                                for s_idx, s_name in enumerate(status_keys):
                                    with hdr_cols[s_idx]:
                                        if s_idx == 0:
                                            st.markdown("<span class='filter-row-marker'></span>", unsafe_allow_html=True)
                                        s_lbl = f"✓ {s_name}" if s_name == cur_draft_st else s_name
                                        if st.button(s_lbl, key=f"st_sel_{rec_id}_{s_idx}", use_container_width=True):
                                            st.session_state[draft_key] = s_name
                                            st.rerun()

                                with hdr_cols[4]:
                                    close_pressed = st.button("✖ Закрыть", key=f"cls_{rec_id}", use_container_width=True)

                                c_left, c_right = st.columns([1.15, 1])
                                with c_left:
                                    r1c1, r1c2 = st.columns(2)
                                    n_fio = r1c1.text_input("ФИО", value=fio_v or "", key=f"fio_{rec_id}")
                                    n_phone = r1c2.text_input("Телефон", value=phone_v or "", key=f"ph_{rec_id}")

                                    r2c1, r2c2 = st.columns(2)
                                    n_comp = r2c1.text_input("Компания", value=comp_v or "", key=f"comp_{rec_id}")
                                    n_city = r2c2.text_input("Город", value=city_v or "", key=f"ct_{rec_id}")

                                    r3c1, r3c2 = st.columns(2)
                                    n_email = r3c1.text_input("Email", value=email_v or "", key=f"em_{rec_id}")
                                    n_tkp = r3c2.text_input("ТКП", value=tkp_v or "", key=f"tkp_{rec_id}")

                                    r4c1, r4c2 = st.columns(2)
                                    n_cat = r4c1.selectbox("Направление", CATEGORIES, index=CATEGORIES.index(cat), key=f"cat_{rec_id}")

                                    d_exist = parse_call_date(r_cdate)
                                    has_d = d_exist is not None
                                    default_d = d_exist if has_d else tomorrow_dt
                                    u_dt = r4c2.date_input("Дата звонка", value=default_d, key=f"dt_{rec_id}")

                                    r5c1, r5c2, r5c3 = st.columns([1.2, 1, 1])
                                    u_chk = r5c1.checkbox("Звонок активен", value=has_d, key=f"chk_{rec_id}")
                                    save_clicked = r5c2.button("💾 Сохранить", key=f"sv_{rec_id}", use_container_width=True)
                                    del_clicked = r5c3.button("🗑️ Удалить", key=f"dl_rec_{rec_id}", use_container_width=True)

                                with c_right:
                                    n_need = st.text_area("Потребность (ТЗ)", value=need_v or "", height=max(95, calc_textarea_height(need_v, min_h=95)), key=f"nd_{rec_id}")
                                    n_notes = st.text_area("Рабочие заметки / Описание", value=notes_v or "", height=max(95, calc_textarea_height(notes_v, min_h=95)), key=f"nt_{rec_id}")
                                    if isinstance(img_v, str) and img_v.startswith("data:image"):
                                        st.markdown("**Скриншот переписки:**")
                                        st.image(img_v, use_container_width=True)

                                fin_d = u_dt.isoformat() if u_chk else ""
                                orig_d = d_exist.isoformat() if d_exist else ""
                                has_changes = (
                                    n_fio != (fio_v or "") or
                                    n_comp != (comp_v or "") or
                                    n_phone != (phone_v or "") or
                                    n_email != (email_v or "") or
                                    n_city != (city_v or "") or
                                    n_tkp != (tkp_v or "") or
                                    n_cat != cat or
                                    cur_draft_st != r_st or
                                    fin_d != orig_d or
                                    n_need != (need_v or "") or
                                    n_notes != (notes_v or "")
                                )
# ==================== КОНЕЦ ЧАСТИ 5 ИЗ 6 ====================

# ==================== НАЧАЛО ЧАСТИ 6 ИЗ 7 ====================
                                if close_pressed or (row_clicked and is_open):
                                    if has_changes:
                                        st.session_state.confirm_exit_id = rec_id
                                        st.rerun()
                                    else:
                                        cursor.execute("UPDATE contacts SET locked_by='', locked_at=0 WHERE id=?", (rec_id,))
                                        conn.commit()
                                        st.session_state.editing_id = None
                                        st.rerun()

                                if st.session_state.confirm_exit_id == rec_id:
                                    st.warning("⚠️ **В карточке есть несохраненные изменения. Сохранить перед выходом?**")
                                    q1, q2 = st.columns(2)
                                    if q1.button("✅ Да, сохранить и выйти", key=f"yes_ex_{rec_id}", use_container_width=True):
                                        cursor.execute("""
                                            UPDATE contacts SET fio=?, company=?, phone=?, email=?, city=?, tkp=?, category=?, status_color=?, call_date=?, need=?, notes=?, locked_by='', locked_at=0
                                            WHERE id=?
                                        """, (n_fio, n_comp, n_phone, n_email, n_city, n_tkp, n_cat, cur_draft_st, fin_d, n_need, n_notes, rec_id))
                                        conn.commit()
                                        st.session_state.editing_id = None
                                        st.session_state.confirm_exit_id = None
                                        st.session_state.saved_notice = f"✅ Изменения по клиенту «{n_fio or n_phone}» сохранены!"
                                        st.rerun()
                                    if q2.button("❌ Нет, выйти без сохранения", key=f"no_ex_{rec_id}", use_container_width=True):
                                        cursor.execute("UPDATE contacts SET locked_by='', locked_at=0 WHERE id=?", (rec_id,))
                                        conn.commit()
                                        st.session_state.editing_id = None
                                        st.session_state.confirm_exit_id = None
                                        st.rerun()

                                if save_clicked:
                                    cursor.execute("""
                                        UPDATE contacts SET fio=?, company=?, phone=?, email=?, city=?, tkp=?, category=?, status_color=?, call_date=?, need=?, notes=?, locked_by='', locked_at=0
                                        WHERE id=?
                                    """, (n_fio, n_comp, n_phone, n_email, n_city, n_tkp, n_cat, cur_draft_st, fin_d, n_need, n_notes, rec_id))
                                    conn.commit()
                                    st.session_state.editing_id = None
                                    st.session_state.confirm_exit_id = None
                                    st.session_state.saved_notice = f"✅ Изменения по клиенту «{n_fio or n_phone}» сохранены!"
                                    st.rerun()

                                if del_clicked:
                                    cursor.execute("DELETE FROM contacts WHERE id=?", (rec_id,))
                                    conn.commit()
                                    st.session_state.editing_id = None
                                    st.session_state.confirm_exit_id = None
                                    st.session_state.saved_notice = "🗑️ Карточка клиента удалена."
                                    st.rerun()
            else:
                st.markdown(f"""
                    <div style="text-align:center; padding:32px 16px; background:#F8FAFC; border:1.5px dashed #CBD5E1; border-radius:12px; margin-top:8px;">
                        <svg width="56" height="56" viewBox="0 0 64 64" fill="none" xmlns="http://w3.org">
                            <rect x="10" y="14" width="44" height="36" rx="6" fill="#E2E8F0"/>
                            <path d="M10 22H54" stroke="#94A3B8" stroke-width="2"/>
                            <circle cx="16" cy="18" r="1.5" fill="#64748B"/>
                            <circle cx="21" cy="18" r="1.5" fill="#64748B"/>
                            <path d="M26 36H38M32 30V42" stroke="#64748B" stroke-width="2.5" stroke-linecap="round"/>
                        </svg>
                        <div style="font-size:15px; font-weight:600; color:#475569; margin-top:8px;">В разделе «{cat}» пока нет записей</div>
                        <div style="font-size:13px; color:#94A3B8; margin-top:2px;">Добавьте клиента во второй вкладке или сбросьте фильтр</div>
                    </div>
                """, unsafe_allow_html=True)
# ==================== КОНЕЦ ЧАСТИ 6 ИЗ 7 ====================
# ==================== НАЧАЛО ЧАСТИ 7 ИЗ 7 ====================
with tab4:
    _, imp_center, _ = st.columns([0.2, 2.6, 0.2])
    with imp_center:
        col_dl, col_ul = st.columns(2)

        with col_dl:
            with st.container(border=True):
                st.markdown("""
                    <div style="display:flex; align-items:center; gap:10px; margin-bottom:6px;">
                        <svg width="38" height="38" viewBox="0 0 48 48" fill="none" xmlns="http://w3.org">
                            <rect width="48" height="48" rx="10" fill="#E3EFE8"/>
                            <path d="M24 12V30M24 30L17 23M24 30L31 23" stroke="#2E6F40" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
                            <path d="M14 35H34" stroke="#2E6F40" stroke-width="3" stroke-linecap="round"/>
                        </svg>
                        <div style="font-size:18px; font-weight:700; color:#1E293B;">Скачать базу</div>
                    </div>
                """, unsafe_allow_html=True)
                st.caption("Выгрузить всех клиентов по всем направлениям одним файлом Excel с цветовой разметкой.")
                if ALL_ROWS:
                    all_exp_rows = [
                        [r[2], r[3], r[4], r[5], r[8], r[11] or "Чиллеры", r[6], r[7], r[9], r[10] or "Непонятно / Новый", r[12] or ""]
                        for r in ALL_ROWS
                    ]
                    df_all_exp = pd.DataFrame(
                        all_exp_rows,
                        columns=["ФИО", "Компания", "Телефон", "Почта", "Описание", "Деятельность", "Город", "ТКП", "В разговоре", "Статус", "Дата звонка"]
                    )
                    st.download_button(
                        label=f"📥 Скачать базу ({len(ALL_ROWS)} клиентов)",
                        data=export_to_excel_bytes(df_all_exp),
                        file_name=f"База_ХолодМаш_{date.today().strftime('%d_%m_%Y')}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
                else:
                    st.info("В базе пока нет записей для скачивания.")

        with col_ul:
            with st.container(border=True):
                st.markdown("""
                    <div style="display:flex; align-items:center; gap:10px; margin-bottom:6px;">
                        <svg width="38" height="38" viewBox="0 0 48 48" fill="none" xmlns="http://w3.org">
                            <rect width="48" height="48" rx="10" fill="#E0ECF8"/>
                            <path d="M24 32V14M24 14L17 21M24 14L31 21" stroke="#2B547E" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
                            <path d="M14 35H34" stroke="#2B547E" stroke-width="3" stroke-linecap="round"/>
                        </svg>
                        <div style="font-size:18px; font-weight:700; color:#1E293B;">Загрузить на сервер новую базу</div>
                    </div>
                """, unsafe_allow_html=True)
                st.info("⚠️ **ПРИ ЗАГРУЗКЕ ФАЙЛА НОВЫЕ КЛИЕНТЫ СОЕДИНЯТСЯ С ИМЕЮЩЕЙСЯ БАЗОЙ (ДУБЛИКАТЫ ПО НОМЕРУ ТЕЛЕФОНА БУДУТ ПРОПУЩЕНЫ, СТАРЫЕ ЗАПИСИ НЕ УДАЛЯТСЯ).**")
                xlsx_up = st.file_uploader("Выберите файл Excel (.xlsx)", type=["xlsx"])
                if xlsx_up is not None:
                    df_in = pd.read_excel(xlsx_up).fillna("")
                    st.write(f"Найдено строк в файле: **{len(df_in)}**")
                    st.dataframe(df_in.head(5), use_container_width=True)
                    if st.button("🚀 Загрузить на сервер новую базу", use_container_width=True):
                        existing_phones = {normalize_phone(r[4]) for r in ALL_ROWS if normalize_phone(r[4])}
                        added = 0
                        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                        for _, row in df_in.iterrows():
                            vals = [str(x).strip() for x in row.tolist()]
                            vals += [""] * (10 - len(vals))
                            fio_i, comp_i, ph_i, em_i, need_i, cat_i, city_i, tkp_i, notes_i, st_i = vals[:10]
                            if not fio_i and not ph_i:
                                continue
                            norm_p = normalize_phone(ph_i)
                            if norm_p and norm_p in existing_phones:
                                continue
                            final_st = st_i if st_i in STATUS_COLORS else detect_status(notes_i, need_i, tkp_i)
                            final_cat = cat_i if cat_i in CATEGORIES else "Чиллеры"
                            cursor.execute("""
                                INSERT INTO contacts (fio, company, phone, email, need, category, city, tkp, notes, status_color, call_date, image_url, created_at, locked_by, locked_at)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, (fio_i, comp_i, ph_i, em_i, need_i, final_cat, city_i, tkp_i, notes_i, final_st, "", "-", now_str, "", 0.0))
                            if norm_p:
                                existing_phones.add(norm_p)
                            added += 1
                        conn.commit()
                        st.success(f"Готово! Добавлено клиентов на сервер: {added}")
                        st.rerun()

conn.close()
# ==================== КОНЕЦ ЧАСТИ 7 ИЗ 7 ====================




