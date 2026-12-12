"""Quality-gate tests: deterministic verifier, template dedup/quota, eval parsing."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from build_curriculum import build as build_curriculum_file  # noqa: E402
from evaluate import denylist_status, parse_completion  # noqa: E402
from pipeline import build as pipeline_build  # noqa: E402
from pipeline import digest, normalized_prompt_tokens, template_hash, token_jaccard  # noqa: E402
from verify_curriculum import verify_row  # noqa: E402


def curriculum_rows():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "curriculum"
        build_curriculum_file(out)
        return [json.loads(line) for line in (out / "candidates.jsonl").read_text().splitlines()]


class DeterministicVerifierTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = curriculum_rows()
        cls.curriculum = [r for r in cls.rows if r["source_id"] == "original-curriculum"]

    def test_every_curriculum_row_recomputes(self):
        failures = [(r["id"], verify_row(r)) for r in self.curriculum if verify_row(r)[0] is not True]
        self.assertEqual(failures, [], failures[:5])

    def test_narration_corruption_is_caught(self):
        row = next(r for r in self.curriculum if r["family"] == "arithmetic-mean")
        answer = row["narration"].split("exact mean is ")[1].rstrip(".")
        corrupted = dict(row, narration=row["narration"].replace(answer, "999"))
        status, _ = verify_row(corrupted)
        self.assertIs(status, False)

    def test_caption_corruption_is_caught(self):
        row = next(r for r in self.curriculum if r["family"] == "stack-lifo")
        corrupted_code = row["code"].replace("Pop returns", "Pop returns ZZZ", 1)
        status, _ = verify_row(dict(row, code=corrupted_code))
        self.assertIs(status, False)

    def test_pilot_rows_are_not_applicable_not_failed(self):
        pilot = next(r for r in self.rows if r["source_id"] == "original-pilot")
        status, _ = verify_row(pilot)
        self.assertIsNone(status)


class TemplateTest(unittest.TestCase):
    def test_same_skeleton_different_data_same_hash(self):
        rows = [r for r in curriculum_rows() if r["family"] == "arithmetic-mean"]
        hashes = {template_hash(r["code"]) for r in rows}
        self.assertEqual(len(hashes), 1)

    def test_alt_template_has_different_hash(self):
        rows = curriculum_rows()
        base = {template_hash(r["code"]) for r in rows if r["family"] == "comparison-search" and "alt" not in r["id"]}
        alt = {template_hash(r["code"]) for r in rows if "alt" in r["id"]}
        self.assertTrue(base.isdisjoint(alt))

    def test_normalized_prompt_near_duplicate_detected(self):
        benchmark = [json.loads(l) for l in (ROOT / "benchmark.jsonl").read_text().splitlines()]
        near = benchmark[0]["prompt"].replace("A-B=4, A-C=1, C-B=2 and B-D=1", "A-B=9, A-C=2, C-B=5 and B-D=3")
        score = token_jaccard(normalized_prompt_tokens(near),
                              normalized_prompt_tokens(benchmark[0]["prompt"]))
        self.assertGreaterEqual(score, 0.85)


class PipelineGateTest(unittest.TestCase):
    def test_fake_perfect_evidence_still_caps_templates(self):
        rows = curriculum_rows()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            cand = tmp / "candidates.jsonl"
            cand.write_text("".join(json.dumps(r) + "\n" for r in rows))
            renders, reviews = [], []
            for r in rows:
                video = hashlib.sha256(r["id"].encode()).hexdigest()
                renders.append({"id": r["id"], "fingerprint": digest(r), "success": True,
                                "duration_seconds": float(r["target_seconds"]), "video_sha256": video})
                reviews.append({"id": r["id"], "fingerprint": digest(r), "video_sha256": video,
                                "correctness": True, "layout": True, "pedagogy": True,
                                "narration_alignment": True})
            for name, data in (("renders.jsonl", renders), ("reviews.jsonl", reviews)):
                (tmp / name).write_text("".join(json.dumps(d) + "\n" for d in data))
            args = SimpleNamespace(candidates=cand, splits=ROOT / "splits.jsonl",
                                   sources=ROOT / "sources.jsonl", benchmark=ROOT / "benchmark.jsonl",
                                   renders=tmp / "renders.jsonl", reviews=tmp / "reviews.jsonl",
                                   out=tmp / "out", max_per_template=4)
            pipeline_build(args)
            summary = json.loads((tmp / "out" / "summary.json").read_text())
            self.assertEqual(summary["status"].get("deterministic_failed", 0), 0)
            self.assertGreater(summary["status"].get("template_quota", 0), 0)
            # Expected: per (family, skeleton) bucket cap of 4, plus unique pilots.
            from collections import Counter as _Counter
            from audit_labels import risks
            self.assertGreater(summary['status'].get('manual_review_required', 0), 0)
            buckets = _Counter((r["family"], template_hash(r["code"]))
                               for r in rows if r["source_id"] == "original-curriculum" and not any(risks(r)))
            expected = sum(min(4, c) for c in buckets.values()) + \
                sum(1 for r in rows if r["source_id"] == "original-pilot")
            self.assertEqual(summary["status"].get("accepted"), expected)

    def test_pilot_export_reproduces(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = SimpleNamespace(candidates=ROOT / "candidates.jsonl",
                                   splits=ROOT / "splits.jsonl", sources=ROOT / "sources.jsonl",
                                   benchmark=ROOT / "benchmark.jsonl",
                                   renders=ROOT / "pilot-run" / "renders.jsonl",
                                   reviews=ROOT / "pilot-run" / "reviews.jsonl",
                                   out=Path(tmp) / "out", max_per_template=4)
            pipeline_build(args)
            summary = json.loads((Path(tmp) / "out" / "summary.json").read_text())
            self.assertEqual(summary["status"], {"accepted": 4})


class FrameSamplingTest(unittest.TestCase):
    def test_step_aligned_fractions_cover_steps(self):
        from render_curriculum import frame_fractions
        rows = curriculum_rows()
        trace = next(r for r in rows if r["family"] == "stack-lifo" and r["source_id"] == "original-curriculum")
        fractions = frame_fractions(trace["code"], 15.0)
        self.assertEqual(len(fractions), 8)
        self.assertTrue(all(0.01 <= f <= 0.99 for f in fractions))
        self.assertEqual(fractions, sorted(fractions))
        # every step center (heading 0.65 + cycle 14.35/n) should have a nearby frame
        from verify_curriculum import _lesson_literal
        steps = len(_lesson_literal(trace["code"])[1])
        for k in range(steps):
            center = (0.65 + (k + 0.5) * (14.35 / steps)) / 15.0
            self.assertTrue(any(abs(f - center) < 0.03 for f in fractions),
                            f"step {k} center {center:.3f} not sampled in {fractions}")

    def test_vector_code_falls_back_to_defaults(self):
        from render_curriculum import DEFAULT_FRACTIONS, frame_fractions
        rows = curriculum_rows()
        vector_row = next(r for r in rows if r["family"] == "vector-addition" and r["source_id"] == "original-curriculum")
        self.assertEqual(frame_fractions(vector_row["code"], 15.0), list(DEFAULT_FRACTIONS))


class EvalParsingTest(unittest.TestCase):
    GOOD_CODE = "from manim import *\n\n\nclass Lesson(Scene):\n    def construct(self):\n        self.wait(1)\n"

    def completion(self, code):
        return json.dumps({"scene": "Lesson", "target_seconds": 15,
                           "narration": "One step.", "code": code})

    def test_good_completion_ok(self):
        parsed, status = parse_completion(self.completion(self.GOOD_CODE))
        self.assertEqual(status, "ok")
        self.assertIsNotNone(parsed)

    def test_denied_import_rejected(self):
        status = denylist_status(self.GOOD_CODE + "\nimport os\n")
        self.assertEqual(status, "denied_import")

    def test_wrong_scene_name_rejected(self):
        _, status = parse_completion(self.completion(self.GOOD_CODE.replace("class Lesson", "class Other")))
        self.assertEqual(status, "missing_scene_class")

    def test_no_json_rejected(self):
        _, status = parse_completion("here is your animation!")
        self.assertEqual(status, "no_json_object")


if __name__ == "__main__":
    unittest.main()
