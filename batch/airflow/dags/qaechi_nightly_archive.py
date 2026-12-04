"""Every night, run whatever is new in the archive folder through qaechi-batch.

The manifest is a folder (trailing "/"): the coordinator lists it and, with `incremental`, skips
documents whose bytes it already parsed in an earlier run. The run ID comes from the logical date,
so a retried or cleared task follows the same run instead of starting another one.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.sdk import Param, dag, task
from qaechi_batch_operator import QaechiBatchRunOperator


@dag(
    schedule="0 2 * * *",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    tags=["qaechi", "batch"],
    render_template_as_native_obj=True,
    params={
        "folder": Param("s3://qaechi-docs/archive/", type="string",
                        description="Folder the coordinator lists (s3://bucket/prefix/ or dir:/path/)"),
        "doc_type": Param("contract", type="string", description="docType for every document"),
    },
    doc_md=__doc__,
)
def qaechi_nightly_archive():
    run = QaechiBatchRunOperator(
        task_id="parse_archive",
        manifest="{{ params.folder }}",
        run_id="nightly-{{ ds_nodash }}",
        run_name="nightly archive {{ ds }}",
        spec={"defaults": {"docType": "{{ params.doc_type }}"}, "incremental": True,
              "failThreshold": 0.02, "retry": {"maxAttempts": 3}},
        poll_interval=timedelta(minutes=1),
        execution_timeout=timedelta(hours=8),
    )

    @task
    def after_run(summary: dict) -> None:
        # Your next step: refresh a search index from the new rows, or post the summary to a channel.
        print(f"run {summary['runId']}: {summary['counts']}, report {summary['reportUri']}")

    after_run(run.output)


qaechi_nightly_archive()
