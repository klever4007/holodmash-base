import streamlit as st
import random

st.set_page_config(page_title="D&D ONLINE | Holodmash Arena", page_icon="🐉", layout="wide")

GRID_W, GRID_H = 12, 9

def generate_new_world(floor_num):
    grid = [[1 for _ in range(GRID_W)] for _ in range(GRID_H)]
    for y in range(1, GRID_H - 1):
        for x in range(1, GRID_W - 1):
            grid[y][x] = 0
    for _ in range(10):
        wx, wy = random.randint(2, GRID_W - 3), random.randint(2, GRID_H - 3)
        grid[wy][wx] = 1

    free = [(x, y) for y in range(1, GRID_H - 1) for x in range(1, GRID_W - 1) if grid[y][x] == 0]
    random.shuffle(free)

    enemies = []
    if floor_num == 3:
        bx, by = free.pop()
        enemies.append({"name": "Дракон Малкор", "x": bx, "y": by, "hp": 85, "max_hp": 85, "ac": 15, "atk": 6, "die": 10, "icon": "🐉"})
    else:
        ex, ey = free.pop()
        enemies.append({"name": "Портал вниз", "x": ex, "y": ey, "hp": 1, "max_hp": 1, "ac": 0, "atk": 0, "die": 0, "icon": "🌀"})

    mob_pool = [
        ("Гоблин", 16 + floor_num * 3, 12, 3, 6, "👺"),
        ("Скелет", 22 + floor_num * 4, 13, 4, 8, "💀"),
        ("Орк", 28 + floor_num * 4, 14, 5, 8, "👹"),
    ]
    for _ in range(3 + floor_num):
        if not free:
            break
        mx, my = free.pop()
        n, hp, ac, atk, die, ic = random.choice(mob_pool)
        enemies.append({"name": n, "x": mx, "y": my, "hp": hp, "max_hp": hp, "ac": ac, "atk": atk, "die": die, "icon": ic})

    for _ in range(2):
        if free:
            cx, cy = free.pop()
            enemies.append({"name": "Сундук", "x": cx, "y": cy, "hp": 1, "max_hp": 1, "ac": 0, "atk": 0, "die": 0, "icon": "📦"})

    return {
        "floor": floor_num,
        "grid": grid,
        "players": {},
        "enemies": enemies,
        "logs": [f"Этаж {floor_num} создан! Ждем героев по сети..."]
    }

@st.cache_resource
def get_shared_world():
    return generate_new_world(1)
def add_log(state, msg):
    state["logs"].append(msg)
    if len(state["logs"]) > 12:
        state["logs"].pop(0)

def enemies_act(state):
    players = state["players"]
    alive = [p for p in players.values() if p["hp"] > 0]
    if not alive:
        return

    for mob in state["enemies"]:
        if mob["icon"] in ("🌀", "📦"):
            continue
        target = min(alive, key=lambda p: abs(p["x"] - mob["x"]) + abs(p["y"] - mob["y"]))
        dx = target["x"] - mob["x"]
        dy = target["y"] - mob["y"]
        dist = abs(dx) + abs(dy)

        if dist == 1:
            d20 = random.randint(1, 20)
            total = d20 + mob["atk"]
            if d20 == 20 or (d20 != 1 and total >= target["ac"]):
                dmg = random.randint(1, mob["die"]) + (3 if d20 == 20 else 0)
                target["hp"] = max(0, target["hp"] - dmg)
                add_log(state, f"{mob['icon']} {mob['name']} бьет {target['name']} [{d20}+{mob['atk']}={total}]: -{dmg} HP!")
            else:
                add_log(state, f"{mob['icon']} {mob['name']} промахнулся по {target['name']}!")
        elif 5 >= dist:
            sx = 1 if dx > 0 else (-1 if 0 > dx else 0)
            sy = 1 if dy > 0 else (-1 if 0 > dy else 0)
            nx, ny = mob["x"] + sx, mob["y"] + sy
            occupied = any(e["x"] == nx and e["y"] == ny for e in state["enemies"]) or any(p["x"] == nx and p["y"] == ny and p["hp"] > 0 for p in players.values())
            if nx >= 0 and GRID_W > nx and ny >= 0 and GRID_H > ny and state["grid"][ny][nx] == 0 and not occupied:
                mob["x"], mob["y"] = nx, ny

