import streamlit as st
import streamlit.components.v1 as components
import random
import json

st.set_page_config(page_title="D&D 2D CANVAS | Holodmash", page_icon="⚔️", layout="wide")

GRID_W, GRID_H = 16, 11

def generate_world(floor_num):
    grid = [[1 for _ in range(GRID_W)] for _ in range(GRID_H)]
    rooms = []
    for _ in range(7):
        rw, rh = random.randint(3, 5), random.randint(3, 4)
        rx = random.randint(1, GRID_W - rw - 2)
        ry = random.randint(1, GRID_H - rh - 2)
        for y in range(ry, ry + rh):
            for x in range(rx, rx + rw):
                grid[y][x] = 0
        rooms.append((rx + rw // 2, ry + rh // 2))

    for i in range(len(rooms) - 1):
        x1, y1 = rooms[i]
        x2, y2 = rooms[i + 1]
        for x in range(min(x1, x2), max(x1, x2) + 1):
            grid[y1][x] = 0
        for y in range(min(y1, y2), max(y1, y2) + 1):
            grid[y][x2] = 0

    free = [(x, y) for y in range(GRID_H) for x in range(GRID_W) if grid[y][x] == 0]
    random.shuffle(free)

    entities = []
    ex, ey = free.pop()
    if 3 > floor_num:
        entities.append({"id": "exit", "type": "exit", "name": "Портал", "x": ex, "y": ey, "hp": 1, "max_hp": 1, "ac": 0, "atk": 0, "die": 0})
    else:
        entities.append({"id": "boss", "type": "boss", "name": "Дракон Малкор", "x": ex, "y": ey, "hp": 90, "max_hp": 90, "ac": 15, "atk": 6, "die": 10})

    mobs = [
        ("goblin", "Гоблин", 16 + floor_num * 3, 12, 3, 6),
        ("skeleton", "Скелет", 22 + floor_num * 4, 13, 4, 8),
        ("orc", "Орк", 28 + floor_num * 4, 14, 5, 8),
    ]
    for idx in range(4 + floor_num):
        if not free:
            break
        mx, my = free.pop()
        tp, nm, hp, ac, atk, die = random.choice(mobs)
        entities.append({"id": f"m_{idx}", "type": tp, "name": nm, "x": mx, "y": my, "hp": hp, "max_hp": hp, "ac": ac, "atk": atk, "die": die})

    for idx in range(2):
        if free:
            cx, cy = free.pop()
            entities.append({"id": f"c_{idx}", "type": "chest", "name": "Сундук", "x": cx, "y": cy, "hp": 1, "max_hp": 1, "ac": 0, "atk": 0, "die": 0})

    return {
        "floor": floor_num,
        "grid": grid,
        "players": {},
        "entities": entities,
        "fx": [],
        "logs": [f"Этаж {floor_num} открыт! Управляй с клавиатуры WASD."]
    }

@st.cache_resource
def get_world():
    return generate_world(1)

def add_log(state, msg):
    state["logs"].append(msg)
    if len(state["logs"]) > 9:
        state["logs"].pop(0)

def add_fx(state, x, y, text, color, ring=False):
    state["fx"].append({"x": x, "y": y, "text": text, "color": color, "ring": ring})
    if len(state["fx"]) > 12:
        state["fx"].pop(0)
def enemies_turn(state):
    alive = [p for p in state["players"].values() if p["hp"] > 0]
    if not alive:
        return
    for ent in state["entities"]:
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
                add_fx(state, target["x"], target["y"], f"-{dmg}", "#EF4444", True)
                add_log(state, f"{ent['name']} [{d20}+{ent['atk']}={tot}] бьет {target['name']}: -{dmg} HP!")
            else:
                add_fx(state, target["x"], target["y"], "Уклон", "#94A3B8", False)
        elif 6 >= dist:
            sx = 1 if dx > 0 else (-1 if 0 > dx else 0)
            sy = 1 if dy > 0 else (-1 if 0 > dy else 0)
            for nx, ny in [(ent["x"] + sx, ent["y"]), (ent["x"], ent["y"] + sy)]:
                occ = any(e["x"] == nx and e["y"] == ny for e in state["entities"]) or any(p["x"] == nx and p["y"] == ny and p["hp"] > 0 for p in alive)
                if 0 <= nx < GRID_W and 0 <= ny < GRID_H and state["grid"][ny][nx] == 0 and not occ:
                    ent["x"], ent["y"] = nx, ny
                    break

def handle_action(state, pname, act):
    p = state["players"].get(pname)
    if not p or 0 >= p["hp"]:
        return

    if act == "heal":
        if p["potions"] > 0 and p["max_hp"] > p["hp"]:
            p["potions"] -= 1
            heal = random.randint(12, 20)
            p["hp"] = min(p["max_hp"], p["hp"] + heal)
            add_fx(state, p["x"], p["y"], f"+{heal} HP", "#4ADE80", True)
            add_log(state, f"{pname} выпил зелье: +{heal} HP!")
            enemies_turn(state)
        return

    if act == "skill":
        if 0 >= p["mana"]:
            add_log(state, f"У {pname} нет энергии для спецприема!")
            return
        p["mana"] -= 1
        add_fx(state, p["x"], p["y"], "ВЗРЫВ!", "#F97316", True)
        for ent in state["entities"][:]:
            if ent["type"] not in ("exit", "chest") and 2 >= abs(ent["x"] - p["x"]) and 2 >= abs(ent["y"] - p["y"]):
                dmg = random.randint(10, 18) + p["atk"]
                ent["hp"] -= dmg
                add_fx(state, ent["x"], ent["y"], f"-{dmg}", "#FB923C", False)
                if 0 >= ent["hp"]:
                    state["entities"].remove(ent)
                    p["gold"] += 25
                    add_log(state, f"{pname} уничтожил {ent['name']} спецприемом!")
        enemies_turn(state)
        return

    if act == "buy_atk" and p["gold"] >= 40:
        p["gold"] -= 40
        p["die"] += 2
        add_log(state, f"{pname} усилил оружие (+2 к урону)!")
        return
    if act == "buy_ac" and p["gold"] >= 45:
        p["gold"] -= 45
        p["ac"] += 1
        add_log(state, f"{pname} укрепил броню (+1 КБ)!")
        return
    if act == "buy_pot" and p["gold"] >= 20:
        p["gold"] -= 20
        p["potions"] += 1
        add_log(state, f"{pname} купил зелье лечения!")
        return

    dirs = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
    if act in dirs:
        dx, dy = dirs[act]
        nx, ny = p["x"] + dx, p["y"] + dy
        if not (0 <= nx < GRID_W and 0 <= ny < GRID_H) or state["grid"][ny][nx] == 1:
            return
        if any(o["x"] == nx and o["y"] == ny and o["hp"] > 0 and o["name"] != pname for o in state["players"].values()):
            return

        target = next((e for e in state["entities"] if e["x"] == nx and e["y"] == ny), None)
        if target is None:
            p["x"], p["y"] = nx, ny
            enemies_turn(state)
        elif target["type"] == "chest":
            state["entities"].remove(target)
            p["x"], p["y"] = nx, ny
            loot = random.randint(30, 60)
            p["gold"] += loot
            p["die"] += 2
            add_fx(state, p["x"], p["y"], f"+{loot}G | Урон+!", "#FFD700", True)
            add_log(state, f"{pname} открыл сундук: +{loot}G и заточка оружия!")
            enemies_turn(state)
        elif target["type"] == "exit":
            nxt = state["floor"] + 1
            old_p = state["players"]
            nw = generate_world(nxt)
            free = [(x, y) for y in range(GRID_H) for x in range(GRID_W) if nw["grid"][y][x] == 0]
            for pl in old_p.values():
                px, py = free.pop()
                pl["x"], pl["y"] = px, py
                pl["hp"] = min(pl["max_hp"], pl["hp"] + 15)
                pl["mana"] = pl["max_mana"]
            state.clear()
            state.update(nw)
            state["players"] = old_p
            add_log(state, f"Отряд вошел в портал на ЭТАЖ {nxt}!")
        else:
            d20 = random.randint(1, 20)
            tot = d20 + p["atk"]
            if d20 == 20 or (d20 != 1 and tot >= target["ac"]):
                dmg = random.randint(1, p["die"]) + 3
                if d20 == 20:
                    dmg *= 2
                    add_fx(state, target["x"], target["y"], f"КРИТ -{dmg}!", "#FFD700", True)
                else:
                    add_fx(state, target["x"], target["y"], f"-{dmg}", "#FFFFFF", False)
                target["hp"] -= dmg
                add_log(state, f"{pname} [{d20}+{p['atk']}={tot}] -> {target['name']}: -{dmg} HP")
                if 0 >= target["hp"]:
                    state["entities"].remove(target)
                    rew = random.randint(15, 30)
                    p["gold"] += rew
                    add_log(state, f"{pname} убил {target['name']} (+{rew}G)!")
            else:
                add_fx(state, target["x"], target["y"], "Промах", "#94A3B8", False)
            enemies_turn(state)
st.markdown("<style>.block-container{padding-top:1rem;padding-bottom:0rem;}</style>", unsafe_allow_html=True)

state = get_world()

if "pname" not in st.session_state:
    st.session_state.pname = ""

if not st.session_state.pname:
    st.title("⚔️ D&D 2D CANVAS: Проклятие Малкора")
    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        nm = st.text_input("Имя героя", placeholder="Рустам")
    with c2:
        cl = st.selectbox("Класс", ["Воин (42 HP, КБ 16)", "Плут (30 HP, КБ 14)", "Маг (26 HP, КБ 12)"])
    with c3:
        st.write("")
        st.write("")
        if st.button("🚀 В БОЙ", use_container_width=True) and nm.strip():
            pname = nm.strip()
            st.session_state.pname = pname
            if pname not in state["players"]:
                free = [(x, y) for y in range(GRID_H) for x in range(GRID_W) if state["grid"][y][x] == 0]
                px, py = random.choice(free)
                if "Воин" in cl:
                    state["players"][pname] = {"name": pname, "cls": "warrior", "x": px, "y": py, "hp": 42, "max_hp": 42, "ac": 16, "atk": 5, "die": 8, "mana": 2, "max_mana": 2, "potions": 2, "gold": 30}
                elif "Плут" in cl:
                    state["players"][pname] = {"name": pname, "cls": "rogue", "x": px, "y": py, "hp": 30, "max_hp": 30, "ac": 14, "atk": 6, "die": 6, "mana": 3, "max_mana": 3, "potions": 2, "gold": 30}
                else:
                    state["players"][pname] = {"name": pname, "cls": "mage", "x": px, "y": py, "hp": 26, "max_hp": 26, "ac": 12, "atk": 5, "die": 10, "mana": 4, "max_mana": 4, "potions": 2, "gold": 30}
                add_log(state, f"{pname} вошел в подземелье!")
            st.rerun()
    st.stop()

pname = st.session_state.pname
if pname not in state["players"]:
    st.session_state.pname = ""
    st.rerun()

# Обработка действий через URL-параметр от клавиатуры Canvas
act = st.query_params.get("act", "")
if act:
    st.query_params.clear()
    if act == "reset":
        nw = generate_world(1)
        state.clear()
        state.update(nw)
        st.session_state.pname = ""
    else:
        handle_action(state, pname, act)
    st.rerun()

state_json = json.dumps(state)

html_code = f"""
<!DOCTYPE html>
<html>
<head>
<style>
  body {{ margin: 0; background: #0B0C10; color: #F8FAFC; font-family: Arial, sans-serif; display: flex; justify-content: center; user-select: none; }}
  canvas {{ border: 2px solid #334155; border-radius: 12px; box-shadow: 0 0 25px rgba(0,0,0,0.8); outline: none; }}
</style>
</head>
<body>
<canvas id="game" width="1120" height="540" tabindex="1"></canvas>
<script>
const state = {state_json};
const meName = "{pname}";
const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");
canvas.focus();

const TILE = 48;
let tick = 0;

function sendAction(act) {{
  const url = new URL(window.parent.location.href);
  url.searchParams.set("act", act);
  window.parent.location.href = url.toString();
}}

window.addEventListener("keydown", (e) => {{
  const k = e.key.toLowerCase();
  if (k === "w" || k === "arrowup" || k === "ц") sendAction("up");
  else if (k === "s" || k === "arrowdown" || k === "ы") sendAction("down");
  else if (k === "a" || k === "arrowleft" || k === "ф") sendAction("left");
  else if (k === "d" || k === "arrowright" || k === "в") sendAction("right");
  else if (k === " ") {{ e.preventDefault(); sendAction("skill"); }}
  else if (k === "h" || k === "р") sendAction("heal");
  else if (k === "1") sendAction("buy_pot");
  else if (k === "2") sendAction("buy_atk");
  else if (k === "3") sendAction("buy_ac");
  else if (k === "r" || k === "к") sendAction("refresh");
}});

function drawSprite(type, x, y, hp, maxHp, label, isMe) {{
  const px = x * TILE + 12, py = y * TILE + 10;
  const cx = px + TILE/2, cy = py + TILE/2;

  ctx.fillStyle = "rgba(0,0,0,0.5)";
  ctx.beginPath(); ctx.ellipse(cx, py + TILE - 6, 14, 5, 0, 0, Math.PI*2); ctx.fill();

  if (type === "warrior" || type === "rogue" || type === "mage") {{
    ctx.fillStyle = type === "warrior" ? "#3B82F6" : (type === "rogue" ? "#10B981" : "#8B5CF6");
    ctx.fillRect(px + 12, py + 16, 24, 24);
    ctx.fillStyle = "#CBD5E1";
    ctx.beginPath(); ctx.arc(cx, py + 13, 9, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle = "#F8FAFC";
    ctx.fillRect(px + 37, py + 8, 4, 26);
    ctx.fillStyle = "#FFD700";
    ctx.fillRect(px + 33, py + 26, 12, 3);
    if (isMe) {{
      ctx.strokeStyle = "#FFD700"; ctx.lineWidth = 2;
      ctx.strokeRect(px + 4, py + 4, TILE - 8, TILE - 8);
    }}
  }} else if (type === "boss") {{
    const flap = Math.sin(tick * 0.15) * 5;
    ctx.fillStyle = "#9F1239";
    ctx.beginPath(); ctx.moveTo(px+2, py+12+flap); ctx.lineTo(px+18, py+24); ctx.lineTo(px+6, py+38); ctx.fill();
    ctx.beginPath(); ctx.moveTo(px+TILE-2, py+12+flap); ctx.lineTo(px+TILE-18, py+24); ctx.lineTo(px+TILE-6, py+38); ctx.fill();
    ctx.fillStyle = "#E11D48";
    ctx.beginPath(); ctx.arc(cx, cy+2, 17, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle = "#FEF08A";
    ctx.fillRect(cx-8, cy-4, 5, 5); ctx.fillRect(cx+3, cy-4, 5, 5);
  }} else if (type === "goblin" || type === "skeleton" || type === "orc") {{
    ctx.fillStyle = type === "goblin" ? "#4ADE80" : (type === "skeleton" ? "#E2E8F0" : "#D97706");
    ctx.beginPath(); ctx.arc(cx, cy+2, 13, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle = "#EF4444";
    ctx.fillRect(cx-6, cy-3, 4, 4); ctx.fillRect(cx+2, cy-3, 4, 4);
  }} else if (type === "chest") {{
    ctx.fillStyle = "#92400E"; ctx.fillRect(px+10, py+16, 28, 20);
    ctx.fillStyle = "#FFD700"; ctx.fillRect(px+10, py+22, 28, 4);
  }} else if (type === "exit") {{
    const r = 14 + Math.sin(tick * 0.15) * 3;
    ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI*2); ctx.stroke();
  }}

  if (maxHp > 1) {{
    ctx.fillStyle = "#450A0A"; ctx.fillRect(px+4, py-2, TILE-8, 5);
    ctx.fillStyle = "#EF4444"; ctx.fillRect(px+4, py-2, (TILE-8)*(hp/maxHp), 5);
  }}
  if (label) {{
    ctx.fillStyle = "#FFFFFF"; ctx.font = "bold 11px Arial"; ctx.textAlign = "center";
    ctx.fillText(label, cx, py - 5);
  }}
}}

function render() {{
  tick++;
  ctx.fillStyle = "#0B0C10";
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  const me = state.players[meName];
  for (let y = 0; y < {GRID_H}; y++) {{
    for (let x = 0; x < {GRID_W}; x++) {{
      const px = x * TILE + 12, py = y * TILE + 10;
      const dist = me ? Math.hypot(x - me.x, y - me.y) : 10;
      const vis = dist <= 5.2;
      if (state.grid[y][x] === 1) {{
        ctx.fillStyle = vis ? "#2C303D" : "#15171E";
        ctx.fillRect(px, py, TILE, TILE);
        if (vis) {{ ctx.fillStyle = "#464C5E"; ctx.fillRect(px, py, TILE, 10); }}
      }} else {{
        ctx.fillStyle = vis ? "#1B1D26" : "#0F1016";
        ctx.fillRect(px, py, TILE, TILE);
        ctx.strokeStyle = "#222530"; ctx.strokeRect(px, py, TILE, TILE);
      }}
    }}
  }}

  for (const ent of state.entities) {{
    const dist = me ? Math.hypot(ent.x - me.x, ent.y - me.y) : 10;
    if (dist <= 5.2 || ent.type === "exit") {{
      drawSprite(ent.type, ent.x, ent.y, ent.hp, ent.max_hp, ent.type === "boss" ? "МАЛКОР" : "", false);
    }}
  }}

  for (const [nm, pl] of Object.entries(state.players)) {{
    if (pl.hp > 0) drawSprite(pl.cls, pl.x, pl.y, pl.hp, pl.max_hp, nm, nm === meName);
  }}

  for (const fx of state.fx) {{
    const cx = fx.x * TILE + 12 + TILE/2, cy = fx.y * TILE + 10;
    if (fx.ring) {{
      ctx.strokeStyle = fx.color; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(cx, cy + TILE/2, 26, 0, Math.PI*2); ctx.stroke();
    }}
    ctx.fillStyle = fx.color; ctx.font = "bold 14px Arial"; ctx.textAlign = "center";
    ctx.fillText(fx.text, cx, cy - 8);
  }}

  // Правая панель HUD
  const hudX = 795;
  ctx.fillStyle = "#13151C"; ctx.fillRect(hudX, 0, 325, 540);
  ctx.strokeStyle = "#334155"; ctx.beginPath(); ctx.moveTo(hudX, 0); ctx.lineTo(hudX, 540); ctx.stroke();

  ctx.textAlign = "left";
  ctx.fillStyle = "#FFD700"; ctx.font = "bold 18px Arial";
  ctx.fillText("ЭТАЖ " + state.floor + " / 3  •  " + meName.toUpperCase(), hudX + 18, 30);

  if (me) {{
    ctx.fillStyle = "#EF4444"; ctx.font = "bold 14px Arial";
    ctx.fillText("❤️ HP: " + me.hp + " / " + me.max_hp + "   🛡️ КБ: " + me.ac, hudX + 18, 60);
    ctx.fillStyle = "#38BDF8";
    ctx.fillText("✨ Энергия: " + me.mana + "/" + me.max_mana + "   ⚔️ 1d" + me.die + "+3", hudX + 18, 84);
    ctx.fillStyle = "#FFD700";
    ctx.fillText("💰 Золото: " + me.gold + "   🧪 Зелья: " + me.potions, hudX + 18, 108);
  }}

  ctx.fillStyle = "#94A3B8"; ctx.font = "12px Arial";
  ctx.fillText("[WASD] Ход/Атака   [SPACE] Спецприем", hudX + 18, 140);
  ctx.fillText("[H] Зелье   [R] Обновить ходы друзей", hudX + 18, 160);
  ctx.fillStyle = "#4ADE80";
  ctx.fillText("ЛАВКА: [1] Зелье(20G) [2] Меч(40G) [3] Броня(45G)", hudX + 18, 185);

  ctx.fillStyle = "#CBD5E1"; ctx.font = "bold 13px Arial";
  ctx.fillText("Журнал боя:", hudX + 18, 220);
  ctx.font = "11px Arial";
  state.logs.slice().reverse().forEach((line, i) => {{
    ctx.fillStyle = "#E2E8F0";
    ctx.fillText(line.slice(0, 44), hudX + 18, 245 + i * 24);
  }});

  requestAnimationFrame(render);
}}
render();
</script>
</body>
</html>
"""

components.html(html_code, height=555)
