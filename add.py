# ==================== НАЧАЛО ЧАСТИ 1 ИЗ 4 ====================
import re
import sqlite3
import base64
from io import BytesIO
from datetime import datetime, date
import streamlit as st
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

DB_FILE = "storage.db"

STATUS_COLORS = {
    "Хороший / В работе": ("#DCFCE7", "DCFCE7"),
    "Надо позвонить": ("#FEF9C3", "FEF9C3"),
    "Плохой / Отказ": ("#FEE2E2", "FEE2E2"),
    "Непонятно / Новый": ("#F1F5F9", "F1F5F9"),
}

CATEGORIES = ["Чиллеры", "Спиральное оборудование", "Транспортеры", "Другое"]

CHILLERS_VX = [
    ("ВХ-6", 6.8, 4.0, 2.5, "1100×750×1200", 160, "390 000 ₽"),
    ("ВХ-9", 9.2, 5.0, 3.0, "1100×750×1200", 175, "450 000 ₽"),
    ("ВХ-13", 13.1, 7.0, 3.5, "1350×800×1350", 190, "530 000 ₽"),
    ("ВХ-16", 16.1, 9.0, 4.0, "1350×800×1350", 220, "590 000 ₽"),
    ("ВХ-19", 19.1, 12.0, 5.0, "1500×900×1400", 270, "670 000 ₽"),
    ("ВХ-24", 24.3, 14.0, 6.0, "1650×1000×1550", 350, "760 000 ₽"),
    ("ВХ-29", 29.7, 16.0, 7.0, "1650×1000×1550", 400, "840 000 ₽"),
    ("ВХ-31", 32.4, 18.0, 9.0, "1800×1100×1650", 450, "900 000 ₽"),
    ("ВХ-38", 39.4, 20.0, 12.0, "1950×1200×1700", 550, "1 030 000 ₽"),
    ("ВХ-43", 44.1, 24.0, 15.0, "1950×1200×1700", 650, "1 140 000 ₽"),
    ("ВХ-58", 59.2, 29.0, 18.0, "2200×1300×1850", 700, "1 330 000 ₽"),
    ("ВХ-69", 69.4, 34.0, 23.0, "2200×1300×1850", 750, "1 490 000 ₽"),
    ("ВХ-88", 88.2, 42.0, 25.0, "2400×1400×1950", 1000, "2 040 000 ₽"),
    ("ВХ-118", 118.3, 54.0, 31.0, "2600×1500×2100", 1050, "2 400 000 ₽"),
    ("ВХ-138", 138.8, 65.0, 40.0, "2800×1600×2200", 1100, "2 700 000 ₽"),
    ("ВХ-177", 177.5, 80.0, 40.0, "3100×1700×2300", 1150, "3 180 000 ₽"),
    ("ВХ-208", 208.3, 92.0, 40.0, "3400×1800×2400", 1250, "3 560 000 ₽"),
]

