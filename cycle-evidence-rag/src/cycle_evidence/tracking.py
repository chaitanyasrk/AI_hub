import time

from mlflow.entities import Metric, Param, RunTag
from mlflow.tracking import MlflowClient


def log_benchmark(report: dict, uri: str, experiment_id: str) -> str:
    """Write aggregate counts and fixture fingerprints to an existing experiment."""
    client = MlflowClient(tracking_uri=uri)
    run = client.create_run(
        experiment_id=experiment_id, run_name="CycleEvidence retrieval comparison"
    )
    run_id = run.info.run_id
    try:
        now = int(time.time() * 1000)
        metrics = [
            Metric(f"{mode}.{name}", float(value), now, 0)
            for mode, values in report["modes"].items()
            for name, value in values.items()
            if name != "cases"
        ]
        params = [Param(key, report[key]) for key in ("archive_sha256", "labels_sha256")]
        client.log_batch(
            run_id,
            metrics=metrics,
            params=params,
            tags=[RunTag("dataset", "fictional-recurring-charges")],
        )
    except Exception:
        client.set_terminated(run_id, status="FAILED")
        raise
    client.set_terminated(run_id)
    return run_id
