import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import webbrowser
from tkinter import messagebox, simpledialog

import ytpick
import ytpick_cli
from ytpick import app, blocklist, constants, i18n, theme, update, util, ytdl

VID = "abcdefghijk"


class VerifyDownloadTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.file = self.dir / f"Title [{VID}].mkv"
        self.file.write_bytes(b"data")

    def info(self, vid=VID, path=None):
        return {"id": vid, "requested_downloads": [{"filepath": str(path or self.file)}]}

    def test_accepts_matching_file(self):
        ok, reason, path = ytdl.verify_download(self.info(), VID, self.dir)
        self.assertTrue(ok, reason)
        self.assertEqual(path, str(self.file))

    def test_rejects_wrong_id(self):
        ok, _, _ = ytdl.verify_download(self.info(vid="zzzzzzzzzzz"), VID, self.dir)
        self.assertFalse(ok)

    def test_rejects_empty_file(self):
        self.file.write_bytes(b"")
        ok, _, _ = ytdl.verify_download(self.info(), VID, self.dir)
        self.assertFalse(ok)

    def test_rejects_file_without_id_in_name(self):
        other = self.dir / "Title.mkv"
        other.write_bytes(b"data")
        ok, _, _ = ytdl.verify_download(self.info(path=other), VID, self.dir)
        self.assertFalse(ok)

    def test_rejects_file_outside_target_folder(self):
        elsewhere = Path(tempfile.mkdtemp()) / f"Title [{VID}].mkv"
        elsewhere.write_bytes(b"data")
        ok, _, _ = ytdl.verify_download(self.info(path=elsewhere), VID, self.dir)
        self.assertFalse(ok)

    def test_accepts_channel_subfolder(self):
        sub = self.dir / "Channel"
        sub.mkdir()
        f = sub / f"Title [{VID}].mkv"
        f.write_bytes(b"data")
        ok, _, _ = ytdl.verify_download(self.info(path=f), VID, self.dir)
        self.assertTrue(ok)

    def test_rejects_missing_info(self):
        ok, _, _ = ytdl.verify_download(None, VID, self.dir)
        self.assertFalse(ok)


class ParseQueryTests(unittest.TestCase):
    def test_plain_search(self):
        spec = ytdl.parse_query("lofi beats")
        self.assertEqual(spec["kind"], "search")
        self.assertTrue(spec["url"].startswith("ytsearch"))

    def test_handle_with_filter(self):
        spec = ytdl.parse_query("@someone training")
        self.assertEqual(spec["kind"], "channel")
        self.assertEqual(spec["term"], "training")
        self.assertTrue(spec["url"].endswith("/@someone/videos"))


class DownloadOptionsTests(unittest.TestCase):
    def opts(self, mode="mkv", **fmt):
        merged = {**constants.DEFAULT_FMT, **fmt}
        return ytdl.download_opts({}, Path("/out"), mode, merged, lambda d: None)

    def test_best_quality_default(self):
        self.assertEqual(self.opts()["format"], "bv*+ba/b")

    def test_height_limit(self):
        self.assertIn("height<=720", self.opts(height=720)["format"])

    def test_channel_folder_template(self):
        self.assertIn("%(channel)s", self.opts(channel_folder=True)["outtmpl"])
        self.assertNotIn("%(channel)s", self.opts()["outtmpl"])

    def test_subtitles_and_chapters(self):
        o = self.opts(subs=True, sub_langs="de, en", chapters=True)
        self.assertEqual(o["subtitleslangs"], ["de", "en"])
        keys = [p["key"] for p in o["postprocessors"]]
        self.assertIn("FFmpegEmbedSubtitle", keys)
        self.assertIn("FFmpegMetadata", keys)

    def test_audio_mode_ignores_video_options(self):
        o = self.opts(mode="audio", subs=True)
        self.assertEqual(o["format"], "bestaudio/best")
        self.assertNotIn("writesubtitles", o)

    def test_mp3_mode(self):
        o = self.opts(mode="mp3", subs=True, chapters=True)
        self.assertEqual(o["format"], "bestaudio/best")
        self.assertNotIn("writesubtitles", o)
        extract = [p for p in o["postprocessors"] if p["key"] == "FFmpegExtractAudio"][0]
        self.assertEqual(extract["preferredcodec"], "mp3")

    def test_embed_cover_and_metadata(self):
        o = self.opts(embed=True)
        keys = [p["key"] for p in o["postprocessors"]]
        self.assertTrue(o["writethumbnail"])
        self.assertEqual(keys[0], "FFmpegThumbnailsConvertor")
        self.assertEqual(keys[-1], "EmbedThumbnail")
        self.assertIn("FFmpegMetadata", keys)

    def test_embed_skipped_for_plain_audio(self):
        self.assertNotIn("writethumbnail", self.opts(mode="audio", embed=True))

    def test_cut_section(self):
        o = self.opts(cut_start=80, cut_end=225)
        self.assertIn("download_ranges", o)
        self.assertTrue(o["force_keyframes_at_cuts"])
        self.assertIn(" clip", o["outtmpl"])
        self.assertNotIn("download_ranges", self.opts())

    def test_mp4_merge(self):
        self.assertEqual(self.opts(mode="mp4")["merge_output_format"], "mp4")


