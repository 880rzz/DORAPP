import unittest
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ImprintMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.svgs = []
        self.styles = []

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "svg":
            self.svgs.append(attrs)
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.styles.append(attrs["href"])


class ImprintEditorialTests(unittest.TestCase):
    def test_artwork_is_decorative_and_preserves_anchors(self):
        page = ImprintMarkup()
        page.feed((ROOT / "impresszum.html").read_text(encoding="utf-8"))
        self.assertIn("impresszum-editorial.css", page.styles[-1])
        self.assertTrue({"main", "a-projektrol", "impresszum", "fenntarto", "keszito",
                         "kozzetetel", "adatvedelem"}.issubset(page.ids))
        self.assertEqual(len(page.ids), len(set(page.ids)))
        self.assertEqual(len(page.svgs), 4)
        for artwork in page.svgs:
            self.assertEqual(artwork.get("aria-hidden"), "true")
            self.assertEqual(artwork.get("focusable"), "false")
            self.assertTrue({"width", "height", "viewbox"}.issubset(artwork))

    def test_motion_is_opt_in_and_link_colors_use_atlas_tokens(self):
        css = (ROOT / "impresszum-editorial.css").read_text(encoding="utf-8")
        base, _, motion = css.partition("@media (prefers-reduced-motion:no-preference)")
        self.assertTrue(motion)
        self.assertNotIn("animation:", base)
        self.assertNotIn("infinite", motion)
        self.assertIn("color:var(--atlas-link)", base)
        self.assertIn("color:var(--bronze-ink)", base)
        self.assertIn("a:focus-visible", base)


if __name__ == "__main__":
    unittest.main()
