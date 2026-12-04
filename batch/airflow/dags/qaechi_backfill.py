"""Backfill on demand: trigger with a manifest (or a folder) and the run's settings.

    airflow dags trigger qaechi_backfill \\
        -c '{"manifest": "s3://qaechi-docs/manifests/2019.jsonl", "doc_type": "invoice"}'

The task fails when more than `fail_threshold` of the documents failed for good; the log lists the
error codes, and the full report (JSON, CSV, HTML) is in the coordinator's QAECHI_BATCH_REPORT_URI.
Give `run_id` to follow up on a run you started before (the same ID never starts a second run).
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.sdk import Param, dag
from qaechi_batch_operator import QaechiBatchRunOperator


@dag(
    schedule=None,
    start_date=datetime(2026, 12, 1),
    catchup=False,
    tags=["qaechi", "batch"],
    render_template_as_native_obj=True,
    params={
        "manifest": Param(type="string", minLength=1,
                          description="JSONL or CSV manifest, or a folder ending in /: s3://..., dir:/..., or a path"),
        "doc_type": Param("contract", type="string", description="docType where a manifest row has none"),
        "fail_threshold": Param(0.02, type="number", minimum=0, maximum=1,
                                description="Share of failed documents above which the task fails"),
        "max_in_flight": Param(500, type="integer", minimum=1, description="Documents in the queue at once"),
        "run_id": Param("", type="string", pattern=r"^([A-Za-z0-9][A-Za-z0-9._-]{0,99})?$",
                        description="Empty: backfill-<time of this DAG run>"),
    },
    doc_md=__doc__,
)
def qaechi_backfill():
    QaechiBatchRunOperator(
        task_id="run_batch",
        manifest="{{ params.manifest }}",
        run_id="{{ params.run_id or 'backfill-' ~ dag_run.run_after.strftime('%Y%m%dT%H%M%S') }}",
        run_name="backfill {{ dag_run.run_id }}",
        spec={"defaults": {"docType": "{{ params.doc_type }}"},
              "failThreshold": "{{ params.fail_threshold }}",
              "maxInFlight": "{{ params.max_in_flight }}"},
        poll_interval=timedelta(seconds=15),
    )


qaechi_backfill()
