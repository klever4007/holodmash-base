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
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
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
# ==================== НАЧАЛО ЧАСТИ 2 ИЗ 5 ====================
st.set_page_config(page_title="ХОЛОДМАШ | База клиентов", page_icon="❄️", layout="wide")

st.markdown("""
    <style>
    html, body, [class*="css"], .stMarkdown, button, input, textarea {
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif !important;
        box-sizing: border-box !important;
    }

    /* Оптимальные отступы основного контейнера на любых экранах */
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 2rem !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
        max-width: 100% !important;
    }

    div[data-baseweb="input"], div[data-baseweb="textarea"], div[data-baseweb="select"] > div {
        border-radius: 8px !important;
        border: 2px solid #1E293B !important;
        background-color: #FFFFFF !important;
        box-shadow: none !important;
    }
    .stTextInput input, .stTextArea textarea {
        border: none !important;
        box-shadow: none !important;
        background: transparent !important;
        font-size: 15px !important;
    }
    .stButton>button {
        background-color: #2B547E !important;
        color: #F8FAFC !important;
        border-radius: 8px !important;
        border: 2px solid #1E293B !important;
        font-weight: 600 !important;
        padding: 0.5rem 1rem !important;
        min-height: 42px !important;
    }
    .stButton>button:hover { background-color: #1E3F66 !important; }

    div[data-testid="stElementContainer"]:has(.filter-row-marker),
    div[data-testid="stElementContainer"]:has(.row-marker),
    div[data-testid="stElementContainer"]:has(.call-btn-marker) {
        display: none !important;
    }

    /* 4 матовые кнопки фильтра/статуса в одну линию на ПК */
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) button {
        width: 100% !important;
        border-radius: 8px !important;
        padding: 0.6rem 0.5rem !important;
        font-weight: 600 !important;
        color: #111827 !important;
        border: 2px solid #1E293B !important;
        margin-top: 0 !important;
        white-space: normal !important;
        line-height: 1.25 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) > div:nth-child(1) button {
        background-color: #E3EFE8 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) > div:nth-child(2) button {
        background-color: #F5EEDB !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) > div:nth-child(3) button {
        background-color: #F4E3E3 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) > div:nth-child(4) button {
        background-color: #ECEFF3 !important;
    }

    /* Плашка клиента: текст строго от левого края с переносом строк */
    div[data-testid="stElementContainer"]:has(.row-marker) + div[data-testid="stElementContainer"] button {
        width: 100% !important;
        display: flex !important;
        justify-content: flex-start !important;
        align-items: center !important;
        text-align: left !important;
        border-radius: 10px !important;
        border: 2px solid #1E293B !important;
        padding: 11px 16px !important;
        color: #111827 !important;
        font-weight: 500 !important;
        font-size: 14.5px !important;
        margin-bottom: 4px !important;
        white-space: normal !important;
        word-break: break-word !important;
        height: auto !important;
        min-height: 46px !important;
        line-height: 1.4 !important;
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
    }
    div[data-testid="stElementContainer"]:has(.row-yellow) + div[data-testid="stElementContainer"] button {
        background-color: #F5EEDB !important;
    }
    div[data-testid="stElementContainer"]:has(.row-red) + div[data-testid="stElementContainer"] button {
        background-color: #F4E3E3 !important;
    }
    div[data-testid="stElementContainer"]:has(.row-gray) + div[data-testid="stElementContainer"] button {
        background-color: #ECEFF3 !important;
    }

    /* Кнопки следующих звонков сверху справа */
    div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button {
        width: 100% !important;
        background-color: #F7F4EB !important;
        color: #1E293B !important;
        border: 2px solid #1E293B !important;
        border-radius: 8px !important;
        padding: 8px 12px !important;
        font-size: 14px !important;
        font-weight: 500 !important;
        justify-content: flex-end !important;
        text-align: right !important;
        margin-bottom: 4px !important;
        white-space: normal !important;
        height: auto !important;
    }
    div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button:hover {
        background-color: #EFE7D1 !important;
    }
    div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button > div,
    div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button p {
        text-align: right !important;
        width: 100% !important;
        margin: 0 !important;
    }

    .edit-panel-box {
        border: 2.5px solid #2B547E;
        border-radius: 10px;
        padding: 16px;
        background-color: #FFFFFF;
        margin-bottom: 14px;
    }

    /* ========== АДАПТАЦИЯ ПОД ПЛАНШЕТЫ И НОУТБУКИ (до 1150px) ========== */
    @media (max-width: 1150px) {
        .block-container {
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }
        h1 {
            font-size: 1.65rem !important;
        }
    }

    /* ========== АДАПТАЦИЯ ПОД ТЕЛЕФОНЫ (до 768px) ========== */
    @media (max-width: 768px) {
        .block-container {
            padding-top: 1rem !important;
            padding-left: 0.65rem !important;
            padding-right: 0.65rem !important;
        }
        h1 {
            font-size: 1.35rem !important;
            line-height: 1.25 !important;
        }
        /* На телефоне 16px предотвращает авто-приближение экрана при вводе текста */
        .stTextInput input, .stTextArea textarea, div[data-baseweb="select"] {
            font-size: 16px !important;
        }
        /* Перестраиваем 4 цветные кнопки в удобную сетку 2x2 на телефоне */
        div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) {
            display: grid !important;
            grid-template-columns: 1fr 1fr !important;
            gap: 6px !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) > div {
            width: 100% !important;
            min-width: 0 !important;
        }
        /* Верхние звонки на телефоне выравниваем по левому краю */
        div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button,
        div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button > div,
        div[data-testid="stElementContainer"]:has(.call-btn-marker) + div[data-testid="stElementContainer"] button p {
            text-align: left !important;
            justify-content: flex-start !important;
            font-size: 13.5px !important;
        }
        /* Компактные отступы внутри карточки на телефоне */
        .edit-panel-box {
            padding: 10px !important;
        }
        div[data-testid="stElementContainer"]:has(.row-marker) + div[data-testid="stElementContainer"] button {
            padding: 10px 12px !important;
            font-size: 13.5px !important;
        }
    }
    </style>
""", unsafe_allow_html=True)
# ==================== КОНЕЦ ЧАСТИ 2 ИЗ 5 ====================



