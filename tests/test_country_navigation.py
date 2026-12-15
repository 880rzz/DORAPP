import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from country_navigation import country_navigation


class MenuParser(HTMLParser):
    def __init__(self, value):
        super().__init__()
        self.links = []
        self.icons = []
        self.menu = {}
        self.feed(value)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "a":
            self.links.append(values["href"])
        if tag == "svg":
            self.icons.append(values)
        if tag == "nav":
            self.menu = values


class CountryNavigationTest(unittest.TestCase):
    def test_scoped_navigation_and_final_world_return(self):
        sections = ["terkep", "kereso", "kozossegek", "oktatas", "programok"]
        root = "https://www.diaszporaterkep.hu"
        for iso, name in (("at", "Ausztria"), ("nl", "Hollandia"), ("us", "Egyesült Államok"), ("cv", 'Cabo "Verde"')):
            country = f"{root}/countries/{iso}/"
            for current, country_url, world_url in (
                (country, "", "../../#vilag"),
                (country + "organizations/example.html", "../", "../../../#vilag"),
                (country + "education/example.html", "../", "../../../#vilag"),
                (country + "events/example.html", "../", "../../../#vilag"),
            ):
                with self.subTest(current=current):
                    menu = MenuParser(country_navigation(name, country_url=country_url, world_url=world_url))
                    self.assertEqual(menu.menu["aria-label"], name + ": országmenü")
                    self.assertEqual([urljoin(current, x) for x in menu.links],
                                     [country + "#" + section for section in sections] + [root + "/#vilag"])
                    self.assertEqual(len(menu.icons), len(menu.links))
                    self.assertTrue(all(i["aria-hidden"] == "true" and i["focusable"] == "false" for i in menu.icons))
