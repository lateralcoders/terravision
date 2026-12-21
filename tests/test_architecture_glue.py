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


def test_bridge_reconnects_efs_and_sns_before_deleting_the_connector():
    tfdata = {
        "provider_detection": {"primary_provider": "aws"},
        "architecture": True,
        "meta_data": {
            "module.weaviate.aws_efs_file_system.this": {
                "tags": {"Name": "koshu-stable-weaviate-data"}
            },
            "aws_sns_topic.ses_email_events": {"name": "koshu-stable-ses-email-events"},
            "module.frontend.aws_route53_record.frontend": {
                "name": "askdanadental.ai",
                "type": "A",
            },
        },
        "graphdict": {
            "module.weaviate.aws_ecs_service.this": [
                "module.weaviate.aws_efs_mount_target.this"
            ],
            "module.weaviate.aws_efs_mount_target.this": [
                "module.weaviate.aws_efs_file_system.this",
                "module.weaviate.aws_security_group.efs",
            ],
            "module.weaviate.aws_efs_file_system.this": [],
            "module.weaviate.aws_security_group.efs": [],
            "aws_sesv2_configuration_set.email_events": [],
            "aws_sesv2_configuration_set_event_destination.sns": [
                "aws_sesv2_configuration_set.email_events",
                "aws_sns_topic.ses_email_events",
            ],
            "aws_sns_topic.ses_email_events": [],
            "module.frontend.aws_route53_record.frontend": [],
            "module.frontend.aws_route53_record.cert_validation": [],
        },
    }
    graphmaker.drop_architecture_glue(tfdata)
    graphmaker.label_architecture_nodes(tfdata)
    graph = tfdata["graphdict"]

    assert "module.weaviate.aws_efs_mount_target.this" not in graph
    assert (
        "module.weaviate.aws_efs_file_system.this"
        in graph["module.weaviate.aws_ecs_service.this"]
    )
    assert "aws_sesv2_configuration_set_event_destination.sns" not in graph
    ses_links = graph["aws_sesv2_configuration_set.email_events"]
    topic_links = graph["aws_sns_topic.ses_email_events"]
    assert (
        "aws_sns_topic.ses_email_events" in ses_links
        or "aws_sesv2_configuration_set.email_events" in topic_links
    )
    assert "module.frontend.aws_route53_record.cert_validation" not in graph
    labels = tfdata["annotations"]["update"]
    assert "askdanadental.ai" in labels["module.frontend.aws_route53_record.frontend"]["label"]
    assert "weaviate-data" in labels["module.weaviate.aws_efs_file_system.this"]["label"]
    assert "ses-email-events" in labels["aws_sns_topic.ses_email_events"]["label"]