def init_db():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fio TEXT, city TEXT, company TEXT, phone TEXT, email TEXT,
            tkp TEXT, need TEXT, notes TEXT, status_color TEXT,
            category TEXT, call_date TEXT, image_url TEXT, created_at TEXT
        )
    """)
    for col in ["phone", "tkp", "status_color", "category", "call_date"]:
        try:
            cursor.execute(f"ALTER TABLE contacts ADD COLUMN {col} TEXT")
        except sqlite3.OperationalError:
            pass
    conn.commit()
    return conn, cursor

def normalize_phone(text):
    digits = re.sub(r"\D", "", str(text or ""))
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return digits[1:]
    return digits

def detect_status(notes_str, need_str, tkp_str):
    txt = f"{notes_str} {need_str}".lower()
    if any(w in txt for w in ["не сможем", "не делаем", "не надо", "китай", "неприятный", "забил", "не влазим"]):
        return "Плохой / Отказ"
    if any(w in txt for w in ["позвонить", "набрать", "январ", "весной", "не взял", "не дозвонился", "созвон", "вторник", "квартал"]):
        return "Надо позвонить"
    if any(w in txt for w in ["продали", "купили", "приобрел", "хороший", "ткп", "сделал", "меряют"]) or str(tkp_str).strip():
        return "Хороший / В работе"
    return "Непонятно / Новый"

def build_word_kp(client_name, company_name, model_tuple, lead_days, custom_price):
    doc = Document()
    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r_title = h.add_run("НПО «ХОЛОДМАШ»\n")
    r_title.bold = True
    r_title.font.size = Pt(18)
    r_title.font.color.rgb = RGBColor(0, 86, 179)
    r_sub = h.add_run("Завод-изготовитель промышленного холодильного оборудования\nг. Ижевск, ул. Красноармейская, д. 74, оф. 4 | Тел.: 8 (912) 441-00-22 | E-mail: holodmash-izh@yandex.ru")
    r_sub.font.size = Pt(9)
    r_sub.font.color.rgb = RGBColor(100, 116, 139)

    p_head = doc.add_paragraph()
    p_head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_kp = p_head.add_run(f"\nКОММЕРЧЕСКОЕ ПРЕДЛОЖЕНИЕ от {datetime.now().strftime('%d.%m.%Y')} г.")
    r_kp.bold = True
    r_kp.font.size = Pt(14)

    to_whom = f"Кому: {company_name} ({client_name})" if company_name else f"Кому: {client_name or 'Заказчику'}"
    doc.add_paragraph(f"{to_whom}\nОборудование: Промышленный чиллер серии ВХ — модель {model_tuple[0]}").runs[0].bold = True

    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    table.rows[0].cells[0].text = "Технический параметр"
    table.rows[0].cells[1].text = "Значение"

    specs = [
        ("Модель установки", model_tuple[0]),
        ("Холодопроизводительность (при +12/+7 °C)", f"{model_tuple[1]} кВт"),
        ("Установленная электрическая мощность", f"{model_tuple[2]} кВт"),
        ("Номинальный расход хладоносителя", f"{model_tuple[3]} м³/час"),
        ("Хладагент", "R507 (фреон 507)"),
        ("Габаритные размеры (Д×Ш×В)", f"{model_tuple[4]} мм"),
        ("Масса установки", f"{model_tuple[5]} кг"),
        ("Срок изготовления", f"{lead_days} рабочих дней"),
        ("Стоимость оборудования", custom_price or model_tuple[6]),
    ]
    for param, val in specs:
        row_cells = table.add_row().cells
        row_cells[0].text = param
        row_cells[1].text = str(val)

    doc.add_paragraph(
        "\nВ базовую комплектацию входят: датчик защиты испарителя от замерзания, трубная обвязка из полипропилена, "
        "электрощит на компонентах Dekraft, паспорт и руководство для автономного запуска.\n\n"
        "С уважением, специалист отдела продаж НПО «ХолодМаш» — Рустам\nТелефон: 8-912-441-00-22 | Почта: holodmash-izh@yandex.ru"
    )
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()

def export_to_excel_bytes(df):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="База ХолодМаш")
        ws = writer.sheets["База ХолодМаш"]
        header_fill = PatternFill(start_color="0056B3", end_color="0056B3", fill_type="solid")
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
# ==================== КОНЕЦ ЧАСТИ 1 ИЗ 4 ====================
# ==================== НАЧАЛО ЧАСТИ 2 ИЗ 4 ====================
st.set_page_config(page_title="ХОЛОДМАШ | База клиентов", page_icon="❄️", layout="wide")

st.markdown("""
    <style>
    /* Убираем двойные рамки (арки) у полей ввода */
    div[data-baseweb="input"], div[data-baseweb="textarea"], div[data-baseweb="select"] > div {
        border-radius: 8px !important;
        border: 1.5px solid #94A3B8 !important;
        background-color: #FFFFFF !important;
        box-shadow: none !important;
    }
    div[data-baseweb="input"]:focus-within, div[data-baseweb="textarea"]:focus-within {
        border-color: #0056B3 !important;
    }
    .stTextInput input, .stTextArea textarea {
        border: none !important;
        box-shadow: none !important;
        background: transparent !important;
    }
    /* Основные кнопки */
    .stButton>button {
        background-color: #0056B3 !important;
        color: white !important;
        border-radius: 8px !important;
        border: none !important;
        font-weight: 600 !important;
        padding: 0.55rem 1rem !important;
    }
    .stButton>button:hover { background-color: #003D82 !important; }

    /* Цветные кнопки фильтра в одну линию */
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) div[data-testid="stElementContainer"]:has(.filter-row-marker) {
        display: none !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) button {
        width: 100% !important;
        border-radius: 8px !important;
        padding: 0.6rem 0.5rem !important;
        font-weight: 700 !important;
        color: #1E293B !important;
        border: 1.5px solid #CBD5E1 !important;
        margin-top: 0 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) > div:nth-child(1) button {
        background-color: #DCFCE7 !important;
        border-color: #16A34A !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) > div:nth-child(2) button {
        background-color: #FEF9C3 !important;
        border-color: #CA8A04 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) > div:nth-child(3) button {
        background-color: #FEE2E2 !important;
        border-color: #DC2626 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.filter-row-marker) > div:nth-child(4) button {
        background-color: #F1F5F9 !important;
        border-color: #64748B !important;
    }

    /* Карточки клиентов в списке */
    div[data-testid="stExpander"] {
        border-radius: 10px !important;
        border: 1px solid #CBD5E1 !important;
        overflow: hidden !important;
        margin-bottom: 8px !important;
    }
    div[data-testid="stExpander"]:has(.marker-green) summary {
        background-color: #DCFCE7 !important;
        border-left: 6px solid #16A34A !important;
    }
    div[data-testid="stExpander"]:has(.marker-yellow) summary {
        background-color: #FEF9C3 !important;
        border-left: 6px solid #CA8A04 !important;
    }
    div[data-testid="stExpander"]:has(.marker-red) summary {
        background-color: #FEE2E2 !important;
        border-left: 6px solid #DC2626 !important;
    }
    div[data-testid="stExpander"]:has(.marker-gray) summary {
        background-color: #F1F5F9 !important;
        border-left: 6px solid #64748B !important;
    }
    .next-calls-box {
        background-color: #FFFBEB;
        border: 1.5px solid #F59E0B;
        border-radius: 10px;
        padding: 10px 14px;
        font-size: 13.5px;
        color: #1E293B;
        line-height: 1.5;
    }
    </style>
