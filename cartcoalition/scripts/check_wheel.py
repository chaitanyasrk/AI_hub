"""Cross-check the bundle schema, built wheel metadata and isolated executable output."""

import configparser
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import jsonschema_rs
import yaml


def check(scratch: Path, reports: Path) -> None:
    project = Path(__file__).resolve().parents[1]
    bundle = yaml.safe_load((project / "databricks.yml").read_text())
    jsonschema_rs.validate(json.loads((scratch / "schema.json").read_text()), bundle)
    job = bundle["resources"]["jobs"]["evaluate_quotes"]
    (task,) = job["tasks"]
    (environment,) = job["environments"]
    if task["environment_key"] != environment["environment_key"]:
        raise ValueError("Wheel task references a missing environment")
    (wheel_path,) = environment["spec"]["dependencies"]
    with ZipFile(scratch / wheel_path) as wheel:
        (metadata_path,) = (
            name for name in wheel.namelist() if name.endswith(".dist-info/entry_points.txt")
        )
        entrypoints = configparser.ConfigParser()
        entrypoints.read_string(wheel.read(metadata_path).decode())
    spec = task["python_wheel_task"]
    if (
        spec["package_name"] != "cartcoalition"
        or entrypoints["console_scripts"][spec["entry_point"]] != "cartcoalition.cli:main"
    ):
        raise ValueError("Bundle task does not select the packaged benchmark")
    report = json.loads((reports / "evaluation.json").read_text())
    if spec["parameters"] != ["bench"] or (report["cases"], report["cases_covering_truth"]) != (
        41,
        41,
    ):
        raise ValueError("Packaged benchmark failed the quote replay check")
    example = json.loads((reports / "partial.json").read_text())
    if (
        example["next_replay"]["active"] != ["volume", "term"]
        or example["net_change_cents"] != -11000
    ):
        raise ValueError("Packaged audit failed its sample replay")


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]))
