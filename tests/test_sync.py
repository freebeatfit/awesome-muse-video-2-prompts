import contextlib
import io
import json
import re
import unittest
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from scripts import build_readme, sync

PROMPT = "Create a 10-second wide shot of a singer walking into a pool of blue stage light as the first chorus begins."
THUMBNAIL = "https://pbs.twimg.com/ext_tw_video_thumb/42/img/preview.jpg"


def candidate(post_id="42", title="Singer in Blue Light"):
    return sync.Candidate(f"https://x.com/Singer/status/{post_id}", "Singer", title, "music-video", PROMPT)


def source_rows(rows):
    return rows


def verified(creator="Singer", model=sync.MODEL, prompt=PROMPT):
    return {
        "status": "found", "creator": creator, "language": "en", "text": f"Made with {model}", "prompt": prompt, "likes": 19,
        "videos": [{"thumbnail": THUMBNAIL, "url": "https://video.twimg.com/clip.mp4",
                    "width": 1280, "height": 720, "duration": 10}],
    }


class SyncTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.output))

    def run_sync(self, *sources):
        return sync.sync(self.root, [(url, source_rows) for url in sources])

    def entries(self):
        return json.loads((self.root / "data/prompts.json").read_bytes())

    @patch.object(sync, "download_preview", return_value=b"preview")
    @patch.object(sync, "verify_post", return_value=verified())
    @patch.object(sync, "read_json")
    def test_dedupes_post_ids_and_skips_failed_source(self, read, verify, download):
        read.side_effect = [OSError("unavailable"), [candidate(), candidate(title="Alternate title")]]
        self.assertEqual(self.run_sync("unavailable-url", "working-url"), 0)
        verify.assert_called_once_with("42")
        download.assert_called_once_with(THUMBNAIL)
        self.assertEqual([entry["id"] for entry in self.entries()], ["x-42"])
        self.assertEqual(self.entries()[0]["model"], sync.MODEL)
        self.assertEqual((self.root / "data/prompts/x-42.txt").read_text(), PROMPT)
        self.assertIn("Source skipped unavailable-url", self.output.getvalue())

    @patch.object(sync, "download_preview", return_value=b"preview")
    @patch.object(sync, "verify_post", return_value=verified())
    @patch.object(sync, "read_json")
    def test_published_ids_and_curated_entries_survive_refresh(self, read, verify, download):
        read.return_value = [candidate()]
        self.assertEqual(self.run_sync("working-url"), 0)
        path = self.root / "data/prompts.json"
        curated = self.entries() + [{
            "id": "fb-singer", "title": "Blue-stage singer",
            "model": sync.MODEL, "category": "music-videos",
            "mode": "r2v", "duration": 10, "aspect_ratio": "16:9", "language": "en",
            "prompt": PROMPT, "creator": "Freebeat original",
            "post_url": "", "thumbnail": "", "video_url": "", "has_preview": False,
            "date_added": "2026-12-17", "likes": 0,
        }]
        path.write_text(json.dumps(curated, indent=2) + "\n")
        original = path.read_bytes(), path.stat().st_mtime_ns
        read.return_value = [candidate(title="Renamed upstream")]
        self.assertEqual(self.run_sync("working-url"), 0)
        read.return_value = []
        self.assertEqual(self.run_sync("working-url"), 0)
        self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), original)
        self.assertTrue((self.root / "data/prompts/fb-singer.txt").exists())
        verify.assert_called_once_with("42")
        download.assert_called_once_with(THUMBNAIL)

    @patch.object(sync, "read_json", side_effect=OSError("unavailable"))
    def test_all_sources_failing_keeps_files_untouched(self, read):
        path = self.root / "data/prompts.json"
        path.parent.mkdir()
        path.write_text("[]\n")
        original = path.read_bytes(), path.stat().st_mtime_ns
        self.assertEqual(self.run_sync("unavailable-url"), 1)
        self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), original)
        self.assertFalse((path.parent / "verification.json").exists())

    @patch.object(sync, "download_preview")
    @patch.object(sync, "verify_post", return_value=verified("SomebodyElse"))
    @patch.object(sync, "read_json", return_value=[candidate()])
    def test_wrong_author_is_not_published_and_is_cached(self, read, verify, download):
        self.assertEqual(self.run_sync("working-url"), 0)
        self.assertEqual(self.run_sync("working-url"), 0)
        self.assertEqual(self.entries(), [])
        verify.assert_called_once_with("42")
        download.assert_not_called()
        self.assertIn("author mismatch: 1", self.output.getvalue())

    @patch.object(sync, "read_json")
    def test_post_verification_passes_model_attribution_and_prompt(self, read):
        caption = f"Made with {sync.MODEL}\n\nPrompt: {PROMPT}"
        read.return_value = {
            "code": 200,
            "tweet": {"id": "42", "author": {"screen_name": "Singer"}, "text": caption},
        }
        result = sync.verify_post("42")
        self.assertEqual(result["text"], caption)
        self.assertEqual(result["prompt"], PROMPT)

    def test_previous_model_does_not_publish(self):
        self.assertEqual(
            sync.choose_entry("42", [candidate()], verified(model="Muse Video 1.0"), {}, "2026-12-17"),
            ("not Muse Video 2", None),
        )

    def test_prompt_must_match_the_creator_post(self):
        self.assertEqual(
            sync.choose_entry("42", [candidate()], verified(prompt=PROMPT + " Cut to black."), {}, "2026-12-17"),
            ("no matching full prompt", None),
        )

    def test_prompt_with_web_link_is_rejected(self):
        text = PROMPT + "\n\nTry it here: https://platform.example.ai/r/abc123"
        ad = sync.Candidate("https://x.com/Singer/status/42", "Singer", "Singer in Blue Light", "music-video", text)
        self.assertEqual(
            sync.choose_entry("42", [ad], verified(prompt=text), {}, "2026-12-17"),
            ("prompt contains web link", None),
        )

    def test_caption_requires_explicit_prompt_header(self):
        marketing = "Generate 4 to 30 seconds at 720p with native sound. Here is my first creation on a new model."
        self.assertEqual(sync.prompt_from_caption(marketing), "")
        self.assertEqual(sync.prompt_from_caption("Prompt 👇\n\n" + PROMPT + "\nhttps://t.co/clip"), PROMPT)
        quoted = f'Here is the prompt:\n"{PROMPT}"\n\nPretty wild right?'
        self.assertEqual(sync.prompt_from_caption(quoted), PROMPT)
        payload = json.dumps({"scene": PROMPT})
        self.assertEqual(sync.prompt_from_caption(f"Meta Muse Video 2\n\n{payload}\nhttps://t.co/clip"), payload)
        self.assertEqual(
            sync.prompt_from_caption("Prompt: Example Model\nImage: Image Model\nVideo: Meta Muse Video 2"), "",
        )

    def test_all_five_muse_video_2_modes_are_classified(self):
        self.assertEqual(sync.prompt_mode([], PROMPT), "t2v")
        self.assertEqual(sync.prompt_mode([], "Animate the first frame with a slow push in."), "i2v")
        self.assertEqual(
            sync.prompt_mode([], "The singer from @Image1 performs the chorus from @Audio1 in the club from @Image2."),
            "r2v",
        )
        self.assertEqual(
            sync.prompt_mode([], "Turn @Video1 into a snowy winter night while keeping the original camera move."),
            "v2v",
        )
        self.assertEqual(
            sync.prompt_mode([], "Hard cut to the alley behind the theater as the singer from @Image1 steps out."),
            "continue",
        )

    @patch.object(build_readme, "has_preview", return_value=True)
    def test_every_readme_links_each_entry_with_prompt_id_model_and_sister_banner(self, preview):
        _, entry = sync.choose_entry("42", [candidate()], verified(), {}, "2026-12-17")
        pages = build_readme.render_all([entry])
        expected_readmes = {
            "README.md", "README.pt.md", "README.ja.md", "README.es.md",
            "README.de.md", "README.zh-CN.md", "README.hi.md", "README.ko.md", "README.fr.md",
        }
        actual_readmes = {p.name for p in pages if p.name.startswith("README")}
        self.assertEqual(actual_readmes, expected_readmes)
        for path, readme in pages.items():
            if not path.name.startswith("README"):
                continue
            with self.subTest(path=path):
                urls = re.findall(re.escape(build_readme.PAGE_URL) + r'[^\s")]+', readme)
                queries = [parse_qs(urlsplit(unescape(url)).query) for url in urls]
                self.assertEqual(sum(q.get("prompt_id") == ["x-42"] for q in queries), 3)
                for query in queries:
                    self.assertEqual(query.get("utm_source"), ["github"])
                    self.assertEqual(query.get("utm_medium"), ["awesome"])
                    self.assertEqual(query.get("utm_campaign"), ["muse-video-2"])
                self.assertIn("https://github.com/freebeatfit/awesome-muse-image-2-prompts", readme)
                self.assertIn(f"`{sync.MODEL}`", readme)

    def test_long_readmes_link_to_full_prompt(self):
        _, entry = sync.choose_entry("42", [candidate()], verified(), {}, "2026-12-17")
        entry["prompt"] = PROMPT * 7000
        pages = build_readme.render_all([entry])
        self.assertIn("(prompts/music-videos.md#x-42)", pages[Path("README.md")])
        self.assertIn(entry["prompt"], pages[Path("prompts/music-videos.md")])
        for path, readme in pages.items():
            if path.name.startswith("README"):
                self.assertLess(len(readme.encode()), build_readme.README_LIMIT)

    def test_categories_come_only_from_source_mapping_or_more(self):
        unmapped = sync.Candidate(
            "https://x.com/Singer/status/42", "Singer", "Music video action battle", "brand-new-source-cat",
            "Create a music video dance performance with comedy dialogue and chase scenes.",
        )
        self.assertEqual(sync.prompt_category([unmapped]), "more")
        commercial = sync.Candidate(
            "https://x.com/Singer/status/43", "Singer", "Music video", "commercial-product",
            "Create a music video dance performance with neon lights and crowd applause.",
        )
        self.assertEqual(sync.prompt_category([commercial]), "product-ads")

    def test_comparison_table_renders_five_rows_in_all_nine_languages(self):
        _, entry = sync.choose_entry("42", [candidate()], verified(), {}, "2026-12-17")
        pages = build_readme.render_all([entry])
        self.assertEqual(len(build_readme.LABELS), 9)
        for lang, labels in build_readme.LABELS.items():
            page = pages[build_readme.readme_path(lang)]
            self.assertEqual(len(labels.rows), 5)
            for aspect, copy, click in labels.rows:
                self.assertIn(f"| **{aspect}** | {copy} | {click} |", page)


