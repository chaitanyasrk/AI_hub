"""Check a ClausePath report in a separately provisioned Ragas environment."""

import asyncio
import json
import math
import os
import sys
from importlib.metadata import version
from pathlib import Path


async def main():
    os.environ["RAGAS_DO_NOT_TRACK"] = "true"
    from ragas import SingleTurnSample
    from ragas.metrics import IDBasedContextPrecision, IDBasedContextRecall

    report = json.loads(Path(sys.argv[1]).read_text())
    precision, recall = IDBasedContextPrecision(), IDBasedContextRecall()
    verified = {}
    for mode, details in report["modes"].items():
        verified[mode] = {}
        for case in details["cases"]:
            sample = SingleTurnSample(
                user_input=case["user_input"],
                retrieved_context_ids=case["retrieved_context_ids"],
                reference_context_ids=case["reference_context_ids"],
            )
            scores = {}
            for name, metric in (("precision", precision), ("recall", recall)):
                value = await metric.single_turn_ascore(sample)
                measured = None if math.isnan(value) else value
                if measured != case[name]:
                    raise ValueError(f"{mode}/{case['case']} {name}: {measured} != {case[name]}")
                scores[name] = measured
            verified[mode][case["case"]] = scores
    print(
        json.dumps(
            {"ragas": version("ragas"), "limit": report["limit"], "scores": verified},
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
