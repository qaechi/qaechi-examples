"""QaechiBatchRunOperator: start a qaechi-batch run, wait for it without holding a worker slot, and
fail the task when the run ends over its failThreshold.

Only `qaechi.batch.client.BatchClient` (pip install qaechi-batch, client only) and the Airflow Task
SDK are used: no provider package. The coordinator URL and token come from an Airflow connection
(default `qaechi_batch`), for example:

    AIRFLOW_CONN_QAECHI_BATCH='{"conn_type": "http", "host": "batch", "port": 3200, "password": "<token>"}'

Waiting is deferrable: between checks the task gives its slot back and Airflow's built-in
TimeDeltaTrigger wakes it again. The run ID is idempotent, so a retried task picks up the same run
instead of starting a second one.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from typing import Any

from airflow.providers.standard.triggers.temporal import TimeDeltaTrigger
from airflow.sdk import BaseHook, BaseOperator
from airflow.sdk.exceptions import AirflowFailException
from qaechi.batch.client import BatchClient
from qaechi.batch.models import FINAL_RUN_STATUSES


def batch_client(conn_id: str = "qaechi_batch") -> BatchClient:
    conn = BaseHook.get_connection(conn_id)
    host = conn.host or "127.0.0.1"
    url = host if "://" in host else f"{conn.schema or 'http'}://{host}"
    if conn.port:
        url = f"{url.rstrip('/')}:{conn.port}"
    return BatchClient(url, token=conn.password or "")


class QaechiBatchRunOperator(BaseOperator):
    """Submit `manifest` with `spec` as run `run_id`, then wait until it finishes.

    Returns (XCom) a summary: runId, status, counts, failedShare, errors by code and reportUri.
    """

    template_fields: Sequence[str] = ("manifest", "run_id", "run_name", "spec")
    template_fields_renderers = {"spec": "json"}
    ui_color = "#ffd84d"

    def __init__(self, *, manifest: str, run_id: str, spec: dict[str, Any] | None = None,
                 run_name: str | None = None, conn_id: str = "qaechi_batch",
                 poll_interval: timedelta = timedelta(seconds=30), **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.manifest, self.run_id, self.spec, self.run_name = manifest, run_id, spec or {}, run_name
        self.conn_id, self.poll_interval = conn_id, poll_interval

    def execute(self, context: Any) -> dict[str, Any]:
        with batch_client(self.conn_id) as batch:
            # Native rendering (render_template_as_native_obj) can turn "2019" into 2019.
            self.run_id = str(self.run_id)
            run = batch.submit(str(self.manifest), self.spec, run_id=self.run_id,
                               name=str(self.run_name) if self.run_name else None)
        self.log.info("run %s: %s, %d document(s) from %s", run.run_id, run.status, run.total, run.manifest)
        return self.check(context)

    def check(self, context: Any, event: Any = None) -> dict[str, Any]:
        with batch_client(self.conn_id) as batch:
            run = batch.get(self.run_id)
            if run.status not in FINAL_RUN_STATUSES:
                self.log.info("run %s: %s, %d/%d done%s", run.run_id, run.status, run.progress.done, run.total,
                              f", about {run.progress.eta_seconds} s left" if run.progress.eta_seconds else "")
                self.defer(trigger=TimeDeltaTrigger(self.poll_interval), method_name="check")
            report = batch.report(self.run_id)
        return self.finish(run, report)

    def finish(self, run: Any, report: dict[str, Any]) -> dict[str, Any]:
        summary = {"runId": run.run_id, "status": run.status, "total": run.total, "counts": run.counts,
                   "failedShare": report.get("failedShare"), "errors": report.get("errors", []),
                   "reportUri": run.report_uri}
        self.log.info("run %s: %s %s, failed %.2f%% (threshold %.2f%%)", run.run_id, run.status, run.counts,
                      100 * (summary["failedShare"] or 0), 100 * run.spec.fail_threshold)
        for e in summary["errors"]:
            self.log.info("  %6d  %s  %s", e["count"], e.get("errorCode") or "(no code)", e.get("example") or "")
        if not BatchClient.ok(run):
            # Not retried: the run already retried each document by error code. Fix the cause,
            # then clear the task, or call retry-failed on the run.
            raise AirflowFailException(f"qaechi-batch run {run.run_id} ended {run.status}"
                                       + (f": {run.error}" if run.error else ""))
        return summary
