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
            for k in ("modal", "provenance", "revmath", "logic", "nontrivial"):
                self.assertEqual(again.get(k), doc.get(k), f"{src.name}: {k}")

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

    @staticmethod
    def _lad(rows):
        return {"sections": [{"blocks": [{"heading": {"lid": "L4", "name": ""}}, {"ladder": {"rows": rows}}]}]}

    def test_cycle(self):
        rows = [{"id": "b", "stmt": "", "deps": "r", "badge": "I"},
                {"id": "s", "stmt": "", "deps": "b", "badge": "I"},
                {"id": "r", "stmt": "", "deps": "s", "badge": "I"}]
        with self.assertRaisesRegex(ValueError, "순환 논증"):
            spn_doc.cycle_check(self._lad(rows))
        rows[2]["progress"] = True
        st = spn_doc.cycle_check(self._lad(rows))
        self.assertEqual((st["back"], st["progress"]), ([("r", "b")], ["r"]))
        self.assertIsNone(spn_doc.cycle_check(self._lad(rows[:2])))
        self.assertIn('class="ed back"', spn_doc.r_graph(self._lad(rows), {}))

    def test_open_state(self):
        rows = [{"id": "h", "stmt": "", "badge": "I", "src": "open"},
                {"id": "g", "stmt": "", "deps": "h", "badge": "I", "src": "open"},
                {"id": "a", "stmt": "", "badge": "C"},
                {"id": "t", "stmt": "", "deps": "g, a", "badge": "I"}]
        st = spn_doc.open_state(self._lad(rows))
        self.assertEqual((st["holes"], st["front"], st["cond"], st["bound"]), (["h", "g"], ["h"], ["t"], "C"))
        self.assertIsNone(spn_doc.open_state(self._lad(rows[2:3])))

    def test_paraconsistent(self):
        rows = [{"id": "g", "stmt": "", "badge": "C", "value": "b"},
                {"id": "u", "stmt": "", "deps": "g", "badge": "I"},
                {"id": "k", "stmt": "", "badge": "I", "key": True},
                {"id": "x", "stmt": "", "deps": "g", "badge": "I", "rules": ["EFQ"]}]
        doc = {**self._lad(rows), "logic": "LP"}
        with self.assertRaisesRegex(ValueError, "LP 에서 무효한 추론 폭발"):
            spn_doc.para_state(doc)
        doc["logic"] = "LFI"
        with self.assertRaisesRegex(ValueError, "consistent"):
            spn_doc.para_state(doc)
        rows[3]["consistent"] = ["A"]
        st = spn_doc.para_state(doc)
        self.assertEqual((st["gluts"], st["touch"], st["clean"], st["gentle"]), (["g"], ["u", "x"], ["k"], ["x"]))
        doc["logic"] = "K3"
        with self.assertRaisesRegex(ValueError, "값 'b'"):
            spn_doc.para_state(doc)
        self.assertIsNone(spn_doc.para_state(self._lad(rows[1:3])))

    def test_modal_lint(self):
        doc = {"header": {"h1": "x"}, "sections": [{"blocks": [{"box": ["$\\square_T p\\to\\Diamond_T p$"]}]}]}
        with self.assertRaisesRegex(ValueError, "미선언.*□_T"):
            spn_doc.modal_lint(doc)
        doc["modal"] = [{"sym": "\\square_T", "reading": "Prov_T"}]
        self.assertEqual(spn_doc.modal_lint(doc), {"T": {"□", "◇"}})     # ◇_T 는 □_T 의 쌍대
        doc["modal"].append({"sym": "\\square", "reading": "필연"})
        with self.assertRaisesRegex(ValueError, "쓰이지 않은"):
            spn_doc.modal_lint(doc)

    def test_provenance(self):
        doc = {"provenance": "kernel", "sections": [{"blocks": [{"ladder": {"rows": [
            {"id": "a", "stmt": "", "badge": "I"}, {"id": "b", "stmt": "", "badge": ["I", "Ext"]},
            {"id": "c", "stmt": "", "badge": "C", "src": "hand"}]}}]}]}
        self.assertEqual([spn_doc.row_src(doc, r) for r in doc["sections"][0]["blocks"][0]["ladder"]["rows"]],
                         ["kernel", "cite", "hand"])
        self.assertIn("<b>33%</b>", spn_doc.src_share(doc))

    def test_nested_rows_roundtrip(self):
        t = {"head": ["#", "판단"], "cols": ["n", ""], "rows": [
            ["[1]", "a"],
            {"key": True, "cells": ["[2]", "∎"], "sub": [
                {"summary": "분기 2.1", "rows": [["[2.1.1]", "b"], {"key": True, "cells": ["[2.1.2]", "∎"],
                                                    "sub": [{"summary": "분기 2.1.2.1", "open": True,
                                                             "rows": [["[x]", "c"]]}]}]},
                {"summary": "분기 2.2", "rows": [["[2.2.1]", "d"]]}]}]}
        doc = {"title": "t", "header": {"h1": "h", "legend": None},
               "sections": [{"blocks": [{"heading": {"lid": "L5", "name": "n"}}, {"table": t}]}]}
        html_ = spn_doc.render(doc)
        self.assertEqual(html_.count("<details"), 3)
        self.assertEqual(convert(html_)["sections"], doc["sections"])

    def test_compare_self_has_no_diff(self):
        import spn_compare
        doc = spn_doc.load(ROOT / "docs/src/sqrt2.yaml")
        cmp = spn_compare.compare(doc, doc, "A", "B")
        self.assertNotIn("diff", str(cmp["sections"]))
        self.assertIn("<svg", spn_compare.render(cmp))

    def test_badge_markup(self):
        self.assertEqual(spn_doc.inline("{{I}}{{Ext}}"),
                         '<span class="b i">I</span><span class="b e">Ext</span>')


if __name__ == "__main__":
    unittest.main()
