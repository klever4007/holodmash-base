import streamlit as st
import streamlit.components.v1 as components
import random
import time

st.set_page_config(page_title="D&D 2D CO-OP | Holodmash", page_icon="🐉", layout="wide")

st.markdown("""
    <style>
    .block-container { padding-top: 0.8rem; padding-bottom: 0.5rem; max-width: 1200px; }
    header, footer { visibility: hidden; }
    .stButton>button {
        border-radius: 10px !important;
        font-weight: bold !important;
        height: 44px;
        background-color: #1E293B !important;
        color: #F8FAFC !important;
        border: 1px solid #334155 !important;
    }
    .stButton>button:hover {
        border-color: #FFD700 !important;
        color: #FFD700 !important;
    }
    </style>
""", unsafe_allow_html=True)

GRID_W, GRID_H = 15, 10
def new_floor(floor_num):
    grid = [[1 for _ in range(GRID_W)] for _ in range(GRID_H)]
    for y in range(1, GRID_H - 1):
        for x in range(1, GRID_W - 1):
            grid[y][x] = 0
    for _ in range(16):
        wx, wy = random.randint(2, GRID_W - 3), random.randint(2, GRID_H - 3)
        grid[wy][wx] = 1

    free = [(x, y) for y in range(1, GRID_H - 1) for x in range(1, GRID_W - 1) if grid[y][x] == 0]
    random.shuffle(free)

    entities = []
    ex, ey = free.pop()
    if 3 > floor_num:
        entities.append({"id": "exit", "type": "exit", "name": "Портал", "x": ex, "y": ey, "hp": 1, "max_hp": 1, "ac": 0, "atk": 0, "die": 0})
    else:
        entities.append({"id": "boss", "type": "boss", "name": "Дракон Малкор", "x": ex, "y": ey, "hp": 95, "max_hp": 95, "ac": 15, "atk": 6, "die": 10})

    mobs = [
        ("goblin", "Гоблин", 15 + floor_num * 3, 12, 3, 6),
        ("skeleton", "Скелет", 20 + floor_num * 4, 13, 4, 8),
        ("orc", "Орк", 26 + floor_num * 4, 14, 5, 8),
    ]
    for i in range(4 + floor_num):
        if not free:
            break
        mx, my = free.pop()
        tp, nm, hp, ac, atk, die = random.choice(mobs)
        entities.append({"id": f"m_{i}", "type": tp, "name": nm, "x": mx, "y": my, "hp": hp, "max_hp": hp, "ac": ac, "atk": atk, "die": die})

    for i in range(2):
        if free:
            cx, cy = free.pop()
            entities.append({"id": f"c_{i}", "type": "chest", "name": "Сундук", "x": cx, "y": cy, "hp": 1, "max_hp": 1, "ac": 0, "atk": 0, "die": 0})

    return {
        "floor": floor_num,
        "grid": grid,
        "players": {},
        "entities": entities,
        "logs": [f"Этаж {floor_num} открыт! Управляй с клавиатуры WASD / Стрелки."]
    }

@st.cache_resource
def get_rooms():
    return {}

rooms = get_rooms()
def add_log(room, msg):
    room["logs"].append(msg)
    if len(room["logs"]) > 11:
        room["logs"].pop(0)

def mobs_turn(room):
    alive = [p for p in room["players"].values() if p["hp"] > 0]
    if not alive:
        return
    for ent in room["entities"]:
        if ent["type"] in ("exit", "chest"):
            continue
        target = min(alive, key=lambda p: abs(p["x"] - ent["x"]) + abs(p["y"] - ent["y"]))
        dx, dy = target["x"] - ent["x"], target["y"] - ent["y"]
        dist = abs(dx) + abs(dy)
        if dist == 1:
            d20 = random.randint(1, 20)
            tot = d20 + ent["atk"]
            if d20 == 20 or (d20 != 1 and tot >= target["ac"]):
                dmg = random.randint(1, ent["die"]) + (3 if d20 == 20 else 0)
                target["hp"] = max(0, target["hp"] - dmg)
                add_log(room, f"👹 {ent['name']} [{d20}+{ent['atk']}={tot}] бьет {target['name']}: -{dmg} HP!")
            else:
                add_log(room, f"🛡️ {target['name']} уклонился от {ent['name']}!")
        elif 5 >= dist:
            sx = 1 if dx > 0 else (-1 if 0 > dx else 0)
            sy = 1 if dy > 0 else (-1 if 0 > dy else 0)
            for nx, ny in [(ent["x"] + sx, ent["y"]), (ent["x"], ent["y"] + sy)]:
                occ = any(e["x"] == nx and e["y"] == ny for e in room["entities"]) or any(p["x"] == nx and p["y"] == ny and p["hp"] > 0 for p in alive)
                if nx >= 0 and GRID_W > nx and ny >= 0 and GRID_H > ny and room["grid"][ny][nx] == 0 and not occ:
                    ent["x"], ent["y"] = nx, ny
                    break