# ==================== НАЧАЛО ЧАСТИ 3 ИЗ 5 ====================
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

conn, cursor = init_db()
cursor.execute("""
    SELECT id, created_at, fio, company, phone, email, city, tkp, need, notes, status_color, category, call_date, image_url, locked_by, locked_at
    FROM contacts ORDER BY id DESC
""")
ALL_ROWS = cursor.fetchall()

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
    st.title("❄️ ХОЛОДМАШ | Единая база клиентов")
with top_r:
    st.markdown("<div style='text-align:right; font-weight:700; font-size:15px; margin-bottom:6px; color:#1E293B;'>📅 Следующие звонки (нажмите, чтобы открыть):</div>", unsafe_allow_html=True)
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

# Порядок вкладок зафиксирован навсегда и никогда не меняется местами
tab2, tab1, tab4 = st.tabs([
    f"🔍 Поиск по направлениям ({len(ALL_ROWS)})",
    "➕ Внести нового клиента",
    "📥 Импорт из Excel"
])

with tab1:
    st.subheader("Форма добавления")
    col1, col2 = st.columns(2)
    with col1:
        fio = st.text_input("👤 ФИО представителя", placeholder="Иванов Иван Иванович")
        city = st.text_input("🌆 Город", placeholder="Москва")
        company = st.text_input("🏢 Компания / Организация", placeholder="ООО Холодмаш-Чиллер")
        phone = st.text_input("📞 Телефон", placeholder="+7 (912) 441-00-22")
        email = st.text_input("✉️ Электронная почта (Email)", placeholder="info@holodmash-chiller.ru")

    with col2:
        category = st.selectbox("⚙️ Направление оборудования", options=CATEGORIES, index=0)
        status_color = st.selectbox("🎨 Цвет / Статус сделки", options=list(STATUS_COLORS.keys()), index=3)
        use_call_date = st.checkbox("📅 Назначить дату следующего звонка")
        call_date_val = st.date_input("Дата звонка", value=tomorrow_dt, disabled=not use_call_date)
        tkp = st.text_input("📄 Номер ТКП", placeholder="205")

    need = st.text_area("🎯 Потребность (ТЗ)", height=95, placeholder="Хладоноситель, мощность...")
    notes = st.text_area("📝 Важные рабочие заметки", height=95, placeholder="Комментарии...")
    uploaded_file = st.file_uploader("📸 Скриншот переписки (.jpg, .png)", type=["jpg", "jpeg", "png"])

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
            st.success(f"✔️ Клиент '{fio or phone}' успешно добавлен!")
            st.rerun()