def process_move(state, pname, dx, dy):
    p = state["players"].get(pname)
    if not p or 0 >= p["hp"]:
        return

    nx, ny = p["x"] + dx, p["y"] + dy
    if not (nx >= 0 and GRID_W > nx and ny >= 0 and GRID_H > ny) or state["grid"][ny][nx] == 1:
        return

    if any(other["x"] == nx and other["y"] == ny and other["hp"] > 0 and other["name"] != pname for other in state["players"].values()):
        add_log(state, "⚠️ Клетка занята другим игроком!")
        return

    target = next((e for e in state["enemies"] if e["x"] == nx and e["y"] == ny), None)

    if target is None:
        p["x"], p["y"] = nx, ny
        enemies_act(state)
    elif target["icon"] == "📦":
        state["enemies"].remove(target)
        p["x"], p["y"] = nx, ny
        loot = random.randint(25, 50)
        p["gold"] += loot
        p["die"] += 2
        add_log(state, f"📦 {pname} открыл сундук: +{loot} золота и урон оружия +2!")
        enemies_act(state)
    elif target["icon"] == "🌀":
        next_fl = state["floor"] + 1
        old_players = state["players"]
        new_world = generate_new_world(next_fl)
        free = [(x, y) for y in range(1, GRID_H - 1) for x in range(1, GRID_W - 1) if new_world["grid"][y][x] == 0]
        for pl in old_players.values():
            px, py = free.pop()
            pl["x"], pl["y"] = px, py
            pl["hp"] = min(pl["max_hp"], pl["hp"] + 12)
            pl["mana"] = pl["max_mana"]
        state.clear()
        state.update(new_world)
        state["players"] = old_players
        add_log(state, f"🌀 Отряд спустился на ЭТАЖ {next_fl}! Здоровье и мана восстановлены.")
    else:
        d20 = random.randint(1, 20)
        total = d20 + p["atk"]
        if d20 == 20 or (d20 != 1 and total >= target["ac"]):
            dmg = random.randint(1, p["die"]) + 3
            if d20 == 20:
                dmg *= 2
                add_log(state, f"🌟 КРИТ! {pname} наносит {dmg} урона по {target['name']}!")
            else:
                add_log(state, f"⚔️ {pname} [{d20}+{p['atk']}={total}] бьет {target['name']}: -{dmg} HP")
            target["hp"] -= dmg
            if 0 >= target["hp"]:
                state["enemies"].remove(target)
                reward = random.randint(15, 30)
                p["gold"] += reward
                add_log(state, f"🏆 {pname} добил {target['name']}! (+{reward} золота)")
        else:
            add_log(state, f"🛡️ {pname} промахнулся по {target['name']} [{d20}+{p['atk']} vs {target['ac']}]")
        enemies_act(state)

def process_skill(state, pname):
    p = state["players"].get(pname)
    if not p or 0 >= p["hp"]:
        return

    if 0 >= p["mana"]:
        add_log(state, f"❌ У {pname} закончилась мана/энергия!")
        return

    p["mana"] -= 1
    hit = False
    for mob in state["enemies"][:]:
        if mob["icon"] not in ("🌀", "📦") and 2 >= abs(mob["x"] - p["x"]) and 2 >= abs(mob["y"] - p["y"]):
            dmg = random.randint(8, 16) + p["atk"]
            mob["hp"] -= dmg
            hit = True
            if 0 >= mob["hp"]:
                state["enemies"].remove(mob)
                p["gold"] += 20
                add_log(state, f"🔥 {pname} испепелил {mob['name']} спецприемом!")
    if hit:
        add_log(state, f"✨ {pname} применяет классовый спецприем по площади!")
    else:
        add_log(state, f"💨 {pname} применил спецприем, но враги слишком далеко.")
    enemies_act(state)

def process_heal(state, pname):
    p = state["players"].get(pname)
    if not p or 0 >= p["hp"]:
        return
    if p["potions"] > 0:
        p["potions"] -= 1
        heal = random.randint(10, 18)
        p["hp"] = min(p["max_hp"], p["hp"] + heal)
        add_log(state, f"🧪 {pname} выпил зелье: +{heal} HP!")
        enemies_act(state)
    else:
        add_log(state, f"❌ У {pname} нет зелий!")
st.markdown("""
    <style>
    .stButton>button {
        border-radius: 10px !important;
        font-weight: bold !important;
        width: 100%;
    }
    .map-box {
        background-color: #11131A;
        padding: 16px;
        border-radius: 14px;
        border: 2px solid #2D3348;
        font-size: 26px;
        line-height: 1.35;
        text-align: center;
        letter-spacing: 4px;
    }
    </style>
""", unsafe_allow_html=True)

st.title("🐉 D&D ONLINE | Кооперативное подземелье")

if "player_name" not in st.session_state:
    st.session_state.player_name = ""

state = get_shared_world()