""", unsafe_allow_html=True)

MARKER_CLASS = {
    "Хороший / В работе": "marker-green",
    "Надо позвонить": "marker-yellow",
    "Плохой / Отказ": "marker-red",
    "Непонятно / Новый": "marker-gray",
}

def calc_textarea_height(text, min_h=110):
    if not text:
        return min_h
    lines = text.count("\n") + max(1, len(text) // 48) + 1
    return max(min_h, lines * 25 + 24)

if "active_status_filter" not in st.session_state:
    st.session_state.active_status_filter = None

conn, cursor = init_db()
cursor.execute("SELECT id, created_at, fio, company, phone, email, city, tkp, need, notes, status_color, category, call_date, image_url FROM contacts ORDER BY id DESC")
ALL_ROWS = cursor.fetchall()

upcoming_calls = sorted(
    [r for r in ALL_ROWS if r[12] and r[10] != "Плохой / Отказ"],
    key=lambda x: x[12]
)

top_l, top_r = st.columns([2.2, 1.5])
with top_l:
    st.title("❄️ ХОЛОДМАШ | Единая база клиентов")
    st.caption("Управление контрагентами по направлениям • 8 (912) 441-00-22")
with top_r:
    if upcoming_calls:
        lines_html = ["<b>📅 Следующие звонки:</b>"]
        for r in upcoming_calls[:4]:
            d_fmt = datetime.strptime(r[12], "%Y-%m-%d").strftime("%d.%m.%Y") if "-" in r[12] else r[12]
            c_name = r[2] or r[3] or "Клиент"
            c_phone = r[4] or "без номера"
            lines_html.append(f"• <b>{d_fmt}</b> — {c_name} (<code>{c_phone}</code>)")
        st.markdown(f"<div class='next-calls-box'>{'<br>'.join(lines_html)}</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='next-calls-box'><b>📅 Следующие звонки:</b><br>Запланированных звонков пока нет</div>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs([
    "➕ Внести нового клиента",
    f"🔍 Поиск по направлениям ({len(ALL_ROWS)})",
    "⚡ Подбор ВХ и КП в Word",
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
        call_date_val = st.date_input("Дата звонка", value=date.today(), disabled=not use_call_date)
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
                INSERT INTO contacts (fio, city, company, phone, email, tkp, need, notes, status_color, category, call_date, image_url, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (fio.strip(), city.strip(), company.strip(), phone.strip(), email.strip(), tkp.strip(), need.strip(), notes.strip(), status_color, category, c_date_str, image_data_url, now_str))
            conn.commit()
            st.success(f"✔️ Клиент '{fio or phone}' успешно добавлен в направление '{category}'!")
            st.rerun()
# ==================== КОНЕЦ ЧАСТИ 2 ИЗ 4 ====================

# ==================== НАЧАЛО ЧАСТИ 3 ИЗ 4 ====================
with tab2:
    search = st.text_input("🔎 Быстрый поиск (ФИО, тел +7/8/-, Город, Компания, кВт)")

    btn_cols = st.columns(4)
    status_keys = list(STATUS_COLORS.keys())
    for idx, st_name in enumerate(status_keys):
        with btn_cols[idx]:
            if idx == 0:
                st.markdown("<span class='filter-row-marker'></span>", unsafe_allow_html=True)
            is_active = (st.session_state.active_status_filter == st_name)
            btn_label = f"✓ {st_name}" if is_active else st_name
            if st.button(btn_label, key=f"fbtn_{idx}", use_container_width=True):
                if is_active:
                    st.session_state.active_status_filter = None
                else:
                    st.session_state.active_status_filter = st_name
                st.rerun()

    sub_tabs = st.tabs([f"📦 {cat}" for cat in CATEGORIES])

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
                    rec_id, created_at, fio_v, comp_v, phone_v, email_v, city_v, tkp_v, need_v, notes_v, _, _, _, img_v = rec
                    m_cls = MARKER_CLASS[r_st]
                    call_tag = f" | 📅 {r_cdate}" if r_cdate else ""

                    # Берем описание из Потребности (или из Заметок, если Потребность пустая)
                    raw_desc = (need_v or notes_v or "").replace("\n", " ").strip()
                    short_desc = (raw_desc[:95] + "...") if len(raw_desc) > 95 else raw_desc
                    desc_tag = f"  —  🎯 {short_desc}" if short_desc else ""

                    header_str = f"📋 {fio_v or 'Без имени'} | {comp_v or '-'} | 📞 {phone_v or '-'} ({city_v or '-'}) | ТКП: {tkp_v or '-'}{call_tag}{desc_tag}"

                    with st.expander(header_str):
                        st.markdown(f"<span class='{m_cls}'></span>", unsafe_allow_html=True)
                        with st.form(key=f"edit_{rec_id}"):
                            c_left, c_right = st.columns([1.15, 1])
                            with c_left:
                                ec1, ec2 = st.columns(2)
                                n_fio = ec1.text_input("ФИО", value=fio_v or "")
                                n_comp = ec2.text_input("Компания", value=comp_v or "")
                                n_phone = ec1.text_input("Телефон", value=phone_v or "")
                                n_email = ec2.text_input("Email", value=email_v or "")
                                n_city = ec1.text_input("Город", value=city_v or "")
                                n_tkp = ec2.text_input("ТКП", value=tkp_v or "")
                                n_cat = ec1.selectbox("Направление", CATEGORIES, index=CATEGORIES.index(cat))
                                n_st = ec2.selectbox("Цвет карточки", status_keys, index=status_keys.index(r_st))

                                has_d = bool(r_cdate)
                                u_chk = ec1.checkbox("Назначить звонок", value=has_d, key=f"chk_{rec_id}")
                                def_d = date.fromisoformat(r_cdate) if has_d else date.today()
                                u_dt = ec2.date_input("Дата звонка", value=def_d, key=f"dt_{rec_id}")

                                b1, b2 = st.columns(2)
                                save_clicked = b1.form_submit_button("💾 Сохранить", use_container_width=True)
                                del_clicked = b2.form_submit_button("🗑️ Удалить", use_container_width=True)
# ==================== КОНЕЦ ЧАСТИ 3 ИЗ 4 ====================

# ==================== НАЧАЛО ЧАСТИ 4 ИЗ 4 ====================
                            with c_right:
                                n_need = st.text_area("🎯 Потребность (ТЗ)", value=need_v or "", height=calc_textarea_height(need_v))
                                n_notes = st.text_area("📝 Рабочие заметки / Описание", value=notes_v or "", height=calc_textarea_height(notes_v))

                                if isinstance(img_v, str) and img_v.startswith("data:image"):
                                    st.markdown("**📸 Скриншот переписки:**")
                                    st.image(img_v, use_container_width=True)

                            if save_clicked:
                                fin_d = u_dt.isoformat() if u_chk else ""
                                cursor.execute("""
                                    UPDATE contacts SET fio=?, company=?, phone=?, email=?, city=?, tkp=?, category=?, status_color=?, call_date=?, need=?, notes=?
                                    WHERE id=?
                                """, (n_fio, n_comp, n_phone, n_email, n_city, n_tkp, n_cat, n_st, fin_d, n_need, n_notes, rec_id))
                                conn.commit()
                                st.rerun()
                            if del_clicked:
                                cursor.execute("DELETE FROM contacts WHERE id=?", (rec_id,))
                                conn.commit()
                                st.rerun()
            else:
                st.info(f"В направлении '{cat}' пока нет записей по выбранным фильтрам.")

with tab3:
    st.subheader("Модельный ряд серии ВХ и генератор КП в Word (.docx)")
    df_vx = pd.DataFrame(CHILLERS_VX, columns=["Модель", "Холод (кВт)", "Потребл. (кВт)", "Расход (м³/ч)", "Габариты (мм)", "Вес (кг)", "Цена"])
    st.dataframe(df_vx, use_container_width=True, hide_index=True)

    st.markdown("### 📄 Сформировать КП для клиента")
    kc1, kc2, kc3 = st.columns(3)
    sel_model = kc1.selectbox("Модель чиллера:", [m[0] for m in CHILLERS_VX])
    m_data = next(m for m in CHILLERS_VX if m[0] == sel_model)
    kp_client = kc2.text_input("ФИО клиента:", placeholder="Иван Иванович")
    kp_comp = kc3.text_input("Компания:", placeholder="ООО Завод")

    kc4, kc5 = st.columns(2)
    kp_days = kc4.text_input("Срок изготовления (раб. дней):", value="15-20")
    kp_price = kc5.text_input("Цена в КП:", value=m_data[6])

    docx_bytes = build_word_kp(kp_client, kp_comp, m_data, kp_days, kp_price)
    st.download_button(
        label=f"📄 Скачать готовое КП на {m_data[0]} в Word (.docx)",
        data=docx_bytes,
        file_name=f"КП_ХолодМаш_{m_data[0]}.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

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
                    INSERT INTO contacts (fio, company, phone, email, need, category, city, tkp, notes, status_color, call_date, image_url, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (fio_i, comp_i, ph_i, em_i, need_i, final_cat, city_i, tkp_i, notes_i, final_st, "", "-", now_str))
                if norm_p:
                    existing_phones.add(norm_p)
                added += 1
            conn.commit()
            st.success(f"Готово! Добавлено клиентов из Excel: {added}")
            st.rerun()

conn.close()
# ==================== КОНЕЦ ЧАСТИ 4 ИЗ 4 ====================
