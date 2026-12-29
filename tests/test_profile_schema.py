"""Regression coverage for grounded DORAPP profile metadata."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from global_profile_schema import PUBLISHER, PUBLISHER_ID, profile_geo, same_entity_urls, verified_event_schema
from update_events import apply_editorial_event_details


class ProfileSchemaTests(unittest.TestCase):
    def setUp(self):
        self.event = {
            "startDate": "2026-12-05T13:00:00",
            "sourceUrl": "https://example.test/event",
            "verifiedAt": "2026-12-04T06:00:00+00:00",
            "venue": "Community Hall",
            "city": "Wien",
        }

    def schema(self, **changes):
        return verified_event_schema({**self.event, **changes}, "https://example.test/dor-event", "Concert", "Ausztria")

    def test_publisher_marks_ukkv_as_in_formation_without_registration_id(self):
        self.assertEqual(PUBLISHER["@id"], PUBLISHER_ID)
        self.assertTrue(PUBLISHER_ID.endswith("/#publisher"))
        self.assertEqual(PUBLISHER["name"], "Ungarischer Kunst und Kultur Verein • Wien")
        self.assertEqual(PUBLISHER["url"], "https://www.ukkv.at/")
        self.assertEqual(PUBLISHER["email"], "dor@ukkv.at")
        self.assertIn("Alapítás alatt", PUBLISHER["description"])
        self.assertNotIn("identifier", PUBLISHER)

    def test_city_placement_is_not_coverage_or_an_invented_address(self):
        geo = profile_geo({"city": "Wien"}, "Ausztria", "Bécs")
        self.assertEqual(geo["location"]["@type"], "City")
        self.assertEqual(geo["location"]["containedInPlace"]["name"], "Ausztria")
        self.assertNotIn("areaServed", geo)
        self.assertNotIn("address", geo)
        self.assertEqual(profile_geo({"city": "Wien / online"}, "Ausztria", "Bécs"), {})
        self.assertEqual(profile_geo({"city": "Ausztria"}, "Ausztria", None), {})

    def test_explicit_scope_can_be_national_or_regional(self):
        self.assertEqual(profile_geo({"scope": "national"}, "Ausztria", None)["areaServed"]["@type"], "Country")
        area = profile_geo({"scope": "statewide"}, "Németország", "Hessen")["areaServed"]
        self.assertEqual((area["@type"], area["name"]), ("AdministrativeArea", "Hessen"))
        self.assertEqual(profile_geo({"scope": "regional"}, "Ausztria", None), {})

    def test_public_formatted_address_is_not_fabricated_postal_components(self):
        address = "20 Park Street, Wien"
        record = {"address": address, "city": "Wien"}
        self.assertNotIn("address", profile_geo(record, "Ausztria", "Bécs"))
        self.assertEqual(profile_geo(record, "Ausztria", "Bécs", address_visible=True)["address"], address)
        self.assertEqual(self.schema(address=address)["location"]["address"], {"@type": "PostalAddress", "name": address})

    def test_only_same_entity_links_qualify(self):
        linked = same_entity_urls({
            "website": "https://example.test",
            "facebook": "https://facebook.com/parent",
            "youtube": "https://youtube.com/@self",
            "publicChannels": [
                {"url": "https://facebook.com/parent", "ownership": "parent"},
                {"url": "https://example.test/news", "ownership": "independent"},
                {"url": "https://example.test/tickets", "ownership": "self", "kind": "ticketing-profile"},
                {"url": "https://example.test/archive", "ownership": "self", "kind": "official-program-archive"},
                {"url": "https://facebook.com/my-org/posts/1", "ownership": "self"},
                {"url": "https://instagram.com/my-org", "ownership": "self"},
                {"url": "https://example.test"},
            ],
        }, ["https://hu.wikipedia.org/wiki/My_org"])
        self.assertEqual(linked, [
            "https://hu.wikipedia.org/wiki/My_org", "https://youtube.com/@self", "https://instagram.com/my-org",
        ])

    def test_incomplete_event_is_not_marked_as_event(self):
        for changes in (
            {"venue": "", "city": "Wien"}, {"venue": "Wien"}, {"verifiedAt": ""},
            {"sourceUrl": "mailto:info@example.test"}, {"startDate": "2026-02-31"},
            {"startDate": "2026-12-05T25:00:00Z"},
        ):
            with self.subTest(changes=changes):
                self.assertIsNone(self.schema(**changes))

    def test_physical_event_preserves_precision_without_adding_status(self):
        event = self.schema()
        self.assertEqual(event["startDate"], "2026-12-05T13:00:00")
        self.assertNotIn("eventStatus", event)
        self.assertNotIn("address", event["location"])
        self.assertEqual(self.schema(startDate="2026-12-05")["startDate"], "2026-12-05")

    def test_reviewed_event_details_apply_only_to_the_exact_occurrence_and_source(self):
        record = {"id": "zwolle-istentisztelet-2026-12-13",
                  "sourceUrl": "https://zwolleireformatus.nl/",
                  "startDate": "2026-12-13T14:30:00+01:00",
                  "venue": "Lutherse Kerk, Koestraat 2-4, 8011 NK Zwolle"}
        fixed, different_day, different_source = apply_editorial_event_details([
            dict(record), {**record, "startDate": "2026-12-14"}, {**record, "sourceUrl": "https://example.test/other"},
        ])
        self.assertEqual(fixed["venue"], "Lutherse Kerk")
        self.assertEqual(fixed["address"], "Koestraat 2-4, 8011 NK Zwolle, Nederland")
        self.assertEqual(fixed["organizer"], "Zwollei Magyar Evangéliumi Református Egyházközség")
        self.assertNotIn("address", different_day)
        self.assertNotIn("address", different_source)

    def test_reviewed_tiered_price_removes_stale_scalar_only_on_exact_event(self):
        record = {
            "id": "becsi-magyar-munkasegylet-szilveszter-2026-2026-12-31t19-00-01-00",
            "sourceUrl": "https://bmme.at/", "startDate": "2026-12-31T19:00:00+01:00",
            "price": "80", "priceCurrency": "EUR", "description": "Old tariff",
        }
        fixed, different_day, different_source = apply_editorial_event_details([
            dict(record), {**record, "startDate": "2027-12-31"}, {**record, "sourceUrl": "https://example.test/other"},
        ])
        self.assertIsNone(fixed["price"])
        self.assertIsNone(fixed["priceCurrency"])
        self.assertIn("90 euró", fixed["description"])
        self.assertIn("tagi díj 80 euró", fixed["description"])
        for unchanged in (different_day, different_source):
            self.assertEqual(unchanged["price"], "80")
            self.assertEqual(unchanged["priceCurrency"], "EUR")
            self.assertEqual(unchanged["description"], "Old tariff")

    def test_calendar_publisher_not_mislabeled_as_reviewed_event_organizer(self):
        fixed, = apply_editorial_event_details([{
            "id": "united-hungarian-societies-cleveland-cleveland-hungarian-museum-christmas-children-s-program-2026-12-12t14-00-00",
            "startDate": "2026-12-12T14:00:00",
            "sourceUrl": "https://hungariancleveland.org/event/cleveland-hungarian-museum-christmas-childrens-program/",
            "organizer": "United Hungarian Societies",
        }])
        self.assertEqual(fixed["organizer"], "Cleveland Hungarian Museum")
        self.assertEqual(fixed["venue"], "Cleveland Hungarian Museum")

    def test_itinerary_is_not_marked_as_single_place_event(self):
        self.assertIsNone(self.schema(address="20 Park Street, Wien", multipleVenues=True))

    def test_preserves_explicit_non_default_event_status(self):
        actual = self.schema(eventStatus="https://schema.org/EventCancelled")
        self.assertEqual(actual["eventStatus"], "https://schema.org/EventCancelled")
        self.assertNotIn("eventStatus", self.schema(eventStatus="https://schema.org/EventScheduled"))

    def test_online_event_requires_explicit_mode_url_and_explicit_offset(self):
        venue = "https://zoom.us/j/789"
        mode = "https://schema.org/OnlineEventAttendanceMode"
        self.assertIsNone(self.schema(venue=venue))
        self.assertIsNone(self.schema(venue=venue, attendanceMode=mode))
        self.assertIsNone(self.schema(venue="Wien", attendanceMode=mode, startDate="2026-12-05T13:00:00+01:00"))
        event = self.schema(venue=venue, attendanceMode=mode, startDate="2026-12-05T13:00:00+01:00")
        self.assertEqual(event["location"], {"@type": "VirtualLocation", "url": venue})
        self.assertEqual(event["eventAttendanceMode"], mode)


if __name__ == "__main__":
    unittest.main()
