"""Simulation core SPBU Tycoon (tanpa Pygame, sehingga bisa diuji dan dilatih nanti).

Koordinat dunia memakai satuan tile. Jalan membentang sepanjang sumbu x pada y=ROAD_Y,
pompa berjajar sepanjang x pada y=PUMP_Y dan tiap pompa punya jalur antrean sendiri.
"""

import math
import random
from dataclasses import dataclass, field

FUEL_TYPES = ("Pertalite", "Pertamax", "Solar")
BASE_PRICES = {"Pertalite": 10000, "Pertamax": 12900, "Solar": 6800}
COST_PRICES = {"Pertalite": 9000, "Pertamax": 11600, "Solar": 6100}
BASE_CAPACITY = {"Pertalite": 12000, "Pertamax": 8000, "Solar": 9000}

START_BALANCE = 125_000_000
TARGET_BALANCE = 175_000_000
BASE_DAILY_COST = 250_000
PUMP_DAILY_COST = 60_000
PUMP_PRICE = 8_000_000
PUMP_PRICE_STEP = 3_000_000
TANK_UPGRADE_PRICE = 12_000_000
RESTOCK_LITERS = 1000
MAX_PUMPS = 6
MIN_PUMPS = 3

ROAD_Y = 16.0
PUMP_Y = 9.0
SLOT_FRONT = 10.6  # pusat kendaraan pertama di depan pompa
GAP = 0.25  # jarak antar kendaraan di antrean (tile)
QUEUE_SPAN = 5.3  # panjang maksimal antrean di jalur satu pompa (tile)
LENGTH = {"Motor": 0.95, "Mobil": 1.5, "Bus": 2.7, "Truk": 2.6}
ACCEL, DECEL = 4.5, 8.0  # tile/detik^2
PLAN = DECEL * 0.7  # rem yang direncanakan lebih lembut dari rem maksimal (cadangan untuk langkah waktu besar)
CRASH_CHANCE, CRASH_Y = 0.35, 10.0
CALL_COST, REPAIR_COST, TOW_TIME = 500_000, 1_500_000, 10.0
SPAWN_X, EXIT_X = -3.0, 27.0
VEHICLE_SPEED = 7.0  # kecepatan maksimal (tile/detik simulasi)
DAY_LENGTH = 150.0  # detik simulasi per hari (jam berjalan 0.16 jam/detik)
HOURS_PER_SECOND = 24.0 / DAY_LENGTH

TRAFFIC_BY_HOUR = (0.25, 0.2, 0.2, 0.2, 0.3, 0.6, 1.2, 1.8, 1.9, 1.3, 1.0, 1.0, 1.2,
                   1.1, 1.0, 1.2, 1.7, 1.9, 1.6, 1.0, 0.7, 0.5, 0.35, 0.3, 0.25)

VEHICLES = {
    "Motor": {"weight": 35, "amount": (8, 18), "patience": 26.0},
    "Mobil": {"weight": 43, "amount": (25, 48), "patience": 34.0},
    "Bus": {"weight": 7, "amount": (100, 180), "patience": 48.0},
    "Truk": {"weight": 15, "amount": (120, 220), "patience": 48.0},
}
VEHICLE_COLORS = ((237, 113, 104), (89, 170, 229), (242, 190, 83), (156, 128, 215),
                  (110, 214, 160), (236, 236, 240), (255, 140, 66))

EVENT_POOL = (
    {"name": "Hujan Deras", "desc": "Jalanan sepi, lalu lintas turun.", "tip": "Hemat biaya, jangan beli stok berlebihan.",
     "traffic": 0.6, "cost": 1.0, "days": 1},
    {"name": "Libur Panjang", "desc": "Banyak kendaraan melintas hari ini!", "tip": "Penuhi stok dan pertimbangkan tambah pompa.",
     "traffic": 1.6, "cost": 1.0, "days": 1},
    {"name": "Harga Kulakan Naik", "desc": "Harga beli BBM naik 8% selama 2 hari.", "tip": "Naikkan harga jual agar margin aman.",
     "traffic": 1.0, "cost": 1.08, "days": 2},
    {"name": "Kota Ramai Festival", "desc": "Lonjakan pengunjung kota.", "tip": "Siapkan stok Pertalite dan Pertamax.",
     "traffic": 1.35, "cost": 1.0, "days": 1},
)