if not st.session_state.player_name:
    st.subheader("Вход в сетевую комнату")
    c1, c2 = st.columns(2)
    with c1:
        name_input = st.text_input("Введи имя героя", placeholder="Рустам")
    with c2:
        class_choice = st.selectbox("Выбери класс", ["Воин (🛡️ 40 HP, КБ 16)", "Плут (🗡️ 30 HP, КБ 14)", "Маг (🔮 25 HP, КБ 12)"])

    if st.button("⚔️ Войти в подземелье"):
        if name_input.strip():
            pname = name_input.strip()
            st.session_state.player_name = pname
            if pname not in state["players"]:
                free = [(x, y) for y in range(1, GRID_H - 1) for x in range(1, GRID_W - 1) if state["grid"][y][x] == 0]
                px, py = random.choice(free)
                if "Воин" in class_choice:
                    state["players"][pname] = {"name": pname, "cls": "Воин", "icon": "🛡️", "x": px, "y": py, "hp": 40, "max_hp": 40, "ac": 16, "atk": 5, "die": 8, "mana": 2, "max_mana": 2, "potions": 2, "gold": 25}
                elif "Плут" in class_choice:
                    state["players"][pname] = {"name": pname, "cls": "Плут", "icon": "🗡️", "x": px, "y": py, "hp": 30, "max_hp": 30, "ac": 14, "atk": 6, "die": 6, "mana": 3, "max_mana": 3, "potions": 2, "gold": 25}
                else:
                    state["players"][pname] = {"name": pname, "cls": "Маг", "icon": "🔮", "x": px, "y": py, "hp": 25, "max_hp": 25, "ac": 12, "atk": 5, "die": 10, "mana": 4, "max_mana": 4, "potions": 2, "gold": 25}
                add_log(state, f"✨ Герой {pname} ({state['players'][pname]['cls']}) присоединился к отряду!")
            st.rerun()
        else:
            st.warning("Введи имя героя!")
    st.stop()

pname = st.session_state.player_name
me = state["players"].get(pname)

if not me:
    st.session_state.player_name = ""
    st.rerun()

col_map, col_ctrl = st.columns([1.4, 1])

with col_map:
    st.subheader(f"🗺️ Этаж {state['floor']} / 3")
    board = []
    for y in range(GRID_H):
        row_str = ""
        for x in range(GRID_W):
            pl_here = next((p for p in state["players"].values() if p["x"] == x and p["y"] == y and p["hp"] > 0), None)
            en_here = next((e for e in state["enemies"] if e["x"] == x and e["y"] == y), None)
            if pl_here:
                row_str += pl_here["icon"]
            elif en_here:
                row_str += en_here["icon"]
            elif state["grid"][y][x] == 1:
                row_str += "🧱"
            else:
                row_str += "⬛"
        board.append(row_str)

    st.markdown(f"<div class='map-box'>{'<br>'.join(board)}</div>", unsafe_allow_html=True)

    st.markdown("### 👥 Отряд онлайн:")
    for pl in state["players"].values():
        status = f"❤️ {pl['hp']}/{pl['max_hp']} | ✨ {pl['mana']}/{pl['max_mana']} | 🛡️ КБ {pl['ac']} | 💰 {pl['gold']}G" if pl["hp"] > 0 else "💀 ПАЛ В БОЮ"
        st.write(f"**{pl['icon']} {pl['name']} ({pl['cls']})** — {status}")

with col_ctrl:
    st.subheader(f"🎮 Управление ({pname})")
    if st.button("🔄 Обновить экран (увидеть ходы друзей)"):
        st.rerun()

    st.markdown("---")
    _, b_up, _ = st.columns(3)
    with b_up:
        if st.button("⬆️ Вверх"):
            process_move(state, pname, 0, -1)
            st.rerun()

    b_left, b_down, b_right = st.columns(3)
    with b_left:
        if st.button("⬅️ Влево"):
            process_move(state, pname, -1, 0)
            st.rerun()
    with b_down:
        if st.button("⬇️ Вниз"):
            process_move(state, pname, 0, 1)
            st.rerun()
    with b_right:
        if st.button("➡️ Вправо"):
            process_move(state, pname, 1, 0)
            st.rerun()

    st.markdown("---")
    c_sp, c_hl = st.columns(2)
    with c_sp:
        if st.button(f"🔥 Спецприем ({me['mana']})"):
            process_skill(state, pname)
            st.rerun()
    with c_hl:
        if st.button(f"🧪 Зелье ({me['potions']})"):
            process_heal(state, pname)
            st.rerun()

    st.markdown("### 📜 Сетевой журнал боя:")
    for line in reversed(state["logs"]):
        st.caption(line)

    st.markdown("---")
    if st.button("🗑️ Сбросить мир и начать заново (для всех)"):
        new_st = generate_new_world(1)
        state.clear()
        state.update(new_st)
        st.session_state.player_name = ""
        st.rerun()