class HelperTests(unittest.TestCase):
    def test_parse_time(self):
        self.assertEqual(util.parse_time("1:20"), 80)
        self.assertEqual(util.parse_time("1:02:03"), 3723)
        self.assertEqual(util.parse_time("45.5"), 45.5)
        self.assertIsNone(util.parse_time("  "))
        with self.assertRaises(ValueError):
            util.parse_time("a:b")
        with self.assertRaises(ValueError):
            util.parse_time("1:2:3:4")

    def test_parse_clock(self):
        self.assertEqual(util.parse_clock("01:30"), 90)
        with self.assertRaises(ValueError):
            util.parse_clock("25:00")

    def test_in_window_overnight(self):
        start, end = 22 * 60, 6 * 60
        self.assertTrue(util.in_window(23 * 60, start, end))
        self.assertTrue(util.in_window(5 * 60, start, end))
        self.assertFalse(util.in_window(12 * 60, start, end))

    def test_in_window_same_day(self):
        self.assertTrue(util.in_window(120, 60, 360))
        self.assertFalse(util.in_window(400, 60, 360))
        self.assertTrue(util.in_window(400, 100, 100))

    def test_detect_browsers(self):
        from unittest import mock
        home = Path(tempfile.mkdtemp())
        (home / ".mozilla" / "firefox").mkdir(parents=True)
        with mock.patch.object(Path, "home", return_value=home), \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": str(home / "x"), "APPDATA": str(home / "y")}):
            self.assertEqual(util.detect_browsers(), ["firefox"])

    def test_playlist_query(self):
        spec = ytdl.parse_query("https://www.youtube.com/playlist?list=PLabc123")
        self.assertEqual(spec["kind"], "playlist")
        self.assertEqual(spec["url"], "https://www.youtube.com/playlist?list=PLabc123")


class NamingTests(unittest.TestCase):
    def test_presets_keep_id(self):
        for key in constants.NAME_PRESETS:
            self.assertIn("[%(id)s]", ytdl.name_template({"name": key}, 3))

    def test_rank_preset(self):
        self.assertTrue(ytdl.name_template({"name": "rank_title"}, 7).startswith("07 - "))

    def test_unknown_preset_falls_back(self):
        self.assertEqual(ytdl.name_template({"name": "nope"}), constants.NAME_PRESETS["title"])

    def test_template_used_in_outtmpl(self):
        o = ytdl.download_opts({}, Path("/out"), "mkv", {**constants.DEFAULT_FMT, "name": "channel_title"},
                                 lambda d: None, 1)
        self.assertIn("%(channel)s - ", o["outtmpl"])


class VideoLinkTests(unittest.TestCase):
    def test_short_link(self):
        spec = ytdl.parse_query("https://youtu.be/abcdefghijk")
        self.assertEqual(spec["kind"], "video")
        self.assertEqual(spec["url"], "https://youtu.be/abcdefghijk")

    def test_watch_link(self):
        self.assertEqual(ytdl.parse_query("https://www.youtube.com/watch?v=abcdefghijk")["kind"], "video")

    def test_watch_link_with_list_is_playlist_free(self):
        spec = ytdl.parse_query("https://www.youtube.com/playlist?list=PLx")
        self.assertEqual(spec["kind"], "playlist")

    def test_clip_regex(self):
        ok = ["https://youtu.be/abcdefghijk", "https://www.youtube.com/watch?v=abcdefghijk",
              "https://music.youtube.com/watch?v=abc"]
        bad = ["https://example.com/watch?v=abc", "hello youtu.be/abc", "https://youtube.com.evil.io/x"]
        for u in ok:
            self.assertTrue(constants.CLIP_RE.match(u), u)
        for u in bad:
            self.assertFalse(constants.CLIP_RE.match(u), u)

    def test_shutdown_command(self):
        self.assertIsInstance(util.shutdown_command(), list)

    def test_frozen_blocks_upgrade(self):
        from unittest import mock
        with mock.patch.object(ytdl, "FROZEN", True):
            with self.assertRaises(RuntimeError):
                ytdl.upgrade_ytdlp()


