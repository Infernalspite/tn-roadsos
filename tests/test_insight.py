"""Road times, which hospital to phone next, hotspots, response times and the drill."""
import random
import unittest
from datetime import date

from firstdoor import analytics, area, checks, data, routing, store
from tests.sample_region import PLACES, TODAY, UNITS, cfg, place


class RoadTimes(unittest.TestCase):
    def test_road_minutes_are_used_when_the_router_answers(self):
        def get(url):
            return {"code": "Ok", "durations": [[600.0, 120.0]]}
        router = routing.Router(get)
        router.prefetch((13.0, 80.2), [("a", 13.1, 80.2), ("b", 13.2, 80.2)])
        self.assertEqual(router.cached((13.0, 80.2), (13.1, 80.2)), 10.0)
        self.assertEqual(router.cached((13.0, 80.2), (13.2, 80.2)), 2.0)

    def test_no_internet_means_estimates_and_a_pause_before_asking_again(self):
        calls, now = [], [100.0]

        def get(url):
            calls.append(url)
            raise OSError("offline")
        router = routing.Router(get, clock=lambda: now[0])
        for _ in range(3):
            router.prefetch((13.0, 80.2), [("a", 13.1, 80.2)])
        self.assertEqual((len(calls), router.cached((13.0, 80.2), (13.1, 80.2))), (1, None))
        self.assertEqual(router.path((13.0, 80.2), (13.1, 80.2)), [[80.2, 13.0], [80.2, 13.1]])
        now[0] += 61
        router.prefetch((13.0, 80.2), [("a", 13.1, 80.2)])
        self.assertEqual(len(calls), 2)

    def test_the_dashboards_say_which_kind_of_time_it_is(self):
        def get(url):
            sources = url.split("/driving/")[1].split("?")[0].split(";")
            return {"code": "Ok", "durations": [[60.0 * n for n in range(1, len(sources))]]}
        c = area.AreaControl(PLACES, [], cfg(), UNITS, router=routing.Router(get))
        incident = c.report_at("bystander", 13.0, 80.2, choose_now=True)
        self.assertEqual(incident["asking"]["source"], "road")


class Rerouting(unittest.TestCase):
    def test_a_new_destination_gets_road_time_even_after_a_restart(self):
        def get(url):
            sources = url.split("/driving/")[1].split("?")[0].split(";")
            return {"code": "Ok", "durations": [[60.0 * n for n in range(1, len(sources))]]}
        router = routing.Router(get)
        c = area.AreaControl(PLACES, [], cfg(), UNITS, router=router)
        first = c.report_at("bystander", 13.0, 80.2, choose_now=True)
        router.times.clear()  # what a restart leaves
        moved = c.turned_away(first["id"], first["asking"]["id"], "emergency")
        self.assertEqual(moved["asking"]["source"], "road")


class CallNext(unittest.TestCase):
    def test_the_hospital_many_places_depend_on_comes_first(self):
        busy = place(4, "hospital", "City Medical College Hospital", 13.0, flags=["major"])
        lonely = place(5, "hospital", "Far Government Hospital", 9.0, flags=["govt"])
        towns = [place(n, "town", f"T{n}", 13.0 + n / 100) for n in range(20, 30)]
        towns.append(place(40, "town", "South", 9.01))
        listed = checks.call_next([busy, lonely, *towns], {}, [], TODAY)
        self.assertEqual([r["id"] for r in listed][:2], [busy["id"], lonely["id"]])
        self.assertIn("never checked", listed[0]["why"])

    def test_a_fresh_check_drops_it_down(self):
        a = place(4, "hospital", "A Medical College Hospital", 13.0, flags=["major"])
        b = place(5, "hospital", "B Government Hospital", 13.5, flags=["govt"])
        towns = [place(n, "town", f"T{n}", 13.0) for n in range(20, 30)]
        fresh = {a["id"]: {"checked_on": TODAY.isoformat()}}
        self.assertEqual(checks.call_next([a, b, *towns], fresh, [], TODAY)[0]["id"], b["id"])


