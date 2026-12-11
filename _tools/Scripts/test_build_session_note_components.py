from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock
from pathlib import Path


SCRIPT_PATH = Path(__file__).with_name("build_session_note_components.py")
SPEC = importlib.util.spec_from_file_location("build_session_note_components", SCRIPT_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Could not import {SCRIPT_PATH}")
components = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = components
SPEC.loader.exec_module(components)

SessionRecapParseError = components.SessionRecapParseError
parse_session_recap = components.parse_session_recap

TEST_DISPLAY_METADATA = {
    "typeDisplayDefaults": {
        "person": {"sessionNote": {"default": "<(*)pronunciation(*;)> <pronouns(,)> <ancestry:n> <subspecies:sn> <species:sn>"}},
        "place": {"sessionNote": {"default": "<(*)pronunciation(*;)> <typeof:sn> <home:2Fq>"}},
        "object": {"sessionNote": {"default": "<(*)pronunciation(*;)> <rarity:sn> <ancestry:n> <subtypeof:sn> <typeof:sn>"}},
        "group": {"sessionNote": {"default": "<(*)pronunciation(*;)> <ancestry:n> <subtypeof:sn> <typeof:sn>"}},
        "unknown": {"sessionNote": {"default": "<(*)pronunciation(*;)> <typeof:sn>"}},
    }
}


class SessionNoteComponentsTest(unittest.TestCase):
    def test_unique_alias_of_duplicate_filename_uses_full_path(self):
        with tempfile.TemporaryDirectory() as root:
            vault = Path(root)
            for folder in ["North", "South"]:
                (vault / folder).mkdir()
                (vault / folder / "Port.md").write_text(f"\ufeff--- \naliases: [{folder} Port]\n---\n")
            index = components.VaultNoteIndex(vault, vault / "_generated")
            self.assertIsNone(index.resolve("Port").note)
            expected = "[[North/Port|North Port]]"
            self.assertEqual(index.resolve("North Port").link("North Port"), expected)
            self.assertEqual(index.autolink_text("North Port", autolink_terms=set()), expected)

    def test_update_preserves_bom_and_refuses_malformed_headers(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "Note.md"
            options = dict(note_path=path, campaign_id="test", number="1", template_name="test")
            path.write_text("\ufeff--- \ncustom: true\n---\nBody\n")
            components.ensure_base_note(**options)
            text = path.read_text()
            self.assertTrue(text.startswith("\ufeff---\n"))
            self.assertTrue(components.split_frontmatter(text)[0]["custom"])
            for malformed in ("---\ncustom: true\nBody\n", "---\n- broken\n---\nBody\n"):
                path.write_text(malformed)
                with self.assertRaises(ValueError):
                    components.ensure_base_note(**options)
                self.assertEqual(path.read_text(), malformed)

    def test_builder_and_templater_share_slot_grammar(self):
        cases = [
            ("<!--  SLOT: cast -->\r\nName\r\n<!--/SLOT-->", {"cast": "Name"}),
            ("<!--SLOT:a.b-->value<!-- /SLOT -->", {"a.b": "value"}),
            ("<!-- SLOT: a -->\n<!-- /SLOT -->", {"a": ""}),
            ("<!-- SLOT: a -->\n<!-- SLOT: b -->\n<!-- /SLOT -->", None),
            ("<!-- SLOT: a -->\n<!-- /SLOT -->\n<!-- SLOT: a --><!--/SLOT-->", None),
            ("<!-- SLOT: a --><!-- SLOT: b --><!-- /SLOT --><!-- /SLOT -->", None),
            ("<!-- SLOT: bad name -->\n<!-- /SLOT -->", None),
            ("<!-- SLOT: a -->", None), ("<!-- /SLOT -->", None),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                if expected is None:
                    with self.assertRaises(components.ComponentSlotParseError):
                        components.parse_component_slots(source, Path("example"))
                else:
                    self.assertEqual(list(components.parse_component_slots(source, Path("example"))), list(expected))
        js = """const renderer = require(process.argv[1])._test;
        const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        console.log(JSON.stringify(cases.map(([source]) => {
            try {return renderer.extractSlots(source, 'example');} catch {return null;}
        })));"""
        actual = subprocess.check_output(["node", "-e", js, str(SCRIPT_PATH.parent / "templater/renderSessionNote.js")],
                                         input=json.dumps(cases), text=True)
        self.assertEqual(json.loads(actual), [expected for _, expected in cases])

    def test_render_session_note_extract_slots_handles_crlf(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for the renderSessionNote slot parser test.")
        render_script = Path(__file__).with_name("templater") / "renderSessionNote.js"
        javascript = (
            "const render = require(process.argv[1])._test; "
            "const slots = render.extractSlots('<!-- SLOT: example -->\\r\\nvalue\\r\\n<!-- /SLOT -->', 'test'); "
            "process.stdout.write(JSON.stringify(slots.example));"
        )

        result = subprocess.run(
            [node, "-e", javascript, str(render_script)],
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, '"value"')

    def test_render_session_note_defaults_missing_related_writings(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for the renderSessionNote slot parser test.")
        render_script = Path(__file__).with_name("templater") / "renderSessionNote.js"
        javascript = (
            "const render = require(process.argv[1])._test; "
            "const slots = {'session.title': 'Example'}; "
            "process.stdout.write(render.renderPlaceholders('{session.title}{session.related_writings}', slots));"
        )
        result = subprocess.run(
            [node, "-e", javascript, str(render_script)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "Example")

    def test_render_session_note_formats_linked_context_at_session_date(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for the renderSessionNote test.")
        render_script = Path(__file__).with_name("templater") / "renderSessionNote.js"
        javascript = textwrap.dedent(r"""
            const assert = require("node:assert/strict");
            const render = require(process.argv[1]);
            const campaignRoot = "Campaigns/Test Campaign";
            const sessionPath = `${campaignRoot}/Sessions/Session 12.md`;
            const componentPath = `${campaignRoot}/_generated/session-notes/test-session-12`;
            const guidePath = `${campaignRoot}/Guide.md`;
            const files = new Map([
                [sessionPath, ""],
                ["_tools/Templates/session-notes/test.md", "# Cast\n\n{cast}"],
                [`${componentPath}/01-session-info.md`, [
                    '<!-- SLOT: session.dr_end -->"1730-01-25"<!-- /SLOT -->',
                    '<!-- SLOT: cast -->',
                    '[[../Guide#Background|The Guide]] (<home>)',
                    '[[Missing]] (<home>)',
                    '[[../Guide]] (<pronunciation>)',
                    '<!-- /SLOT -->',
                ].join("\n")],
                [`${componentPath}/02-technical-updates.md`, ""],
                [`${componentPath}/03-narrative.md`, ""],
            ]);
            globalThis.app = {
                workspace: {getActiveFile: () => ({path: sessionPath})},
                metadataCache: {
                    getFileCache: () => ({frontmatter: {
                        campaign: "test", sessionNumber: 12, "session-template": "test", DR: "1730-01-24",
                    }}),
                    getFirstLinkpathDest(target, sourcePath) {
                        assert.equal(sourcePath, sessionPath);
                        return target === "../Guide" ? {path: guidePath} : null;
                    },
                },
                vault: {
                    getAbstractFileByPath: path => files.has(path) ? {path} : null,
                    adapter: {read: path => files.get(path), write: (path, text) => files.set(path, text)},
                },
            };
            globalThis.Taelgarverse = {
                apiVersion: 1,
                async getNoteQueries() {
                    return {
                        getCampaigns: () => [{code: "test", name: "Test Campaign", campaignRoot}],
                        formatNoteText(template, path, {date}) {
                            assert.equal(path, guidePath);
                            assert.equal(date, "1730-01-25");
                            return template === "<home>" ? "Tollen" : "";
                        },
                    };
                },
            };
            globalThis.Notice = class {};
            render().then(() => assert.equal(files.get(sessionPath), [
                "# Cast", "", "[[../Guide#Background|The Guide]] (Tollen)",
                "[[Missing]] (<home>)", "[[../Guide]]", "",
            ].join("\n"))).catch(error => { console.error(error); process.exitCode = 1; });
        """)

        result = subprocess.run(
            [node, "-e", javascript, str(render_script)],
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def make_workspace(self) -> Path:
        tmpdir = Path(tempfile.mkdtemp(prefix="session-note-components-test."))
        self.addCleanup(lambda: shutil.rmtree(tmpdir, ignore_errors=True))
        vault = tmpdir / "vault"
        (vault / ".obsidian").mkdir(parents=True)
        (vault / "_tools/Templates" / "session-notes").mkdir(parents=True)
        (vault / "People").mkdir(parents=True)
        (vault / "Places").mkdir(parents=True)
        (vault / "Items").mkdir(parents=True)
        (vault / "Organizations").mkdir(parents=True)
        (vault / "Campaigns" / "Test Campaign" / "Sessions").mkdir(parents=True)
        (vault / "_tools/Templates" / "session-notes" / "test-session.md").write_text(
            textwrap.dedent(
                """\
                # {session.title}

                *{session.tagline}*

                {session.summary}

                ## Timeline
                {timeline}

                ## Cast
                {cast}

                ## Narrative
                {narrative.short}
                """
            ),
            encoding="utf-8",
        )
        (vault / "session.yaml").write_text(
            textwrap.dedent(
                """\
                schemaVersion: "1.0"
                sourceType: transcript
                scope: session
                campaign: Test Campaign
                sessionNumber: 12
                realWorldDate: 2026-03-29
                sourceUrl: https://example.com/session-12
                sourceTitle: Into the Deep
                sourceAuthor: Kiya
                drStart: 1730-01-25
                drEnd: 1730-01-25
                participants: []
                sourceInputPath: /tmp/source.cleaned.md
                sourceConfigPath: /tmp/config.yaml
                participantsPath: /tmp/participants.yaml
                preparedSourcePath: /tmp/prepared.md
                sessionNote:
                  templatePath: _tools/Templates/session-notes/test-session.md
                  generatedRoot: Campaigns/Test Campaign/_generated/session-notes
                """
            ),
            encoding="utf-8",
        )
        (vault / "session-recap.md").write_text(self.reviewed_recap_text(), encoding="utf-8")
        (vault / "People" / "Kalima.md").write_text(
            textwrap.dedent(
                """\
                ---
                tags: [person]
                species: human
                gender: female
                pronunciation: kah-LEE-mah
                whereabouts: Frostbridge
                aliases: [Kalima of the Chasm]
                ---

                # Kalima
                """
            ),
            encoding="utf-8",
        )
        (vault / "Places" / "Zeyfa's Labyrinth.md").write_text(
            textwrap.dedent(
                """\
                ---
                tags: [place]
                typeOf: labyrinth
                whereabouts: Great Chasm
                ---

                # Zeyfa's Labyrinth
                """
            ),
            encoding="utf-8",
        )
        (vault / "Places" / "Great Chasm Encampment.md").write_text(
            textwrap.dedent(
                """\
                ---
                tags: [place]
                typeOf: encampment
                whereabouts: Great Chasm
                ---

                # Great Chasm Encampment
                """
            ),
            encoding="utf-8",
        )
        (vault / "Items" / "Romil's token.md").write_text(
            textwrap.dedent(
                """\
                ---
                tags: [object]
                typeOf: token
                owner: Kalima
                whereabouts: Frostbridge
                aliases: [Romil token]
                ---

                # Romil's token
                """
            ),
            encoding="utf-8",
        )
        (vault / "Organizations" / "Ashen Knives.md").write_text(
            textwrap.dedent(
                """\
                ---
                tags: [group]
                typeOf: raiders
                whereabouts: Great Chasm
                ---

                # Ashen Knives
                """
            ),
            encoding="utf-8",
        )
        return vault

    def reviewed_recap_text(self) -> str:
        return textwrap.dedent(
            """\
            # Session Recap

            ## Session Header

            - Title: Test Session 12: Into the Labyrinth
            - Desc Title: Into the Labyrinth
            - Tagline: in which the party descends
            - One-Sentence Summary: The party descends into Zeyfa's Labyrinth, fights Ashen Knives raiders, and escapes with Kalima and Romil's token.
            - Campaign: Test Campaign
            - Arc: Beneath the Great Chasm
            - Session Number: 12
            - DR Date: 1730-01-25
            - Real Date: 2026-03-29
            - DM: Maris
            - PCs: Ekko, Justas, Eolo
            - Table Notes: The party advances to level 4.

            ## Timeline

            ### Jan 25th, 1730 (afternoon)

            - Timeline Segment: timeline-001
            - Timeline Key: (DR:: 1730-01-25), afternoon
            - Resolution: part-of-day
            - Beat IDs: beat-001, beat-002
            - Locations: Zeyfa's Labyrinth
            - NPCs: Kalima
            - Organizations: Ashen Knives
            - Items: Romil's token
            - Combat Beats: beat-002

            #### Short
            The party enters Zeyfa's Labyrinth with Kalima and survives an ambush by Ashen Knives raiders.

            #### Long
            The party descends into Zeyfa's Labyrinth with Kalima as their guide, recovers Romil's token from the raiders, and breaks the Ashen Knives ambush before retreating back toward the surface.

            ### Jan 25th, 1730 (evening)

            - Timeline Segment: timeline-002
            - Timeline Key: (DR:: 1730-01-25), evening
            - Resolution: part-of-day
            - Beat IDs: beat-003
            - Locations: Great Chasm Encampment
            - NPCs: Kalima
            - Organizations: none
            - Items: Romil's token
            - Combat Beats: none

            #### Short
            At dusk the party returns to Great Chasm Encampment with Kalima and the recovered token.

            #### Long
            By evening the party is back at Great Chasm Encampment, where Kalima keeps close hold of Romil's token while the group shares the day's account and prepares for what comes next.

            ## Recap

            ### recap-001 | Into the Labyrinth

            - Kind: beat
            - Beat IDs: beat-001
            - Date: 1730-01-25
            - Time: afternoon
            - Source Range: u0001 -> u0100
            - Locations: Zeyfa's Labyrinth
            - NPCs: Kalima
            - Organizations: none
            - Items: none
            - Enemies: none

            #### Short
            The party descends into Zeyfa's Labyrinth with Kalima guiding them past the first frozen forks.

            #### Intermediate
            Kalima leads the party into Zeyfa's Labyrinth, where the first passages narrow under the ice and force the group to trust her memory of the maze.

            #### Long
            Kalima leads the party down the ice bridge and into Zeyfa's Labyrinth, where the frozen passages twist through old stone and leave the group dependent on her frightened but steady guidance.

            ### recap-002 | The Ashen Knives Ambush

            - Kind: combat
            - Beat IDs: beat-002
            - Date: 1730-01-25
            - Time: afternoon
            - Source Range: u0101 -> u0200
            - Locations: Zeyfa's Labyrinth
            - NPCs: Kalima
            - Organizations: Ashen Knives
            - Items: Romil's token
            - Enemies: Ashen Knives raiders

            #### Short
            Ashen Knives raiders spring an ambush in the maze, but the party drives them off and recovers Romil's token.

            #### Intermediate
            The Ashen Knives try to cut the party down in the frozen corridors, yet the ambush breaks apart when the raiders lose Romil's token and Kalima helps the party hold the line.

            #### Long
            Ashen Knives raiders crash into the party from a side passage and nearly split the group in the narrow corridor, but Kalima steadies the retreat long enough for the party to turn the fight, reclaim Romil's token, and force the survivors to flee deeper into the maze.

            ### recap-003 | Return to Camp

            - Kind: beat
            - Beat IDs: beat-003
            - Date: 1730-01-25
            - Time: evening
            - Source Range: u0201 -> u0280
            - Locations: Great Chasm Encampment
            - NPCs: Kalima
            - Organizations: none
            - Items: Romil's token
            - Enemies: none

            #### Short
            The party returns to Great Chasm Encampment with Kalima and the recovered token before night closes in.

            #### Intermediate
            By dusk the party is back in Great Chasm Encampment, where Kalima takes custody of Romil's token and the group recounts the Ashen Knives ambush to the camp.

            #### Long
            The party reaches Great Chasm Encampment by evening, hands Romil's token over to Kalima for safekeeping, and ends the day comparing the ambush to the older stories that first drew them into Zeyfa's Labyrinth.

            ## Cast

            ### NPCs

            - Kalima (companion, met): frightened guide
              - Zeyfa's Labyrinth, 1730-01-25
              - Great Chasm Encampment, 1730-01-25

            ## Locations

            - Zeyfa's Labyrinth
              - Summary: frozen maze beneath the Great Chasm
              - Sublocations: ice bridge, first forked passages
              - Date Visited: 1730-01-25
            - Great Chasm Encampment
              - Summary: surface camp above the labyrinth
              - Sublocations: watchfires, outer tents
              - Date Visited: 1730-01-25

            ## Organizations And Items

            ### Organizations

            - Ashen Knives (enemy): raiders contesting the labyrinth approaches
              - Zeyfa's Labyrinth, 1730-01-25

            ### Items

            - Romil's token (encountered): silver token recovered from the raiders
              - Zeyfa's Labyrinth, 1730-01-25
              - Great Chasm Encampment, 1730-01-25

            ## Combat

            ### recap-002 | The Ashen Knives Ambush

            - Beat IDs: beat-002
            - Enemies: Ashen Knives raiders
            - Context / Outcome: The party survives an Ashen Knives ambush in the labyrinth, routs the raiders, and recovers Romil's token.

            ## Source Files

            - Context JSON: /tmp/unused-context.json
            - Beats JSON: /tmp/unused-beats.json
            - Beat Facts JSON: /tmp/unused-beat-facts.json
            - Cleaned Source: /tmp/source.cleaned.md
            """
        )

    def run_builder(
        self,
        vault: Path,
        *,
        overwrite: bool = False,
        update: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        try:
            session_payload = components.read_yaml_mapping(vault / "session.yaml")
            recap = components.parse_session_recap((vault / "session-recap.md").read_text(encoding="utf-8"))
            generated_root = vault / "Campaigns" / "Test Campaign" / "_generated" / "session-notes"
            component_dir = generated_root / components.session_output_name(
                "test-campaign", session_payload["sessionNumber"],
            )
            component_dir.mkdir(parents=True, exist_ok=True)
            components.ensure_component_files_writable(
                [
                    component_dir / "01-session-info.md",
                    component_dir / "02-technical-updates.md",
                    component_dir / "03-narrative.md",
                ],
                overwrite=overwrite,
                update=update,
            )
            note_index = components.VaultNoteIndex(vault, generated_root)
            status_messages: list[str] = []
            slots = components.build_slots(
                recap=recap,
                note_index=note_index,
                session_payload=session_payload,
                campaign_slug="test-campaign",
                display_metadata=TEST_DISPLAY_METADATA,
                session_dir=vault,
                audio_output_root=vault / "assets" / "session-audio" / "test-campaign-session-12",
                status_messages=status_messages,
            )
            components.write_component_file(
                component_dir / "01-session-info.md",
                title="Session Info",
                session_manifest=str(vault / "session.yaml"),
                slots=slots["info"],
                overwrite=overwrite,
                update=update,
            )
            components.write_component_file(
                component_dir / "02-technical-updates.md",
                title="Technical Updates",
                session_manifest=str(vault / "session.yaml"),
                slots=slots["technical"],
                overwrite=overwrite,
                update=update,
            )
            components.write_component_file(
                component_dir / "03-narrative.md",
                title="Narrative",
                session_manifest=str(vault / "session.yaml"),
                slots=slots["narrative"],
                overwrite=overwrite,
                update=update,
            )
            return subprocess.CompletedProcess(
                args=[str(SCRIPT_PATH)],
                returncode=0,
                stdout="\n".join(status_messages),
                stderr="",
            )
        except Exception as exc:
            return subprocess.CompletedProcess(args=[str(SCRIPT_PATH)], returncode=1, stdout="", stderr=repr(exc))

    def remove_slot(self, text: str, slot_name: str) -> str:
        return re.sub(
            rf"<!-- SLOT: {re.escape(slot_name)} -->\n.*?<!-- /SLOT -->\n\n?",
            "",
            text,
            count=1,
            flags=re.DOTALL,
        )

    def replace_slot_body(self, text: str, slot_name: str, body: str) -> str:
        return re.sub(
            rf"<!-- SLOT: {re.escape(slot_name)} -->\n.*?<!-- /SLOT -->",
            f"<!-- SLOT: {slot_name} -->\n{body.rstrip()}\n<!-- /SLOT -->",
            text,
            count=1,
            flags=re.DOTALL,
        )

    def slot_body(self, text: str, slot_name: str) -> str:
        match = re.search(
            rf"<!-- SLOT: {re.escape(slot_name)} -->\n(?P<body>.*?)\n<!-- /SLOT -->",
            text,
            flags=re.DOTALL,
        )
        if match is None:
            self.fail(f"Missing slot: {slot_name}")
        return match.group("body")

    def test_parser_extracts_reviewed_recap_sections(self) -> None:
        recap = parse_session_recap(self.reviewed_recap_text())

        self.assertEqual(recap["header"]["Title"], "Test Session 12: Into the Labyrinth")
        self.assertEqual(recap["header"]["Desc Title"], "Into the Labyrinth")
        self.assertEqual(recap["header"]["Arc"], "Beneath the Great Chasm")
        self.assertEqual(recap["header"]["Table Notes"], "The party advances to level 4.")
        self.assertEqual(len(recap["timeline"]), 2)
        self.assertEqual(recap["timeline"][1]["locations"], ["Great Chasm Encampment"])
        self.assertEqual(recap["recap"][1]["kind"], "combat")
        self.assertEqual(recap["cast"][0]["name"], "Kalima")
        self.assertEqual(recap["cast"][0]["relation"], "companion, met")
        self.assertEqual(recap["locations"][0]["summary"], "frozen maze beneath the Great Chasm")
        self.assertEqual(recap["locations"][0]["sublocations"], "ice bridge, first forked passages")
        self.assertEqual(recap["locations"][0]["dateVisited"], "1730-01-25")
        self.assertEqual(recap["items"][0]["history"][-1]["location"], "Great Chasm Encampment")
        self.assertEqual(recap["combat"][0]["title"], "The Ashen Knives Ambush")

    def test_parser_accepts_recap_frontmatter(self) -> None:
        recap = parse_session_recap("---\ntags: [status/recap-review]\n---\n\n" + self.reviewed_recap_text())

        self.assertEqual(recap["header"]["Title"], "Test Session 12: Into the Labyrinth")
        self.assertEqual(len(recap["timeline"]), 2)

    def test_related_writings_are_optional_and_rendered(self) -> None:
        original = self.reviewed_recap_text()
        self.assertEqual(parse_session_recap(original)["relatedWritings"], [])
        reviewed = original.replace(
            "## Source Files",
            "## Related Writings\n\n- [[Asineau Fallout]]\n- [[Hunting Lorin]]\n\n## Source Files",
        )
        recap = parse_session_recap(reviewed)
        self.assertEqual(recap["relatedWritings"], ["- [[Asineau Fallout]]", "- [[Hunting Lorin]]"])
        vault = self.make_workspace()
        slots = components.build_slots(
            recap=recap,
            note_index=components.VaultNoteIndex(vault, vault / "_generated"),
            session_payload={},
            campaign_slug="test",
            display_metadata=TEST_DISPLAY_METADATA,
        )
        self.assertEqual(
            slots["info"]["session.related_writings"],
            "## Related Writings\n\n- [[Asineau Fallout]]\n- [[Hunting Lorin]]",
        )
        
    def test_builder_accepts_omitted_timeline_and_tagline(self) -> None:
        for omit_timeline, omit_tagline in ((True, False), (False, True), (True, True)):
            with self.subTest(omit_timeline=omit_timeline, omit_tagline=omit_tagline):
                vault = self.make_workspace()
                text = self.reviewed_recap_text()
                if omit_timeline:
                    text = re.sub(r"(?ms)^## Timeline\n.*?(?=^## Recap\n)", "", text)
                if omit_tagline:
                    text = re.sub(r"(?m)^- Tagline:.*\n", "", text)
                recap_path = vault / "session-recap.md"
                recap_path.write_text(text, encoding="utf-8")

                result = self.run_builder(vault)

                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                component_dir = vault / "Campaigns" / "Test Campaign" / "_generated" / "session-notes" / "test-campaign-session-12"
                info = (component_dir / "01-session-info.md").read_text(encoding="utf-8")
                technical = (component_dir / "02-technical-updates.md").read_text(encoding="utf-8")
                narrative = (component_dir / "03-narrative.md").read_text(encoding="utf-8")
                self.assertEqual(recap_path.read_text(encoding="utf-8"), text)
                if omit_timeline:
                    self.assertIn("<!-- SLOT: timeline -->\n<!-- /SLOT -->", info)
                    self.assertEqual(self.slot_body(technical, "updates.timeline"), "- none")
                    self.assertEqual(self.slot_body(technical, "updates.whereabouts.party"), "- none")
                else:
                    self.assertIn("1730-01-25", self.slot_body(info, "timeline"))
                if omit_tagline:
                    self.assertIn("<!-- SLOT: session.tagline -->\n<!-- /SLOT -->", info)
                else:
                    self.assertEqual(self.slot_body(info, "session.tagline"), "in which the party descends")
                self.assertIn("raiders crash into the party from a side passage", self.slot_body(narrative, "narrative.long"))

    def test_parser_still_validates_present_timeline_and_required_header_fields(self) -> None:
        for field in ("Timeline Segment", "Title"):
            with self.subTest(field=field):
                text = re.sub(rf"(?m)^- {field}:.*\n", "", self.reviewed_recap_text(), count=1)
                with self.assertRaises(SessionRecapParseError) as ctx:
                    parse_session_recap(text)
                self.assertTrue(any(field in error for error in ctx.exception.errors))

    def test_parser_allows_locations_without_sublocations(self) -> None:
        text = re.sub(r"(?m)^  - Sublocations:.*\n", "", self.reviewed_recap_text())

        recap = parse_session_recap(text)

        self.assertIsNone(recap["locations"][0]["sublocations"])
        self.assertIsNone(recap["locations"][1]["sublocations"])

    def test_parser_allows_human_removed_zoom_sections(self) -> None:
        text = re.sub(
            r"\n#### Long\n.*?(?=\n### Jan 25th, 1730 \(evening\))",
            "",
            self.reviewed_recap_text(),
            count=1,
            flags=re.DOTALL,
        )
        text = re.sub(
            r"\n#### Intermediate\n.*?(?=\n#### Long)",
            "",
            text,
            count=1,
            flags=re.DOTALL,
        )

        recap = parse_session_recap(text)

        self.assertEqual(recap["timeline"][0]["long"], "")
        self.assertEqual(recap["recap"][0]["intermediate"], "")

    def test_parser_extracts_optional_recap_media(self) -> None:
        text = (
            self.reviewed_recap_text()
            .replace(
                "- Enemies: none\n\n"
                "#### Short\n"
                "The party descends",
                "- Enemies: none\n"
                "- Image: zeyfa-labyrinth.jpg\n"
                "- Image Placement: start\n"
                "- Image Render: right|400\n"
                "- Image Caption: The first frozen fork.\n\n"
                "#### Short\n"
                "The party descends",
                1,
            )
            + textwrap.dedent(
                """\

                ## Pull Quotes

                - ID: quote-test-001
                  - Quote: "The maze remembers."
                  - Speaker: Kalima
                  - Source Lines: u0010-u0012

                - ID: quote-test-002
                  - Quote: "It opens only once."
                  - Speaker: Sera
                  - Source Lines: u0013-u0014

                ## Audio Highlights

                - ID: audio-test-001
                  - Title: Kalima explains the maze
                  - Speaker: Kalima
                  - Source Lines: u0010-u0040
                  - Output: kalima-explains-the-maze.m4a
                """
            )
        )

        recap = parse_session_recap(text)

        self.assertEqual(recap["recap"][0]["images"][0]["path"], "zeyfa-labyrinth.jpg")
        self.assertEqual(recap["recap"][0]["images"][0]["render"], "right|400")
        self.assertEqual(recap["recap"][0]["images"][0]["caption"], "The first frozen fork.")
        self.assertEqual(recap["pullQuotes"][0]["ID"], "quote-test-001")
        self.assertEqual(recap["audioHighlights"][0]["Output"], "kalima-explains-the-maze.m4a")

    def test_parser_and_renderer_support_semantic_images_and_galleries(self) -> None:
        text = (
            self.reviewed_recap_text()
            .replace(
                "- Enemies: none\n\n"
                "#### Short\n"
                "The party descends",
                "- Enemies: none\n"
                "- Image: first-view.jpg\n"
                "- Image Role: figure\n"
                "- Image Size: small\n"
                "- Image Placement:\n"
                "- Image Render:\n"
                "- Image Caption: The first frozen fork.\n"
                "- Image Alt: Frosted stone passages\n"
                "- Image 2: second-view.jpg\n"
                "- Image 2 Role: figure\n"
                "- Image 2 Size: large\n"
                "- Image 2 Placement:\n"
                "- Image 2 Render: 480\n"
                "- Image 2 Caption: The bridge below.\n"
                "- Image 2 Alt:\n\n"
                "#### Short\n"
                "The party descends",
                1,
            )
            .replace(
                "- Enemies: Ashen Knives raiders\n\n"
                "#### Short\n"
                "Ashen Knives",
                "- Enemies: Ashen Knives raiders\n"
                "- Image: ambush.jpg\n"
                "- Image Role: hero\n"
                "- Image Size:\n"
                "- Image Placement:\n"
                "- Image Render:\n"
                "- Image Caption: The ambush closes in.\n"
                "- Image Alt:\n\n"
                "#### Short\n"
                "Ashen Knives",
                1,
            )
        )

        recap = parse_session_recap(text)
        first_images = recap["recap"][0]["images"]
        self.assertEqual(len(first_images), 2)
        self.assertEqual(first_images[0]["role"], "figure")
        self.assertEqual(first_images[0]["size"], "small")
        self.assertEqual(first_images[0]["placement"], "end")
        self.assertEqual(first_images[0]["alt"], "Frosted stone passages")
        self.assertEqual(recap["recap"][1]["images"][0]["role"], "hero")
        self.assertEqual(recap["recap"][1]["images"][0]["placement"], "end")

        long_narrative = components.render_narrative_zoom(recap["recap"], "long")
        self.assertIn(
            "> [!gallery]\n"
            "> - ![[first-view.jpg]]\n"
            ">   *The first frozen fork.*\n"
            "> - ![[second-view.jpg|480]]\n"
            ">   *The bridge below.*",
            long_narrative,
        )
        self.assertIn(
            "> [!image|hero]\n"
            "> ![[ambush.jpg]]\n"
            "> *The ambush closes in.*",
            long_narrative,
        )
        self.assertIn(
            "> [!image|left exact]\n"
            "> ![[portrait.jpg|280]]\n"
            "> *A supporting portrait.*",
            components.render_recap_image(
                {
                    "path": "portrait.jpg",
                    "placement": "start",
                    "render": "left|280",
                    "caption": "A supporting portrait.",
                    "role": "aside",
                    "size": "small",
                }
            ),
        )

    def test_parser_accepts_legacy_image_placement_aliases(self) -> None:
        text = self.reviewed_recap_text().replace(
            "- Enemies: none\n\n"
            "#### Short\n"
            "The party descends",
            "- Enemies: none\n"
            "- Image: old-scene.jpg\n"
            "- Image Placement: beginning\n\n"
            "#### Short\n"
            "The party descends",
            1,
        )

        recap = parse_session_recap(text)

        self.assertEqual(recap["recap"][0]["images"][0]["placement"], "start")

    def test_parser_normalizes_wikilinked_world_entries(self) -> None:
        linked = (
            self.reviewed_recap_text()
            .replace("Locations: Zeyfa's Labyrinth", "Locations: [[Zeyfa's Labyrinth]]")
            .replace("- Kalima (companion, met):", "- [[Kalima]] (companion, met):")
            .replace("- Zeyfa's Labyrinth\n", "- [[Zeyfa's Labyrinth]]\n")
            .replace("- Romil's token (encountered):", "- [[Romil's token]] (encountered):")
            .replace("  - Zeyfa's Labyrinth, 1730-01-25", "  - [[Zeyfa's Labyrinth]], 1730-01-25")
        )

        recap = parse_session_recap(linked)

        self.assertEqual(recap["timeline"][0]["locations"], ["Zeyfa's Labyrinth"])
        self.assertEqual(recap["cast"][0]["name"], "Kalima")
        self.assertEqual(recap["locations"][0]["name"], "Zeyfa's Labyrinth")
        self.assertEqual(recap["items"][0]["name"], "Romil's token")
        self.assertEqual(recap["items"][0]["history"][0]["location"], "Zeyfa's Labyrinth")

    def test_builder_preserves_explicit_location_link_aliases(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text().replace(
                "- Zeyfa's Labyrinth\n",
                "- [[Zeyfa's Labyrinth|the labyrinth]]\n",
            ),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("[[Zeyfa's Labyrinth|the labyrinth]]", info_text)

    def test_builder_preserves_explicit_location_link_aliases_in_legacy_entries(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text().replace(
                "- Zeyfa's Labyrinth\n"
                "  - Summary: frozen maze beneath the Great Chasm\n"
                "  - Sublocations: ice bridge, first forked passages\n"
                "  - Date Visited: 1730-01-25\n",
                "- [[Zeyfa's Labyrinth|the labyrinth]]: frozen maze beneath the Great Chasm\n",
            ),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("[[Zeyfa's Labyrinth|the labyrinth]]", info_text)


    def test_parser_rejects_malformed_world_section(self) -> None:
        broken = self.reviewed_recap_text().replace("### NPCs", "### Allies")

        with self.assertRaises(SessionRecapParseError) as ctx:
            parse_session_recap(broken)

        self.assertTrue(any("Cast section is missing subsection ### NPCs." in error for error in ctx.exception.errors))

    def test_builder_writes_component_notes_with_required_frontmatter_and_slots(self) -> None:
        vault = self.make_workspace()
        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        component_dir = vault / "Campaigns" / "Test Campaign" / "_generated" / "session-notes" / "test-campaign-session-12"
        info_path = component_dir / "01-session-info.md"
        tech_path = component_dir / "02-technical-updates.md"
        narrative_path = component_dir / "03-narrative.md"
        self.assertTrue(info_path.exists())
        self.assertTrue(tech_path.exists())
        self.assertTrue(narrative_path.exists())

        for generated_path in (info_path, tech_path, narrative_path):
            self.assertNotIn(b"\r\n", generated_path.read_bytes())
        note_path = vault / "Campaigns" / "Test Campaign" / "Sessions" / "Line Endings.md"
        components.ensure_base_note(
            campaign_id="test",
            note_path=note_path,
            number="12",
            template_name="test-session.md",
        )
        self.assertNotIn(b"\r\n", note_path.read_bytes())

        info_text = info_path.read_text(encoding="utf-8")
        self.assertNotIn("status/check/ai", info_text)
        self.assertIn('excludePublish: ["all"]', info_text)
        self.assertIn("<!-- SLOT: session.summary -->", info_text)
        self.assertIn("<!-- SLOT: session.pull_quotes -->", info_text)
        self.assertIn("<!-- SLOT: session.audio_highlights -->", info_text)
        self.assertIn("<!-- SLOT: session.highlights -->\n<!-- /SLOT -->", info_text)
        self.assertIn("<!-- SLOT: session.desc_title -->", info_text)
        self.assertIn('<!-- SLOT: session.arc -->\n"Beneath the Great Chasm"', info_text)
        self.assertIn(
            "<!-- SLOT: session.table_notes -->\n"
            "> [!info] Table Notes\n"
            "> The party advances to level 4.",
            info_text,
        )
        self.assertIn("<!-- SLOT: session.dr_end -->\n1730-01-25", info_text)
        self.assertIn("<!-- SLOT: session.dr_range_inline -->\n(DR:: 1730-01-25)", info_text)
        self.assertIn("<!-- SLOT: session.source_url -->\nhttps://example.com/session-12", info_text)
        self.assertIn(
            "<!-- SLOT: session.source_header -->\n"
            "> *Kiya's Recap: [Into the Deep](https://example.com/session-12)*",
            info_text,
        )
        self.assertIn("<!-- SLOT: session.pcs_plain_inline -->\nEkko, Justas, Eolo", info_text)
        self.assertIn("<!-- SLOT: session.companions_plain_inline -->\nKalima", info_text)
        self.assertIn("<!-- SLOT: session.companions_inline -->\n[[Kalima]]", info_text)
        self.assertIn(
            "<!-- SLOT: session.featuring_inline -->\nFeaturing: Ekko, Justas, and Eolo, with [[Kalima]]",
            info_text,
        )
        self.assertIn("Into the Labyrinth", info_text)
        self.assertIn("<!-- SLOT: timeline -->", info_text)
        self.assertIn("<!-- SLOT: groups -->", info_text)
        self.assertIn("<!-- SLOT: groups.section -->", info_text)
        self.assertIn("<!-- SLOT: objects -->", info_text)
        self.assertIn("<!-- SLOT: objects.section -->", info_text)
        self.assertIn(
            "- [[Ashen Knives]] (<(*)pronunciation(*;)> <ancestry:n> <subtypeof:sn> <typeof:sn>): raiders contesting the labyrinth approaches.",
            info_text,
        )
        self.assertNotIn("  - [[Zeyfa's Labyrinth]], 1730-01-25", self.slot_body(info_text, "groups"))
        self.assertEqual(
            self.slot_body(info_text, "groups.section"),
            "### Organizations\n\n" + self.slot_body(info_text, "groups"),
        )
        frontmatter = info_text.split("---", 2)[1]
        self.assertNotIn("[[", frontmatter)
        self.assertIn(
            "- [[Zeyfa's Labyrinth]] (<(*)pronunciation(*;)> <typeof:sn> <home:2Fq>): frozen maze beneath the Great Chasm. Session context includes: ice bridge and first forked passages.",
            info_text,
        )
        self.assertEqual(self.slot_body(info_text, "objects"), self.slot_body(info_text, "items.treasure"))
        self.assertEqual(
            self.slot_body(info_text, "objects.section"),
            "## Treasure and Things\n\n" + self.slot_body(info_text, "objects"),
        )
        self.assertNotIn("  - [[Zeyfa's Labyrinth]], 1730-01-25", self.slot_body(info_text, "objects"))
        self.assertEqual(
            self.slot_body(info_text, "combat.summary"),
            "**The [[Ashen Knives]] Ambush.** The party survives an [[Ashen Knives]] ambush in the labyrinth, routs the raiders, and recovers [[Romil's token]].",
        )
        self.assertEqual(
            self.slot_body(info_text, "combat.section"),
            "## Combat\n\n" + self.slot_body(info_text, "combat.summary"),
        )

        tech_text = tech_path.read_text(encoding="utf-8")
        tech_frontmatter = tech_text.split("---", 2)[1]
        self.assertNotIn("[[", tech_frontmatter)
        self.assertIn("<!-- SLOT: updates.whereabouts.party -->", tech_text)
        self.assertIn("<!-- SLOT: updates.whereabouts.locations -->", tech_text)
        self.assertIn("<!-- SLOT: updates.review -->", tech_text)

        narrative_text = narrative_path.read_text(encoding="utf-8")
        narrative_frontmatter = narrative_text.split("---", 2)[1]
        self.assertNotIn("[[", narrative_frontmatter)
        self.assertIn("<!-- SLOT: narrative.short -->", narrative_text)
        self.assertIn("<!-- SLOT: narrative.long -->", narrative_text)
        self.assertIn("The party descends into [[Zeyfa's Labyrinth]] with [[Kalima]]", narrative_text)

        self.assertEqual(self.slot_body(info_text, "session.pov"), "1730")
        self.assertNotIn("session.session_key", info_text)

    def test_builder_leaves_optional_source_slots_blank_when_source_url_is_absent(self) -> None:
        vault = self.make_workspace()
        session_path = vault / "session.yaml"
        session_path.write_text(
            session_path.read_text(encoding="utf-8").replace(
                "sourceUrl: https://example.com/session-12\n",
                "",
            ),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("<!-- SLOT: session.source_url -->\n<!-- /SLOT -->", info_text)
        self.assertIn("<!-- SLOT: session.source_header -->\n<!-- /SLOT -->", info_text)

    def test_builder_leaves_companion_slots_blank_when_no_npc_is_tagged_companion(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text().replace("(companion, met)", "(met)"),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "<!-- SLOT: session.companions_plain_inline -->\n<!-- /SLOT -->",
            info_text,
        )
        self.assertIn(
            "<!-- SLOT: session.companions_inline -->\n<!-- /SLOT -->",
            info_text,
        )
        self.assertEqual(
            self.slot_body(info_text, "session.featuring_inline"),
            "Featuring: Ekko, Justas, and Eolo",
        )

    def test_builder_leaves_human_owned_session_fields_blank_when_none(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text()
            .replace("- Arc: Beneath the Great Chasm", "- Arc: none")
            .replace("- Table Notes: The party advances to level 4.", "- Table Notes: none"),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("<!-- SLOT: session.arc -->\n<!-- /SLOT -->", info_text)
        self.assertIn("<!-- SLOT: session.table_notes -->\n<!-- /SLOT -->", info_text)

    def test_builder_renders_images_and_pull_quotes_but_no_audio_without_source(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text()
            .replace(
                "- Enemies: none\n\n"
                "#### Short\n"
                "The party descends",
                "- Enemies: none\n"
                "- Image: zeyfa-labyrinth.jpg\n"
                "- Image Placement: start\n"
                "- Image Render: right|400\n"
                "- Image Caption: The first frozen fork.\n\n"
                "#### Short\n"
                "The party descends",
                1,
            )
            .replace(
                "- Enemies: Ashen Knives raiders\n\n"
                "#### Short\n"
                "Ashen Knives",
                "- Enemies: Ashen Knives raiders\n"
                "- Image: ambush.jpg\n"
                "- Image Placement: end\n"
                "- Image Render: left|320\n\n"
                "#### Short\n"
                "Ashen Knives",
                1,
            )
            + textwrap.dedent(
                """\

                ## Pull Quotes

                - ID: quote-test-001
                  - Quote: "The maze remembers."
                  - Speaker: Kalima
                  - Source Lines: u0010-u0012

                - ID: quote-test-002
                  - Quote: "It opens only once."
                  - Speaker: Sera
                  - Source Lines: u0013-u0014

                ## Audio Highlights

                - ID: audio-test-001
                  - Title: Kalima explains the maze
                  - Speaker: Kalima
                  - Source Lines: u0010-u0040
                  - Output: kalima-explains-the-maze.m4a
                """
            ),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        component_dir = vault / "Campaigns" / "Test Campaign" / "_generated" / "session-notes" / "test-campaign-session-12"
        info_text = (component_dir / "01-session-info.md").read_text(encoding="utf-8")
        narrative_text = (component_dir / "03-narrative.md").read_text(encoding="utf-8")
        tech_text = (component_dir / "02-technical-updates.md").read_text(encoding="utf-8")

        self.assertIn(
            "<!-- SLOT: session.pull_quotes -->\n"
            "> [!quote] Kalima\n"
            "> *The maze remembers.*\n\n"
            "> [!quote] Sera\n"
            "> *It opens only once.*",
            info_text,
        )
        self.assertIn(
            "<!-- SLOT: session.highlights -->\n"
            "## Highlights\n\n"
            "> [!quote] [[Kalima]]\n"
            "> *The maze remembers.*\n\n"
            "> [!quote] Sera\n"
            "> *It opens only once.*",
            info_text,
        )
        self.assertIn("<!-- SLOT: session.audio_highlights -->\n<!-- /SLOT -->", info_text)
        self.assertNotIn("## Audio Highlights", info_text)
        self.assertNotIn("Audio highlights:", tech_text)
        short_slot = self.slot_body(narrative_text, "narrative.short")
        intermediate_slot = self.slot_body(narrative_text, "narrative.intermediate")
        long_slot = self.slot_body(narrative_text, "narrative.long")
        self.assertNotIn("zeyfa-labyrinth.jpg", short_slot)
        self.assertNotIn("ambush.jpg", short_slot)
        self.assertNotIn("zeyfa-labyrinth.jpg", intermediate_slot)
        self.assertNotIn("ambush.jpg", intermediate_slot)
        self.assertIn("> [!image|right]\n> ![[zeyfa-labyrinth.jpg|400]]\n> *The first frozen fork.*", long_slot)
        self.assertIn("force the survivors to flee deeper into the maze.\n\n![[ambush.jpg|left|320]]", long_slot)

    def test_builder_cuts_audio_and_renders_session_prefixed_clip_name(self) -> None:
        vault = self.make_workspace()
        audio_path = vault / "source.m4a"
        audio_path.write_bytes(b"fake audio")
        source_path = vault / "source.cleaned.md"
        source_path.write_text(
            textwrap.dedent(
                """\
                [u0010 | 00:01:00.000-00:01:03.000 | Kalima] The maze remembers.
                [u0040 | 00:01:20.000-00:01:25.000 | Kalima] It opens only once.
                """
            ),
            encoding="utf-8",
        )
        session_path = vault / "session.yaml"
        session_path.write_text(
            session_path.read_text(encoding="utf-8") + f"sourceAudioPath: {audio_path}\n",
            encoding="utf-8",
        )
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text().replace(
                "- Cleaned Source: /tmp/source.cleaned.md",
                f"- Cleaned Source: {source_path}",
            )
            + textwrap.dedent(
                """\

                ## Audio Highlights

                - ID: audio-test-001
                  - Title: Kalima explains the maze
                  - Speaker: Kalima
                  - Source Lines: u0010-u0040
                  - Output: kalima-explains-the-maze.m4a
                """
            ),
            encoding="utf-8",
        )

        with (
            mock.patch.object(components.audio_tools, "resolve_clip_backend", return_value=components.audio_tools.MediaBackend('ffmpeg','ffmpeg')),
            mock.patch.object(components.audio_tools.subprocess, "run") as run_mock,
        ):
            def write_clip(command, **kwargs):
                Path(command[-1]).write_bytes(b'clip')
                return subprocess.CompletedProcess(args=command, returncode=0, stdout='', stderr='')
            run_mock.side_effect = write_clip
            result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        component_dir = vault / "Campaigns" / "Test Campaign" / "_generated" / "session-notes" / "test-campaign-session-12"
        info_text = (component_dir / "01-session-info.md").read_text(encoding="utf-8")
        self.assertNotIn("## Audio Highlights", info_text)
        self.assertIn(
            "**Kalima explains the maze:** \n"
            "![[assets/session-audio/test-campaign-session-12/"
            "test-campaign-session-12-kalima-explains-the-maze.m4a]]",
            info_text,
        )
        self.assertIn(
            "Generated 1 audio clip(s) in",
            result.stdout,
        )
        self.assertIn("test-campaign-session-12-kalima-explains-the-maze.m4a", result.stdout)

        audio_output = (
            vault
            / "assets"
            / "session-audio"
            / "test-campaign-session-12"
            / "test-campaign-session-12-kalima-explains-the-maze.m4a"
        )
        self.assertEqual(run_mock.call_count, 1)
        command = run_mock.call_args.args[0]
        self.assertEqual(Path(command[0]).name, "ffmpeg")
        self.assertIn("-ss", command)
        self.assertEqual(command[command.index("-ss") + 1], "60.000")
        self.assertIn("-t", command)
        self.assertEqual(command[command.index("-t") + 1], "25.000")
        self.assertIn("-c:a", command)
        self.assertEqual(command[command.index("-c:a") + 1], "aac")
        self.assertIn("-b:a", command)
        self.assertEqual(command[command.index("-b:a") + 1], "64k")
        self.assertIn("-ac", command)
        self.assertEqual(command[command.index("-ac") + 1], "1")
        self.assertEqual(Path(command[-1]), audio_output.resolve())

    def test_base_note_uses_session_template_frontmatter_key(self) -> None:
        vault = self.make_workspace()
        note_path = vault / "Campaigns" / "Test Campaign" / "Sessions" / "Session 12.md"

        components.ensure_base_note(
            campaign_id="test",
            note_path=note_path,
            number="012.10",
            template_name="test-session.md",
        )

        note_text = note_path.read_text(encoding="utf-8")
        self.assertIn("session-template: test-session.md", note_text)
        self.assertNotRegex(note_text, r"(?m)^template:")
        self.assertNotIn("sessionKey", note_text)
        frontmatter, _ = components.split_frontmatter(note_text)
        self.assertEqual(frontmatter["sessionNumber"], "12.10")
        self.assertEqual(components.session_output_name("test", "012.10"), "test-session-12.10")

    def test_base_note_migrates_legacy_template_frontmatter_key(self) -> None:
        vault = self.make_workspace()
        note_path = vault / "Campaigns" / "Test Campaign" / "Sessions" / "Session 12.md"
        note_path.write_text("---\ntemplate: legacy-session.md\n---\nExisting body\n", encoding="utf-8")

        components.ensure_base_note(
            campaign_id="test",
            note_path=note_path,
            number="12",
            template_name="test-session.md",
        )

        note_text = note_path.read_text(encoding="utf-8")
        self.assertIn("session-template: legacy-session.md", note_text)
        self.assertNotRegex(note_text, r"(?m)^template:")
        self.assertIn("Existing body", note_text)

    def test_builder_leaves_blank_dr_end_out_of_inline_range(self) -> None:
        vault = self.make_workspace()
        session_path = vault / "session.yaml"
        session_path.write_text(
            session_path.read_text(encoding="utf-8").replace("drEnd: 1730-01-25\n", ""),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("<!-- SLOT: session.dr_end -->\n<!-- /SLOT -->", info_text)
        self.assertIn("<!-- SLOT: session.dr_range_inline -->\n(DR:: 1730-01-25)", info_text)

    def test_builder_renders_distinct_dr_end_in_inline_range(self) -> None:
        vault = self.make_workspace()
        session_path = vault / "session.yaml"
        session_path.write_text(
            session_path.read_text(encoding="utf-8").replace("drEnd: 1730-01-25", "drEnd: 1730-01-27"),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("<!-- SLOT: session.dr_end -->\n1730-01-27", info_text)
        self.assertIn(
            "<!-- SLOT: session.dr_range_inline -->\n(DR:: 1730-01-25) to (DR_end:: 1730-01-27)",
            info_text,
        )

    def test_builder_uses_reviewed_recap_as_canonical_source(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text().replace(
                "frightened guide",
                "battle-worn guide",
            ),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("battle-worn guide", info_text)
        self.assertNotIn("frightened guide", info_text)

    def test_builder_writes_blank_groups_slot_when_organizations_are_empty(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text().replace(
                "- Ashen Knives (enemy): raiders contesting the labyrinth approaches\n"
                "  - Zeyfa's Labyrinth, 1730-01-25\n\n"
                "### Items",
                "\n### Items",
            ),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("<!-- SLOT: groups -->\n<!-- /SLOT -->", info_text)
        self.assertIn("<!-- SLOT: groups.section -->\n<!-- /SLOT -->", info_text)

    def test_builder_omits_entire_combat_section_when_combat_is_empty(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_text = self.reviewed_recap_text()
        combat_start = recap_text.index("## Combat")
        source_start = recap_text.index("## Source Files", combat_start)
        recap_path.write_text(
            recap_text[:combat_start] + "## Combat\n\n" + recap_text[source_start:],
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("<!-- SLOT: combat.summary -->\n<!-- /SLOT -->", info_text)
        self.assertIn("<!-- SLOT: combat.section -->\n<!-- /SLOT -->", info_text)

    def test_builder_omits_entire_objects_section_when_items_are_empty(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text().replace(
                "- Romil's token (encountered): silver token recovered from the raiders\n"
                "  - Zeyfa's Labyrinth, 1730-01-25\n"
                "  - Great Chasm Encampment, 1730-01-25\n\n"
                "## Combat",
                "## Combat",
            ),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("<!-- SLOT: objects -->\n<!-- /SLOT -->", info_text)
        self.assertIn("<!-- SLOT: objects.section -->\n<!-- /SLOT -->", info_text)

    def test_builder_enriches_from_notes_and_surfaces_location_conflicts(self) -> None:
        vault = self.make_workspace()
        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        component_dir = vault / "Campaigns" / "Test Campaign" / "_generated" / "session-notes" / "test-campaign-session-12"
        info_text = (component_dir / "01-session-info.md").read_text(encoding="utf-8")
        tech_text = (component_dir / "02-technical-updates.md").read_text(encoding="utf-8")

        self.assertIn(
            "[[Kalima]] (<(*)pronunciation(*;)> <pronouns(,)> <ancestry:n> <subspecies:sn> <species:sn>): frightened guide.",
            info_text,
        )
        self.assertIn(
            "[[Romil's token]] (<(*)pronunciation(*;)> <rarity:sn> <ancestry:n> <subtypeof:sn> <typeof:sn>): silver token recovered from the raiders.",
            info_text,
        )
        self.assertIn(
            "note currently says whereabouts 'Frostbridge', but the reviewed recap ends them at 'Great Chasm Encampment'.",
            tech_text,
        )
        self.assertIn(
            "note currently says whereabouts 'Frostbridge', but the reviewed recap last places it at 'Great Chasm Encampment'.",
            tech_text,
        )

    def test_builder_resolves_frontmatter_aliases_without_obsidian_metadata(self) -> None:
        vault = self.make_workspace()
        recap_path = vault / "session-recap.md"
        recap_path.write_text(
            self.reviewed_recap_text().replace("Kalima", "Kalima of the Chasm"),
            encoding="utf-8",
        )

        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        ).read_text(encoding="utf-8")
        self.assertIn("[[Kalima|Kalima of the Chasm]]", info_text)
        self.assertNotIn("metadata.json", result.stdout + result.stderr)

    def test_builder_refuses_to_overwrite_existing_components_by_default(self) -> None:
        vault = self.make_workspace()
        first_result = self.run_builder(vault)
        self.assertEqual(first_result.returncode, 0, first_result.stdout + first_result.stderr)
        info_path = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        )
        info_path.write_text("manual edits\n", encoding="utf-8")

        second_result = self.run_builder(vault)

        self.assertEqual(second_result.returncode, 1)
        self.assertIn("pass --overwrite to replace", second_result.stderr)
        self.assertEqual("manual edits\n", info_path.read_text(encoding="utf-8"))

    def test_builder_overwrites_existing_components_with_flag(self) -> None:
        vault = self.make_workspace()
        first_result = self.run_builder(vault)
        self.assertEqual(first_result.returncode, 0, first_result.stdout + first_result.stderr)
        info_path = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        )
        info_path.write_text("manual edits\n", encoding="utf-8")

        second_result = self.run_builder(vault, overwrite=True)

        self.assertEqual(second_result.returncode, 0, second_result.stdout + second_result.stderr)
        self.assertIn("# Session Info", info_path.read_text(encoding="utf-8"))
        self.assertNotEqual("manual edits\n", info_path.read_text(encoding="utf-8"))

    def test_builder_update_adds_missing_slots_without_overwriting_existing_slots(self) -> None:
        vault = self.make_workspace()
        first_result = self.run_builder(vault)
        self.assertEqual(first_result.returncode, 0, first_result.stdout + first_result.stderr)
        info_path = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        )
        old_text = self.remove_slot(info_path.read_text(encoding="utf-8"), "groups")
        old_text = self.replace_slot_body(old_text, "session.summary", "Manual summary preserved.")
        info_path.write_text(old_text, encoding="utf-8")

        second_result = self.run_builder(vault, update=True)

        self.assertEqual(second_result.returncode, 0, second_result.stdout + second_result.stderr)
        updated_text = info_path.read_text(encoding="utf-8")
        self.assertIn("<!-- SLOT: session.summary -->\nManual summary preserved.\n<!-- /SLOT -->", updated_text)
        self.assertIn("<!-- SLOT: groups -->", updated_text)
        self.assertIn("[[Ashen Knives]]", updated_text)
        self.assertLess(updated_text.index("<!-- SLOT: groups -->"), updated_text.index("<!-- SLOT: combat.summary -->"))

    def test_builder_update_creates_missing_component_files(self) -> None:
        vault = self.make_workspace()
        first_result = self.run_builder(vault)
        self.assertEqual(first_result.returncode, 0, first_result.stdout + first_result.stderr)
        narrative_path = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "03-narrative.md"
        )
        narrative_path.unlink()

        second_result = self.run_builder(vault, update=True)

        self.assertEqual(second_result.returncode, 0, second_result.stdout + second_result.stderr)
        self.assertTrue(narrative_path.exists())
        self.assertIn("<!-- SLOT: narrative.long -->", narrative_path.read_text(encoding="utf-8"))

    def test_builder_update_rejects_duplicate_existing_slot_markers(self) -> None:
        vault = self.make_workspace()
        first_result = self.run_builder(vault)
        self.assertEqual(first_result.returncode, 0, first_result.stdout + first_result.stderr)
        info_path = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        )
        original_text = info_path.read_text(encoding="utf-8")
        duplicate_text = original_text + "\n<!-- SLOT: session.summary -->\nduplicate\n<!-- /SLOT -->\n"
        info_path.write_text(duplicate_text, encoding="utf-8")

        second_result = self.run_builder(vault, update=True)

        self.assertEqual(second_result.returncode, 1)
        self.assertIn("duplicate slot 'session.summary'", second_result.stderr)
        self.assertEqual(duplicate_text, info_path.read_text(encoding="utf-8"))

    def test_builder_update_rejects_malformed_existing_slot_markers(self) -> None:
        vault = self.make_workspace()
        first_result = self.run_builder(vault)
        self.assertEqual(first_result.returncode, 0, first_result.stdout + first_result.stderr)
        info_path = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "01-session-info.md"
        )
        malformed_text = info_path.read_text(encoding="utf-8").replace("<!-- /SLOT -->", "<!-- /SLOT BROKEN -->", 1)
        info_path.write_text(malformed_text, encoding="utf-8")

        second_result = self.run_builder(vault, update=True)

        self.assertEqual(second_result.returncode, 1)
        self.assertIn("malformed slot end marker", second_result.stderr)
        self.assertEqual(malformed_text, info_path.read_text(encoding="utf-8"))

    def test_autolink_does_not_link_possessive_owner_without_full_phrase_note(self) -> None:
        vault = self.make_workspace()
        (vault / "People" / "Ryu.md").write_text(
            textwrap.dedent(
                """\
                ---
                tags: [person]
                ---

                # Ryu
                """
            ),
            encoding="utf-8",
        )
        note_index = components.VaultNoteIndex(
            vault,
            vault / "Campaigns" / "Test Campaign" / "_generated" / "session-notes",
        )

        linked = note_index.autolink_text(
            "Ryu visits Ryu's tower while Ryu\u2019s shark waits nearby.",
            autolink_terms={"Ryu"},
        )

        self.assertIn("[[Ryu]] visits Ryu's tower", linked)
        self.assertIn("Ryu\u2019s shark", linked)
        self.assertNotIn("[[Ryu]]'s", linked)
        self.assertNotIn("[[Ryu]]\u2019s", linked)

    def test_autolink_prefers_existing_possessive_phrase_note(self) -> None:
        vault = self.make_workspace()
        (vault / "People" / "Ryu.md").write_text(
            textwrap.dedent(
                """\
                ---
                tags: [person]
                ---

                # Ryu
                """
            ),
            encoding="utf-8",
        )
        (vault / "Places" / "Ryu's Tower.md").write_text(
            textwrap.dedent(
                """\
                ---
                tags: [place]
                typeOf: tower
                ---

                # Ryu's Tower
                """
            ),
            encoding="utf-8",
        )
        note_index = components.VaultNoteIndex(
            vault,
            vault / "Campaigns" / "Test Campaign" / "_generated" / "session-notes",
        )

        linked = note_index.autolink_text(
            "Ryu's tower overlooks the bay. Ryu visits often. Ryu\u2019s tower is old.",
            autolink_terms={"Ryu"},
        )

        self.assertIn("[[Ryu's Tower|Ryu's tower]] overlooks the bay", linked)
        self.assertIn("[[Ryu]] visits often", linked)
        self.assertIn("[[Ryu's Tower|Ryu\u2019s tower]] is old", linked)
        self.assertNotIn("[[Ryu]]'s", linked)
        self.assertNotIn("[[Ryu]]\u2019s", linked)

    def test_builder_emits_review_only_update_candidates(self) -> None:
        vault = self.make_workspace()
        result = self.run_builder(vault)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        tech_text = (
            vault
            / "Campaigns"
            / "Test Campaign"
            / "_generated"
            / "session-notes"
            / "test-campaign-session-12"
            / "02-technical-updates.md"
        ).read_text(encoding="utf-8")

        self.assertIn("Candidate party whereabouts: (DR:: 1730-01-25), evening: party ends at [[Great Chasm Encampment]].", tech_text)
        self.assertIn("[[Kalima]]: candidate whereabouts update from (DR:: 1730-01-25), evening -> [[Great Chasm Encampment]].", tech_text)
        self.assertIn("Whereabouts line: `- {type: away, start: 1730-01-25, location: Great Chasm Encampment}`", tech_text)
        self.assertNotIn("location: [[Great Chasm Encampment]]", tech_text)
        self.assertIn("[[Romil's token]]: candidate item-location update from (DR:: 1730-01-25), evening -> [[Great Chasm Encampment]].", tech_text)


if __name__ == "__main__":
    unittest.main()