class StatsTests(unittest.TestCase):
    def test_compute_stats(self):
        from datetime import datetime
        today = datetime(2026, 10, 8, 12, 0, 0)
        downloads = {
            "a": {"mode": "mkv", "channel": "X", "at": "2026-10-08 09:00:00", "size": 1000, "duration": 60},
            "b": {"mode": "mp3", "channel": "X", "at": "2026-10-05 09:00:00", "size": 500, "duration": 120},
            "c": {"mode": "mp4", "channel": "Y", "at": "2026-09-20 09:00:00", "size": 200, "duration": 30},
            "d": {"mode": "audio", "channel": "Z", "at": "2025-01-01 09:00:00"},
        }
        st = util.compute_stats(downloads, {"a", "b", "c", "d", "old"}, today)
        self.assertEqual(st["total"], 4)
        self.assertEqual(st["videos"], 2)
        self.assertEqual(st["music"], 2)
        self.assertEqual(st["without_record"], 1)
        self.assertEqual((st["today"], st["week"], st["month"]), (1, 2, 3))
        self.assertEqual(st["size"], 1700)
        self.assertEqual(st["duration"], 210)
        self.assertEqual(st["channels"][0], ("X", 2))
        self.assertEqual(len(st["months"]), 12)
        self.assertEqual(st["months"][-1], ("2026-10", 2))
        self.assertEqual(dict(st["months"])["2026-09"], 1)

    def test_formatting(self):
        self.assertEqual(util.fmt_size(512), "512 B")
        self.assertEqual(util.fmt_size(1536), "1.5 KB")
        self.assertEqual(util.fmt_hours(3660), "1:01 h")

    def test_empty(self):
        st = util.compute_stats({}, set())
        self.assertEqual((st["total"], st["size"]), (0, 0))


class UpgradeTests(unittest.TestCase):
    def test_reports_pip_failure(self):
        from unittest import mock
        fake = mock.Mock(returncode=1, stderr="line one\nerror: externally-managed-environment", stdout="")
        with mock.patch("subprocess.run", return_value=fake):
            with self.assertRaises(RuntimeError) as ctx:
                ytdl.upgrade_ytdlp()
        self.assertIn("externally-managed", str(ctx.exception))

    def test_returns_installed_version(self):
        from unittest import mock
        fake = mock.Mock(returncode=0, stderr="", stdout="ok")
        with mock.patch("subprocess.run", return_value=fake), \
                mock.patch.object(ytdl, "installed_ytdlp_version", return_value="9.9.9"):
            self.assertEqual(ytdl.upgrade_ytdlp(), "9.9.9")


class NormalizeTests(unittest.TestCase):
    def test_verified_flag_is_optional(self):
        self.assertIsNone(ytdl.normalize({"id": VID}, None)["verified"])
        self.assertTrue(ytdl.normalize({"id": VID, "channel_is_verified": True}, None)["verified"])


class EasterEggTests(unittest.TestCase):
    def test_lookup(self):
        for q in ("Harry Potter", "  hsv ", "@HSV", "SEAHAWKS", "hamburg", "Seattle", "konami"):
            self.assertTrue(util.easter_egg(q), q)
        for q in ("hsv training", "", None, "lofi"):
            self.assertIsNone(util.easter_egg(q), q)

    def test_all_eggs_translated(self):
        for key, text in util.EGGS.items():
            if key != "konami":
                self.assertIn(text, i18n.TRANSLATIONS, key)


class UpdateCheckTests(unittest.TestCase):
    def test_parse_and_compare_versions(self):
        self.assertEqual(update.parse_version("v0.4.1"), (0, 4, 1))
        self.assertEqual(update.parse_version("1.0.0-beta"), (1, 0, 0))
        self.assertIsNone(update.parse_version("latest"))
        self.assertTrue(update.is_newer("0.10.0", "0.9.9"))
        self.assertTrue(update.is_newer("v1.0.0", "0.99.99"))
        self.assertFalse(update.is_newer("0.4.0", "0.4.0"))
        self.assertFalse(update.is_newer("0.3.9", "0.4.0"))
        self.assertFalse(update.is_newer("kaputt", "0.4.0"))

    def test_fetch_latest_release(self):
        import io
        import json as js

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        body = js.dumps({"tag_name": "v9.9.9", "html_url": "https://github.com/x/y/releases/tag/v9.9.9"})
        with mock.patch.object(update, "urlopen", return_value=Resp(body.encode())):
            info = update.fetch_latest_release()
        self.assertEqual(info, {"version": "9.9.9", "url": "https://github.com/x/y/releases/tag/v9.9.9"})
        with mock.patch.object(update, "urlopen", return_value=Resp(b'{"tag_name": "x"}')):
            with self.assertRaises(ValueError):
                update.fetch_latest_release()


