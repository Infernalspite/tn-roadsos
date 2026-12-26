"""Tamil Nadu places, outline and roads from OpenStreetMap."""
import gzip
import http.client
import io
import json
import tempfile
import unittest
from pathlib import Path

from firstdoor import region


def element(number, tags, lat=13.0, lon=80.0, kind="node"):
    where = {"lat": lat, "lon": lon}
    body = {"type": kind, "id": number, "tags": tags}
    body.update(where if kind == "node" else {"center": where})
    return body


def places(*elements):
    return region.parse_places({"elements": list(elements)})


class Places(unittest.TestCase):
    def test_each_kind_of_help_is_recognised(self):
        tags = [{"amenity": "hospital"}, {"amenity": "police"}, {"emergency": "ambulance_station"},
                {"shop": "tyres"}, {"shop": "car_repair"}, {"shop": "motorcycle_repair"},
                {"shop": "car"}, {"shop": "motorcycle"}]
        found = places(*[element(n, {**t, "name": f"P{n}"}) for n, t in enumerate(tags)])
        self.assertEqual([p["kind"] for p in found],
                         ["hospital", "police", "ambulance", "puncture", "repair", "repair",
                          "showroom", "showroom"])
        self.assertEqual(found[0]["id"], "osm-node-0")

    def test_towns_need_a_name_and_other_things_are_left_out(self):
        found = places(element(1, {"place": "town", "name": "Sriperumbudur"}),
                       element(2, {"place": "town"}), element(3, {"amenity": "school"}),
                       {"type": "node", "id": 4, "tags": {"amenity": "police"}})
        self.assertEqual([(p["kind"], p["name"]) for p in found], [("town", "Sriperumbudur")])

    def test_names_phones_and_ways(self):
        found = places(element(5, {"amenity": "hospital", "name": "அரசு மருத்துவமனை",
                                   "name:en": "Government Hospital", "name:ta": "அரசு மருத்துவமனை",
                                   "contact:phone": "044 1234; 044 5678"}, kind="way"),
                       element(6, {"shop": "tyres"}))
        self.assertEqual((found[0]["id"], found[0]["name"], found[0]["ta"], found[0]["phone"]),
                         ("osm-way-5", "Government Hospital", "அரசு மருத்துவமனை", "044 1234"))
        self.assertEqual(found[1]["name"], "")

    def test_which_hospitals_count_as_major_government_or_specialist(self):
        def flags(name, **tags):
            found = places(element(1, {"amenity": "hospital", "name": name, **tags}))[0]
            return tuple(sorted(found["flags"]))

        self.assertEqual(flags("Government Stanley Medical College Hospital"), ("govt", "major"))
        self.assertEqual(flags("District Headquarters Hospital, Cuddalore"), ("govt", "major"))
        self.assertEqual(flags("Government Taluk Hospital"), ("govt",))
        self.assertEqual(flags("City Care Hospital", emergency="yes"), ("emergency",))
        self.assertEqual(flags("PSG Medical College Hospital"), ("major",))
        for name in ("Rajiv Gandhi Government General Hospital", "Government Rajaji Hospital in Madurai",
                     "Mahatma Gandhi Memorial Government Hospital", "Royapettah Government Hospital"):
            self.assertEqual(flags(name), ("govt", "major"), name)
        self.assertEqual(flags("Thangamma Nursing and Paramedical College Hospital"), ())
        self.assertEqual(flags("Goverment Hospital Kedar"), ("govt",))
        for name in ("Appolo Clinic", "SP Scan Centre", "Somu Medicals", "Auroville Health Center"):
            self.assertEqual(flags(name), ("small",), name)
        self.assertEqual(flags("Government Primary Health Centre"), ("govt", "small"))
        self.assertEqual(flags(""), ("small",))
        for name in ("Institute of Child Health", "Womens Medical Centre",
                     "Government Veterinary Hospital", "Institute of Obstetrics and Gynaecology"):
            self.assertEqual(flags(name), ("specialist",), name)
        self.assertEqual(flags("Vetri Selvan Hospital"), ())
        self.assertEqual(flags("City Care Hospital", emergency="no"), ("closed",))
        self.assertEqual(flags("Sankara Eye Hospital"), ("specialist",))
        self.assertEqual(flags("Sri Dental and Fertility Centre"), ("specialist",))
        for name in ("King's Institute of Preventive Medicine & Research", "Santosham Chest Hospital",
                     "Tamil Nadu Urological Research Centre", "Annai Naturopathy Hospital",
                     "Sri Varahi Herbal Research Centre and Hospital", "Kaanthi Makapperu Hospital",
                     "Vasan"):
            self.assertIn("specialist", flags(name), name)
        self.assertNotIn("specialist", flags("Sri Ramachandra Institute of Higher Education and Research"))
        self.assertEqual(flags("Kovai Hospital"), ())

    def test_sidha_unani_and_dialysis_places_are_not_where_a_crash_victim_goes(self):
        def flags(name):
            return places(element(1, {"amenity": "hospital", "name": name}))[0]["flags"]

        for name in ("Rajavinayagar Sidha Hospital", "Government Sidha Hospital",
                     "Government Unani Hospital", "Tanker Dialysis Foundation Unit",
                     "Shastha Dialysis Center"):
            self.assertIn("specialist", flags(name), name)
        # People's names that only look alike stay usable.
        for name in ("Dr. Karunanithy Hospital", "Sidharth Hospital"):
            self.assertNotIn("specialist", flags(name), name)


