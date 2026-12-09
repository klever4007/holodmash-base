import ssl
import streamlit as st
import pg8000.dbapi

st.set_page_config(page_title="НПО «ХолодМаш»", layout="wide")
st.title("❄️ НПО «ХолодМаш» — Проверка связи с базой")

try:
    pg = st.secrets["postgres"]
    ssl_ctx = ssl.create_default_context()
    ssl_ctx.check_hostname = False
    ssl_ctx.verify_mode = ssl.CERT_NONE

    db_host = ".".join(["aws-0-eu-west-1", "pooler", "supabase", "com"])

    conn = pg8000.dbapi.connect(
        host=db_host,
        port=int(pg["port"]),
        database=pg["dbname"],
        user=pg["user"],
        password=pg["password"],
        ssl_context=ssl_ctx
    )
    cur = conn.cursor()
    cur.execute("SELECT version();")
    ver = cur.fetchone()[0]
    cur.close()
    conn.close()
    st.success(f"✅ Связь с базой Supabase установлена! ({ver[:35]}...)")
except Exception as e:
    st.error(f"❌ Ошибка подключения: {e}")
