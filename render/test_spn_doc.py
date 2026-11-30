import unittest
from pathlib import Path

import spn_doc
from html2spn import convert

ROOT = Path(__file__).resolve().parent.parent


class Doc(unittest.TestCase):
    def test_docs_are_built_from_sources(self):
        """docs/*.html 은 docs/src/*.yaml 의 렌더 결과와 같아야 한다 (손편집 금지)."""
        for src in sorted((ROOT / "docs/src").glob("*.yaml")):
            out = ROOT / "docs" / (src.stem + ".html")
            self.assertEqual(out.read_text(encoding="utf-8"), spn_doc.render(spn_doc.load(src)), src.name)

    def test_roundtrip(self):
        """YAML → HTML → YAML 이 고정점이다."""
        for src in sorted((ROOT / "docs/src").glob("*.yaml")):
            doc = spn_doc.load(src)
            again = convert(spn_doc.render(doc))
            self.assertEqual(again["sections"], doc["sections"], src.name)

    def test_layout(self):
        doc = {"sections": [{"blocks": [
            {"heading": {"lid": "L2", "name": "공리"}},
            {"table": {"rows": [["A1", "x"]]}},
            {"heading": {"lid": "L4", "name": "사다리"}},
            {"ladder": {"rows": [{"id": "T1", "stmt": "", "deps": "A1", "badge": "I"},
                                 {"id": "T2", "stmt": "", "deps": "T1, A1", "badge": "C"},
                                 {"id": "T3", "stmt": "", "deps": "T2", "badge": "I", "key": True}]}}]}]}
        nodes, edges = spn_doc.collect_graph(doc)
        self.assertEqual(set(edges), {("A1", "T1"), ("T1", "T2"), ("A1", "T2"), ("T2", "T3")})
        layer, _ = spn_doc.layout(nodes, edges)
        self.assertEqual([layer[n] for n in ("A1", "T1", "T2", "T3")], [0, 1, 2, 3])
        svg = spn_doc.r_graph(doc, {})
        self.assertEqual(svg.count('class="ed"'), 4)

    def test_badge_markup(self):
        self.assertEqual(spn_doc.inline("{{I}}{{Ext}}"),
                         '<span class="b i">I</span><span class="b e">Ext</span>')


if __name__ == "__main__":
    unittest.main()