class Shapes(unittest.TestCase):
    def test_simplify_keeps_bends_and_drops_straight_points(self):
        straight = [[0, 0], [1, 0.0001], [2, 0], [3, 0]]
        self.assertEqual(region.simplify(straight, 0.01), [[0, 0], [3, 0]])
        bent = [[0, 0], [1, 1], [2, 0]]
        self.assertEqual(region.simplify(bent, 0.01), bent)
        ring = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]
        self.assertEqual(region.simplify(ring, 0.01), ring)

    def test_roads_become_short_lines(self):
        answer = {"elements": [
            {"type": "way", "id": 1, "geometry": [{"lat": 11.000001, "lon": 78.0},
                                                  {"lat": 11.1, "lon": 78.000001}]},
            {"type": "way", "id": 2, "geometry": [{"lat": 11, "lon": 78}]}]}
        self.assertEqual(region.parse_roads(answer), [[[78.0, 11.0], [78.0, 11.1]]])

    def test_outline_pieces_are_joined_into_one_ring_whatever_their_direction(self):
        def way(*points, role="outer"):
            return {"type": "way", "role": role,
                    "geometry": [{"lon": x, "lat": y} for x, y in points]}

        relation = {"elements": [{"type": "relation", "id": 1, "members": [
            way((0, 0), (1, 0)), way((1, 1), (1, 0)), way((1, 1), (0, 1)), way((0, 1), (0, 0)),
            way((5, 5), (6, 6), role="inner")]}]}
        rings = region.parse_outline(relation)
        self.assertEqual(len(rings), 1)
        self.assertEqual(rings[0][0], rings[0][-1])
        self.assertEqual({tuple(p) for p in rings[0]}, {(0, 0), (1, 0), (1, 1), (0, 1)})