class CliTests(unittest.TestCase):
    def parse(self, *argv):
        args = ytpick_cli.make_parser().parse_args(list(argv))
        args.cut_range = ytpick_cli.parse_cut(args.cut)
        return args

    def test_version_matches_gui(self):
        self.assertEqual(ytpick_cli.__version__, ytpick.__version__)

    def test_parse_query_kinds(self):
        q = ytpick_cli.parse_query
        self.assertEqual(q("lofi beats")["kind"], "search")
        self.assertEqual(q("@channel")["url"], "https://www.youtube.com/@channel/videos")
        self.assertEqual(q("@channel tor")["term"], "tor")
        self.assertEqual(q("https://youtu.be/abcdefghijk")["kind"], "video")
        self.assertEqual(q("https://www.youtube.com/watch?v=abcdefghijk&list=PL1")["kind"], "video")
        self.assertEqual(q("https://www.youtube.com/playlist?list=PL1")["kind"], "playlist")
        self.assertEqual(q("https://www.youtube.com/@x")["kind"], "channel")
        self.assertEqual(q("http://127.0.0.1:8000/a.mp4")["kind"], "video")

    def test_parse_cut(self):
        self.assertEqual(ytpick_cli.parse_cut("1:20-3:45"), (80.0, 225.0))
        self.assertEqual(ytpick_cli.parse_cut(""), (None, None))
        for bad in ("5-1", "abc", "10"):
            with self.assertRaises(ValueError):
                ytpick_cli.parse_cut(bad)

    def test_parse_selection(self):
        self.assertEqual(ytpick_cli.parse_selection("1,3,2-4", 5), [1, 3, 2, 4])
        self.assertEqual(ytpick_cli.parse_selection("all", 3), [1, 2, 3])
        with self.assertRaises(ValueError):
            ytpick_cli.parse_selection("9", 3)

    def test_options_match_gui(self):
        cases = [
            ((), "mkv", {}),
            (("--mp4", "--max-height", "720"), "mp4", {"height": 720}),
            (("--mp3",), "mp3", {}),
            (("--mp3", "--embed"), "mp3", {"embed": True}),
            (("--audio",), "audio", {}),
            (("--embed", "--chapters", "--subs", "de,en"), "mkv",
             {"embed": True, "chapters": True, "subs": True, "sub_langs": "de,en"}),
            (("--cut", "10-20", "--channel-folder", "--name", "channel"), "mkv",
             {"cut_start": 10.0, "cut_end": 20.0, "channel_folder": True, "name": "channel_title"}),
        ]
        out = Path(tempfile.mkdtemp())
        for argv, mode, fmt in cases:
            cli = ytpick_cli.build_opts(self.parse(*argv), out)
            gui = ytdl.download_opts({}, out, mode, fmt, lambda d: None)
            for key in ("format", "merge_output_format", "format_sort", "postprocessors", "outtmpl",
                        "writesubtitles", "subtitleslangs", "writethumbnail", "force_keyframes_at_cuts"):
                self.assertEqual(cli.get(key), gui.get(key), (argv, key))

    def test_fetch_filters_channel_by_term(self):
        entries = [{"id": f"{i:011d}", "title": t, "channel": "C", "duration": 60, "view_count": 5}
                   for i, t in enumerate(["Tor des Monats", "Interview", "Alle Tore"])]

        class Fake:
            def __init__(self, opts):
                self.opts = opts

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def extract_info(self, url, download=False):
                return {"entries": entries, "channel": "C"}

        with mock.patch.object(ytpick_cli.yt_dlp, "YoutubeDL", Fake):
            got = ytpick_cli.fetch(ytpick_cli.parse_query("@C tor"), 10, self.parse())
        self.assertEqual([e["title"] for e in got], ["Tor des Monats", "Alle Tore"])

    def test_bad_cut_exits(self):
        with self.assertRaises(SystemExit):
            ytpick_cli.main(["--cut", "5-1", "x"])


class GuiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sys.platform != "win32" and not os.environ.get("DISPLAY"):
            raise unittest.SkipTest("no display")
        home = Path(tempfile.mkdtemp())
        paths = {
            "STATE_FILE": home / "state.json",
            "CACHE_FILE": home / "cache.json",
            "LOG_FILE": home / "log.txt",
            "THUMB_DIR": home / "thumbs",
        }
        for module in (constants, app, util, blocklist, theme):
            for name, value in paths.items():
                if hasattr(module, name):
                    setattr(module, name, value)
        try:
            cls.app = app.App()
        except Exception as err:
            raise unittest.SkipTest(f"tk unavailable: {err}")
        cls.app.show_readme.set(False)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "app"):
            cls.app.destroy()

    def items(self, n=5):
        return [{"id": f"vid{i:08d}", "title": f"Video {i}", "channel": f"Ch {i % 2}",
                 "channel_id": f"UC{i % 2}", "duration": 60 * i, "views": 100 * i,
                 "date": "20260101", "verified": i % 2 == 0} for i in range(n)]

    def show(self, items):
        self.app.token += 1
        self.app._show(items, self.app.token, "test")
        self.app.update()

    def test_render_and_pin(self):
        self.show(self.items())
        self.assertEqual(len(self.app.tree.get_children()), 5)
        target = "vid00000003"
        self.app.tree.selection_set([target])
        self.app.toggle_pin()
        self.assertEqual(self.app.tree.get_children()[0], target)
        self.app.toggle_pin()
        self.assertNotIn(target, self.app.pinned)

    def test_new_videos_of_watched_channel_are_shown(self):
        video = self.items(1)[0]
        self.app.watch["UC0"] = {"name": "Ch 0", "url": "https://www.youtube.com/channel/UC0",
                                 "seen": [], "new": [video], "checked": None}
        self.addCleanup(self.app.watch.pop, "UC0", None)
        self.app.open_watch()
        self.addCleanup(lambda: self.app.w_win.destroy())
        self.app.show_watch_new()
        self.app.update()
        self.assertEqual(self.app.tree.get_children(), (video["id"],))
        self.assertEqual(self.app.watch["UC0"]["new"], [])
        self.assertIn(video["id"], self.app.watch["UC0"]["seen"])

    def test_pinned_survive_new_search(self):
        self.show(self.items())
        self.app.set_pin(["vid00000001"])
        self.show(self.items()[2:])
        self.assertIn("vid00000001", self.app.tree.get_children())
        self.app.set_pin(["vid00000001"])

    def test_column_settings(self):
        self.app.open_settings()
        self.app.set_order.reverse()
        self.app.set_vis.discard("dauer")
        self.app.apply_settings()
        shown = list(self.app.tree.cget("displaycolumns"))
        self.assertNotIn("dauer", shown)
        self.assertIn("titel", shown)
        self.assertEqual(shown, [k for k in self.app.col_order if k in self.app.col_visible])

    def test_format_dialog_opens(self):
        self.show(self.items())
        self.app.open_format_dialog([self.app.items[0]])
        self.app.update()
        self.assertTrue(self.app.fmt_win.winfo_exists())
        self.app.fmt_win.destroy()

    def test_filters(self):
        items = self.items()
        items[1]["duration"] = 30
        items[2]["duration"] = 7200
        self.show(items)
        total = len(self.app.tree.get_children())
        self.app.f_min.set("1")
        self.app.update()
        self.assertEqual(len(self.app.tree.get_children()), total - 2)
        self.app.reset_filters()
        self.app.f_verified.set(True)
        self.app.update()
        self.assertTrue(all(self.app.by_id[i].get("verified") for i in self.app.tree.get_children()))
        self.app.reset_filters()
        self.app.update()
        self.assertEqual(len(self.app.tree.get_children()), total)

    def test_date_filter(self):
        items = self.items(3)
        items[0]["date"] = "20200101"
        self.show(items)
        label = i18n._(constants.DATE_RANGES[1][0])
        self.app.f_range.set(label)
        self.app.update()
        self.assertNotIn("vid00000000", self.app.tree.get_children())
        self.app.reset_filters()

    def test_playlist_limit_shows_all_items(self):
        items = self.items(60)
        self.app.token += 1
        self.app._show(items, self.app.token, "playlist", constants.CHANNEL_POOL)
        self.app.update()
        self.assertEqual(len(self.app.tree.get_children()), 60)
        self.show(items)
        self.assertEqual(len(self.app.tree.get_children()), constants.RESULTS)

    def test_duplicate_download_prompt(self):
        from unittest import mock
        self.show(self.items())
        item = self.app.items[0]
        self.app.history.add(item["id"])
        self.app.paused = True
        before = len(self.app.jobs)
        with mock.patch.object(messagebox, "askyesnocancel", return_value=False):
            self.app.enqueue([item], dict(constants.DEFAULT_FMT), "mkv")
        self.assertEqual(len(self.app.jobs), before)
        with mock.patch.object(messagebox, "askyesnocancel", return_value=True):
            self.app.enqueue([item], dict(constants.DEFAULT_FMT), "mp3")
        self.assertEqual(len(self.app.jobs), before + 1)
        with mock.patch.object(messagebox, "askyesnocancel", return_value=None):
            self.app.cancel_jobs(all_jobs=True)
            self.app.enqueue([item], dict(constants.DEFAULT_FMT), "mkv")
        self.assertEqual(len(self.app.jobs), before + 2 - 1)
        self.app.history.discard(item["id"])
        self.app.paused = False
        if self.app.q_win:
            self.app.q_win.destroy()

    def test_queue_window_opens_only_when_enabled(self):
        item = self.items()[0]
        item["id"] = "queue_open_x"
        self.app.open_queue_on_add = True
        with mock.patch.object(self.app, "open_queue") as opened:
            self.app.enqueue([item], dict(constants.DEFAULT_FMT), "mp3")
        opened.assert_called_once()
        self.app.open_queue_on_add = False
        item2 = dict(item, id="queue_open_y")
        with mock.patch.object(self.app, "open_queue") as opened:
            self.app.enqueue([item2], dict(constants.DEFAULT_FMT), "mp3")
        opened.assert_not_called()
        self.app.cancel_jobs(all_jobs=True)

    def test_explain_hidden_when_nothing_visible(self):
        items = self.items()
        self.show(items)
        self.assertEqual(self.app.explain_hidden(), "")
        for it in items:
            self.app.hidden[it["id"]] = {"title": it["title"], "channel": it["channel"], "at": ""}
        self.app.render()
        self.assertEqual(self.app.shown, [])
        self.assertIn(str(len(items)), self.app.explain_hidden())
        for it in items:
            self.app.hidden.pop(it["id"], None)
        self.app.render()

    def test_show_more_raises_limit(self):
        self.show(self.items())
        before = self.app.limit
        self.app.show_more()
        self.assertEqual(self.app.limit, before + constants.RESULTS)

    def test_show_more_loads_bigger_pool_when_exhausted(self):
        self.show(self.items())
        self.app.cur_spec = ytdl.parse_query("@abc")
        self.app.pool_end = False
        with mock.patch.object(self.app, "load_more_pool") as loader:
            self.app.limit = 1000
            self.app.show_more()
        loader.assert_called_once()
        self.app.pool_end = True
        with mock.patch.object(self.app, "load_more_pool") as loader:
            self.app.show_more()
        loader.assert_not_called()
        self.app.cur_spec = None

    def test_queued_videos_are_marked(self):
        items = self.items()
        self.show(items)
        with mock.patch.object(self.app, "open_queue"):
            self.app.enqueue([items[0]], dict(constants.DEFAULT_FMT), "mp3")
        iid = items[0]["id"]
        self.assertIn("queued", self.app.tree.item(iid, "tags"))
        self.assertTrue(self.app.tree.set(iid, "titel").startswith("⏳"))
        self.assertNotIn("queued", self.app.tree.item(items[1]["id"], "tags"))
        self.app.jobs[-1]["status"] = "running"
        self.app.render()
        self.assertTrue(self.app.tree.set(iid, "titel").startswith("⬇"))
        self.app.cancel_jobs(all_jobs=True)
        self.app.jobs[-1]["cancel"] = False
        self.app.jobs[-1]["status"] = "cancelled"
        self.app.render()
        self.assertNotIn("queued", self.app.tree.item(iid, "tags"))

    def test_select_all(self):
        self.show(self.items())
        self.assertEqual(self.app.select_all(), "break")
        self.assertEqual(set(self.app.tree.selection()), set(self.app.tree.get_children()))

    def test_keyboard_selection(self):
        self.show(self.items())
        ids = list(self.app.tree.get_children())
        self.assertGreaterEqual(len(ids), 3)
        self.app.key_nav(1, False)
        self.assertEqual(self.app.tree.selection(), (ids[0],))
        self.app.key_nav(1, True)
        self.app.key_nav(1, True)
        self.assertEqual(self.app.tree.selection(), tuple(ids[:3]))
        self.app.key_nav(-1, True)
        self.assertEqual(self.app.tree.selection(), tuple(ids[:2]))
        self.app.key_nav(0, False, -1)
        self.assertEqual(self.app.tree.selection(), (ids[-1],))
        self.app.key_nav(0, True, 0)
        self.assertEqual(self.app.tree.selection(), tuple(ids))

    def test_update_bar_and_skip(self):
        self.app.update_skip = ""
        self.app.update_bar = None
        info = {"version": "99.0.0", "url": "https://example.invalid/r"}
        self.app.on_update_result(info, None, False)
        self.assertIsNotNone(self.app.update_bar)
        self.assertTrue(self.app.update_bar.winfo_manager())
        with mock.patch.object(webbrowser, "open") as opened:
            self.app.open_update_page()
        opened.assert_called_once_with("https://example.invalid/r")
        self.app.skip_update()
        self.assertEqual(self.app.update_skip, "99.0.0")
        self.assertFalse(self.app.update_bar.winfo_manager())
        self.app.on_update_result(info, None, False)
        self.assertFalse(self.app.update_bar.winfo_manager())
        self.app.on_update_result(info, None, True)
        self.assertTrue(self.app.update_bar.winfo_manager())
        self.app.hide_update_bar()
        same = {"version": ytpick.__version__, "url": "u"}
        with mock.patch.object(messagebox, "showinfo") as shown:
            self.app.on_update_result(same, None, True)
        shown.assert_called_once()
        with mock.patch.object(messagebox, "showerror") as failed:
            self.app.on_update_result(None, "offline", True)
        failed.assert_called_once()
        self.app.on_update_result(None, "offline", False)
        self.app.update_skip = ""

    def test_toast_shows_and_replaces(self):
        self.app.show_toast("eins")
        first = self.app.toast
        self.assertTrue(first.winfo_exists())
        self.app.show_toast("zwei")
        self.assertFalse(first.winfo_exists())
        self.assertTrue(self.app.toast.winfo_exists())
        self.app.toast.destroy()

    def test_rate_limit_applied(self):
        self.show(self.items())
        self.app.paused = True
        self.app.rate_mb = 2
        self.app.enqueue([self.app.items[3]], dict(constants.DEFAULT_FMT), "mkv")
        self.assertEqual(self.app.jobs[-1]["base"]["ratelimit"], 2 * 1048576)
        self.app.rate_mb = 0
        self.app.cancel_jobs(all_jobs=True)
        self.app.paused = False
        if self.app.q_win:
            self.app.q_win.destroy()

    def test_search_history(self):
        self.app.q.delete(0, "end")
        self.app.q.insert(0, "lofi")
        self.app.remember_query("lofi")
        self.app.remember_query("jazz")
        self.app.remember_query("lofi")
        self.assertEqual(self.app.search_hist[:2], ["lofi", "jazz"])
        self.assertEqual(len(self.app.search_hist), len(set(self.app.search_hist)))
        for i in range(60):
            self.app.remember_query(f"q{i}")
        self.assertEqual(len(self.app.search_hist), constants.HISTORY_MAX)

    def test_clipboard_bar(self):
        from unittest import mock
        url = "https://youtu.be/abcdefghijk"
        with mock.patch.object(self.app, "clipboard_get", return_value=url), \
                mock.patch.object(self.app, "focus_displayof", return_value=self.app), \
                mock.patch.object(self.app, "after"):
            self.app.clip_last = ""
            self.app.poll_clipboard()
        self.assertEqual(self.app.clip_url, url)
        self.assertTrue(self.app.clip_bar.winfo_manager())
        self.app.hide_clip_bar()
        self.assertFalse(self.app.clip_bar.winfo_manager())
        with mock.patch.object(self.app, "clipboard_get", return_value="https://example.com/x"), \
                mock.patch.object(self.app, "focus_displayof", return_value=self.app), \
                mock.patch.object(self.app, "after"):
            self.app.clip_last = ""
            self.app.poll_clipboard()
        self.assertEqual(self.app.clip_last, "")

    def test_clipboard_ignored_without_focus(self):
        from unittest import mock
        with mock.patch.object(self.app, "clipboard_get", return_value="https://youtu.be/abcdefghijk"), \
                mock.patch.object(self.app, "focus_displayof", return_value=None), \
                mock.patch.object(self.app, "after"):
            self.app.clip_last = ""
            self.app.poll_clipboard()
        self.assertEqual(self.app.clip_last, "")

    def test_queue_finished_actions(self):
        from unittest import mock
        job = {"n": 99, "item": {"id": "x", "title": "T"}, "status": "done", "pct": 100.0, "speed": "",
               "msg": "", "cancel": False}
        self.app.jobs.append(job)
        with mock.patch.object(self.app, "beep") as beep, \
                mock.patch.object(self.app, "start_shutdown_countdown") as sd:
            self.app.done_action = "sound"
            self.app.on_queue_finished()
            self.assertEqual((beep.call_count, sd.call_count), (1, 0))
            self.app.on_queue_finished()
            self.assertEqual(beep.call_count, 1)
            job["notified"] = False
            self.app.done_action = "shutdown"
            self.app.on_queue_finished()
            self.assertEqual(sd.call_count, 1)
            job["notified"] = False
            self.app.jobs.append({**job, "n": 100, "status": "failed", "notified": False})
            self.app.on_queue_finished()
            self.assertEqual(sd.call_count, 1)
            job["notified"] = False
            self.app.done_action = "none"
            beep.reset_mock()
            self.app.on_queue_finished()
            self.assertEqual(beep.call_count, 0)
        self.app.jobs[:] = [j for j in self.app.jobs if j["n"] < 99]
        self.app.done_action = "sound"

    def test_shutdown_countdown_cancel(self):
        from unittest import mock
        with mock.patch.object(self.app, "run_shutdown") as run:
            self.app.start_shutdown_countdown()
            self.app.update()
            self.assertTrue(self.app.shutdown_win.winfo_exists())
            self.app.shutdown_win.destroy()
            self.app.update()
            self.assertEqual(run.call_count, 0)

    def test_pin_lists(self):
        self.show(self.items())
        all_label = i18n._("Alle")
        self.app.pin_view.set(all_label)
        self.app.set_pin(["vid00000001"])
        self.assertEqual(self.app.pinned["vid00000001"]["list"], constants.DEFAULT_PIN_LIST)
        self.app.pin_lists.add("Musik")
        self.app.refresh_pin_lists()
        self.app.tree.selection_set(["vid00000002"])
        from unittest import mock
        with mock.patch.object(simpledialog, "askstring", return_value="Musik"):
            self.app.move_to_list()
        self.assertEqual(self.app.pinned["vid00000002"]["list"], "Musik")
        self.app.pin_view.set("Musik")
        self.app.sync_pins()
        self.assertEqual(self.app.tree.get_children()[0], "vid00000002")
        self.assertTrue(self.app.in_view("vid00000002"))
        self.assertFalse(self.app.in_view("vid00000001"))
        self.app.pin_view.set(constants.DEFAULT_PIN_LIST)
        self.app.sync_pins()
        self.assertEqual(self.app.tree.get_children()[0], "vid00000001")
        self.app.pinned.clear()
        self.app.pin_lists.clear()
        self.app.pin_view.set(all_label)
        self.app.refresh_pin_lists()
        self.app.sync_pins()

    def test_pins_from_other_search_view(self):
        self.show(self.items(3))
        self.app.pin_view.set(i18n._("Alle"))
        self.app.pinned["gone0000001"] = {"id": "gone0000001", "title": "Old", "channel": "C", "channel_id": "",
                                          "duration": 10, "views": 1, "date": "20260101", "verified": None,
                                          "list": "Musik"}
        self.app.pin_lists.add("Musik")
        self.app.refresh_pin_lists()
        self.app.sync_pins()
        self.assertIn("gone0000001", self.app.tree.get_children())
        self.app.pin_view.set(constants.DEFAULT_PIN_LIST)
        self.app.sync_pins()
        self.assertNotIn("gone0000001", self.app.tree.get_children())
        self.app.pinned.clear()
        self.app.pin_lists.clear()
        self.app.pin_view.set(i18n._("Alle"))
        self.app.refresh_pin_lists()
        self.app.sync_pins()

    def test_stats_window(self):
        self.app.downloads["vid00000002"] = {"title": "T", "channel": "C", "mode": "mp3", "height": 0,
                                             "at": util.now(), "file": "", "size": 2048, "duration": 90}
        self.app.open_stats()
        self.app.update()
        values = [self.app.s_trees["sum"].item(i, "values") for i in self.app.s_trees["sum"].get_children()]
        self.assertTrue(any(str(v[1]) == "1" for v in values if v[0] == i18n._("Downloads gesamt")))
        self.assertEqual(len(self.app.s_trees["month"].get_children()), 12)
        self.app.s_win.destroy()
        self.app.downloads.pop("vid00000002")

    def test_history_window(self):
        self.app.downloads["vid00000001"] = {"title": "T", "channel": "C", "mode": "mp3", "height": 0,
                                             "at": "2026-01-01 10:00:00", "file": "/nonexistent/x.mp3"}
        self.app.open_history()
        self.app.update()
        self.assertIn("vid00000001", self.app.h_tree.get_children())
        self.app.h_tree.selection_set("vid00000001")
        self.app.remove_history()
        self.assertNotIn("vid00000001", self.app.downloads)
        self.app.h_win.destroy()

    def test_enqueue_deduplicates(self):
        self.show(self.items())
        self.app.paused = True
        before = len(self.app.jobs)
        self.app.enqueue([self.app.items[0]], dict(constants.DEFAULT_FMT), "mkv")
        self.app.enqueue([self.app.items[0]], dict(constants.DEFAULT_FMT), "mkv")
        self.assertEqual(len(self.app.jobs), before + 1)
        self.app.cancel_jobs(all_jobs=True)
        self.app.paused = False
        if self.app.q_win:
            self.app.q_win.destroy()


if __name__ == "__main__":
    unittest.main()
