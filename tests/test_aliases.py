"""Exhibit-label synonyms: registration, chained expansion and live re-evaluation."""
from domain.seed import GALLERY, SAIL, STAR
from tests import GalleryCase


class AliasTests(GalleryCase):
    def register(self, **updates):
        values = {"work": STAR, "expected_revision": 1, "canonical": "星轨", "alias": "印叶子",
                  "authority_ref": "ALIAS-STAR", **updates}
        return self.call("label.alias_record", values, "operator")

    def query(self, access, text):
        return self.call("search.query", {"access_pass": access["access_pass"], "query": text})

    def test_curator_registers_colloquial_name_on_current_label(self):
        recorded = self.register()
        self.assertEqual(recorded["canonical"], "星轨")
        self.assertEqual(recorded["work_revision"], 1)
        issued = self.pass_()
        found = self.query(issued, "印叶子")
        self.assertEqual(found["status"], "found")
        self.assertEqual([row["work"] for row in found["matches"]], [STAR])
        self.assertEqual(len(found["aliases"]), 1)
        self.assertEqual(found["aliases"][0]["alias"], "印叶子")
        self.assertEqual(found["aliases"][0]["canonical"], "星轨")
        self.assertEqual(found["aliases"][0]["terms"], ["星", "星轨", "轨"])

    def test_plain_query_before_registration_misses_the_label(self):
        issued = self.pass_()
        missed = self.query(issued, "印叶子")
        self.assertEqual(missed["status"], "no_supported_match")
        self.assertEqual(missed["aliases"], [])

    def test_chain_requires_every_label_inside_the_pass(self):
        self.register()
        self.register(work=SAIL, canonical="纸帆", alias="星轨", authority_ref="ALIAS-SAIL")
        both = self.pass_(works=[STAR, SAIL], code="PASS-BOTH")
        found = self.query(both, "印叶子")
        self.assertEqual({row["work"] for row in found["matches"]}, {STAR, SAIL})
        self.assertEqual({row["alias"] for row in found["aliases"]}, {"印叶子", "星轨"})

        only_star = self.pass_(works=[STAR], code="PASS-ONLY-STAR")
        narrowed = self.query(only_star, "印叶子")
        self.assertEqual([row["work"] for row in narrowed["matches"]], [STAR])
        # The second hop lives on a label outside the pass, so the chain stops after the first pair.
        self.assertEqual({row["alias"] for row in narrowed["aliases"]}, {"印叶子"})

    def test_revoked_label_drops_its_pair_but_keeps_an_independent_chain(self):
        self.register()
        self.register(work=SAIL, canonical="纸帆", alias="折纸", authority_ref="ALIAS-FOLD")
        issued = self.pass_(works=[STAR, SAIL], code="PASS-PAIR")
        before = self.query(issued, "印叶子折纸")
        self.assertEqual({row["work"] for row in before["matches"]}, {STAR, SAIL})
        self.assertEqual(len(before["aliases"]), 2)

        self.grant()  # revoke STAR's current consent
        after = self.query(issued, "印叶子折纸")
        self.assertEqual([row["work"] for row in after["matches"]], [SAIL])
        self.assertEqual({row["alias"] for row in after["aliases"]}, {"折纸"})

    def test_registration_loses_when_a_revision_committed_first(self):
        self.call("gallery.revise", self.body(work=STAR, expected_revision=1, source_ref="SHEET-NEW"),
                  "operator")
        self.deny("label.alias_record",
                  {"work": STAR, "expected_revision": 1, "canonical": "星轨", "alias": "印叶子",
                   "authority_ref": "ALIAS-LATE"}, "edition_stale", "operator")

    def test_new_edition_needs_a_fresh_alias_after_a_new_approval(self):
        self.register()
        revised = {"work": STAR, "expected_revision": 1, "source_ref": "SHEET-NEW-STAR",
                   "invented_title": "纸风弧线", "display_summary": "一张灰纸上的星轨和透明线条。",
                   "technique": "剪入三段蓝纸，用细点胶固定层次。", "motif": "以多层星光和空白圆圈构成纸环。",
                   "structure_labels": ["灰纸", "星轨", "圆圈"]}
        self.call("gallery.revise", revised, "operator")
        self.grant(work_revision=2, level="citations", authority_ref="PROOF-V2")
        fresh = self.pass_(code="PASS-V2")
        reused = self.query(fresh, "印叶子")
        self.assertEqual(reused["status"], "no_supported_match")
        self.assertEqual(reused["aliases"], [])

        self.register(expected_revision=2, authority_ref="ALIAS-STAR-V2")
        reactivated = self.query(fresh, "印叶子")
        self.assertEqual([row["work"] for row in reactivated["matches"]], [STAR])
        self.assertEqual(reactivated["aliases"][0]["work_revision"], 2)

        kept = self.call("label.alias_history", {"work": STAR}, "operator")
        self.assertEqual([row["current"] for row in kept["aliases"]], [False, True])

    def test_canonical_must_be_present_and_visible_on_the_label(self):
        self.deny("label.alias_record",
                  {"work": STAR, "expected_revision": 1, "canonical": "苔纹", "alias": "印叶子",
                   "authority_ref": "ALIAS-MISSING"}, "label_term", "operator")
        self.deny("label.alias_record",
                  {"work": STAR, "expected_revision": 1, "canonical": "星轨", "alias": "星轨",
                   "authority_ref": "ALIAS-SAME"}, "input", "operator")

        self.register()
        self.deny("label.alias_record",
                  {"work": STAR, "expected_revision": 1, "canonical": "星轨", "alias": "印叶子",
                   "authority_ref": "ALIAS-AGAIN"}, "alias_duplicate", "operator")

    def test_caption_pass_cannot_route_through_a_hidden_section(self):
        self.grant(level="caption", work_revision=1, authority_ref="PROOF-CAPTION")
        self.register(section="motif", canonical="圆圈", alias="印叶子", authority_ref="ALIAS-CIRCLE")
        issued = self.pass_(code="PASS-CAPTION")
        found = self.query(issued, "印叶子")
        self.assertEqual(found["matches"], [])
        self.assertEqual(found["aliases"], [])

    def test_viewer_may_not_register_aliases(self):
        self.deny("label.alias_record",
                  {"work": STAR, "expected_revision": 1, "canonical": "星轨", "alias": "印叶子",
                   "authority_ref": "ALIAS-VIEW"}, "forbidden", "viewer")

    def test_personal_fields_are_rejected(self):
        self.deny("label.alias_record",
                  {"work": STAR, "expected_revision": 1, "canonical": "星轨", "alias": "印叶子",
                   "authority_ref": "ALIAS-PII", "phone": "12345678901"}, "private_fields", "operator")