class Finding(unittest.TestCase):
    def setUp(self):
        self.places = places(
            element(1, {"amenity": "hospital", "name": "Far"}, lat=13.30),
            element(2, {"amenity": "hospital", "name": "Near"}, lat=13.01),
            element(3, {"amenity": "police", "name": "Station"}, lat=13.02),
            element(4, {"place": "town", "name": "Poonamallee"}, lat=13.05))

    def test_nearest_is_sorted_by_distance_and_by_kind(self):
        found = region.nearest(self.places, 13.0, 80.0, "hospital", 5)
        self.assertEqual([p["name"] for _, p in found], ["Near", "Far"])
        self.assertAlmostEqual(found[0][0], 1.11, places=1)

    def test_a_spot_is_named_after_the_nearest_town(self):
        self.assertEqual(region.spot_name(self.places, 13.0, 80.0), "Near Poonamallee")
        self.assertEqual(region.spot_name(self.places, 9.0, 77.0), "9.000, 77.000")

    def test_simulated_ambulances_are_spread_out_over_government_hospitals(self):
        hospitals = places(*[element(n, {"amenity": "hospital", "name": f"Government Hospital {n}"},
                                     lat=lat) for n, lat in enumerate((10.0, 10.01, 11.0, 12.0))])
        units = region.ambulance_bases(hospitals, 3)
        self.assertEqual(len(units), 3)
        self.assertEqual(sorted(u.lat for u in units), [10.0, 11.0, 12.0])
        self.assertTrue(all(u.name.startswith("SIMULATED 108 unit") for u in units))

    def test_the_simulated_fleet_is_big_enough_to_reach_people(self):
        many = places(*(element(n, {"amenity": "hospital", "name": "Government Hospital"},
                                lat=9 + n / 100) for n in range(1, 201)))
        self.assertEqual(len(region.ambulance_bases(many)), 150)

    def test_some_of_the_simulated_fleet_carries_life_support(self):
        many = places(*(element(n, {"amenity": "hospital", "name": "Government Hospital"},
                                lat=9 + n / 5) for n in range(1, 13)))
        kinds = [u.kind for u in region.ambulance_bases(many, 12)]
        self.assertEqual((kinds.count("ALS"), kinds.count("BLS")), (3, 9))


class Stored(unittest.TestCase):
    def test_written_and_read_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            found = places(element(1, {"amenity": "hospital", "name": "Government Hospital"}))
            region.save(tmp, found, [[[0, 0], [1, 1], [0, 0]]], [[[0, 0], [1, 1]]], "2026-12-25")
            back = region.load(tmp)
            self.assertEqual(back.places, found)
            text = (Path(tmp) / "places.json").read_text(encoding="utf-8")
            (Path(tmp) / "places.json").write_text(text.replace('["govt"]', '[]'), encoding="utf-8")
            self.assertEqual(region.load(tmp).places, found)  # flags follow today's rules
            self.assertEqual(back.outline, [[[0, 0], [1, 1], [0, 0]]])
            self.assertEqual(back.roads, [[[0, 0], [1, 1]]])
            self.assertEqual(back.fetched, "2026-12-25")
            stored = json.loads((Path(tmp) / "places.json").read_text(encoding="utf-8"))
            self.assertIn("OpenStreetMap", stored["source"])

    def test_missing_data_says_what_to_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(region.data.DataError, "run.py region"):
                region.load(tmp)

    def test_the_questions_name_tamil_nadu_and_send_no_personal_details(self):
        for name in ("places", "outline", *region.ROAD_QUERIES):
            request = region.build_request(name)
            self.assertIn(b"IN-TN", request.data)
            self.assertEqual(request.get_header("User-agent"), "firstdoor-prototype")


class Downloading(unittest.TestCase):
    def fetch(self, *answers):
        left, calls = list(answers), []

        def opener(request, timeout):
            calls.append(request)
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(answer)

        got = region.download("places", say=lambda t: None, opener=opener, sleep=lambda s: None)
        return got, calls

    def test_a_dropped_connection_is_tried_again(self):
        dropped = http.client.IncompleteRead(b"half")
        got, calls = self.fetch(dropped, OSError("busy"), gzip.compress(b'{"elements": []}'))
        self.assertEqual((got, len(calls)), ({"elements": []}, 3))
        self.assertEqual(calls[0].get_header("Accept-encoding"), "gzip")

    def test_it_gives_up_with_a_message(self):
        with self.assertRaisesRegex(region.data.DataError, "places"):
            self.fetch(*[OSError("down")] * region.TRIES)


if __name__ == "__main__":
    unittest.main()


def node(number, lat, lon, **tags):
    return {"type": "node", "id": number, "lat": lat, "lon": lon, "tags": tags}


def square(south, west, size=1.0):
    corners = [(south, west), (south, west + size), (south + size, west + size),
               (south + size, west), (south, west)]
    return [{"lat": lat, "lon": lon} for lat, lon in corners]


