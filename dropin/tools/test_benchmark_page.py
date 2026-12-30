"""Offline checks for the measurement harness and the published benchmark snapshot."""
import json
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import benchmark_page as page
import colab_cpu
import everyday_report
import format_matrix


class RouteTests(unittest.TestCase):
    def measure(self, routes):
        calls = []

        def invoke(args, engine, words, folder, *, prefer=False):
            calls.append((engine, prefer))
            return len(calls), next(routes) if engine == "bb" else None

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            media = root / "media"
            media.mkdir()
            args = SimpleNamespace(media=media, runs=2)
            with patch.object(format_matrix, "run", invoke), patch.object(
                format_matrix, "check_pair", return_value={"ffmpeg": {}, "smear": {}}
            ) as inspect:
                item = format_matrix.measure(args, {"command": "-y -i photo.png out.webp"}, root)
                return item, calls, inspect.call_count

    def test_handoffs_have_no_timings_even_if_a_native_encoder_exists(self):
        for preferred in ("native", "delegated"):
            row, calls, checks = self.measure(iter(["delegated", preferred]))
            self.assertEqual(row, {"route": "delegated", "optIn": preferred == "native"})
            self.assertEqual(calls, [("bb", False), ("bb", True)])
            self.assertEqual(checks, 0)

    def test_default_warmups_alternate_then_check_outputs(self):
        row, calls, checks = self.measure(iter(["native"] * 3))
        self.assertEqual(calls, [(k, False) for k in ("bb", "ff", "ff", "bb", "bb", "ff")])
        self.assertEqual((row["bb"], row["ff"]), ([4, 5], [3, 6]))
        self.assertEqual(checks, 1)

    def test_route_change_invalidates_a_measurement(self):
        with self.assertRaisesRegex(ValueError, "route changed"):
            self.measure(iter(["native", "native", "delegated"]))

    def test_trace_must_agree_with_default_route(self):
        row = dict(command="-i a b", exit=0, ours=True, who="smear: ffmpeg does it")
        with self.assertRaisesRegex(ValueError, "unverified"):
            everyday_report.native_cases(["copy | -i a b"], [row])


class ValidationTests(unittest.TestCase):
    def test_samples_must_be_complete_finite_positive_and_numeric(self):
        for bad in ([0, 3], [1], [-1, 2], [math.inf, 2], [math.nan, 2], [True, 2], ["1", 2]):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "incomplete timing"):
                page.check_times(dict(bb=bad, ff=[1, 2]), 2, "test")

    def test_stale_and_duplicate_commands_are_rejected(self):
        for names in (["a"], ["a", "c"], ["a", "a", "b"]):
            with self.assertRaisesRegex(ValueError, "stale command"):
                page.index([dict(command=n) for n in names], ["a", "b"])

    def test_html_payload_escapes_script_terminators_and_can_be_replaced(self):
        template = "<html>" + page.START + "{}" + page.END + "</html>"
        record = {"text": "</script><script>alert(1)</script>"}
        result = page.render(template, record)
        self.assertEqual(result.count("</script>"), 1)
        self.assertEqual(json.loads(result.split(page.START)[1].split(page.END)[0]), record)
        self.assertEqual(page.render(result, {}), template)

    def test_local_paths_are_redacted(self):
        for root in ("/Users/me", "/home/user", "/content", "/tmp", "/dev/shm"):
            self.assertEqual(page.safe_error(f"read {root}/private.wav failed"), "read [path] failed")

    def test_incomplete_or_mixed_runs_cannot_be_published(self):
        run = dict(binary="b", reference="f", probe="p", source="s", fixtures="x", tools="t",
                   policy="installed", runs=6)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "matrix.json"
            empty = dict(run, jobs=format_matrix.jobs(), rows={})
            path.write_text(json.dumps(empty))
            with self.assertRaisesRegex(ValueError, "incomplete conversion"):
                page.add_matrix(path.parent, dict(run))
            for field in run:
                with self.subTest(field=field), self.assertRaisesRegex(ValueError, "disagree"):
                    page.add_matrix(path.parent, dict(run, **{field: "different"}), partial=True)


