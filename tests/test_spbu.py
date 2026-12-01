import unittest

from spbu_core import (BASE_PRICES, CALL_COST, GAP, LENGTH, MAX_PUMPS, MIN_PUMPS, PUMP_PRICE, QUEUE_SPAN,
                       SLOT_FRONT, TOW_TIME, SPBUSim, Vehicle, queue_span)


def run(sim, seconds, step=0.05):
    sim.crash_chance = 0
    for _ in range(int(seconds / step)):
        sim.update(step)


class SPBUSimTests(unittest.TestCase):
    def test_vehicles_get_served_and_money_increases(self):
        sim = SPBUSim(seed=1)
        start = sim.balance
        run(sim, 40)
        self.assertGreater(sim.served_today, 0)
        self.assertGreater(sim.balance, start)
        self.assertGreater(sim.revenue_today, sim.cogs_today)

    def test_stock_is_deducted_by_sales(self):
        sim = SPBUSim(seed=2)
        before = sum(sim.stock.values())
        run(sim, 40)
        self.assertLess(sum(sim.stock.values()), before)

    def test_queue_never_exceeds_lane_length(self):
        sim = SPBUSim(seed=4)
        sim.crash_chance = 0
        sim.speed = 4
        for _ in range(2000):
            sim.update(0.05)
            for pump in sim.pumps:
                self.assertLessEqual(queue_span(pump), QUEUE_SPAN + 1e-9)

    def test_vehicles_never_overlap_on_the_lane(self):
        sim = SPBUSim(seed=6)
        sim.crash_chance = 0
        sim.speed = 4
        for _ in range(2000):
            sim.update(0.05)
            for pump in sim.pumps:
                cars = [v for v in pump.queue if abs(v.x - pump.x) < 0.01 and v.y < 15.0]
                cars.sort(key=lambda v: v.y)
                for front, back in zip(cars, cars[1:]):
                    self.assertGreaterEqual(back.y - front.y, (LENGTH[front.kind] + LENGTH[back.kind]) / 2 - 0.05)

    def test_add_pump_costs_money_and_has_limit(self):
        sim = SPBUSim(seed=1)
        before = sim.balance
        self.assertTrue(sim.add_pump())
        self.assertEqual(len(sim.pumps), MIN_PUMPS + 1)
        self.assertEqual(sim.balance, before - PUMP_PRICE)
        while len(sim.pumps) < MAX_PUMPS:
            sim.add_pump()
        self.assertFalse(sim.add_pump())

    def test_buy_stock_respects_capacity_and_balance(self):
        sim = SPBUSim(seed=1)
        sim.stock["Pertalite"] = sim.capacity["Pertalite"]
        self.assertFalse(sim.buy_stock("Pertalite"))
        sim.stock["Pertalite"] = 0
        sim.balance = 100
        self.assertFalse(sim.buy_stock("Pertalite"))

    def test_stockout_makes_customer_leave_and_hurts_reputation(self):
        sim = SPBUSim(seed=1)
        sim.stock["Solar"] = 0
        pump = sim.pumps[0]
        truck = Vehicle("Truk", "Solar", 150, pump.x, SLOT_FRONT, (255, 255, 255), pump=0, state="queue")
        pump.queue.append(truck)
        sim.vehicles.append(truck)
        rep = sim.reputation
        sim.update(0.05)
        self.assertEqual(truck.state, "leave")
        self.assertEqual(truck.mood, "angry")
        self.assertLess(sim.reputation, rep)

    def test_high_price_reduces_acceptance(self):
        sim = SPBUSim(seed=1)
        self.assertEqual(sim.price_acceptance("Pertalite"), 1.0)
        sim.prices["Pertalite"] = int(BASE_PRICES["Pertalite"] * 1.2)
        self.assertLess(sim.price_acceptance("Pertalite"), 0.5)

    def test_day_rollover_writes_report(self):
        sim = SPBUSim(seed=1)
        sim.speed = 4
        while sim.day == 1:
            sim.update(0.05)
        self.assertEqual(len(sim.history), 1)
        self.assertEqual(sim.history[0]["day"], 1)
        kinds = [event["type"] for event in sim.pop_events()]
        self.assertIn("day_report", kinds)

    def test_auto_restock_refills_low_tanks(self):
        sim = SPBUSim(seed=1)
        sim.stock["Solar"] = 100
        sim.auto_restock = True
        run(sim, 5)
        self.assertGreater(sim.stock["Solar"], 100)

    def test_vehicles_are_removed_after_leaving(self):
        sim = SPBUSim(seed=7)
        sim.speed = 4
        run(sim, 60)
        self.assertLess(len(sim.vehicles), 27)


class CrashTests(unittest.TestCase):
    def crashed_sim(self):
        sim = SPBUSim(seed=1)
        sim.crash_hour = 0.0
        sim.hour = 9.0
        for _ in range(200):
            sim.update(0.05)
            if sim.incident and sim.incident["car"].state == "crashed":
                break
        return sim

    def test_vehicles_accelerate_instead_of_teleporting_to_full_speed(self):
        sim = SPBUSim(seed=1)
        sim.crash_chance = 0
        sim.spawn_timer = 0
        sim.update(0.05)
        car = sim.vehicles[0]
        self.assertLess(car.speed, 7.0)

    def test_crash_freezes_station_until_called(self):
        sim = self.crashed_sim()
        self.assertTrue(sim.frozen)
        served, vehicles = sim.served_today, len(sim.vehicles)
        for _ in range(400):
            sim.update(0.05)
        self.assertEqual(sim.served_today, served)  # tidak ada layanan baru
        self.assertLessEqual(len(sim.vehicles), vehicles)  # tidak ada kendaraan baru
        self.assertTrue(sim.incident["pump"].blocked)

    def test_call_resumes_then_tow_clears_pump(self):
        sim = self.crashed_sim()
        before = sim.balance
        self.assertTrue(sim.call_emergency())
        self.assertEqual(sim.balance, before - CALL_COST)
        self.assertFalse(sim.frozen)
        self.assertFalse(sim.call_emergency())  # tidak bisa dua kali
        pump = sim.incident["pump"]
        for _ in range(int((TOW_TIME + 2) / 0.05)):
            sim.update(0.05)
        self.assertIsNone(sim.incident)
        self.assertFalse(pump.blocked)

    def test_cannot_call_before_impact(self):
        sim = SPBUSim(seed=1)
        sim.crash_hour = 0.0
        sim.update(0.05)
        self.assertEqual(sim.incident["car"].state, "crash_in")
        self.assertFalse(sim.call_emergency())

    def test_no_crash_on_first_day(self):
        sim = SPBUSim(seed=1)
        self.assertIsNone(sim.crash_hour)


if __name__ == "__main__":
    unittest.main()