class MoreLayers(unittest.TestCase):
    def test_fire_stations_and_addresses(self):
        found = region.parse_places({"elements": [
            node(1, 13.0, 80.2, amenity="fire_station", name="Guindy Fire Station"),
            node(2, 13.0, 80.2, amenity="hospital", name="City Hospital",
                 **{"addr:housenumber": "4", "addr:street": "Mount Road", "addr:city": "Chennai",
                    "addr:postcode": "600002"}),
        ]})
        self.assertEqual(found[0]["kind"], "fire")
        self.assertEqual(found[1]["address"], "4 Mount Road, Chennai 600002")

    def test_districts_hold_their_points(self):
        districts = region.parse_districts({"elements": [
            {"type": "relation", "id": 1, "tags": {"name:en": "Chennai District", "name:ta": "சென்னை"},
             "members": [{"type": "way", "role": "outer", "geometry": square(12.0, 80.0)}]},
            {"type": "relation", "id": 2, "tags": {"name": "Salem"},
             "members": [{"type": "way", "role": "outer", "geometry": square(11.0, 78.0)}]},
        ]})
        self.assertEqual([d["name"] for d in districts], ["Chennai", "Salem"])
        self.assertEqual(region.district_of(districts, 12.5, 80.5), "Chennai")
        self.assertEqual(region.district_of(districts, 11.5, 78.5), "Salem")
        self.assertEqual(region.district_of(districts, 9.0, 77.0), "")

    def test_localities_keep_both_names(self):
        found = region.parse_localities({"elements": [
            node(1, 13.0067, 80.2206, place="suburb", name="கிண்டி", **{"name:en": "Guindy",
                                                                       "name:ta": "கிண்டி"}),
            node(2, 13.0, 80.0, place="village"),
        ]})
        self.assertEqual(found, [{"name": "Guindy", "ta": "கிண்டி", "lat": 13.0067, "lon": 80.2206}])

    def test_roads_keep_their_numbers(self):
        answer = {"elements": [
            {"type": "way", "id": 1, "tags": {"ref": "NH32", "name": "GST Road"},
             "geometry": [{"lat": 13.0, "lon": 80.2}, {"lat": 13.1, "lon": 80.2}]},
            {"type": "way", "id": 2, "tags": {},
             "geometry": [{"lat": 12.0, "lon": 79.0}, {"lat": 12.1, "lon": 79.0}]},
        ]}
        named = region.parse_named_roads(answer)
        self.assertEqual([r["label"] for r in named], ["NH32 (GST Road)"])
        self.assertEqual(region.road_at(named, 13.05, 80.2005), "NH32 (GST Road)")
        self.assertEqual(region.road_at(named, 13.05, 80.25), "")

    def test_new_layers_are_saved_and_optional(self):
        with tempfile.TemporaryDirectory() as tmp:
            region.save(tmp, [], [[[80, 12], [81, 12], [81, 13], [80, 12]]], [], "2026-12-25")
            bare = region.load(tmp)
            self.assertEqual((bare.districts, bare.localities, bare.named_roads), ([], [], []))
            region.save_layer(tmp, "districts", [{"name": "Chennai", "ta": "", "rings": []}], "2026-12-25")
            region.save_layer(tmp, "localities", [{"name": "Guindy"}], "2026-12-25")
            full = region.load(tmp)
            self.assertEqual(full.districts[0]["name"], "Chennai")
            self.assertEqual(full.localities[0]["name"], "Guindy")

    def test_a_neighbouring_states_district_is_dropped(self):
        answer = {"elements": [
            {"type": "relation", "id": n, "tags": {"name": name},
             "members": [{"type": "way", "role": "outer", "geometry": square(south, west)}]}
            for n, name, south, west in ((1, "Chennai", 12.0, 80.0), (2, "Kolar", 13.0, 77.0))]}
        tamil_nadu = [[[79.0, 11.0], [81.0, 11.0], [81.0, 14.0], [79.0, 14.0], [79.0, 11.0]]]
        self.assertEqual([d["name"] for d in region.parse_districts(answer, tamil_nadu)], ["Chennai"])
