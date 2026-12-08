import streamlit as st
import streamlit.components.v1 as components
import json
import random
import time

st.set_page_config(page_title="D&D 2D CO-OP | Holodmash", page_icon="🐉", layout="wide")

GRID_W, GRID_H = 16, 11

def create_server_world(floor_num):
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
        entities.append({"id": "exit", "type": "exit", "name": "Портал", "x": ex, "y": ey, "hp": 1, "maxHp": 1, "ac": 0, "atk": 0, "die": 0})
    else:
        entities.append({"id": "boss", "type": "boss", "name": "Дракон Малкор", "x": ex, "y": ey, "hp": 95, "maxHp": 95, "ac": 15, "atk": 6, "die": 10})

    mobs = [
        ("goblin", "Гоблин", 16 + floor_num * 3, 12, 3, 6),
        ("skeleton", "Скелет", 22 + floor_num * 4, 13, 4, 8),
        ("orc", "Орк", 28 + floor_num * 4, 14, 5, 8),
    ]
    for i in range(4 + floor_num):
        if not free:
            break
        mx, my = free.pop()
        tp, nm, hp, ac, atk, die = random.choice(mobs)
        entities.append({"id": f"m_{i}_{random.randint(100,999)}", "type": tp, "name": nm, "x": mx, "y": my, "hp": hp, "maxHp": hp, "ac": ac, "atk": atk, "die": die})

    for i in range(2):
        if free:
            cx, cy = free.pop()
            entities.append({"id": f"c_{i}", "type": "chest", "name": "Сундук", "x": cx, "y": cy, "hp": 1, "maxHp": 1, "ac": 0, "atk": 0, "die": 0})

    return {"floor": floor_num, "grid": grid, "entities": entities, "ver": time.time()}

@st.cache_resource
def get_rooms():
    return {}

rooms = get_rooms()

# Прямой обработчик сетевого обмена через query_params
if "sync" in st.query_params:
    try:
        req = json.loads(st.query_params["sync"])
        rcode = str(req.get("room", "1111"))
        pname = str(req.get("name", ""))
        now = time.time()

        if rcode not in rooms or req.get("reset"):
            rooms[rcode] = {
                "world": create_server_world(1),
                "players": {},
                "events": []
            }

        rm = rooms[rcode]
        if req.get("world") and req["world"]["ver"] > rm["world"]["ver"]:
            rm["world"] = req["world"]

        if req.get("me") and pname:
            pdata = req["me"]
            pdata["ts"] = now
            rm["players"][pname] = pdata

        if req.get("ev"):
            ev = req["ev"]
            ev["id"] = f"{now}_{random.randint(1000, 9999)}"
            rm["events"].append(ev)
            if len(rm["events"]) > 15:
                rm["events"].pop(0)

        rm["players"] = {k: v for k, v in rm["players"].items() if 25 > now - v.get("ts", 0)}
        res_data = {"ok": True, "world": rm["world"], "players": rm["players"], "events": rm["events"]}
    except Exception as e:
        res_data = {"ok": False, "err": str(e)}

    st.write(f"SYNC_START{json.dumps(res_data)}SYNC_END")
    st.stop()

st.markdown("""
    <style>
    .block-container { padding-top: 0.4rem; padding-bottom: 0rem; max-width: 1200px; }
    header, footer { visibility: hidden; }
    </style>
""", unsafe_allow_html=True)

