import unittest

from firstdoor import mapview, tables, travel
from firstdoor.data import Stand
from tests.helpers import config, hospital

CFG = config(radius_km=6, grid_spacing_m=1000)


def town():
    return [
        hospital("a", name="Alpha", lat=12.0, lon=76.97, emergency="yes"),
        hospital("b", name="Beta", lat=12.0, lon=77.03, emergency="yes", ct="yes",
                 neuro="yes", neuro_night="no"),
        hospital("c", name="Gamma", checked_days_ago=None, lat=12.04, lon=77.0),
    ]


def build(hospitals=None, designated=("a",), synthetic=False):
    hospitals = hospitals or town()
    for h in hospitals:
        h.pmrahat_designated = "yes" if h.id in designated else "no"
    stands = [Stand("S", "Clock Tower", 12.0, 77.0)]
    grid = travel.grid_points(CFG)
    table = travel.TravelTable()
    travel.fill_estimates(table, stands, hospitals, grid)
    return mapview.analyse(grid, hospitals, table, CFG), stands, hospitals, table, grid, synthetic


class MapTest(unittest.TestCase):
    def test_states_follow_the_nearest_hospital_whatever_it_can_do(self):
        result = build()[0]
        day = dict(zip((g[0] for g in travel.grid_points(CFG)), result["any"]["day"]))
        self.assertEqual(day["G0_-3"], "red")    # nearest is Alpha, no CT
        self.assertEqual(day["G0_3"], "green")   # nearest is Beta
        self.assertEqual(day["G4_0"], "grey")    # nearest was never phoned

    def test_neurosurgeon_off_at_night_turns_the_area_red(self):
        result = build()[0]
        self.assertIn("green", result["any"]["day"])
        self.assertNotIn("green", result["any"]["night"])

    def test_designated_figure_uses_only_designated_hospitals(self):
        result = build()[0]
        self.assertEqual(set(result["designated"]["day"]), {"red"})
        self.assertIsNone(build(designated=())[0]["designated"]["day"])

    def test_shares_add_up(self):
        shares = mapview.shares(build()[0]["any"]["day"])
        self.assertEqual(sum(shares[s][0] for s in ("red", "green", "grey")),
                         len(travel.grid_points(CFG)))

    def test_svg_works_offline_and_is_stamped_when_synthetic(self):
        result, stands, hospitals, _, grid, _ = build(designated=())
        svg = mapview.svg(result, grid, hospitals, stands, CFG, synthetic=True)
        self.assertNotIn("http://unpkg", svg)
        self.assertNotIn("<image", svg)
        self.assertIn("SYNTHETIC", svg)
        self.assertIn("No designated hospital recorded", svg)

    def test_html_credits_openstreetmap(self):
        result, stands, hospitals, _, grid, _ = build()
        page = mapview.html(result, grid, hospitals, stands, CFG, synthetic=False, max_zoom=13)
        self.assertIn("OpenStreetMap</a> contributors", page)
        self.assertIn("maxZoom: 13", page)


class EstimateNoteTest(unittest.TestCase):
    def outputs(self, source):
        result, stands, hospitals, table, grid, _ = build()
        for row in table.times.values():
            for entry in row.values():
                entry[2] = source
        note = mapview.estimate_note(table, [s.id for s in stands] + [g[0] for g in grid],
                                     hospitals)
        return [mapview.svg(result, grid, hospitals, stands, CFG, False, note),
                mapview.html(result, grid, hospitals, stands, CFG, False, note=note),
                tables.page(stands, hospitals, table, CFG, False),
                tables.sensitivity(stands, hospitals, table, CFG, False)]

    def test_every_output_using_an_estimate_says_so(self):
        for text in self.outputs("estimate"):
            self.assertIn("straight-line estimates", text)

    def test_routed_times_carry_no_such_note(self):
        for text in self.outputs("osrm"):
            self.assertNotIn("straight-line estimates", text)


class TablesTest(unittest.TestCase):
    def test_capability_table_flags_old_and_missing_checks(self):
        _, stands, hospitals, table, _, _ = build()
        hospitals.append(hospital("d", name="Delta", checked_days_ago=60, emergency="yes"))
        travel.fill_estimates(table, stands, hospitals)
        page = tables.page(stands, hospitals, table, CFG, synthetic=False)
        self.assertIn("never checked", page)
        self.assertIn("too old, not used", page)

    def test_sensitivity_lists_each_T(self):
        _, stands, hospitals, table, _, _ = build()
        text = tables.sensitivity(stands, hospitals, table, CFG, synthetic=False)
        self.assertIn("| Clock Tower | day |", text)
        self.assertIn("T = 10", text)
        self.assertIn("T = 20", text)


if __name__ == "__main__":
    unittest.main()