def do_move(room, pname, dx, dy):
    p = room["players"].get(pname)
    if not p or 0 >= p["hp"]:
        return
    nx, ny = p["x"] + dx, p["y"] + dy
    if not (nx >= 0 and GRID_W > nx and ny >= 0 and GRID_H > ny) or room["grid"][ny][nx] == 1:
        return
    if any(o["x"] == nx and o["y"] == ny and o["hp"] > 0 and o["name"] != pname for o in room["players"].values()):
        return

    target = next((e for e in room["entities"] if e["x"] == nx and e["y"] == ny), None)
    if target is None:
        p["x"], p["y"] = nx, ny
        mobs_turn(room)
    elif target["type"] == "chest":
        room["entities"].remove(target)
        p["x"], p["y"] = nx, ny
        loot = random.randint(25, 50)
        p["gold"] += loot
        p["die"] += 2
        add_log(room, f"📦 {pname} открыл сундук: +{loot}G и улучшил оружие!")
        mobs_turn(room)
    elif target["type"] == "exit":
        nxt = room["floor"] + 1
        old_p = room["players"]
        nw = new_floor(nxt)
        free = [(x, y) for y in range(GRID_H) for x in range(GRID_W) if nw["grid"][y][x] == 0]
        for pl in old_p.values():
            px, py = free.pop()
            pl["x"], pl["y"] = px, py
            pl["hp"] = min(pl["max_hp"], pl["hp"] + 15)
            pl["mana"] = pl["max_mana"]
        room.clear()
        room.update(nw)
        room["players"] = old_p
        add_log(room, f"🌀 {pname} перевел отряд на ЭТАЖ {nxt}!")
    else:
        d20 = random.randint(1, 20)
        tot = d20 + p["atk"]
        crit_n = 19 if p["cls"] == "rogue" else 20
        if d20 >= crit_n or (d20 != 1 and tot >= target["ac"]):
            dmg = random.randint(1, p["die"]) + 3
            if d20 >= crit_n:
                dmg *= 2
                add_log(room, f"🌟 КРИТ! {pname} наносит {dmg} урона по {target['name']}!")
            else:
                add_log(room, f"⚔️ {pname} [{d20}+{p['atk']}={tot}] -> {target['name']}: -{dmg} HP")
            target["hp"] -= dmg
            if 0 >= target["hp"]:
                room["entities"].remove(target)
                rew = random.randint(15, 30)
                p["gold"] += rew
                add_log(room, f"🏆 {pname} убил {target['name']} (+{rew}G)!")
        else:
            add_log(room, f"🛡️ {pname} промахнулся по {target['name']} [{d20}+{p['atk']} vs {target['ac']}]")
        mobs_turn(room)

def do_skill(room, pname):
    p = room["players"].get(pname)
    if not p or 0 >= p["hp"]:
        return
    if 0 >= p["mana"]:
        add_log(room, f"❌ У {pname} нет энергии!")
        return
    p["mana"] -= 1
    hit = False
    for ent in room["entities"][:]:
        if ent["type"] not in ("exit", "chest") and 2 >= abs(ent["x"] - p["x"]) and 2 >= abs(ent["y"] - p["y"]):
            dmg = random.randint(10, 18) + p["atk"]
            ent["hp"] -= dmg
            hit = True
            if 0 >= ent["hp"]:
                room["entities"].remove(ent)
                p["gold"] += 20
                add_log(room, f"🔥 {pname} сжег {ent['name']} спецприемом!")
    add_log(room, f"✨ {pname} применил спецприем!" if hit else f"💨 {pname} применил спецприем впустую.")
    mobs_turn(room)