@dataclass
class Vehicle:
    kind: str
    fuel: str
    amount: int
    x: float
    y: float
    color: tuple
    pump: int = -1
    state: str = "approach"  # approach, queue, service, leave
    path: list = field(default_factory=list)
    patience: float = 30.0
    service_total: float = 2.0
    service_left: float = 2.0
    heading: str = "x"
    dir: tuple = (1.0, 0.0)
    speed: float = 0.0
    mood: str = "neutral"  # neutral, happy, angry


class Pump:
    def __init__(self, index):
        self.index = index
        self.x = 4.5 + 3.0 * index
        self.queue = []
        self.served = 0
        self.blocked = False  # tertutup karena kecelakaan

    @property
    def busy(self):
        return bool(self.queue) and self.queue[0].state == "service"


def slot_y(pump, index):
    """Posisi y pusat kendaraan ke-index di antrean; menyesuaikan panjang tiap kendaraan."""
    y = SLOT_FRONT
    for ahead, behind in zip(pump.queue[:index], pump.queue[1:index + 1]):
        y += (LENGTH[ahead.kind] + LENGTH[behind.kind]) / 2 + GAP
    return y


def queue_span(pump):
    return sum(LENGTH[v.kind] + GAP for v in pump.queue)


def traffic_curve(hour):
    hour = hour % 24
    low = int(hour)
    return TRAFFIC_BY_HOUR[low] + (TRAFFIC_BY_HOUR[low + 1] - TRAFFIC_BY_HOUR[low]) * (hour - low)