class CatalogTests(unittest.TestCase):
    def test_each_prompt_has_copyable_text_and_source_or_original_credit(self):
        root = sync.ROOT
        entries = sync.read_local(root / "data/prompts.json", [])
        self.assertGreaterEqual(len(entries), 40)
        self.assertLessEqual(len(entries), 60)
        self.assertEqual(len({entry["id"] for entry in entries}), len(entries))
        self.assertTrue(any(entry["creator"] == "Freebeat original" for entry in entries))
        self.assertTrue(any(entry["post_url"] for entry in entries))
        for entry in entries:
            id = entry["id"]
            with self.subTest(id=id):
                self.assertEqual((root / "data" / "prompts" / f"{id}.txt").read_text(), entry["prompt"])
                self.assertEqual(entry["model"], sync.MODEL)
                self.assertIn(entry["mode"], sync.VALID_MODES)
                self.assertIn(entry["category"], sync.CATEGORIES)
                limit = 9_964 if entry["mode"] == "i2v" else 10_000
                self.assertLessEqual(len(entry["prompt"]), limit)
                if entry["duration"] is not None:
                    self.assertGreaterEqual(entry["duration"], 4)
                    self.assertLessEqual(entry["duration"], 30)
                if entry["aspect_ratio"] is not None:
                    self.assertIn(entry["aspect_ratio"], set(sync.RATIOS.values()))
                if entry["creator"] == "Freebeat original":
                    self.assertFalse(entry["post_url"])
                    self.assertFalse(entry["thumbnail"] or entry["video_url"])
                    self.assertFalse(build_readme.has_preview(entry))
                else:
                    self.assertEqual(urlsplit(entry["post_url"]).scheme, "https")
                    self.assertEqual(build_readme.has_preview(entry), bool(entry["thumbnail"] or entry["video_url"]))


if __name__ == "__main__":
    unittest.main()