def do_heal(room, pname):
    p = room["players"].get(pname)
    if not p or 0 >= p["hp"]:
        return
    if p["potions"] > 0 and p["max_hp"] > p["hp"]:
        p["potions"] -= 1
        h = random.randint(12, 20)
        p["hp"] = min(p["max_hp"], p["hp"] + h)
        add_log(room, f"🧪 {pname} выпил зелье: +{h} HP!")
        mobs_turn(room)
def render_svg(room, me_name):
    T = 50
    W, H = GRID_W * T, GRID_H * T
    me = room["players"].get(me_name)
    svg = [f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#08090D;border-radius:14px;border:2px solid #334155;display:block;margin:auto;box-shadow:0 0 25px rgba(0,0,0,0.8);">']

    for y in range(GRID_H):
        for x in range(GRID_W):
            px, py = x * T, y * T
            vis = True
            if me:
                vis = 5.5 >= ((x - me["x"])**2 + (y - me["y"])**2)**0.5
            if room["grid"][y][x] == 1:
                c1 = "#2C303D" if vis else "#14161D"
                svg.append(f'<rect x="{px}" y="{py}" width="{T}" height="{T}" fill="{c1}"/>')
                if vis:
                    svg.append(f'<rect x="{px}" y="{py}" width="{T}" height="10" fill="#464C5E"/>')
            else:
                c2 = "#1B1D26" if vis else "#0E0F15"
                svg.append(f'<rect x="{px}" y="{py}" width="{T}" height="{T}" fill="{c2}" stroke="#222530" stroke-width="1"/>')

    for ent in room["entities"]:
        if me and ent["type"] != "exit":
            if ((ent["x"] - me["x"])**2 + (ent["y"] - me["y"])**2)**0.5 > 5.5:
                continue
        px, py = ent["x"] * T, ent["y"] * T
        cx, cy = px + T // 2, py + T // 2
        if ent["type"] == "exit":
            svg.append(f'<circle cx="{cx}" cy="{cy}" r="16" fill="#0284C7" stroke="#7DD3FC" stroke-width="3"/>')
        elif ent["type"] == "chest":
            svg.append(f'<rect x="{px+10}" y="{py+16}" width="30" height="22" rx="4" fill="#92400E" stroke="#FFD700" stroke-width="2"/>')
            svg.append(f'<rect x="{px+10}" y="{py+24}" width="30" height="4" fill="#FFD700"/>')
        elif ent["type"] == "boss":
            svg.append(f'<polygon points="{px+2},{py+12} {px+20},{py+25} {px+6},{py+40}" fill="#9F1239"/>')
            svg.append(f'<polygon points="{px+48},{py+12} {px+30},{py+25} {px+44},{py+40}" fill="#9F1239"/>')
            svg.append(f'<circle cx="{cx}" cy="{cy+2}" r="18" fill="#E11D48"/>')
            svg.append(f'<rect x="{cx-8}" y="{cy-4}" width="5" height="5" fill="#FEF08A"/>')
            svg.append(f'<rect x="{cx+3}" y="{cy-4}" width="5" height="5" fill="#FEF08A"/>')
        else:
            col = "#4ADE80" if ent["type"] == "goblin" else ("#E2E8F0" if ent["type"] == "skeleton" else "#D97706")
            svg.append(f'<circle cx="{cx}" cy="{cy+2}" r="14" fill="{col}"/>')
            svg.append(f'<rect x="{cx-6}" y="{cy-3}" width="4" height="4" fill="#EF4444"/>')
            svg.append(f'<rect x="{cx+2}" y="{cy-3}" width="4" height="4" fill="#EF4444"/>')

        if ent["max_hp"] > 1:
            hw = int((T - 10) * max(0, ent["hp"] / ent["max_hp"]))
            svg.append(f'<rect x="{px+5}" y="{py+2}" width="{T-10}" height="5" fill="#450A0A"/>')
            svg.append(f'<rect x="{px+5}" y="{py+2}" width="{hw}" height="5" fill="#EF4444"/>')

    for nm, pl in room["players"].items():
        if 0 >= pl["hp"]:
            continue
        px, py = pl["x"] * T, pl["y"] * T
        cx = px + T // 2
        col = "#3B82F6" if pl["cls"] == "warrior" else ("#10B981" if pl["cls"] == "rogue" else "#8B5CF6")
        if nm == me_name:
            svg.append(f'<rect x="{px+3}" y="{py+3}" width="{T-6}" height="{T-6}" rx="6" fill="none" stroke="#FFD700" stroke-width="2"/>')
        svg.append(f'<rect x="{px+13}" y="{py+18}" width="24" height="24" rx="4" fill="{col}"/>')
        svg.append(f'<circle cx="{cx}" cy="{py+14}" r="9" fill="#CBD5E1"/>')
        svg.append(f'<rect x="{px+38}" y="{py+10}" width="4" height="26" fill="#F8FAFC"/>')
        hw = int((T - 10) * max(0, pl["hp"] / pl["max_hp"]))
        svg.append(f'<rect x="{px+5}" y="{py+2}" width="{T-10}" height="4" fill="#450A0A"/>')
        svg.append(f'<rect x="{px+5}" y="{py+2}" width="{hw}" height="4" fill="#4ADE80"/>')
        svg.append(f'<text x="{cx}" y="{py-3}" fill="#FFFFFF" font-size="11" font-weight="bold" font-family="Arial" text-anchor="middle">{nm}</text>')

    svg.append('</svg>')
    return "".join(svg)
if "joined" not in st.session_state:
    st.session_state.joined = False
    st.session_state.pname = ""
    st.session_state.rcode = "1111"

if not st.session_state.joined:
    st.title("🐉 D&D 2D CO-OP ЛОББИ (Сервер Holodmash)")
    st.info("Введи РАЗНЫЕ имена с другом и ОДИНАКОВЫЙ код комнаты (например 1111).")
    c1, c2, c3 = st.columns(3)
    with c1:
        nm_in = st.text_input("Твое имя", placeholder="Рустам")
    with c2:
        rm_in = st.text_input("Код комнаты", value="1111")
    with c3:
        cl_in = st.selectbox("Класс героя", ["Воин (42 HP, КБ 16)", "Плут (30 HP, КБ 14)", "Маг (26 HP, КБ 12)"])

    if st.button("⚔️ ВОЙТИ В КОМНАТУ", use_container_width=True):
        pname = nm_in.strip() or f"Герой_{random.randint(10, 99)}"
        rcode = rm_in.strip() or "1111"
        if rcode not in rooms:
            rooms[rcode] = new_floor(1)
        room = rooms[rcode]
        if pname not in room["players"]:
            free = [(x, y) for y in range(GRID_H) for x in range(GRID_W) if room["grid"][y][x] == 0]
            px, py = random.choice(free)
            if "Воин" in cl_in:
                room["players"][pname] = {"name": pname, "cls": "warrior", "x": px, "y": py, "hp": 42, "max_hp": 42, "ac": 16, "atk": 5, "die": 8, "mana": 2, "max_mana": 2, "potions": 2, "gold": 30}
            elif "Плут" in cl_in:
                room["players"][pname] = {"name": pname, "cls": "rogue", "x": px, "y": py, "hp": 30, "max_hp": 30, "ac": 14, "atk": 6, "die": 6, "mana": 3, "max_mana": 3, "potions": 2, "gold": 30}
            else:
                room["players"][pname] = {"name": pname, "cls": "mage", "x": px, "y": py, "hp": 26, "max_hp": 26, "ac": 12, "atk": 5, "die": 10, "mana": 4, "max_mana": 4, "potions": 2, "gold": 30}
            add_log(room, f"✨ {pname} вошел в комнату #{rcode}!")
        st.session_state.joined = True
        st.session_state.pname = pname
        st.session_state.rcode = rcode
        st.rerun()
    st.stop()
pname = st.session_state.pname
rcode = st.session_state.rcode
if rcode not in rooms:
    rooms[rcode] = new_floor(1)
room = rooms[rcode]
me = room["players"].get(pname)

if not me:
    st.session_state.joined = False
    st.rerun()

col_map, col_ui = st.columns([1.75, 1])

@st.fragment(run_every=0.8)
def live_arena():
    st.markdown(f"### 🟢 КОМНАТА #{rcode}  |  ЭТАЖ {room['floor']}/3  |  Игроков: {len(room['players'])}")
    st.markdown(render_svg(room, pname), unsafe_allow_html=True)
    for pl in room["players"].values():
        st_txt = f"❤️ {pl['hp']}/{pl['max_hp']} | ✨ {pl['mana']}/{pl['max_mana']} | 🛡️ КБ {pl['ac']} | 💰 {pl['gold']}G" if pl["hp"] > 0 else "💀 ПАЛ В БОЮ"
        st.write(f"**{pl['name']}** — {st_txt}")

with col_map:
    live_arena()

with col_ui:
    st.subheader("⌨️ Клавиатура: WASD / Стрелки")
    _, b_u, _ = st.columns(3)
    with b_u:
        if st.button("⬆️ [W]", use_container_width=True):
            do_move(room, pname, 0, -1)
            st.rerun()
    b_l, b_d, b_r = st.columns(3)
    with b_l:
        if st.button("⬅️ [A]", use_container_width=True):
            do_move(room, pname, -1, 0)
            st.rerun()
    with b_d:
        if st.button("⬇️ [S]", use_container_width=True):
            do_move(room, pname, 0, 1)
            st.rerun()
    with b_r:
        if st.button("➡️ [D]", use_container_width=True):
            do_move(room, pname, 1, 0)
            st.rerun()

    c_s, c_h = st.columns(2)
    with c_s:
        if st.button(f"🔥 Навык [SPACE] ({me['mana']})", use_container_width=True):
            do_skill(room, pname)
            st.rerun()
    with c_h:
        if st.button(f"🧪 Зелье [H] ({me['potions']})", use_container_width=True):
            do_heal(room, pname)
            st.rerun()

    st.markdown("**Лавка за золото:**")
    s1, s2, s3 = st.columns(3)
    with s1:
        if st.button("🧪 20G", use_container_width=True) and me["gold"] >= 20:
            me["gold"] -= 20; me["potions"] += 1; st.rerun()
    with s2:
        if st.button("⚔️ +2 (40G)", use_container_width=True) and me["gold"] >= 40:
            me["gold"] -= 40; me["die"] += 2; st.rerun()
    with s3:
        if st.button("🛡️ +1 (45G)", use_container_width=True) and me["gold"] >= 45:
            me["gold"] -= 45; me["ac"] += 1; st.rerun()

    if 0 >= me["hp"]:
        if st.button("💖 ВОЗРОДИТЬСЯ", use_container_width=True):
            me["hp"] = me["max_hp"]; me["mana"] = me["max_mana"]; st.rerun()

    st.markdown("### 📜 Журнал боя:")
    for line in reversed(room["logs"]):
        st.caption(line)

    if st.button("🚪 Выйти в лобби", use_container_width=True):
        st.session_state.joined = False
        st.rerun()

components.html("""
<script>
const doc = window.parent.document;
if (!doc._dndKeyHooked2) {
  doc._dndKeyHooked2 = true;
  let lastPress = 0;
  doc.addEventListener("keydown", function(e) {
    if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA")) return;
    const now = Date.now();
    if (120 > now - lastPress) return;

    const k = e.key.toLowerCase();
    let label = null;
    if (k === "w" || k === "arrowup" || k === "ц") label = "⬆️";
    else if (k === "s" || k === "arrowdown" || k === "ы") label = "⬇️";
    else if (k === "a" || k === "arrowleft" || k === "ф") label = "⬅️";
    else if (k === "d" || k === "arrowright" || k === "в") label = "➡️";
    else if (k === " ") label = "🔥";
    else if (k === "h" || k === "р") label = "🧪 Зелье";

    if (label) {
      e.preventDefault();
      lastPress = now;
      const btns = Array.from(doc.querySelectorAll("button"));
      const target = btns.find(b => b.innerText && b.innerText.includes(label));
      if (target) target.click();
    }
  });
}
</script>
""", height=0)
