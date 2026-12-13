"""Launch (and follow) an HF Jobs run replicating the proven v0 Halo job.

Inspects the previous successful job (6b1c3ffe83f78225c49d9324) for its exact
image and flavor, then launches training/eval with the bootstrap script
embedded as the command, env pinned to the frozen dataset revision, and
HF_TOKEN passed as a job secret. Polls until terminal state and fails loudly
if the job errors; on completion verifies the expected output repo exists.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

PREVIOUS_JOB = "6b1c3ffe83f78225c49d9324"
FALLBACK_IMAGE = "nvcr.io/nvidia/pytorch:26.03-py3"
FALLBACK_FLAVOR = "h200"
ADAPTER_FILES = {"adapter_model.safetensors", "adapter_config.json"}


def files(info):
    return {item.rfilename for item in info.siblings or []}


def check_training_data(api, dataset, revision):
    info = api.dataset_info(dataset, revision=revision)
    if info.sha != revision:
        sys.exit("HF did not resolve the pinned dataset SHA")
    required = {"manifest.json", "train.jsonl", "benchmark.jsonl",
                "training/train_visualgemma.py", "training/sft.yaml"}
    if required - files(info):
        sys.exit(f"Missing pinned dataset files: {sorted(required - files(info))}")

    def download(name):
        return Path(api.hf_hub_download(dataset, name, repo_type="dataset", revision=revision))

    manifest = json.loads(download("manifest.json").read_bytes())
    train = download("train.jsonl").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(train).hexdigest() != manifest.get("train_sha256"):
        sys.exit("Training checksum does not match manifest")
    rows = [json.loads(line) for line in train.splitlines() if line.strip()]
    families = manifest.get("training_families")
    if (len(rows) < 24 or len(rows) != manifest.get("accepted_rows")
            or not isinstance(families, list) or len(set(families)) < 6):
        sys.exit("Invalid manifest or insufficient training rows/families")
    prompts = {row["messages"][0]["content"].strip().casefold() for row in rows}
    if manifest.get('version') in ('v3-director','v2-reviewed','v4-grounded','v5-grounded','v6-grounded','v7-grounded','v8-grounded'):
        raw = download('validation.jsonl').read_bytes()
        validation = [json.loads(line) for line in raw.splitlines() if line.strip()]
        if (not validation or len(validation) != manifest['validation_rows']
                or hashlib.sha256(raw).hexdigest() != manifest['validation_sha256']
                or not all(r.get('family') for r in rows+validation)
                or {r['family'] for r in rows} != set(families)
                or (not manifest['version'].endswith('-grounded') and set(families).intersection(r['family'] for r in validation))
                or {r['lesson_id'] for r in rows}.intersection(r['lesson_id'] for r in validation)):
            sys.exit('Missing family or invalid held-out split')
    benchmark = [json.loads(line)["prompt"].strip().casefold()
                 for line in download("benchmark.jsonl").read_bytes().splitlines() if line.strip()]
    if not benchmark or len(benchmark) != manifest.get("benchmark_rows") or prompts.intersection(benchmark):
        sys.exit("Invalid benchmark count or training overlap")


def job_stage(status):
    stage = status.get("stage") if isinstance(status, dict) else getattr(status, "stage", status)
    return str(getattr(stage, "value", stage)).strip().upper().removeprefix("JOBSTAGE.")


def follow(api, job_id, max_polls, interval):
    for poll in range(max_polls):
        try:
            info = api.inspect_job(job_id=job_id)
        except Exception as error:
            print(f"poll {poll}: inspection failed ({type(error).__name__})", flush=True)
        else:
            stage = job_stage(info.status)
            print(f"poll {poll}: stage={stage}", flush=True)
            if stage in {"COMPLETED", "COMPLETE", "SUCCESS", "SUCCEEDED"}:
                return
            if stage in {"ERROR", "FAILED", "FAILURE", "TIMEOUT", "TIMED_OUT", "CANCELED", "CANCELLED", "STOPPED"}:
                sys.exit(f"HF job ended with stage {stage}")
        if poll + 1 < max_polls:
            time.sleep(interval)
    sys.exit("polling exhausted before terminal state")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, default=Path("training/bootstrap_halo.sh"))
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--adapter", required=True)
    parser.add_argument("--adapter-revision", default="")
    parser.add_argument("--verify-repo", default=None,
                        help="HF repo that must exist after the job (adapter or dataset)")
    parser.add_argument("--verify-type", default="model", choices=["model", "dataset"])
    parser.add_argument("--poll-seconds", type=int, default=60)
    parser.add_argument("--max-polls", type=int, default=150)
    args = parser.parse_args()

    token = os.environ.get("HF_TOKEN")
    if not token:
        sys.exit("HF_TOKEN secret is required")
    if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
        parser.error("--revision must be a full dataset commit SHA")
    if args.max_polls < 1 or args.poll_seconds < 0:
        parser.error("invalid polling limits")
    bootstrap = args.bootstrap.read_text(encoding="utf-8")
    if args.bootstrap.name == 'bootstrap_eval.sh':
        if not re.fullmatch(r'[0-9a-f]{40}', args.adapter_revision):
            parser.error('pin the evaluation adapter revision')
        bootstrap += "\npython - <<'VG_GENERATE'\n" + args.bootstrap.with_name('eval_on_hf.py').read_text(encoding='utf8') + '\nVG_GENERATE\n'
    from huggingface_hub import HfApi
    api = HfApi(token=token)
    if args.verify_type == "model":
        if args.verify_repo is not None and args.verify_repo != args.adapter:
            parser.error("model verification must target --adapter")
        check_training_data(api, args.dataset, args.revision)
        # Exclusive creation also prevents concurrent launches sharing a destination.
        api.create_repo(args.adapter, repo_type="model", private=True, exist_ok=False)
        before = api.model_info(args.adapter)
        if before.private is not True or before.siblings is None or files(before) - {".gitattributes"}:
            sys.exit("Adapter destination must be private and empty")

    image, flavor = FALLBACK_IMAGE, FALLBACK_FLAVOR
    try:
        previous = api.inspect_job(job_id=PREVIOUS_JOB)
        print("previous job:", json.dumps(
            {"image": previous.image, "flavor": str(previous.flavor),
             "status": job_stage(previous.status)}, default=str), flush=True)
        if previous.image:
            image = previous.image
        if previous.flavor:
            flavor = previous.flavor
    except Exception as error:
        print(f"WARNING: could not inspect previous job ({type(error).__name__}); "
              f"using fallback image/flavor {image}/{flavor}", flush=True)

    job = api.run_job(
        image=image,
        command=["bash", "-c", bootstrap],
        env={"VG_DATASET": args.dataset, "VG_DATA_REVISION": args.revision,
             "VG_ADAPTER": args.adapter, "VG_ADAPTER_REVISION": args.adapter_revision,
             "VG_UPLOAD": "1"},
        secrets={"HF_TOKEN": token},
        flavor=flavor,
        timeout=7200,
    )
    print(f"launched job id={job.id} flavor={flavor} image={image}", flush=True)

    follow(api, job.id, args.max_polls, args.poll_seconds)
    if args.verify_type == "model":
        info = api.model_info(args.adapter)
        if info.private is not True or not info.sha or info.sha == before.sha or not ADAPTER_FILES <= files(info):
            sys.exit("Missing new private adapter commit with weights and config")
        print(f"verified output {args.adapter} sha={info.sha}", flush=True)
    elif args.verify_repo:
        info = api.dataset_info(args.verify_repo)
        print(f"verified output {args.verify_repo} sha={info.sha} files={sorted(files(info))}", flush=True)
    print("HF_JOB_OK")


if __name__ == "__main__":
    main()