class ColabTests(unittest.TestCase):
    def test_archive_only_contains_a_linux_build_and_its_runner(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "smear-input.zip"
            binary = root / "alternate-name"
            (root / "local-state.json").write_text("{}")
            binary.write_bytes(b"bad executable")
            with self.assertRaisesRegex(ValueError, "Linux x86-64"):
                colab_cpu.pack(binary, output)
            self.assertFalse(output.exists())
            binary.write_bytes(b"\x7fELF\x02\x01" + b"\0" * 12 + b"\x3e\0")
            with patch("builtins.print"):
                colab_cpu.pack(binary, output)
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(archive.namelist(), list(colab_cpu.FILES))
                self.assertEqual(archive.read("smear"), binary.read_bytes())
                self.assertEqual(set(archive.namelist()[1:]), set(everyday_report.TOOLS))
            with self.assertRaises(FileExistsError):
                colab_cpu.pack(binary, output)

    def test_unexpected_names_do_not_get_extracted_or_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with zipfile.ZipFile(root / "smear-input.zip", "w") as archive:
                for name in (*colab_cpu.FILES, "../unexpected"):
                    archive.writestr(name, "unused")
            with patch("builtins.print"), self.assertRaisesRegex(ValueError, "unexpected files"):
                colab_cpu.run(root)
            self.assertFalse((root / "unexpected").exists())


class PublishedDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = page.PAGE.read_text()
        cls.result = json.loads(cls.html.split(page.START)[1].split(page.END)[0])

    def test_trial_export_matches_published_csv(self):
        result = self.result
        if "frames" not in result:
            self.skipTest("no separate frame study")
        file = page.PAGE.with_name("frame-trials.csv")
        params = (result["quality"], result["hosts"], result["revision"])
        self.assertEqual(result["frames"], page.frame_trials(file, *params))
        with tempfile.TemporaryDirectory() as directory:
            truncated = Path(directory) / file.name
            truncated.write_text("\n".join(file.read_text().splitlines()[:-1]))
            with self.assertRaisesRegex(ValueError, "incomplete frame trials"):
                page.frame_trials(truncated, *params)

    def test_report_is_complete_and_has_no_handoff_ratios(self):
        html, result = self.html, self.result
        self.assertNotRegex(html, r"/(?:Users|private|tmp|home|content|dev/shm)/")
        self.assertEqual(page.render(html, result), html)
        self.assertEqual(result["matrix"], format_matrix.matrix())
        self.assertEqual([r["command"] for r in result["cases"]],
                         [s.split(" | ", 1)[1] for s in everyday_report.commands()])
        self.assertEqual([r["name"] for r in result["cases"]], page.TITLES)
        self.assertEqual(len(result["cases"]), 60)
        self.assertTrue(result["hosts"])
        self.assertEqual(result["issues"], {key: number for number, keys in page.ISSUES.items()
                                            for key in keys.split()})
        page.check_quality(result["quality"], result["hosts"])
        cells = [c for g in result["matrix"].values() for src in g["inputs"] for c in src["cells"]]
        self.assertEqual((len(cells), sum("na" in c for c in cells), sum("case" in c for c in cells)), (111, 10, 31))
        self.assertEqual(len(format_matrix.jobs()), 70)
        for host in result["hosts"]:
            self.assertNotIn("qa", host)
            self.assertEqual(host["policy"], "installed")
            self.assertEqual([r["id"] for r in host["rows"]], list(range(1, 61)))
            self.assertEqual(set(host["extra"]), set(format_matrix.jobs()))
            all_rows = {str(r["id"]): r for r in host["rows"]}
            all_rows.update(host["extra"])
            for key, row in all_rows.items():
                with self.subTest(platform=host["id"], command=key):
                    self.assertNotIn("error", row)
                    if row.get("route") == "delegated" or ("routes" in row and not row["routes"][1]):
                        self.assertIn(key, result["issues"])
                        self.assertFalse(set(row) - {"id", "routes", "route", "optIn"})
                    else:
                        page.check_times(row, host["runs"], key)
                        self.assertIsInstance(row["issues"], list)


if __name__ == "__main__":
    unittest.main()