class SPBUSim:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.balance = START_BALANCE
        self.day = 1
        self.hour = 7.0
        self.speed = 1
        self.paused = False
        self.prices = BASE_PRICES.copy()
        self.stock = {"Pertalite": 9000, "Pertamax": 4500, "Solar": 6000}
        self.capacity = BASE_CAPACITY.copy()
        self.cost_mult = 1.0
        self.pumps = [Pump(i) for i in range(MIN_PUMPS)]
        self.vehicles = []
        self.selected = 0
        self.auto_restock = False
        self.reputation = 3.5
        self.event = None
        self.history = []
        self.hour_revenue = [0.0] * 24
        self.message = "SPBU siap beroperasi. Kendaraan akan datang otomatis."
        self.message_timer = 6.0
        self.pending = []  # event visual untuk renderer
        self.spawn_timer = 1.0
        self.auto_timer = 0.0
        self.game_over = False
        self.won = False
        self.crash_chance = CRASH_CHANCE
        self.crash_hour = None
        self.incident = None
        self.total_served = 0
        self._reset_day_counters()

    # ---------- util ----------
    def _reset_day_counters(self):
        self.revenue_today = 0
        self.cogs_today = 0
        self.served_today = 0
        self.lost_today = 0
        self.hour_revenue = [0.0] * 24

    def notify(self, message):
        self.message = message
        self.message_timer = 4.5

    def emit(self, kind, **data):
        data["type"] = kind
        self.pending.append(data)

    def pop_events(self):
        items, self.pending = self.pending, []
        return items

    def cost_price(self, fuel):
        return round(COST_PRICES[fuel] * self.cost_mult)

    def margin(self, fuel):
        return self.prices[fuel] - self.cost_price(fuel)

    def profit_today(self):
        return self.revenue_today - self.cogs_today

    @property
    def fuel(self):
        return FUEL_TYPES[self.selected]

    @property
    def traffic(self):
        factor = self.event["traffic"] if self.event else 1.0
        return traffic_curve(self.hour) * factor

    @property
    def frozen(self):
        """SPBU berhenti total selama kecelakaan belum dilaporkan lewat telepon."""
        return bool(self.incident and not self.incident["called"])

    def price_acceptance(self, fuel):
        ratio = self.prices[fuel] / BASE_PRICES[fuel]
        if ratio <= 1.0:
            return 1.0
        return max(0.08, 1.0 - (ratio - 1.0) * 3.0)

    def pump_price(self):
        return PUMP_PRICE + PUMP_PRICE_STEP * (len(self.pumps) - MIN_PUMPS)

    # ---------- aksi pemain ----------
    def select(self, index):
        self.selected = index % len(FUEL_TYPES)

    def change_price(self, delta):
        fuel = self.fuel
        self.prices[fuel] = max(1000, self.prices[fuel] + delta)
        self.notify(f"Harga {fuel} menjadi Rp{self.prices[fuel]:,}/L")

    def buy_stock(self, fuel=None, liters=RESTOCK_LITERS, silent=False):
        fuel = fuel or self.fuel
        quantity = min(liters, self.capacity[fuel] - self.stock[fuel])
        cost = quantity * self.cost_price(fuel)
        if quantity > 0 and self.balance >= cost:
            self.balance -= cost
            self.stock[fuel] += quantity
            self.emit("restock", fuel=fuel, liters=quantity)
            if not silent:
                self.notify(f"Membeli {quantity:,} L {fuel} (Rp{cost:,}).")
            return True
        if not silent:
            self.notify("Dana tidak cukup atau tangki sudah penuh.")
        return False

    def add_pump(self):
        if len(self.pumps) >= MAX_PUMPS:
            self.notify("Jumlah pompa sudah maksimal.")
            return False
        price = self.pump_price()
        if self.balance < price:
            self.notify(f"Saldo kurang. Pompa baru butuh Rp{price:,}.")
            return False
        self.balance -= price
        self.pumps.append(Pump(len(self.pumps)))
        self.emit("pump_added", pump=len(self.pumps) - 1)
        self.notify(f"Pompa {len(self.pumps)} aktif! Kapasitas layanan naik.")
        return True

    def upgrade_tank(self):
        fuel = self.fuel
        if self.balance < TANK_UPGRADE_PRICE:
            self.notify(f"Saldo kurang. Upgrade tangki butuh Rp{TANK_UPGRADE_PRICE:,}.")
            return False
        self.balance -= TANK_UPGRADE_PRICE
        self.capacity[fuel] = int(self.capacity[fuel] * 1.25 / 100) * 100
        self.notify(f"Tangki {fuel} diperbesar menjadi {self.capacity[fuel]:,} L.")
        return True

    def toggle_auto(self):
        self.auto_restock = not self.auto_restock
        self.notify("Auto-restock " + ("AKTIF: stok di bawah 20% dibeli otomatis." if self.auto_restock else "dimatikan."))

    def set_speed(self, speed):
        self.speed = speed

    def toggle_pause(self):
        self.paused = not self.paused

    # ---------- simulasi ----------
    def update(self, dt):
        self.message_timer = max(0.0, self.message_timer - dt)
        if self.paused or self.game_over:
            return
        sdt = dt * self.speed
        self._advance_clock(sdt)
        self._update_incident(sdt)
        self._spawn(sdt)
        for pump in self.pumps:
            self._update_pump(pump, sdt)
        for vehicle in self.vehicles[:]:
            if vehicle.state == "leave":
                self._drive(vehicle, sdt)
                if not vehicle.path:
                    self.vehicles.remove(vehicle)
        self._auto_restock(sdt)
        self._check_goals()

    def _advance_clock(self, sdt):
        self.hour += sdt * HOURS_PER_SECOND
        if self.hour >= 24:
            self.hour -= 24
            self._end_day()

    def _end_day(self):
        fixed = BASE_DAILY_COST + PUMP_DAILY_COST * len(self.pumps)
        self.balance -= fixed
        report = {
            "day": self.day, "revenue": self.revenue_today, "cogs": self.cogs_today, "fixed": fixed,
            "profit": self.revenue_today - self.cogs_today - fixed, "served": self.served_today,
            "lost": self.lost_today, "reputation": self.reputation, "balance": self.balance,
            "hours": list(self.hour_revenue),
        }
        self.history.append(report)
        self.history = self.history[-14:]
        self.day += 1
        self._reset_day_counters()
        self.emit("day_report", report=report)
        self.notify(f"Hari {self.day} dimulai. Biaya operasional Rp{fixed:,}.")
        self._roll_event()
        self.crash_hour = self.rng.uniform(8, 20) if self.rng.random() < self.crash_chance else None

    def _roll_event(self):
        if self.event:
            self.event["left"] -= 1
            if self.event["left"] <= 0:
                self.event = None
                self.cost_mult = 1.0
        if not self.event and self.rng.random() < 0.45:
            chosen = dict(self.rng.choice(EVENT_POOL))
            chosen["left"] = chosen["days"]
            self.event = chosen
            self.cost_mult = chosen["cost"]
            self.emit("event", event=chosen)
            self.notify(f"Kejadian: {chosen['name']} - {chosen['desc']}")

    def _spawn(self, sdt):
        if self.frozen:
            return
        self.spawn_timer -= sdt
        if self.spawn_timer > 0:
            return
        rep_boost = 0.5 + 0.25 * self.reputation
        rate = max(0.05, self.traffic * rep_boost)
        self.spawn_timer = 3.0 / rate * self.rng.uniform(0.7, 1.3)
        if len(self.vehicles) >= 26:
            return
        kinds = list(VEHICLES)
        kind = self.rng.choices(kinds, [VEHICLES[k]["weight"] for k in kinds])[0]
        fuel = "Solar" if kind in ("Bus", "Truk") else self.rng.choice(("Pertalite", "Pertalite", "Pertamax"))
        low, high = VEHICLES[kind]["amount"]
        if self.rng.random() > self.price_acceptance(fuel):
            self._lost("Kemahalan!", SPAWN_X + 3, ROAD_Y, 0.01)
            return
        candidates = [(len(p.queue), self.rng.random(), p.index) for p in self.pumps
                      if not p.blocked and queue_span(p) + LENGTH[kind] + GAP <= QUEUE_SPAN]
        if not candidates:
            self._lost("Antrean penuh", SPAWN_X + 3, ROAD_Y, 0.05)
            return
        pump = self.pumps[min(candidates)[2]]
        vehicle = Vehicle(kind, fuel, self.rng.randint(low, high), SPAWN_X, ROAD_Y,
                          self.rng.choice(VEHICLE_COLORS), pump=pump.index,
                          patience=VEHICLES[kind]["patience"])
        vehicle.speed = 5.0
        pump.queue.append(vehicle)
        vehicle.path = [(pump.x, ROAD_Y), (pump.x, slot_y(pump, len(pump.queue) - 1))]
        self.vehicles.append(vehicle)

    def _lost(self, reason, x, y, penalty):
        self.lost_today += 1
        self.reputation = max(0.0, self.reputation - penalty)
        self.emit("lost", x=x, y=y, reason=reason)

    @staticmethod
    def _advance(vehicle, step):
        while step > 1e-9 and vehicle.path:
            tx, ty = vehicle.path[0]
            dx, dy = tx - vehicle.x, ty - vehicle.y
            distance = math.hypot(dx, dy)
            if distance > 1e-9:
                vehicle.heading = "x" if abs(dx) >= abs(dy) else "y"
                vehicle.dir = (dx / distance, dy / distance)
            if distance <= step:
                vehicle.x, vehicle.y = tx, ty
                vehicle.path.pop(0)
                step -= distance
            else:
                vehicle.x += dx / distance * step
                vehicle.y += dy / distance * step
                step = 0

    def _drive(self, v, sdt):
        """Gerak dengan percepatan: mengerem di ujung jalur dan tikungan, jaga jarak dari kendaraan di depan."""
        target = VEHICLE_SPEED
        if v.path:
            left, px, py = 0.0, v.x, v.y
            for tx, ty in v.path:
                left += math.hypot(tx - px, ty - py)
                px, py = tx, ty
            target = min(target, max(math.sqrt(2 * PLAN * left), 0.5))
            if len(v.path) > 1:  # pelan sebelum belok (2.5 tile/detik di tikungan)
                corner = math.hypot(v.path[0][0] - v.x, v.path[0][1] - v.y)
                target = min(target, math.sqrt(2.5 ** 2 + 2 * PLAN * corner))
        for o in self.vehicles:
            if o is v or o.state == "crash_in":
                continue
            ox, oy = o.x - v.x, o.y - v.y
            ahead = ox * v.dir[0] + oy * v.dir[1]
            if 0 < ahead < 6 and abs(ox * v.dir[1] - oy * v.dir[0]) < 0.9:
                gap = ahead - (LENGTH[v.kind] + LENGTH[o.kind]) / 2 - 0.1
                target = min(target, math.sqrt(2 * PLAN * max(0.0, gap)))
        v.speed += max(-DECEL * sdt, min(ACCEL * sdt, target - v.speed))
        self._advance(v, v.speed * sdt)
        if not v.path:
            v.speed = 0.0

    def _update_pump(self, pump, sdt):
        for vehicle in list(pump.queue):
            if vehicle not in pump.queue:
                continue
            index = pump.queue.index(vehicle)
            if vehicle.state == "approach":
                self._drive(vehicle, sdt)
                if not vehicle.path:
                    vehicle.state = "queue"
            elif vehicle.state == "queue":
                desired = (pump.x, slot_y(pump, index))
                if not vehicle.path or vehicle.path[-1] != desired:
                    if abs(vehicle.y - desired[1]) > 0.02:
                        vehicle.path = [desired]
                if vehicle.path:
                    self._drive(vehicle, sdt)
                elif index == 0:
                    self._start_service(pump, vehicle)
                if index > 0:
                    vehicle.patience -= sdt
                    if vehicle.patience <= 0:
                        self._leave(pump, vehicle, "angry")
                        self._lost("Bosan menunggu", vehicle.x, vehicle.y, 0.25)
            elif vehicle.state == "service":
                if not self.frozen:
                    vehicle.service_left -= sdt
                if vehicle.service_left <= 0:
                    self._finish_service(pump, vehicle)

    def _start_service(self, pump, vehicle):
        if self.stock[vehicle.fuel] <= 0:
            self._leave(pump, vehicle, "angry")
            self._lost(f"{vehicle.fuel} habis!", vehicle.x, vehicle.y, 0.2)
            self.notify(f"Stok {vehicle.fuel} habis! Pelanggan pergi.")
            return
        vehicle.state = "service"
        vehicle.service_total = vehicle.service_left = min(6.5, max(1.5, 1.3 + vehicle.amount / 50))

    def _finish_service(self, pump, vehicle):
        sold = min(vehicle.amount, self.stock[vehicle.fuel])
        self.stock[vehicle.fuel] -= sold
        revenue = sold * self.prices[vehicle.fuel]
        self.balance += revenue
        self.revenue_today += revenue
        self.cogs_today += sold * self.cost_price(vehicle.fuel)
        self.hour_revenue[min(23, int(self.hour))] += revenue
        self.served_today += 1
        self.total_served += 1
        pump.served += 1
        if sold < vehicle.amount:
            self.notify(f"Stok {vehicle.fuel} kurang: hanya {sold} L terjual.")
            self.reputation = max(0.0, self.reputation - 0.1)
        else:
            self.reputation = min(5.0, self.reputation + 0.02)
        self.emit("sale", x=vehicle.x, y=vehicle.y, amount=revenue, fuel=vehicle.fuel, pump=pump.index)
        self._leave(pump, vehicle, "happy")

    def _leave(self, pump, vehicle, mood):
        if vehicle in pump.queue:
            pump.queue.remove(vehicle)
        vehicle.state = "leave"
        vehicle.mood = mood
        lane = pump.x + 1.5
        vehicle.path = [(lane, vehicle.y), (lane, ROAD_Y), (EXIT_X, ROAD_Y)]

    def _update_incident(self, sdt):
        inc = self.incident
        if inc is None:
            if self.crash_hour is not None and self.hour >= self.crash_hour:
                free = [p for p in self.pumps if not p.queue and not p.blocked]
                if free:
                    self._start_crash(self.rng.choice(free))
            return
        car = inc["car"]
        if car.state == "crash_in":  # melaju tak terkendali ke arah pompa
            self._advance(car, 9.0 * sdt)
            if not car.path:
                car.state, car.speed = "crashed", 0.0
                self.emit("crash", pump=inc["pump"].index, x=car.x, y=car.y)
                self.notify(f"KECELAKAAN! Mobil menabrak pompa {inc['pump'].index + 1}. Telepon bantuan dulu!")
        elif not inc["called"]:
            inc["idle"] += sdt
            if inc["idle"] >= 20:
                inc["idle"] = 0.0
                self.reputation = max(0.0, self.reputation - 0.1)
                self.notify("SPBU masih berhenti! Segera telepon bantuan.")
        else:
            inc["eta"] -= sdt
            if inc["eta"] <= 0:
                self._clear_crash()

    def _start_crash(self, pump):
        pump.blocked = True
        self.crash_hour = None
        car = Vehicle("Mobil", "Pertalite", 0, SPAWN_X, ROAD_Y, self.rng.choice(VEHICLE_COLORS), pump=pump.index,
                      state="crash_in", path=[(pump.x, ROAD_Y), (pump.x, CRASH_Y)])
        self.vehicles.append(car)
        self.incident = {"pump": pump, "car": car, "called": False, "eta": TOW_TIME, "idle": 0.0}

    def call_emergency(self):
        inc = self.incident
        if not inc or inc["called"] or inc["car"].state != "crashed":
            return False
        inc["called"] = True
        self.balance -= CALL_COST
        self.emit("call")
        self.notify(f"Menelepon 112... derek tiba dalam {TOW_TIME:.0f} detik. SPBU kembali beroperasi.")
        return True

    def _clear_crash(self):
        inc = self.incident
        self.vehicles.remove(inc["car"])
        inc["pump"].blocked = False
        self.balance -= REPAIR_COST
        self.emit("cleared", x=inc["car"].x, y=inc["car"].y)
        self.notify(f"Derek selesai. Pompa {inc['pump'].index + 1} diperbaiki (Rp{REPAIR_COST:,}).")
        self.incident = None

    def _auto_restock(self, sdt):
        if not self.auto_restock:
            return
        self.auto_timer -= sdt
        if self.auto_timer > 0:
            return
        self.auto_timer = 2.0
        for fuel in FUEL_TYPES:
            if self.stock[fuel] < self.capacity[fuel] * 0.2:
                cost = RESTOCK_LITERS * 2 * self.cost_price(fuel)
                if self.balance - cost > 1_000_000:
                    self.buy_stock(fuel, RESTOCK_LITERS * 2, silent=True)
                    self.notify(f"Auto-restock: {fuel} ditambah.")

    def _check_goals(self):
        if not self.won and self.balance >= TARGET_BALANCE:
            self.won = True
            self.emit("goal")
            self.notify(f"Target Rp{TARGET_BALANCE:,} tercapai! Kamu boleh lanjut bermain.")
        if self.balance < -2_000_000:
            self.game_over = True
            self.emit("bankrupt")