class PhoneChecks(unittest.TestCase):
    def test_a_check_typed_in_the_control_room_changes_the_answer(self):
        db = store.Store(":memory:")
        c = area.AreaControl(PLACES, [], cfg(), UNITS)
        caps = checks.clean_caps({"emergency_day": "yes", "emergency_night": "yes",
                                  "ct_day": "yes", "ct_night": "yes", "neuro_day": "yes",
                                  "neuro_night": "yes"})
        db.add_check("osm-node-4", caps, "asha", TODAY.isoformat(), "")
        for row in checks.rows(db, PLACES):
            c.record_check(row)
        incident = c.report_at("bystander", 13.0, 80.2, choose_now=True)
        self.assertEqual(incident["asking"]["name"], "Government Medical College Hospital")
        self.assertTrue(incident["asking"]["checked"])

    def test_only_known_words_are_kept(self):
        self.assertEqual(checks.clean_caps({"ct_day": "yes", "bogus": "yes"})["ct_day"], "yes")
        self.assertNotIn("bogus", checks.clean_caps({"bogus": "yes"}))
        with self.assertRaises(data.DataError):
            checks.clean_caps({"ct_day": "maybe"})


def happened(n, lat, lon, hour, **extra):
    t = 1_798_160_000.0 + hour * 3600
    return {"id": f"I{n}", "lat": lat, "lon": lon, "source": "bystander", "status": "arrived",
            "district": "Chennai", "priority": "high", "road": "NH32", "reports": [{}],
            "events": [{"t": t, "what": "reported"}, {"t": t + 30, "what": "asked"},
                       {"t": t + 90, "what": "accepted"}, {"t": t + 690, "what": "arrived"}],
            **extra}


class Looking_back(unittest.TestCase):
    def test_response_times_come_from_the_timeline(self):
        found = analytics.metrics([happened(1, 13, 80, 0), happened(2, 13, 80, 1),
                                   happened(3, 13, 80, 2, source="camera", status="rejected")])
        self.assertEqual(found["total"], 3)
        self.assertEqual(found["to_accept"], {"seconds": 90, "n": 3})
        self.assertEqual(found["camera"], {"alerts": 1, "rejected": 1})
        self.assertEqual(found["by_district"], {"Chennai": 3})

    def test_no_data_gives_no_number(self):
        self.assertEqual(analytics.metrics([])["to_accept"], {"seconds": None, "n": 0})

    def test_a_hotspot_needs_repeats(self):
        points = [{"lat": 13.0001 + n / 10000, "lon": 80.2001, "t": 1_798_160_000.0,
                   "road": "NH32"} for n in range(3)]
        points.append({"lat": 12.0, "lon": 79.0, "t": 1_798_160_000.0, "road": ""})
        spots = analytics.hotspots(points)
        self.assertEqual([(s["count"], s["road"]) for s in spots], [(3, "NH32")])

    def test_practice_history_says_so(self):
        rows = analytics.practice_history([(13.0, 80.2, "Guindy")], 30, random.Random(1), 0.0)
        self.assertEqual(len(rows), 30)
        self.assertTrue(all(r["synthetic"] for r in rows))


class Drill(unittest.TestCase):
    def test_the_right_answer_follows_the_same_rule(self):
        c = area.AreaControl(PLACES, [], cfg(), UNITS)
        towns = [p for p in PLACES if p["kind"] == "town"]
        drill = analytics.Drill(c, towns, random.Random(3))
        question = drill.question()
        self.assertGreaterEqual(len(question["choices"]), 3)
        self.assertIn("town_ta", question)
        door = c.suggest(*[question[k] for k in ("lat", "lon")], question["category"])
        result = drill.grade(question["key"], door["id"])
        self.assertTrue(result["correct"])
        self.assertEqual(result["basis"], "map")
        with self.assertRaises(analytics.DrillError):
            drill.grade(question["key"], door["id"])  # one go each


if __name__ == "__main__":
    unittest.main()
