import re
import base64
from io import BytesIO
from datetime import datetime
import streamlit as st
import pandas as pd
import psycopg2
from openpyxl.styles import Font, PatternFill, Alignment

st.set_page_config(page_title="НПО «ХолодМаш» | Единая CRM-база", page_icon="❄️", layout="wide")

# Фирменный стиль НПО «ХолодМаш»
st.markdown("""
<style>
    .stTextInput>div>div>input, .stTextArea>div>div>textarea, .stSelectbox>div>div {
        border-radius: 10px !important;
        border: 1px solid #0284C7 !important;
        background-color: #F8FAFC !important;
    }
    .stButton>button {
        background-color: #0284C7 !important;
        color: white !important;
        border-radius: 10px !important;
        border: none !important;
        font-weight: 600 !important;
        padding: 0.55rem 1rem !important;
    }
    .stButton>button:hover {
        background-color: #0369A1 !important;
    }
    .status-badge {
        padding: 4px 10px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 13px;
        display: inline-block;
        color: #1E293B;
    }
</style>
""", unsafe_allow_html=True)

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


def get_conn():
    return psycopg2.connect(st.secrets["postgres"]["uri"])


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            id SERIAL PRIMARY KEY,
            fio TEXT,
            city TEXT,
            company TEXT,
            phone TEXT,
            email TEXT,
            tkp TEXT,
            need TEXT,
            notes TEXT,
            status_color TEXT,
            category TEXT,
            image_url TEXT,
            created_at TEXT
        )
    """)
    for col in ["phone", "tkp", "status_color", "category"]:
        cur.execute(f"ALTER TABLE contacts ADD COLUMN IF NOT EXISTS {col} TEXT")
    conn.commit()
    cur.close()
    conn.close()


def normalize_phone(text):
    digits = re.sub(r"\D", "", str(text or ""))
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return digits[1:]
    return digits


def export_to_excel_bytes(df):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="База ХолодМаш")
        ws = writer.sheets["База ХолодМаш"]
        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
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


try:
    init_db()
except Exception as e:
    st.error(f"Ошибка подключения к Supabase: {e}")
    st.stop()

st.title("❄️ НПО «ХОЛОДМАШ» | Облачная CRM-база")
st.caption("Синхронизация с Supabase 24/7 • Доступ с ПК и телефона • 8 (912) 441-00-22")

tab_add, tab_list, tab_calc = st.tabs(["➕ Новый клиент", "🔍 База клиентов (поиск и цвета)", "⚡ Подбор чиллеров ВХ"])

with tab_add:
    c1, c2 = st.columns(2)
    with c1:
        fio = st.text_input("👤 ФИО представителя *", placeholder="Иванов Иван Иванович")
        company = st.text_input("🏢 Компания", placeholder="ООО Холодмаш")
        phone = st.text_input("📞 Телефон", placeholder="+7 (912) 441-00-22")
        email = st.text_input("✉️ Почта (Email)", placeholder="client@mail.ru")
        city = st.text_input("🌆 Город", placeholder="Ижевск")

    with c2:
        category = st.selectbox("⚙️ Направление", options=CATEGORIES, index=0)
        status_color = st.selectbox("🎨 Цвет / Статус сделки", options=list(STATUS_COLORS.keys()), index=3)
        tkp = st.text_input("📄 Номер ТКП", placeholder="205")
        need = st.text_area("🎯 Описание / Потребность (ТЗ)", height=90, placeholder="Мощность кВт, температура воды/гликоля...")
        notes = st.text_area("📝 В разговоре / Заметки", height=90, placeholder="Когда перезвонить, итоги разговора...")
        uploaded_file = st.file_uploader("📸 Скриншот переписки (.png, .jpg)", type=["jpg", "jpeg", "png"])

    if st.button("💾 Сохранить клиента в облачную базу", use_container_width=True):
        if not fio.strip() and not phone.strip():
            st.error("Укажите хотя бы ФИО или номер телефона!")
        else:
            img_data = "-"
            if uploaded_file is not None:
                b64 = base64.b64encode(uploaded_file.getvalue()).decode("utf-8")
                mime = uploaded_file.type or "image/png"
                img_data = f"data:{mime};base64,{b64}"
            now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO contacts (fio, city, company, phone, email, tkp, need, notes, status_color, category, image_url, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (fio.strip(), city.strip(), company.strip(), phone.strip(), email.strip(), tkp.strip(), need.strip(), notes.strip(), status_color, category, img_data, now_str))
            conn.commit()
            cur.close()
            conn.close()
            st.success(f"✔️ Клиент «{fio or phone}» сохранен в базу Supabase!")
with tab_list:
    f1, f2, f3 = st.columns([2, 1, 1])
    with f1:
        search_q = st.text_input("🔎 Поиск (ФИО, телефон в любом формате +7/8/-, город, компания, кВт):")
    with f2:
        cat_filter = st.selectbox("Направление:", ["Все направления"] + CATEGORIES)
    with f3:
        st_filter = st.selectbox("Цвет / Статус:", ["Все статусы"] + list(STATUS_COLORS.keys()))

    # Легенда цветов
    leg_cols = st.columns(4)
    for idx, (st_name, (hex_bg, _)) in enumerate(STATUS_COLORS.items()):
        leg_cols[idx].markdown(f"<div class='status-badge' style='background:{hex_bg}; width:100%; text-align:center;'>{st_name}</div>", unsafe_allow_html=True)

    st.markdown("---")

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, created_at, fio, company, phone, email, city, tkp, need, notes, status_color, category, image_url
        FROM contacts ORDER BY id DESC LIMIT 1000
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()

    q_lower = search_q.lower().strip()
    q_phone = normalize_phone(search_q)

    filtered = []
    for r in rows:
        r_cat = r[11] or "Чиллеры"
        r_st = r[10] if r[10] in STATUS_COLORS else "Непонятно / Новый"
        if cat_filter != "Все направления" and r_cat != cat_filter:
            continue
        if st_filter != "Все статусы" and r_st != st_filter:
            continue
        if q_lower:
            text_blob = " ".join(str(x or "") for x in r[2:10]).lower()
            r_phone = normalize_phone(r[4])
            phone_hit = bool(q_phone and len(q_phone) >= 3 and q_phone in r_phone)
            if not (q_lower in text_blob or phone_hit):
                continue
        filtered.append((r, r_cat, r_st))

    st.write(f"Найдено клиентов: **{len(filtered)}**")

    if filtered:
        export_rows = [
            [r[2], r[3], r[4], r[5], r[8], r[11], r[6], r[7], r[9], r_st]
            for r, _, r_st in filtered
        ]
        df_exp = pd.DataFrame(export_rows, columns=["ФИО", "Компания", "Телефон", "Почта", "Описание", "Деятельность", "Город", "ТКП", "В разговоре", "Статус"])
        st.download_button(
            label="📊 Скачать текущую выборку в Excel (.xlsx) с цветами",
            data=export_to_excel_bytes(df_exp),
            file_name="База_ХолодМаш.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    for r, r_cat, r_st in filtered:
        rec_id, created_at, fio_v, comp_v, phone_v, email_v, city_v, tkp_v, need_v, notes_v, _, _, img_v = r
        hex_bg = STATUS_COLORS[r_st][0]
        header_line = f"{fio_v or 'Без имени'} | {comp_v or '-'} | 📞 {phone_v or '-'} | 🌆 {city_v or '-'} | ТКП: {tkp_v or '-'} — [{r_st}]"

        with st.expander(header_line):
            st.markdown(f"<div class='status-badge' style='background:{hex_bg}; margin-bottom:10px;'>Статус: {r_st} • Направление: {r_cat} • Добавлен: {created_at or '-'}</div>", unsafe_allow_html=True)
            col_left, col_right = st.columns([1.3, 1])

            with col_left:
                with st.form(key=f"edit_form_{rec_id}"):
                    ec1, ec2 = st.columns(2)
                    new_fio = ec1.text_input("ФИО", value=fio_v or "")
                    new_comp = ec2.text_input("Компания", value=comp_v or "")
                    new_phone = ec1.text_input("Телефон", value=phone_v or "")
                    new_email = ec2.text_input("Почта", value=email_v or "")
                    new_city = ec1.text_input("Город", value=city_v or "")
                    new_tkp = ec2.text_input("ТКП", value=tkp_v or "")
                    new_cat = ec1.selectbox("Направление", CATEGORIES, index=CATEGORIES.index(r_cat) if r_cat in CATEGORIES else 0)
                    new_st = ec2.selectbox("Цвет / Статус", list(STATUS_COLORS.keys()), index=list(STATUS_COLORS.keys()).index(r_st))
                    new_need = st.text_area("Описание / ТЗ", value=need_v or "", height=75)
                    new_notes = st.text_area("В разговоре", value=notes_v or "", height=75)

                    b1, b2 = st.columns(2)
                    if b1.form_submit_button("💾 Сохранить изменения"):
                        conn = get_conn()
                        cur = conn.cursor()
                        cur.execute("""
                            UPDATE contacts SET fio=%s, company=%s, phone=%s, email=%s, city=%s, tkp=%s, category=%s, status_color=%s, need=%s, notes=%s
                            WHERE id=%s
                        """, (new_fio, new_comp, new_phone, new_email, new_city, new_tkp, new_cat, new_st, new_need, new_notes, rec_id))
                        conn.commit()
                        cur.close()
                        conn.close()
                        st.rerun()

                    if b2.form_submit_button("🗑️ Удалить клиента"):
                        conn = get_conn()
                        cur = conn.cursor()
                        cur.execute("DELETE FROM contacts WHERE id=%s", (rec_id,))
                        conn.commit()
                        cur.close()
                        conn.close()
                        st.rerun()

            with col_right:
                st.markdown("**📋 Быстрое копирование:**")
                if phone_v:
                    st.code(phone_v, language=None)
                if email_v:
                    st.code(email_v, language=None)
                reply_text = (
                    f"Добрый день{', ' + fio_v if fio_v else ''}! Меня зовут Рустам, НПО «ХолодМаш» (г. Ижевск).\n"
                    f"Мы изготавливаем промышленные чиллеры под заказ под ваши задачи.\n"
                    f"Подскажите, пожалуйста, какие у вас основные параметры (требуемая мощность охлаждения, температура воды или гликоля)?\n"
                    f"Можем обсудить детали по телефону 8-912-441-00-22, или отправьте запрос на почту holodmash-izh@yandex.ru."
                )
                st.text_area("Шаблон ответа (нажмите иконку копирования справа сверху):", value=reply_text, height=115, key=f"tpl_{rec_id}")

                if isinstance(img_v, str) and img_v.startswith("data:image"):
                    st.markdown("**📸 Скриншот переписки:**")
                    st.image(img_v, use_container_width=True)

with tab_calc:
    st.subheader("Модельный ряд серии ВХ (R507, вход +12°C / выход +7°C)")
    df_vx = pd.DataFrame(CHILLERS_VX, columns=["Модель", "Холод (кВт)", "Потребл. (кВт)", "Расход (м³/ч)", "Габариты (мм)", "Вес (кг)", "Цена"])
    st.dataframe(df_vx, use_container_width=True, hide_index=True)

    sel_model = st.selectbox("Выберите модель для формирования текста КП:", [m[0] for m in CHILLERS_VX])
    m_data = next(m for m in CHILLERS_VX if m[0] == sel_model)
    kp_msg = (
        f"Предлагаем промышленный чиллер {m_data[0]} (производство НПО «ХолодМаш», г. Ижевск):\n"
        f"• Холодопроизводительность: {m_data[1]} кВт (при +12/+7 °C)\n"
        f"• Потребляемая мощность: {m_data[2]} кВт | Расход: {m_data[3]} м³/ч\n"
        f"• Габариты: {m_data[4]} мм, вес {m_data[5]} кг\n"
        f"• Базовая стоимость: {m_data[6]}\n"
        f"Контакты: Рустам, 8-912-441-00-22, holodmash-izh@yandex.ru"
    )
    st.text_area("Готовый текст для отправки клиенту (скопируйте):", value=kp_msg, height=150)
