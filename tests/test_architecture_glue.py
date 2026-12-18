"""--architecture deletes inventory glue and does not bridge across it."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules import graphmaker  # noqa: E402


def _tfdata():
    return {
        "provider_detection": {"primary_provider": "aws"},
        "meta_data": {
            "aws_iam_role_policy.app": {"type": "aws_iam_role_policy"},
            "aws_cloudwatch_metric_alarm.errors": {"type": "alarm"},
        },
        "graphdict": {
            "aws_lambda_function.app": [
                "aws_dynamodb_table.history",
                "aws_iam_role_policy.app",
            ],
            "aws_iam_role_policy.app": [
                "aws_dynamodb_table.history",
                "aws_s3_bucket.uploads",
            ],
            "aws_cloudwatch_metric_alarm.errors": ["aws_lambda_function.app"],
            "aws_group.aws_cloudwatch_metric_alarm": [
                "aws_cloudwatch_metric_alarm.errors"
            ],
            "aws_group.aws_lambda_function": ["aws_lambda_function.app"],
            "aws_dynamodb_table.history": [],
            "aws_s3_bucket.uploads": [],
            "aws_vpc.main": ["aws_lambda_function.app"],
        },
    }


def test_drop_architecture_glue_removes_inventory_without_bridging():
    tfdata = _tfdata()
    graphmaker.drop_architecture_glue(tfdata)
    graph = tfdata["graphdict"]

    assert "aws_iam_role_policy.app" not in graph
    assert "aws_cloudwatch_metric_alarm.errors" not in graph
    assert "aws_group.aws_cloudwatch_metric_alarm" not in graph
    assert "aws_iam_role_policy.app" not in tfdata["meta_data"]

    assert graph["aws_lambda_function.app"] == ["aws_dynamodb_table.history"]
    assert "aws_group.aws_lambda_function" in graph
    assert graph["aws_group.aws_lambda_function"] == ["aws_lambda_function.app"]
    assert "aws_s3_bucket.uploads" in graph
    assert "aws_vpc.main" in graph


def test_collapse_architecture_nodes_folds_lambdas_into_one():
    tfdata = _tfdata()
    tfdata["graphdict"]["aws_lambda_function.worker"] = ["aws_s3_bucket.uploads"]
    tfdata["graphdict"]["aws_group.aws_lambda_function"].append(
        "aws_lambda_function.worker"
    )
    graphmaker.collapse_architecture_nodes(tfdata)
    graph = tfdata["graphdict"]

    assert "aws_lambda_function.app" not in graph
    assert "aws_lambda_function.worker" not in graph
    assert "aws_group.aws_lambda_function" not in graph
    assert set(graph["aws_lambda_function.function"]) == {
        "aws_dynamodb_table.history",
        "aws_s3_bucket.uploads",
        "aws_iam_role_policy.app",
    }
    assert "aws_lambda_function.function" in graph["aws_cloudwatch_metric_alarm.errors"]
    assert "aws_dynamodb_table.history" in graph