HTML_GAME = """
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<style>
  body {
    margin: 0; background: #08090D; color: #F8FAFC;
    font-family: 'Segoe UI', Arial, sans-serif;
    display: flex; flex-direction: column; align-items: center;
    user-select: none; overflow: hidden;
  }
  #wrap { position: relative; width: 1140px; height: 580px; margin-top: 4px; }
  canvas {
    background: #0B0C10; border: 2px solid #334155; border-radius: 14px;
    box-shadow: 0 0 35px rgba(0,0,0,0.95); outline: none; display: block;
  }
  #menuOverlay {
    position: absolute; top: 0; left: 0; width: 1140px; height: 580px;
    background: rgba(8, 9, 13, 0.94); border-radius: 14px;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
  }
  .title { font-size: 32px; font-weight: 900; color: #FFD700; margin-bottom: 6px; letter-spacing: 1px; text-shadow: 0 0 15px rgba(255,215,0,0.4); }
  .sub { font-size: 14px; color: #94A3B8; margin-bottom: 20px; }
  .inputs-row { display: flex; gap: 14px; margin-bottom: 22px; }
  .inp {
    padding: 12px 16px; font-size: 16px; border-radius: 10px;
    border: 2px solid #3B82F6; background: #131620; color: #FFF;
    width: 230px; text-align: center; outline: none; font-weight: bold;
  }
  .inp-room { border-color: #FFD700; color: #FFD700; }
  .cards { display: flex; gap: 18px; }
  .card {
    width: 245px; padding: 18px; border-radius: 12px; background: #141824;
    border: 2px solid #334155; cursor: pointer; transition: 0.15s; text-align: left;
  }
  .card:hover { transform: translateY(-5px); border-color: #FFD700; background: #1B2030; }
  .card h3 { margin: 0 0 8px 0; font-size: 18px; }
  .card p { margin: 0; font-size: 12px; color: #CBD5E1; line-height: 1.45; }
</style>
</head>
<body>
<div id="wrap">
  <canvas id="game" width="1140" height="580" tabindex="0"></canvas>
  <div id="menuOverlay">
    <div class="title">🐉 D&D 2D ULTRA: ТРОН МАЛКОРА</div>
    <div class="sub">Введи РАЗНЫЕ имена и ОДИНАКОВЫЙ код комнаты (например 1111)</div>
    <div class="inputs-row">
      <input id="nameInput" class="inp" type="text" placeholder="Твое имя (Рустам)" maxlength="14" />
      <input id="roomInput" class="inp inp-room" type="text" value="1111" placeholder="Код комнаты (1111)" maxlength="10" />
    </div>
    <div class="cards">
      <div class="card" style="border-color:#3B82F6" onclick="joinLobby('warrior')">
        <h3 style="color:#3B82F6">🛡️ ВОИН</h3>
        <p>42 HP • Броня (КБ) 16<br>Меч: 1d8+3<br><b>[SPACE] Вихрь клинка</b> по всем вокруг</p>
      </div>
      <div class="card" style="border-color:#10B981" onclick="joinLobby('rogue')">
        <h3 style="color:#10B981">🗡️ ПЛУТ</h3>
        <p>30 HP • Броня (КБ) 14<br>Клинки: 1d6+3 (Крит 19-20)<br><b>[SPACE] Теневой удар</b> (двойной урон)</p>
      </div>
      <div class="card" style="border-color:#8B5CF6" onclick="joinLobby('mage')">
        <h3 style="color:#8B5CF6">🔮 МАГ</h3>
        <p>26 HP • Броня (КБ) 12<br>Посох: 1d10+3 (4 маны)<br><b>[SPACE] Огненный шар</b> по площади</p>
      </div>
    </div>
  </div>
</div>

<script>
const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");
const TILE = 48;
const GRID_W = 16, GRID_H = 11;

let netStatus = "🟡 Ожидание входа...";
let roomCode = "1111";
let me = null;
let visPos = {};
let remotePlayers = {};
let world = null;
let worldDirty = false;
let pendingEv = null;
let pendingReset = false;
let seenEvs = new Set();
let isSyncing = false;

let floaters = [];
let effects = [];
let particles = [];
let torches = [];
let shake = 0;
let tick = 0;
let logs = ["WASD — ход/атака, SPACE — навык, H — зелье."];

function addLog(msg) {
  logs.push(msg);
  if (logs.length > 11) logs.shift();
}

function spawnFloat(text, gx, gy, color) {
  floaters.push({ text, x: gx * TILE + 36, y: gy * TILE + 12, color, life: 45 });
}

function spawnFx(gx, gy, color, maxR, shk = 0) {
  effects.push({ x: gx * TILE + 36, y: gy * TILE + 36, color, r: 6, maxR });
  if (shk > 0) shake = shk;
  for (let i = 0; i < 14; i++) {
    const a = Math.random() * Math.PI * 2;
    const s = 1.5 + Math.random() * 4.5;
    particles.push({ x: gx * TILE + 36, y: gy * TILE + 36, vx: Math.cos(a)*s, vy: Math.sin(a)*s, color, life: 24 });
  }
}

function buildTorches(grid) {
  torches = [];
  for (let y = 1; y < GRID_H - 1; y++) {
    for (let x = 1; x < GRID_W - 1; x++) {
      if (grid[y][x] === 1 && grid[y + 1][x] === 0 && (x * 7 + y * 13) % 5 === 0) {
        torches.push([x, y]);
      }
    }
  }
}

function generateLocalNextFloor(floor) {
  const grid = Array.from({ length: GRID_H }, () => Array(GRID_W).fill(1));
  const rooms = [];
  for (let i = 0; i < 7; i++) {
    const rw = 3 + Math.floor(Math.random() * 3);
    const rh = 3 + Math.floor(Math.random() * 2);
    const rx = 1 + Math.floor(Math.random() * (GRID_W - rw - 2));
    const ry = 1 + Math.floor(Math.random() * (GRID_H - rh - 2));
    for (let y = ry; y < ry + rh; y++) {
      for (let x = rx; x < rx + rw; x++) grid[y][x] = 0;
    }
    rooms.push([Math.floor(rx + rw / 2), Math.floor(ry + rh / 2)]);
  }
  for (let i = 0; i < rooms.length - 1; i++) {
    const [x1, y1] = rooms[i], [x2, y2] = rooms[i + 1];
    for (let x = Math.min(x1, x2); x <= Math.max(x1, x2); x++) grid[y1][x] = 0;
    for (let y = Math.min(y1, y2); y <= Math.max(y1, y2); y++) grid[y][x2] = 0;
  }
  const free = [];
  for (let y = 0; y < GRID_H; y++) {
    for (let x = 0; x < GRID_W; x++) if (grid[y][x] === 0) free.push([x, y]);
  }
  free.sort(() => Math.random() - 0.5);
  const entities = [];
  const [ex, ey] = free.pop();
  if (3 > floor) {
    entities.push({ id: "exit", type: "exit", name: "Портал", x: ex, y: ey, hp: 1, maxHp: 1, ac: 0, atk: 0, die: 0 });
  } else {
    entities.push({ id: "boss", type: "boss", name: "Дракон Малкор", x: ex, y: ey, hp: 95, maxHp: 95, ac: 15, atk: 6, die: 10 });
  }
  const mobTypes = [
    ["goblin", "Гоблин", 16 + floor * 3, 12, 3, 6],
    ["skeleton", "Скелет", 22 + floor * 4, 13, 4, 8],
    ["orc", "Орк", 28 + floor * 4, 14, 5, 8],
  ];
  for (let i = 0; i < 4 + floor && free.length > 0; i++) {
    const [mx, my] = free.pop();
    const [type, name, hp, ac, atk, die] = mobTypes[Math.floor(Math.random() * mobTypes.length)];
    entities.push({ id: "m_" + i + "_" + Math.random().toString(36).slice(2, 6), type, name, x: mx, y: my, hp, maxHp: hp, ac, atk, die });
  }
  for (let i = 0; i < 2 && free.length > 0; i++) {
    const [cx, cy] = free.pop();
    entities.push({ id: "c_" + i, type: "chest", name: "Сундук", x: cx, y: cy, hp: 1, maxHp: 1, ac: 0, atk: 0, die: 0 });
  }
  return { floor, grid, entities, ver: Date.now() / 1000 };
}

function placePlayerFree() {
  if (!world || !me) return;
  const free = [];
  for (let y = 0; y < GRID_H; y++) {
    for (let x = 0; x < GRID_W; x++) if (world.grid[y][x] === 0) free.push([x, y]);
  }
  const [px, py] = free[Math.floor(Math.random() * free.length)];
  me.x = px; me.y = py;
}

async function syncServer() {
  if (!me || isSyncing) return;
  isSyncing = true;
  try {
    const payload = {
      room: roomCode,
      name: me.name,
      me: world ? me : null,
      world: worldDirty ? world : null,
      ev: pendingEv,
      reset: pendingReset
    };
    worldDirty = false;
    pendingEv = null;
    pendingReset = false;

    const base = window.parent.location.origin + window.parent.location.pathname;
    const res = await fetch(base + "?sync=" + encodeURIComponent(JSON.stringify(payload)));
    const txt = await res.text();
    const m = txt.match(/SYNC_START(.*?)SYNC_END/);
    if (m && m[1]) {
      const data = JSON.parse(m[1]);
      if (data.ok) {
        const pList = Object.keys(data.players || {});
        netStatus = "🟢 КОМНАТА #" + roomCode + " (" + Math.max(1, pList.length) + " игр.)";

        if (data.world) {
          const isFirst = !world;
          if (isFirst || data.world.ver > world.ver) {
            world = data.world;
            buildTorches(world.grid);
            if (isFirst || world.grid[me.y][me.x] === 1) {
              placePlayerFree();
            }
          }
        }

        remotePlayers = {};
        for (const [k, v] of Object.entries(data.players || {})) {
          if (k !== me.name) remotePlayers[k] = v;
        }

        for (const ev of (data.events || [])) {
          if (!seenEvs.has(ev.id)) {
            seenEvs.add(ev.id);
            if (ev.sender !== me.name) {
              addLog(ev.log);
              if (ev.fx) spawnFx(ev.fx.x, ev.fx.y, ev.fx.color, 45, 0);
              if (ev.flt) spawnFloat(ev.flt.text, ev.flt.x, ev.flt.y, ev.flt.color);
            }
          }
        }
      }
    }
  } catch (e) {
    netStatus = "🟡 Связь...";
  }
  isSyncing = false;
}

function triggerSync(log = null, fx = null, flt = null, dirty = true) {
  if (dirty && world) {
    world.ver = Date.now() / 1000;
    worldDirty = true;
  }
  if (log) {
    addLog(log);
    pendingEv = { sender: me.name, log, fx, flt };
  }
  syncServer();
}

function joinLobby(cls) {
  const rawName = document.getElementById("nameInput").value.trim();
  const rawRoom = document.getElementById("roomInput").value.trim();
  const name = rawName || ("Герой_" + Math.floor(100 + Math.random() * 899));
  roomCode = rawRoom || "1111";

  document.getElementById("menuOverlay").style.display = "none";
  canvas.focus();

  if (cls === "warrior") {
    me = { name, cls, x: 2, y: 2, hp: 42, maxHp: 42, ac: 16, atk: 5, die: 8, mana: 2, maxMana: 2, potions: 2, gold: 30 };
  } else if (cls === "rogue") {
    me = { name, cls, x: 2, y: 2, hp: 30, maxHp: 30, ac: 14, atk: 6, die: 6, mana: 3, maxMana: 3, potions: 2, gold: 30 };
  } else {
    me = { name, cls, x: 2, y: 2, hp: 26, maxHp: 26, ac: 12, atk: 5, die: 10, mana: 4, maxMana: 4, potions: 2, gold: 30 };
  }

  // Не генерируем мир локально при входе — забираем единый мир комнаты с сервера!
  pendingEv = { sender: me.name, log: "✨ " + me.name + " вошел в комнату #" + roomCode + "!" };
  netStatus = "🟡 Загрузка комнаты #" + roomCode + "...";
  syncServer();
}

function enemiesTurn() {
  if (!me || 0 >= me.hp || !world) return;
  for (const ent of world.entities) {
    if (ent.type === "exit" || ent.type === "chest") continue;
    const dx = me.x - ent.x, dy = me.y - ent.y;
    const dist = Math.abs(dx) + Math.abs(dy);
    if (dist === 1) {
      const d20 = 1 + Math.floor(Math.random() * 20);
      const tot = d20 + ent.atk;
      if (d20 === 20 || (d20 !== 1 && tot >= me.ac)) {
        const dmg = 1 + Math.floor(Math.random() * ent.die) + (d20 === 20 ? 3 : 0);
        me.hp = Math.max(0, me.hp - dmg);
        spawnFx(me.x, me.y, "#EF4444", 36, 5);
        spawnFloat("-" + dmg + " HP", me.x, me.y, "#EF4444");
        triggerSync("👹 " + ent.name + " [" + d20 + "+" + ent.atk + "=" + tot + "] бьет " + me.name + ": -" + dmg + " HP!");
      } else {
        spawnFloat("Уклон!", me.x, me.y, "#94A3B8");
      }
    } else if (5 >= dist) {
      const sx = dx > 0 ? 1 : (0 > dx ? -1 : 0);
      const sy = dy > 0 ? 1 : (0 > dy ? -1 : 0);
      const dirs = Math.random() > 0.5 ? [[ent.x + sx, ent.y], [ent.x, ent.y + sy]] : [[ent.x, ent.y + sy], [ent.x + sx, ent.y]];
      for (const [nx, ny] of dirs) {
        if (nx >= 0 && GRID_W > nx && ny >= 0 && GRID_H > ny && world.grid[ny][nx] === 0) {
          const occ = world.entities.some(e => e.x === nx && e.y === ny) || (me.x === nx && me.y === ny);
          if (!occ) { ent.x = nx; ent.y = ny; break; }
        }
      }
    }
  }
}

function handleMove(dx, dy) {
  if (!me || 0 >= me.hp || !world) return;
  const nx = me.x + dx, ny = me.y + dy;
  if (0 > nx || nx >= GRID_W || 0 > ny || ny >= GRID_H || world.grid[ny][nx] === 1) return;

  const target = world.entities.find(e => e.x === nx && e.y === ny);
  if (!target) {
    me.x = nx; me.y = ny;
    enemiesTurn();
    triggerSync();
  } else if (target.type === "chest") {
    world.entities = world.entities.filter(e => e.id !== target.id);
    me.x = nx; me.y = ny;
    const loot = 25 + Math.floor(Math.random() * 35);
    me.gold += loot; me.die += 2;
    spawnFx(me.x, me.y, "#FFD700", 42, 3);
    spawnFloat("+" + loot + "G | Урон+!", me.x, me.y, "#FFD700");
    enemiesTurn();
    triggerSync("📦 " + me.name + " открыл сундук: +" + loot + "G и улучшение оружия!");
  } else if (target.type === "exit") {
    const nextFloor = world.floor + 1;
    world = generateLocalNextFloor(nextFloor);
    buildTorches(world.grid);
    placePlayerFree();
    me.hp = Math.min(me.maxHp, me.hp + 15);
    me.mana = me.maxMana;
    spawnFx(me.x, me.y, "#38BDF8", 60, 4);
    triggerSync("🌀 " + me.name + " открыл портал на ЭТАЖ " + nextFloor + "!");
  } else {
    const d20 = 1 + Math.floor(Math.random() * 20);
    const tot = d20 + me.atk;
    const critNum = me.cls === "rogue" ? 19 : 20;
    if (d20 >= critNum || (d20 !== 1 && tot >= target.ac)) {
      let dmg = 1 + Math.floor(Math.random() * me.die) + 3;
      if (d20 >= critNum) {
        dmg *= 2;
        spawnFx(target.x, target.y, "#FFD700", 50, 7);
        spawnFloat("КРИТ -" + dmg + "!", target.x, target.y, "#FFD700");
      } else {
        spawnFx(target.x, target.y, "#FFFFFF", 32, 3);
        spawnFloat("-" + dmg, target.x, target.y, "#FFFFFF");
      }
      target.hp -= dmg;
      let logStr = "⚔️ " + me.name + " [" + d20 + "+" + me.atk + "=" + tot + "] -> " + target.name + ": -" + dmg + " HP";
      if (0 >= target.hp) {
        world.entities = world.entities.filter(e => e.id !== target.id);
        const rew = 15 + Math.floor(Math.random() * 20);
        me.gold += rew;
        logStr = "🏆 " + me.name + " убил " + target.name + " (+" + rew + "G)!";
      }
      enemiesTurn();
      triggerSync(logStr, { x: target.x, y: target.y, color: "#FFD700" });
    } else {
      spawnFloat("Промах!", target.x, target.y, "#94A3B8");
      addLog("🛡️ Промах [" + d20 + "+" + me.atk + "=" + tot + " vs КБ " + target.ac + "]");
      enemiesTurn();
      triggerSync();
    }
  }
}

function useSkill() {
  if (!me || 0 >= me.hp || !world) return;
  if (0 >= me.mana) { addLog("❌ Нет энергии для спецприема!"); return; }
  me.mana--;
  spawnFx(me.x, me.y, "#F97316", 95, 8);
  let hit = false;
  for (const ent of [...world.entities]) {
    if (ent.type !== "exit" && ent.type !== "chest" && 2 >= Math.abs(ent.x - me.x) && 2 >= Math.abs(ent.y - me.y)) {
      const dmg = 10 + Math.floor(Math.random() * 10) + me.atk;
      ent.hp -= dmg;
      spawnFloat("-" + dmg, ent.x, ent.y, "#FB923C");
      hit = true;
      if (0 >= ent.hp) {
        world.entities = world.entities.filter(e => e.id !== ent.id);
        me.gold += 20;
      }
    }
  }
  enemiesTurn();
  triggerSync(hit ? ("🔥 " + me.name + " накрыл врагов спецприемом!") : ("💨 " + me.name + " применил спецприем впустую."));
}

window.addEventListener("keydown", (e) => {
  if (!me || !world) return;
  const k = e.key.toLowerCase();
  if (0 >= me.hp && (k === "r" || k === "к")) {
    me.hp = me.maxHp; me.mana = me.maxMana; placePlayerFree(); triggerSync(null, null, null, false); return;
  }
  if (k === "w" || k === "arrowup" || k === "ц") { e.preventDefault(); handleMove(0, -1); }
  else if (k === "s" || k === "arrowdown" || k === "ы") { e.preventDefault(); handleMove(0, 1); }
  else if (k === "a" || k === "arrowleft" || k === "ф") { e.preventDefault(); handleMove(-1, 0); }
  else if (k === "d" || k === "arrowright" || k === "в") { e.preventDefault(); handleMove(1, 0); }
  else if (k === " ") { e.preventDefault(); useSkill(); }
  else if (k === "h" || k === "р") {
    if (me.potions > 0 && me.maxHp > me.hp) {
      me.potions--;
      const h = 12 + Math.floor(Math.random() * 10);
      me.hp = Math.min(me.maxHp, me.hp + h);
      spawnFx(me.x, me.y, "#4ADE80", 40, 0);
      spawnFloat("+" + h + " HP", me.x, me.y, "#4ADE80");
      enemiesTurn();
      triggerSync("🧪 " + me.name + " выпил зелье: +" + h + " HP");
    }
  }
  else if (k === "1" && me.gold >= 20) { me.gold -= 20; me.potions++; addLog("🧪 Куплено зелье!"); triggerSync(null, null, null, false); }
  else if (k === "2" && me.gold >= 40) { me.gold -= 40; me.die += 2; addLog("⚔️ Оружие усилено (+2 урона)!"); triggerSync(null, null, null, false); }
  else if (k === "3" && me.gold >= 45) { me.gold -= 45; me.ac += 1; addLog("🛡️ Броня укреплена (+1 КБ)!"); triggerSync(null, null, null, false); }
  else if (k === "n" || k === "т") {
    world = null;
    pendingReset = true;
    triggerSync("🔄 " + me.name + " перезапустил карту комнаты #" + roomCode + "!", null, null, false);
  }
});

function getSmoothPos(id, tx, ty) {
  if (!visPos[id]) visPos[id] = { x: tx, y: ty };
  visPos[id].x += (tx - visPos[id].x) * 0.28;
  visPos[id].y += (ty - visPos[id].y) * 0.28;
  return visPos[id];
}

function drawEntity(id, type, gx, gy, hp, maxHp, label, isMe, ox, oy) {
  const sp = getSmoothPos(id, gx, gy);
  const px = sp.x * TILE + 14 + ox, py = sp.y * TILE + 24 + oy;
  const cx = px + TILE / 2, cy = py + TILE / 2;

  ctx.fillStyle = "rgba(0,0,0,0.55)";
  ctx.beginPath(); ctx.ellipse(cx, py + TILE - 6, 14, 5, 0, 0, Math.PI * 2); ctx.fill();

  if (type === "warrior" || type === "rogue" || type === "mage") {
    ctx.fillStyle = type === "warrior" ? "#3B82F6" : (type === "rogue" ? "#10B981" : "#8B5CF6");
    ctx.fillRect(px + 12, py + 16, 24, 24);
    ctx.fillStyle = "#CBD5E1";
    ctx.beginPath(); ctx.arc(cx, py + 13, 9, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#F8FAFC"; ctx.fillRect(px + 37, py + 8, 4, 26);
    ctx.fillStyle = "#FFD700"; ctx.fillRect(px + 33, py + 26, 12, 3);
    if (isMe) {
      ctx.strokeStyle = "#FFD700"; ctx.lineWidth = 2;
      ctx.strokeRect(px + 4, py + 4, TILE - 8, TILE - 8);
    }
  } else if (type === "boss") {
    const flap = Math.sin(tick * 0.15) * 5;
    ctx.fillStyle = "#9F1239";
    ctx.beginPath(); ctx.moveTo(px + 2, py + 12 + flap); ctx.lineTo(px + 18, py + 24); ctx.lineTo(px + 6, py + 38); ctx.fill();
    ctx.beginPath(); ctx.moveTo(px + TILE - 2, py + 12 + flap); ctx.lineTo(px + TILE - 18, py + 24); ctx.lineTo(px + TILE - 6, py + 38); ctx.fill();
    ctx.fillStyle = "#E11D48";
    ctx.beginPath(); ctx.arc(cx, cy + 2, 17, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#FEF08A";
    ctx.fillRect(cx - 8, cy - 4, 5, 5); ctx.fillRect(cx + 3, cy - 4, 5, 5);
  } else if (type === "goblin" || type === "skeleton" || type === "orc") {
    ctx.fillStyle = type === "goblin" ? "#4ADE80" : (type === "skeleton" ? "#E2E8F0" : "#D97706");
    ctx.beginPath(); ctx.arc(cx, cy + 2, 13, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#EF4444";
    ctx.fillRect(cx - 6, cy - 3, 4, 4); ctx.fillRect(cx + 2, cy - 3, 4, 4);
  } else if (type === "chest") {
    ctx.fillStyle = "#92400E"; ctx.fillRect(px + 10, py + 16, 28, 20);
    ctx.fillStyle = "#FFD700"; ctx.fillRect(px + 10, py + 22, 28, 4);
  } else if (type === "exit") {
    const r = 14 + Math.sin(tick * 0.15) * 3;
    ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
  }

  if (maxHp > 1) {
    ctx.fillStyle = "#450A0A"; ctx.fillRect(px + 4, py - 3, TILE - 8, 5);
    ctx.fillStyle = "#EF4444"; ctx.fillRect(px + 4, py - 3, (TILE - 8) * Math.max(0, hp / maxHp), 5);
  }
  if (label) {
    ctx.fillStyle = "#FFFFFF"; ctx.font = "bold 11px Arial"; ctx.textAlign = "center";
    ctx.fillText(label, cx, py - 6);
  }
}

function loop() {
  tick++;
  if (shake > 0) shake--;
  const ox = shake > 0 ? (Math.random() - 0.5) * shake * 2 : 0;
  const oy = shake > 0 ? (Math.random() - 0.5) * shake * 2 : 0;

  ctx.fillStyle = "#0B0C10";
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  if (world) {
    for (let y = 0; y < GRID_H; y++) {
      for (let x = 0; x < GRID_W; x++) {
        const px = x * TILE + 14 + ox, py = y * TILE + 24 + oy;
        const dist = me ? Math.hypot(x - me.x, y - me.y) : 10;
        const vis = 5.5 >= dist;
        if (world.grid[y][x] === 1) {
          ctx.fillStyle = vis ? "#2C303D" : "#14161D";
          ctx.fillRect(px, py, TILE, TILE);
          if (vis) { ctx.fillStyle = "#464C5E"; ctx.fillRect(px, py, TILE, 10); }
        } else {
          ctx.fillStyle = vis ? "#1B1D26" : "#0F1016";
          ctx.fillRect(px, py, TILE, TILE);
          ctx.strokeStyle = "#222530"; ctx.strokeRect(px, py, TILE, TILE);
        }
      }
    }

    for (const [tx, ty] of torches) {
      const dist = me ? Math.hypot(tx - me.x, ty - me.y) : 10;
      if (5.5 >= dist) {
        const fx = tx * TILE + 14 + TILE / 2 + ox;
        const fy = ty * TILE + 24 + TILE - 8 + oy;
        const fl = Math.sin(tick * 0.35 + tx) * 2.5;
        ctx.fillStyle = "#F97316";
        ctx.beginPath(); ctx.arc(fx, fy - 4, 5 + fl * 0.4, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#FEF08A";
        ctx.beginPath(); ctx.arc(fx, fy - 3, 2.5, 0, Math.PI * 2); ctx.fill();
      }
    }

    for (const ent of world.entities) {
      const dist = me ? Math.hypot(ent.x - me.x, ent.y - me.y) : 10;
      if (5.5 >= dist || ent.type === "exit") {
        drawEntity(ent.id, ent.type, ent.x, ent.y, ent.hp, ent.maxHp, ent.type === "boss" ? "МАЛКОР" : "", false, ox, oy);
      }
    }
  } else if (me) {
    ctx.fillStyle = "#FFD700"; ctx.font = "bold 20px Arial"; ctx.textAlign = "center";
    ctx.fillText("Получение общей карты комнаты #" + roomCode + "...", 397, 290);
  }

  for (const [nm, pl] of Object.entries(remotePlayers)) {
    if (pl.hp > 0 && world) drawEntity("pl_" + nm, pl.cls, pl.x, pl.y, pl.hp, pl.maxHp, nm, false, ox, oy);
  }
  if (me && me.hp > 0 && world) drawEntity("pl_" + me.name, me.cls, me.x, me.y, me.hp, me.maxHp, me.name, true, ox, oy);

  for (let i = particles.length - 1; i >= 0; i--) {
    const p = particles[i];
    p.x += p.vx; p.y += p.vy; p.life--;
    ctx.fillStyle = p.color; ctx.fillRect(p.x + ox, p.y + oy, 4, 4);
    if (0 >= p.life) particles.splice(i, 1);
  }
  for (let i = effects.length - 1; i >= 0; i--) {
    const ef = effects[i];
    ef.r += 4;
    ctx.strokeStyle = ef.color; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(ef.x + ox, ef.y + oy, ef.r, 0, Math.PI * 2); ctx.stroke();
    if (ef.r >= ef.maxR) effects.splice(i, 1);
  }
  for (let i = floaters.length - 1; i >= 0; i--) {
    const fl = floaters[i];
    fl.y -= 0.9; fl.life--;
    ctx.fillStyle = fl.color; ctx.font = "bold 14px Arial"; ctx.textAlign = "center";
    ctx.fillText(fl.text, fl.x + ox, fl.y + oy);
    if (0 >= fl.life) floaters.splice(i, 1);
  }

  const hx = 795;
  ctx.fillStyle = "#12151E"; ctx.fillRect(hx, 0, 345, 580);
  ctx.strokeStyle = "#334155"; ctx.beginPath(); ctx.moveTo(hx, 0); ctx.lineTo(hx, 580); ctx.stroke();

  ctx.textAlign = "left";
  ctx.fillStyle = "#94A3B8"; ctx.font = "12px Arial";
  ctx.fillText(netStatus + "  |  Этаж " + (world ? world.floor : 1) + "/3", hx + 16, 24);

  if (me) {
    ctx.fillStyle = "#FFD700"; ctx.font = "bold 18px Arial";
    ctx.fillText(me.name + " (" + me.cls.toUpperCase() + ")", hx + 16, 52);

    ctx.fillStyle = "#EF4444"; ctx.font = "bold 14px Arial";
    ctx.fillText("❤️ HP: " + me.hp + "/" + me.maxHp + "   🛡️ КБ: " + me.ac, hx + 16, 80);
    ctx.fillStyle = "#38BDF8";
    ctx.fillText("✨ Энергия: " + me.mana + "/" + me.maxMana + "   ⚔️ 1d" + me.die + "+3", hx + 16, 104);
    ctx.fillStyle = "#FFD700";
    ctx.fillText("💰 Золото: " + me.gold + "   🧪 Зелья: " + me.potions, hx + 16, 128);
  }

  ctx.fillStyle = "#94A3B8"; ctx.font = "12px Arial";
  ctx.fillText("[WASD] Ход/Атака   [SPACE] Спецприем", hx + 16, 160);
  ctx.fillText("[H] Зелье   [N] Сброс карты комнаты", hx + 16, 180);
  ctx.fillStyle = "#4ADE80";
  ctx.fillText("ЛАВКА: Зелье(20G) Меч(40G) Броня(45G)", hx + 16, 205);

  ctx.fillStyle = "#CBD5E1"; ctx.font = "bold 13px Arial";
  ctx.fillText("Журнал боя:", hx + 16, 238);
  ctx.font = "11px Arial";
  logs.slice().reverse().forEach((line, i) => {
    ctx.fillStyle = "#E2E8F0";
    ctx.fillText(line.slice(0, 48), hx + 16, 262 + i * 24);
  });

  if (me && 0 >= me.hp) {
    ctx.fillStyle = "rgba(0,0,0,0.75)"; ctx.fillRect(0, 0, 795, 580);
    ctx.fillStyle = "#EF4444"; ctx.font = "bold 28px Arial"; ctx.textAlign = "center";
    ctx.fillText("ВЫ ПАЛИ В БОЮ! Нажмите [R] для возрождения", 397, 290);
  }

  requestAnimationFrame(loop);
}

setInterval(() => {
  if (me) syncServer();
}, 900);

loop();
</script>
</body>
</html>
"""

components.html(HTML_GAME, height=600)
