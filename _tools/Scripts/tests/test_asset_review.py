import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import find_misplaced_images as finder
import move_assets as mover


class AssetReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.vault = self.home / "vault"
        (self.vault / "assets").mkdir(parents=True)

    def put(self, relative, text="fixture bytes"):
        path = self.vault / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def scan(self, **kwargs):
        return finder.scan(self.vault, **kwargs)

    def proposed(self, plan):
        return {m["source"]: m["destination"] for m in plan["moves"]}

    def test_recursive_classification_regular_precedence_and_recovery_from_buckets(self):
        self.put("assets/maps/scene.png")
        self.put("assets/dm/shared.png")
        self.put("assets/campaign/draft.png")
        self.put("assets/worldbuilding/private.png")
        self.put("assets/_unlinked/rediscovered.png")
        self.put("Campaigns/Test/Test.md", "![[scene.png]]\n![[rediscovered.png]]")
        self.put("Campaigns/Test/Items/Object.md", "![[shared.png]]")
        self.put("_DM_/Private.md", "![[shared.png]]\n![[private.png]]")
        self.put("Worldbuilding/Chats/Chat.md", "![[draft.png]]")
        self.assertEqual(self.proposed(self.scan()), {
            "assets/maps/scene.png": "assets/campaign/scene.png",
            "assets/dm/shared.png": "assets/shared.png",
            "assets/campaign/draft.png": "assets/worldbuilding/draft.png",
            "assets/worldbuilding/private.png": "assets/dm/private.png",
            "assets/_unlinked/rediscovered.png": "assets/campaign/rediscovered.png",
        })

    def test_audio_and_unlinked_nested_images_and_excluded_folders(self):
        self.put("assets/nested/orphan.png")
        self.put("assets/audio/orphan.mp3")
        self.put("assets/_incoming/incoming.png")
        self.put("assets/pc-references/pc.png")
        self.put("assets/campaign/already.png")
        self.put("assets/pc-references/source.md", "![[already.png]]")
        plan = self.scan()
        self.assertEqual(set(self.proposed(plan)), {"assets/nested/orphan.png", "assets/audio/orphan.mp3"})
        self.assertEqual(plan["summary"]["excluded"], 2)
        self.assertEqual(len(self.scan(media="images")["moves"]), 1)
        self.assertEqual(len(self.scan(media="audio")["moves"]), 1)

    def test_session_tags_recap_fields_and_generated_components_are_campaign(self):
        for name in ("tagged.png", "recap.png", "generated.png", "short.png"):
            self.put("assets/old/" + name)
        self.put("Campaigns/Test/Session.md", '---\ntags:\n  - "session-note"\n---\n![[tagged.png]]')
        self.put("_sessions/test/cleaned/recap.md", "- Image: recap.png\n- Image 2: ![[short.png|400]]")
        self.put("Campaigns/Test/_generated/session-notes/1.md", "![[generated.png]]")
        self.assertEqual({m["category"] for m in self.scan()["moves"]}, {"campaign"})
        self.assertEqual(len(self.scan()["moves"]), 4)

    def test_bom_crlf_header_and_stale_explicit_paths(self):
        self.put("assets/stale.png")
        self.put("assets/current.png")
        self.put("Campaigns/S.md", "\ufeff--- \r\ntags: [session-note]\r\n---\r\n![[current.png]] ![[Old/stale.png]]")
        self.assertEqual(self.proposed(self.scan()), {"assets/current.png": "assets/campaign/current.png"})

    def test_registered_landing_page_can_differ_from_its_folder_name(self):
        self.put("_tools/Config/campaign-registry.json", '{"sea": "Campaigns/_Index/Sea.md"}')
        self.put("Campaigns/_Index/Sea.md",
                 "---\nname: Sea\ncampaignDirectory: Campaigns/Sea\n"
                 "campaignPage: Campaigns/Sea/Introduction.md\n---\n")
        self.put("Campaigns/Sea/Introduction.md", "![[ship.png]] and ![[port.png]]")
        self.put("Campaigns/Sea/Sea.md", "![[village.png]]")
        self.put("assets/campaign/ship.png")
        self.put("assets/port.png")
        self.put("assets/village.png")

        self.assertEqual(self.proposed(self.scan()), {"assets/port.png": "assets/campaign/port.png"})

    def test_registry_does_not_guess_missing_pages_and_preserves_unregistered_hubs(self):
        self.put("_tools/Config/campaign-registry.json",
                 '{"sea": "Campaigns/_Index/Sea.md", "ice": "Campaigns/_Index/Ice.md"}')
        self.put("Campaigns/_Index/Sea.md",
                 "---\nname: Sea\ncampaignDirectory: Campaigns/Sea\n"
                 "campaignPage: Campaigns/Sea/Old Page.md\n---\n")
        self.put("Campaigns/_Index/Ice.md", "---\nname: Ice\ncampaignDirectory: Campaigns/Ice\n---\n")
        for name in ("Campaigns/Sea/Sea.md", "Campaigns/Ice/Ice.md", "Campaigns/Sea/Renamed.md"):
            self.put(name)
        hubs = {"Campaigns/Campaigns.md", "Campaigns/Current Games.md", "Campaigns/Campaign Archive.md",
                "Campaigns/Sky/Sky.md", "Campaigns/One Shots/One Shots.md", "Campaigns/One Shots/Fire/Fire.md"}
        for name in hubs:
            self.put(name)

        landings = finder.landing_pages(self.vault)
        self.assertTrue(hubs <= landings)
        self.assertTrue({"Campaigns/Sea/Sea.md", "Campaigns/Sea/Renamed.md", "Campaigns/Ice/Ice.md"}.isdisjoint(landings))

    def test_mixed_special_uses_leave_private_folder_for_regular_root(self):
        self.put("assets/dm/mixed.png")
        self.put("_sessions/recap.md", "- Image: mixed.png")
        self.put("Worldbuilding/Idea.md", "![[mixed.png]]")
        self.assertEqual(self.proposed(self.scan()), {"assets/dm/mixed.png": "assets/mixed.png"})

    def test_correct_subfolders_and_regular_specialty_folders_stay(self):
        self.put("assets/campaign/test/scene.png")
        self.put("assets/maps/atlas.png")
        self.put("_sessions/recap.md", "- Image: scene.png")
        self.put("Places/Atlas.md", "![[atlas.png]]")
        self.assertEqual(self.scan()["moves"], [])

    def test_paths_code_mentions_drawings_and_collisions_are_held(self):
        for name in ("path.png", "code.png", "mention.png", "drawing.png", "duplicate.png", "relative.png", "definition.png"):
            self.put("assets/" + name)
        self.put("assets/other/duplicate.png")
        self.put("_sessions/recap.md", "![[assets/path.png]]\n- Image: code.png\n- Image: mention.png\n![[drawing.png]]\n![[duplicate.png]]\n![image](relative.png)\n[image]: definition.png")
        self.put("_tools/Scripts/example.py", 'image = "code.png"\n')
        self.put("_dm_notes/Review.md", "Consider mention.png later")
        self.put("assets/drawing-details.md", "---\nexcalidraw-plugin: parsed\n---\n")
        plan = self.scan()
        self.assertFalse(plan["moves"])
        held = {m["source"]: m["blockers"] for m in plan["held"]}
        self.assertIn("path-dependent-or-ambiguous-reference", held["assets/path.png"])
        self.assertIn("unparsed-filename-mention", held["assets/code.png"])
        self.assertIn("editable-drawing-relationship", held["assets/drawing.png"])
        self.assertIn("duplicate-filename", held["assets/duplicate.png"])
        self.assertIn("path-dependent-or-ambiguous-reference", held["assets/definition.png"])

    def test_encoded_wikilink_is_a_blocker_and_literal_unicode_still_resolves(self):
        self.put("assets/old/Café Scene.png")
        self.put("assets/old/short.png")
        self.put("assets/old/Café.png")
        self.put("_sessions/recap.md", "![[Cafe\u0301%20Scene.png|400]]\n![[short]]\n![[Cafe\u0301.png]]")
        plan = self.scan()
        self.assertEqual(set(self.proposed(plan)), {"assets/old/Café.png"})
        self.assertEqual({r["source"] for r in plan["held"]}, {"assets/old/Café Scene.png", "assets/old/short.png"})
        for row in plan["held"]:
            self.assertIn("path-dependent-or-ambiguous-reference", row["blockers"])

    def test_wiki_and_markdown_references_to_percent_names_are_distinct(self):
        self.put("assets/White Hart.png")
        self.put("assets/White%20Hart.png")
        self.put("_sessions/recap.md", "![[White%20Hart.png]]\n![Hart](White%20Hart.png)")
        plan = self.scan()
        self.assertEqual(list(self.proposed(plan)), ["assets/White%20Hart.png"])
        self.assertEqual([r["source"] for r in plan["held"]], ["assets/White Hart.png"])

    def test_external_urls_do_not_count_as_local_links(self):
        self.put("assets/remote.png")
        self.put("Places/Note.md", "![remote](https://example.test/remote.png)")
        self.assertEqual(self.scan()["moves"][0]["category"], "unlinked")

    def test_note_links_do_not_link_same_stem_images(self):
        self.put("assets/_unlinked/Person.png")
        self.put("People/Person.md", "A person.")
        self.put("Places/Town.md", "[[Person]] and ![[Person]]")
        self.assertFalse(self.scan()["moves"])
        self.assertEqual(self.scan()["summary"]["unlinked"], 1)

    def test_support_reference_reopens_unlinked_review(self):
        self.put("assets/_unlinked/reference.png")
        self.put("_vault/Guide.md", "![[reference.png]]")
        plan = self.scan()
        self.assertFalse(plan["moves"])
        self.assertIn("support-only-use-needs-review", plan["held"][0]["blockers"])

    def test_external_consumers_and_live_plugin_settings_block_moves(self):
        self.put("assets/a.png")
        self.put("assets/b.png")
        self.put("assets/c.png")
        self.put("_sessions/recap.md", "- Image: a.png\n- Image 2: b.png\n- Image 3: c.png")
        external = self.home / "website.json"
        external.write_text('{"map": "a.png"}')
        self.put(".obsidian/plugins/maps/data.json", '{"image": "b.png"}')
        self.put("_tools/Scripts/settings.json", '{"image": "c.png"}')
        plan = self.scan(consumer_roots=[external])
        self.assertFalse(plan["moves"])
        self.assertTrue(all("code-or-config-reference" in m["blockers"] for m in plan["held"]))

    def test_report_cannot_contaminate_vault(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            finder.outside_scan(self.vault / "review.json", self.vault, [])

    def test_review_groups_pairs_with_held_and_stationary_members(self):
        for name in ("map.png", "map.svg", "second/Map.PNG", "second/map.SVG"):
            self.put("assets/" + name)
        self.put("Places/Atlas.md", "![[assets/map.svg]]\n![[assets/second/Map.PNG]]")
        plan = self.scan()
        self.assertEqual(plan["companionGroups"], [
            ["assets/map.png", "assets/map.svg"], ["assets/second/Map.PNG", "assets/second/map.SVG"]])
        lines = list(finder.review_lines(plan))
        self.assertIn("unchecked", lines[0])
        self.assertIn("held", next(line for line in lines if "assets/map.png ->" in line))
        self.assertIn("assets/map.svg (stays in place)", "\n".join(lines))
        self.assertEqual(sum("assets/second/Map.PNG (stays in place)" in line for line in lines), 1)

    def test_cli_checks_core_sources_and_publication_and_rechecks_selected_moves(self):
        core = self.home / "core"
        src = core / "src"
        src.mkdir(parents=True)
        (src / "folder-exclusions.mjs").write_text("""
export const NO_PUBLISH_MARKER = '.nopublish';
export const isPublicationEntry = (entry, relative) =>
  !entry.isSymbolicLink() && !entry.name.startsWith('.') && !relative.startsWith('assets/dm') &&
  !(entry.isDirectory() && entry.name.startsWith('_'));
""")
        (src / "content-store.mjs").write_text("export const ASSET_TYPES = new Set(['.png']);")
        (src / "gallery.jsx").write_text('const item = {"image": "guard.png"};')
        for name in ("dm/trade.png", "dm/trade.svg", "_unlinked/guard.png", "hide.png", "stay.png"):
            self.put("assets/" + name)
        self.put("Places/Trade.md", "![[trade.png]]")
        self.put("_sessions/recap.md", "- Image: stay.png")
        plan_file = self.home / "plan.json"
        result = subprocess.run([sys.executable, "-B", finder.__file__, "--vault", str(self.vault),
                                 "--output", str(plan_file)], capture_output=True, text=True, check=True,
                                env={**os.environ, "TAELGARVERSE_CORE": str(core)})
        plan = json.loads(plan_file.read_text())
        rows = {r["source"]: r for r in plan["moves"] + plan["held"]}
        self.assertEqual(rows["assets/dm/trade.png"]["publication"], {"before": False, "after": True})
        self.assertEqual(rows["assets/hide.png"]["publication"], {"before": True, "after": False})
        self.assertEqual(rows["assets/dm/trade.svg"]["publication"], {"before": False, "after": False})
        self.assertEqual(rows["assets/stay.png"]["publication"], {"before": True, "after": True})
        guard = rows["assets/_unlinked/guard.png"]
        self.assertIn("code-or-config-reference", guard["blockers"])
        self.assertEqual(guard["references"][0]["source"], str(src / "gallery.jsx"))
        self.assertIn("BECOMES ELIGIBLE", result.stdout)
        self.assertIn("BECOMES EXCLUDED", result.stdout)
        self.assertIn("PNG/SVG companions", result.stdout)
        mover.validate_plan(plan, sources=["assets/stay.png"], core_root=core)
        self.put("assets/campaign/.nopublish", "")
        with self.assertRaisesRegex(ValueError, "Publication eligibility changed"):
            mover.validate_plan(plan, sources=["assets/stay.png"], core_root=core)

    def test_ignored_assets_cannot_be_exposed_by_move(self):
        subprocess.run(["git", "init", "-q", str(self.vault)], check=True)
        self.put(".gitignore", "assets/generated/\n")
        self.put("assets/generated/orphan.png")
        plan = self.scan()
        self.assertFalse(plan["moves"])
        self.assertEqual(plan["held"][0]["blockers"], ["would-expose-git-ignored-asset"])

    def test_same_inputs_produce_identical_json(self):
        self.put("assets/scene.png")
        self.put("_sessions/recap.md", "- Image: scene.png")
        self.assertEqual(finder.encoded(self.scan()), finder.encoded(self.scan()))

    def test_selected_subset_moves_verifies_and_preserves_other_files(self):
        scene = self.put("assets/scene.png")
        self.put("assets/audio/orphan.mp3")
        recap = self.put("_sessions/recap.md", "- Image: scene.png")
        plan = self.scan()
        sources = ["assets/scene.png"]
        mover.validate_plan(plan, sources=sources)
        self.assertTrue(scene.exists())
        for path in (scene, recap):
            os.utime(path, (1000, 1000))
        with patch.object(finder, "walk_files", side_effect=AssertionError("Approval walked the vault")):
            result = mover.apply_plan(plan, self.home / "receipt.json", sources=sources)
        self.assertEqual(result["status"], "verified")
        self.assertEqual((self.vault / "assets/campaign/scene.png").read_text(), "fixture bytes")
        self.assertFalse((self.vault / "assets/scene.png").exists())
        self.assertTrue((self.vault / "assets/audio/orphan.mp3").exists())
        self.assertEqual((self.vault / "_sessions/recap.md").read_text(), "- Image: scene.png")

    def test_held_source_cannot_be_selected(self):
        self.put("assets/a.png")
        self.put("_sessions/recap.md", "![[assets/a.png]]")
        plan = self.scan()
        receipt = self.home / "receipt.json"
        with self.assertRaisesRegex(ValueError, "unavailable for moves"):
            mover.apply_plan(plan, receipt, sources=["assets/a.png"])
        self.assertFalse(receipt.exists())

    def test_missing_and_changed_sources_edited_proposals_and_collisions_are_rejected(self):
        for change, reason in {
            "missing": "source no longer exists",
            "bytes": "Source changed",
            "destination": "proposal was edited",
            "collision": "destination already exists",
        }.items():
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temp:
                vault = Path(temp) / "vault"
                (vault / "assets").mkdir(parents=True)
                source = vault / "assets/scene.png"
                source.write_text("before")
                plan = finder.scan(vault)
                if change == "missing":
                    source.unlink()
                elif change == "bytes":
                    source.write_text("changed")
                elif change == "destination":
                    plan["moves"][0]["destination"] = "../elsewhere.png"
                else:
                    (vault / "assets/_unlinked").mkdir()
                    (vault / "assets/_unlinked/scene.png").write_text("keep")
                with self.assertRaisesRegex(ValueError, reason):
                    mover.apply_plan(plan, Path(temp) / "receipt.json")
                self.assertEqual(source.exists(), change != "missing")

    def test_late_failure_rolls_back_completed_moves(self):
        self.put("assets/a.png", "a")
        self.put("assets/b.png", "b")
        plan = self.scan()
        original_transfer = mover.transfer
        def failing_transfer(source, destination, digest):
            if source == self.vault / "assets/b.png":
                raise OSError("simulated disk failure")
            original_transfer(source, destination, digest)
        with patch.object(mover, "transfer", side_effect=failing_transfer):
            with self.assertRaisesRegex(OSError, "simulated"):
                mover.apply_plan(plan, self.home / "receipt.json")
        self.assertEqual((self.vault / "assets/a.png").read_text(), "a")
        self.assertEqual((self.vault / "assets/b.png").read_text(), "b")
        self.assertEqual(json.loads((self.home / "receipt.json").read_text())["status"], "rolled-back")

    def test_symlink_and_edited_plan_entries_rejected(self):
        self.put("assets/a.png")
        plan = self.scan()
        plan["moves"].append(copy.deepcopy(plan["moves"][0]))
        with self.assertRaisesRegex(ValueError, "proposal was edited"):
            mover.validate_plan(plan)
        (self.vault / "assets/a.png").unlink()
        external = self.home / "outside.png"; external.write_text("outside")
        (self.vault / "assets/a.png").symlink_to(external)
        self.assertIn("symlink", self.scan()["held"][0]["blockers"])

    def test_transfer_never_overwrites_an_existing_destination(self):
        source = self.put("assets/a.png", "original")
        destination = self.put("assets/_unlinked/a.png", "existing")
        with self.assertRaises(FileExistsError):
            mover.transfer(source, destination, finder.digest_file(source))
        self.assertEqual(source.read_text(), "original")
        self.assertEqual(destination.read_text(), "existing")


if __name__ == "__main__":
    unittest.main()