# ==================== КОНЕЦ ЧАСТИ 3 ИЗ 5 ====================

# ==================== НАЧАЛО ЧАСТИ 4 ИЗ 5 ====================
with tab2:
    if st.session_state.saved_notice:
        st.success(st.session_state.saved_notice)
        st.session_state.saved_notice = ""

    search = st.text_input("🔎 Быстрый поиск (ФИО, тел +7/8/-, Город, Компания, кВт)")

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

    # Фиксированный порядок направлений (никогда не прыгает)
    sub_tabs = st.tabs([f"📦 {cat}" for cat in CATEGORIES])

    q_lower = search.lower().strip()
    q_phone = normalize_phone(search)
    active_flt = st.session_state.active_status_filter

    # Если нажали на звонок сверху — автоматически переключаемся на вкладку направления этого клиента и прокручиваем к нему
    if st.session_state.scroll_to_edit and st.session_state.editing_id:
        target_row = next((x for x in ALL_ROWS if x[0] == st.session_state.editing_id), None)
        target_cat = target_row[11] if (target_row and target_row[11] in CATEGORIES) else "Другое"
        target_tab_idx = CATEGORIES.index(target_cat)
        st.session_state.scroll_to_edit = False
        st.components.v1.html(f"""
            <script>
            setTimeout(function() {{
                const doc = window.parent.document;
                const tabLists = doc.querySelectorAll('div[data-baseweb="tab-list"]');
                if (tabLists.length > 1) {{
                    const subTabs = tabLists[1].querySelectorAll('button[role="tab"]');
                    if (subTabs[{target_tab_idx}]) subTabs[{target_tab_idx}].click();
                }}
                setTimeout(function() {{
                    const panel = doc.querySelector('.edit-panel-box');
                    if (panel) panel.scrollIntoView({{behavior: 'smooth', block: 'center'}});
                }}, 250);
            }}, 150);
            </script>
        """, height=0)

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
                exp_rows = [[r[2], r[3], r[4], r[5], r[8], cat, r[6], r[7], r[9], r_st, r_cdate] for r, r_st, r_cdate in records]
                df_excel = pd.DataFrame(exp_rows, columns=["ФИО", "Компания", "Телефон", "Почта", "Описание", "Деятельность", "Город", "ТКП", "В разговоре", "Статус", "Дата звонка"])
                st.download_button(
                    label=f"📥 Скачать список '{cat}' в Excel (.xlsx) ({len(records)})",
                    data=export_to_excel_bytes(df_excel),
                    file_name=f"baza_{cat}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key=f"dl_{i}"
                )

                for rec, r_st, r_cdate in records:
                    rec_id, created_at, fio_v, comp_v, phone_v, email_v, city_v, tkp_v, need_v, notes_v, _, _, _, img_v, lock_by, lock_at = rec
                    r_cls = ROW_MARKER_CLASS[r_st]
                    d_parsed = parse_call_date(r_cdate)
                    call_tag = f" | 📅 {d_parsed.strftime('%d.%m.%Y')}" if d_parsed else ""
                    raw_desc = (need_v or notes_v or "").replace("\n", " ").strip()
                    short_desc = (raw_desc[:95] + "...") if len(raw_desc) > 95 else raw_desc
                    desc_tag = f"  —  🎯 {short_desc}" if short_desc else ""

                    is_locked_by_other = bool(lock_by and lock_by != my_token and lock_at and (now_ts - float(lock_at) < LOCK_TIMEOUT))
                    is_open = (st.session_state.editing_id == rec_id)
                    prefix_icon = "🔒 [Занято другим] " if is_locked_by_other else ("📂 " if is_open else "📋 ")

                    row_label = f"{prefix_icon}{fio_v or 'Без имени'} | {comp_v or '-'} | 📞 {phone_v or '-'} ({city_v or '-'}) | ТКП: {tkp_v or '-'}{call_tag}{desc_tag}"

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

