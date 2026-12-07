"""Every night, crawl a site and run the pages whose text changed through qaechi-batch.

1. `crawl_site` runs `qaechi-batch crawl` in this task: pages within the spec's scope and their
   linked attachments are saved to the object store, and a manifest with each page's URL
   (`sourceUrl`) and a fingerprint of its visible text is written next to them. A crawl over the
   same `out` folder asks with If-None-Match / If-Modified-Since, so unchanged pages are not
   downloaded again.
2. `parse_pages` runs that manifest with `incremental`: documents whose fingerprint and request
   are the same as at their last success are skipped, so only new and changed pages are parsed.
   Every result keeps the page URL, and every value where on the page it came from.

The default spec crawls the qaechi-stack sample site (start the stack with the `lake` and
`sample-site` profiles). For your own site, put a spec next to this file and pass its path as
`spec`. Check that you may crawl it first: terms of use, robots.txt, copyright, personal data.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.sdk import Param, dag, task
from airflow.sdk.exceptions import AirflowFailException
from qaechi_batch_operator import QaechiBatchRunOperator

RUN_ID = "{{ params.run_id or 'crawl-' ~ ds_nodash }}"


@dag(
    schedule="0 3 * * *",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    tags=["qaechi", "batch", "crawl"],
    render_template_as_native_obj=True,
    params={
        "spec": Param("/opt/airflow/dags/crawl/sample-site.yaml", type="string",
                      description="Crawl spec (YAML or JSON) on the Airflow worker"),
        "out": Param("s3://qaechi-docs/crawl/", type="string",
                     description="Where pages are saved; the same folder every night"),
        "source_root": Param("s3://qaechi-docs", type="string",
                             description="The parser workers' source root (QAECHI_BATCH_SOURCE_ROOT)"),
        "fail_threshold": Param(0.05, type="number", minimum=0, maximum=1,
                                description="Share of failed documents above which the task fails"),
        "run_id": Param("", type="string", pattern=r"^([A-Za-z0-9][A-Za-z0-9._-]{0,99})?$",
                        description="Empty: crawl-<logical date>"),
    },
    doc_md=__doc__,
)
def qaechi_site_crawl():
    @task(execution_timeout=timedelta(hours=2))
    def crawl_site(spec: str, out: str, source_root: str, run_id: str) -> dict:
        # qaechi-batch[crawl,s3]: the crawler, and boto3 with QAECHI_S3_ENDPOINT_URL and the AWS_*
        # credentials from the environment.
        from qaechi.batch.crawl import crawl, load_crawl_spec

        manifest = f"{source_root.rstrip('/')}/manifests/{run_id}.jsonl"
        stats = crawl(load_crawl_spec(spec), out, manifest, source_root=source_root).to_json()
        print(f"crawl: {stats}")
        if not stats["pages"] + stats["attachments"]:
            raise AirflowFailException(f"nothing saved: {stats}")
        return {"manifest": manifest, **stats}

    crawled = crawl_site(spec="{{ params.spec }}", out="{{ params.out }}",
                         source_root="{{ params.source_root }}", run_id=RUN_ID)

    run = QaechiBatchRunOperator(
        task_id="parse_pages",
        manifest="{{ ti.xcom_pull(task_ids='crawl_site')['manifest'] }}",
        run_id=RUN_ID,
        run_name="site crawl {{ ds }}",
        spec={"incremental": True, "failThreshold": "{{ params.fail_threshold }}"},
        poll_interval=timedelta(seconds=30),
        execution_timeout=timedelta(hours=8),
    )
    crawled >> run

    @task
    def after_run(summary: dict) -> None:
        # Your next step: refresh a search index from the new rows, or post the summary to a channel.
        print(f"run {summary['runId']}: {summary['counts']}, report {summary['reportUri']}")

    after_run(run.output)


qaechi_site_crawl()
