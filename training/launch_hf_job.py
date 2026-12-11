"""Launch (and follow) an HF Jobs run replicating the proven v0 Halo job.

Inspects the previous successful job (6b1c3ffe83f78225c49d9324) for its exact
image and flavor, then launches training/eval with the bootstrap script
embedded as the command, env pinned to the frozen dataset revision, and
HF_TOKEN passed as a job secret. Polls until terminal state and fails loudly
if the job errors; on completion verifies the expected output repo exists.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

from huggingface_hub import HfApi

PREVIOUS_JOB = "6b1c3ffe83f78225c49d9324"
FALLBACK_IMAGE = "nvcr.io/nvidia/pytorch:26.03-py3"
FALLBACK_FLAVOR = "h200"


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
    api = HfApi(token=token)

    image, flavor = FALLBACK_IMAGE, FALLBACK_FLAVOR
    try:
        previous = api.inspect_job(job_id=PREVIOUS_JOB)
        print("previous job:", json.dumps(
            {"image": previous.image, "flavor": str(previous.flavor),
             "status": str(previous.status)}, default=str), flush=True)
        if previous.image:
            image = previous.image
        if previous.flavor:
            flavor = previous.flavor
    except Exception as error:
        print(f"WARNING: could not inspect previous job ({type(error).__name__}); "
              f"using fallback image/flavor {image}/{flavor}", flush=True)

    bootstrap = args.bootstrap.read_text(encoding="utf-8")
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

    for poll in range(args.max_polls):
        info = api.inspect_job(job_id=job.id)
        status = str(info.status).lower()
        print(f"poll {poll}: status={status}", flush=True)
        if "complete" in status or "success" in status:
            break
        if any(word in status for word in ("error", "fail", "timeout", "cancel")):
            tail = list(api.fetch_job_logs(job_id=job.id))[-60:]
            print("\n".join(tail), flush=True)
            sys.exit(f"HF job ended with status {status}")
        time.sleep(args.poll_seconds)
    else:
        sys.exit("polling exhausted before terminal state")

    tail = list(api.fetch_job_logs(job_id=job.id))[-40:]
    print("--- job log tail ---")
    print("\n".join(tail), flush=True)

    if args.verify_repo:
        if args.verify_type == "model":
            info = api.model_info(args.verify_repo)
        else:
            info = api.dataset_info(args.verify_repo)
        files = [s.rfilename for s in (info.siblings or [])]
        print(f"verified output {args.verify_repo} sha={info.sha} files={files}", flush=True)
        if args.verify_type == "model" and "adapter_model.safetensors" not in files:
            sys.exit("adapter weights missing from output repo — not a successful run")
    print("HF_JOB_OK")


if __name__ == "__main__":
    main()
