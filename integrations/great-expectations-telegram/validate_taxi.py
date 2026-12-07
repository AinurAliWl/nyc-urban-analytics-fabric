import argparse
from pathlib import Path

import great_expectations as gx
import pandas as pd
from great_expectations import expectations as gxe


DEFAULT_CSV = (
    Path(__file__).resolve().parent / "data" / "fact_taxi_daily_2024_02.csv"
)


def quality_report(csv_path: Path) -> tuple[bool, str]:
    data = pd.read_csv(csv_path, sep=None, engine="python", encoding="utf-8-sig")

    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas(name="taxi_exports")
    asset = source.add_dataframe_asset(name="fact_taxi_daily")
    batch = asset.add_batch_definition_whole_dataframe("csv_export")

    suite = context.suites.add(gx.ExpectationSuite(name="taxi_daily_quality"))
    for expectation in (
        gxe.ExpectTableRowCountToBeBetween(
            min_value=1, meta={"label": "Export contains rows"}
        ),
        gxe.ExpectColumnValuesToNotBeNull(
            column="date_key", meta={"label": "Dates are present"}
        ),
        gxe.ExpectColumnValuesToNotBeNull(
            column="pickup_location_id", meta={"label": "Pickup zones are present"}
        ),
        gxe.ExpectCompoundColumnsToBeUnique(
            column_list=["date_key", "pickup_location_id"],
            meta={"label": "Each date and pickup zone is unique"},
        ),
        gxe.ExpectColumnValuesToNotBeNull(
            column="trip_count", meta={"label": "Trip counts are present"}
        ),
        gxe.ExpectColumnValuesToBeBetween(
            column="trip_count",
            min_value=1,
            meta={"label": "Trip counts are positive"},
        ),
    ):
        suite.add_expectation(expectation)

    validation = context.validation_definitions.add(
        gx.ValidationDefinition(name="check_taxi_export", data=batch, suite=suite)
    )
    result = validation.run(
        batch_parameters={"dataframe": data},
        result_format={"result_format": "BASIC"},
    )

    lines = [
        f"Data quality report: {csv_path.name}",
        f"Rows: {len(data):,}",
        f"Passed: {result.statistics['successful_expectations']}/{len(result.results)}",
    ]
    for check in result.results:
        label = check.expectation_config.meta["label"]
        status = "PASS" if check.success else "FAIL"
        line = f"{status} - {label}"
        unexpected_count = check.result.get("unexpected_count")
        if not check.success and unexpected_count is not None:
            line += f" ({unexpected_count} unexpected rows)"
        lines.append(line)

    return result.success, "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", type=Path, nargs="?", default=DEFAULT_CSV)
    args = parser.parse_args()
    passed, report = quality_report(args.csv_path)
    print(report)
    raise SystemExit(0 if passed else 1)