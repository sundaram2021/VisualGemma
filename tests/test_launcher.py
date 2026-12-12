import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from training import launch_hf_job as launcher


SHA = "a" * 40
DATA = Path(__file__).resolve().parents[1] / "dataset-v1"


def repo(sha, *names, private=True):
    return NS(sha=sha, private=private, siblings=[NS(rfilename=name) for name in names])


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api.dataset_info.return_value = repo(
            SHA, "manifest.json", "train.jsonl", "benchmark.jsonl",
            "training/sft.yaml", "training/train_visualgemma.py")

        def download(dataset, name, *, revision, repo_type):
            self.assertEqual((dataset, revision, repo_type), ("org/data", SHA, "dataset"))
            return DATA / name

        self.api.hf_hub_download.side_effect = download
        self.before = repo("old", ".gitattributes")
        self.after = repo("new", "adapter_model.safetensors", "adapter_config.json")
        self.api.model_info.side_effect = [self.before, self.after]
        self.api.inspect_job.side_effect = [OSError(), NS(status=NS(stage="COMPLETED"))]
        self.api.run_job.return_value.id = "new-job"
        self.output = io.StringIO()

    def launch(self, *extra, revision=SHA):
        argv = ["launcher", "--dataset", "org/data", "--revision", revision,
                "--adapter", "org/model", "--poll-seconds", "0", *extra]
        hub = NS(HfApi=Mock(return_value=self.api))
        with patch.dict(sys.modules, huggingface_hub=hub), patch.object(sys, "argv", argv), \
                patch.object(launcher.os, "environ", {"HF_TOKEN": "mock-only"}), \
                redirect_stdout(self.output), redirect_stderr(self.output):
            launcher.main()

    def test_training_order_and_secret_isolation(self):
        self.launch("--verify-repo", "org/model")
        self.api.dataset_info.assert_called_once_with("org/data", revision=SHA)
        self.api.create_repo.assert_called_once_with("org/model", repo_type="model", private=True, exist_ok=False)
        calls = [c[0] for c in self.api.method_calls]
        self.assertLess(calls.index("create_repo"), calls.index("model_info"))
        self.assertLess(calls.index("model_info"), calls.index("run_job"))
        params = self.api.run_job.call_args.kwargs
        self.assertEqual(params["env"]["VG_DATA_REVISION"], SHA)
        self.assertNotIn("HF_TOKEN", params["env"])
        self.assertEqual(params["secrets"], {"HF_TOKEN": "mock-only"})
        self.assertNotIn("mock-only", self.output.getvalue())
        self.assertIn("HF_JOB_OK", self.output.getvalue())

    def test_unpinned_or_mismatched_revision(self):
        with self.assertRaises(SystemExit):
            self.launch(revision="main")
        self.api.dataset_info.assert_not_called()
        self.api.dataset_info.return_value.sha = "b" * 40
        with self.assertRaisesRegex(SystemExit, "SHA"):
            self.launch()
        self.api.create_repo.assert_not_called()
        self.api.run_job.assert_not_called()

    def test_bad_checksum(self):
        self.api.hf_hub_download.side_effect = [DATA / "manifest.json", DATA / "benchmark.jsonl"]
        with self.assertRaisesRegex(SystemExit, "checksum"):
            self.launch()
        self.api.create_repo.assert_not_called()
        self.api.run_job.assert_not_called()

    def test_destination_conflict(self):
        self.api.create_repo.side_effect = FileExistsError()
        with self.assertRaises(FileExistsError):
            self.launch()
        self.api.run_job.assert_not_called()

    def test_public_or_populated_destination(self):
        self.api.model_info.side_effect = [repo("old", private=False), self.after]
        for _ in range(2):
            with self.assertRaisesRegex(SystemExit, "private and empty"):
                self.launch()
        self.api.run_job.assert_not_called()

    def test_stale_or_incomplete_output(self):
        for output in (repo("new", "adapter_model.safetensors"), self.after):
            self.after.sha = self.before.sha
            self.api.model_info.side_effect = [self.before, output]
            self.api.inspect_job.side_effect = [OSError(), NS(status="COMPLETED")]
            with self.assertRaisesRegex(SystemExit, "new private adapter"):
                self.launch()
        self.assertNotIn("HF_JOB_OK", self.output.getvalue())

    def test_poll_stage_ignores_message_and_retries_inspection(self):
        self.api.inspect_job.side_effect = [TimeoutError(), NS(status=NS(stage="RUNNING", message="success")),
                                            NS(status={"stage": "FAILED", "message": "complete"})]
        with redirect_stdout(self.output), self.assertRaisesRegex(SystemExit, "FAILED"):
            launcher.follow(self.api, "job", 3, 0)

    def test_nonterminal_exhaustion(self):
        self.api.inspect_job.side_effect = [NS(status="INCOMPLETE")]
        with redirect_stdout(self.output), self.assertRaisesRegex(SystemExit, "exhausted"):
            launcher.follow(self.api, "job", 1, 0)

    def test_eval_keeps_adapter_as_input(self):
        self.launch("--verify-type", "dataset", "--verify-repo", "org/eval", "--adapter-revision", SHA,
                    "--bootstrap", "training/bootstrap_eval.sh")
        self.api.create_repo.assert_not_called()
        self.api.model_info.assert_not_called()
        self.api.dataset_info.assert_called_once_with("org/eval")
        self.assertEqual(self.api.run_job.call_args.kwargs["env"]["VG_ADAPTER_REVISION"], SHA)