# ==================== НАЧАЛО ЧАСТИ 5 ИЗ 5 ====================
                    if st.session_state.editing_id == rec_id and not is_locked_by_other:
                        cursor.execute("UPDATE contacts SET locked_at=? WHERE id=? AND locked_by=?", (now_ts, rec_id, my_token))
                        conn.commit()

                        draft_key = f"draft_st_{rec_id}"
                        if draft_key not in st.session_state:
                            st.session_state[draft_key] = r_st
                        cur_draft_st = st.session_state[draft_key]

                        st.markdown("<div class='edit-panel-box'>", unsafe_allow_html=True)

                        hdr_cols = st.columns([1.2, 1.2, 1.2, 1.2, 0.8])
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
                            ec1, ec2 = st.columns(2)
                            n_fio = ec1.text_input("ФИО", value=fio_v or "", key=f"fio_{rec_id}")
                            n_comp = ec2.text_input("Компания", value=comp_v or "", key=f"comp_{rec_id}")
                            n_phone = ec1.text_input("Телефон", value=phone_v or "", key=f"ph_{rec_id}")
                            n_email = ec2.text_input("Email", value=email_v or "", key=f"em_{rec_id}")
                            n_city = ec1.text_input("Город", value=city_v or "", key=f"ct_{rec_id}")
                            n_tkp = ec2.text_input("ТКП", value=tkp_v or "", key=f"tkp_{rec_id}")
                            n_cat = st.selectbox("Направление", CATEGORIES, index=CATEGORIES.index(cat), key=f"cat_{rec_id}")

                            d_exist = parse_call_date(r_cdate)
                            has_d = d_exist is not None
                            u_chk = ec1.checkbox("Назначить звонок", value=has_d, key=f"chk_{rec_id}")
                            default_d = d_exist if has_d else tomorrow_dt
                            u_dt = ec2.date_input("Дата звонка", value=default_d, key=f"dt_{rec_id}")

                            b1, b2 = st.columns(2)
                            save_clicked = b1.button("💾 Сохранить", key=f"sv_{rec_id}", use_container_width=True)
                            del_clicked = b2.button("🗑️ Удалить", key=f"dl_rec_{rec_id}", use_container_width=True)

                        with c_right:
                            n_need = st.text_area("🎯 Потребность (ТЗ)", value=need_v or "", height=calc_textarea_height(need_v), key=f"nd_{rec_id}")
                            n_notes = st.text_area("📝 Рабочие заметки / Описание", value=notes_v or "", height=calc_textarea_height(notes_v), key=f"nt_{rec_id}")
                            if isinstance(img_v, str) and img_v.startswith("data:image"):
                                st.markdown("**📸 Скриншот переписки:**")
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

                        st.markdown("</div>", unsafe_allow_html=True)
            else:
                st.info(f"В направлении '{cat}' пока нет записей по выбранным фильтрам.")

with tab4:
    st.subheader("📥 Загрузить старую таблицу База.xlsx в программу")
    xlsx_up = st.file_uploader("Выберите файл Excel (.xlsx)", type=["xlsx"])
    if xlsx_up is not None:
        df_in = pd.read_excel(xlsx_up).fillna("")
        st.write(f"Найдено строк в файле: **{len(df_in)}**")
        st.dataframe(df_in.head(5), use_container_width=True)
        if st.button("🚀 Перенести всех клиентов из Excel в базу"):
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
            st.success(f"Готово! Добавлено клиентов из Excel: {added}")
            st.rerun()

conn.close()
# ==================== КОНЕЦ ЧАСТИ 5 ИЗ 5 ====================
