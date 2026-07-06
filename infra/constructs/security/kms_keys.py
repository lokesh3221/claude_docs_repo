
from __future__ import annotations

from typing import Any

import aws_cdk as cdk
from aws_cdk import RemovalPolicy, aws_iam as iam, aws_kms as kms
from constructs import Construct

class KmsKeysConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: Any,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        account = cdk.Aws.ACCOUNT_ID
        region = cdk.Aws.REGION

        def _base_statements() -> list[iam.PolicyStatement]:
            return [
                iam.PolicyStatement(
                    sid="AllowAccountRoot",
                    effect=iam.Effect.ALLOW,
                    principals=[iam.AccountRootPrincipal()],
                    actions=["kms:*"],
                    resources=["*"],
                ),
            ]

        def _service_grant(service: str, *, sid: str) -> iam.PolicyStatement:
            return iam.PolicyStatement(
                sid=sid,
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal(service)],
                actions=[
                    "kms:Encrypt",
                    "kms:Decrypt",
                    "kms:ReEncrypt*",
                    "kms:GenerateDataKey*",
                    "kms:CreateGrant",
                    "kms:DescribeKey",
                ],
                resources=["*"],
            )

        def _bedrock_logs_grant() -> iam.PolicyStatement:
            return iam.PolicyStatement(
                sid="AllowBedrockInvocationLogs",
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal("bedrock.amazonaws.com")],
                actions=["kms:GenerateDataKey"],
                resources=["*"],
                conditions={
                    "StringEquals": {
                        "aws:SourceAccount": account,
                    },
                    "ArnLike": {
                        "aws:SourceArn": f"arn:aws:bedrock:{region}:{account}:*",
                    },
                },
            )

        def _make_key(
            key_id: str,
            alias: str,
            description: str,
            extra_statements: list[iam.PolicyStatement] | None = None,
        ) -> kms.Key:
            statements = _base_statements()
            if extra_statements:
                statements.extend(extra_statements)

            key = kms.Key(
                self,
                key_id,
                description=description,
                enable_key_rotation=True,
                removal_policy=RemovalPolicy.RETAIN,
                pending_window=cdk.Duration.days(30),
                policy=iam.PolicyDocument(statements=statements),
            )
            kms.Alias(
                self,
                f"{key_id}Alias",
                alias_name=f"alias/{alias}",
                target_key=key,
                removal_policy=RemovalPolicy.RETAIN,
            )
            return key

        self.data_key = _make_key(
            "DataKey",
            config.KMS_DATA_KEY_ALIAS,
            "RCA Bot data key for DynamoDB, S3 config, vectors, and KB data",
            [
                _service_grant("dynamodb.amazonaws.com", sid="AllowDynamoDB"),
                _service_grant("s3.amazonaws.com", sid="AllowS3"),
                _service_grant(
                    "indexing.s3vectors.amazonaws.com",
                    sid="AllowS3VectorsIndexing",
                ),
            ],
        )
        self.secrets_key = _make_key(
            "SecretsKey",
            config.KMS_SECRETS_KEY_ALIAS,
            "RCA Bot secrets key for Secrets Manager",
            [
                _service_grant(
                    "secretsmanager.amazonaws.com",
                    sid="AllowSecretsManager",
                ),
            ],
        )
        self.logs_key = _make_key(
            "LogsKey",
            config.KMS_LOGS_KEY_ALIAS,
            "RCA Bot logs key for CloudWatch Logs and S3 access or flow logs",
            [
                _service_grant(
                    f"logs.{region}.amazonaws.com",
                    sid="AllowCloudWatchLogs",
                ),
                _bedrock_logs_grant(),
                iam.PolicyStatement(
                    sid="AllowS3LogDelivery",
                    effect=iam.Effect.ALLOW,
                    principals=[
                        iam.ServicePrincipal("logging.s3.amazonaws.com"),
                        iam.ServicePrincipal("delivery.logs.amazonaws.com"),
                    ],
                    actions=[
                        "kms:Encrypt",
                        "kms:Decrypt",
                        "kms:ReEncrypt*",
                        "kms:GenerateDataKey*",
                        "kms:DescribeKey",
                    ],
                    resources=["*"],
                    conditions={
                        "StringEquals": {
                            "aws:SourceAccount": account,
                        }
                    },
                ),
                iam.PolicyStatement(
                    sid="AllowCloudTrail",
                    effect=iam.Effect.ALLOW,
                    principals=[iam.ServicePrincipal("cloudtrail.amazonaws.com")],
                    actions=[
                        "kms:GenerateDataKey*",
                        "kms:Decrypt",
                        "kms:DescribeKey",
                    ],
                    resources=["*"],
                    conditions={
                        "StringEquals": {
                            "aws:SourceAccount": account,
                        },
                        "ArnLike": {
                            "aws:SourceArn": (
                                f"arn:aws:cloudtrail:{region}:{account}:trail/"
                                f"{config.CLOUDTRAIL_TRAIL_NAME}"
                            ),
                        },
                    },
                ),
            ],
        )

        self.sns_key = _make_key(
            "SnsKey",
            config.KMS_SNS_KEY_ALIAS,
            "RCA Bot SNS/SQS key for the KB ingest DLQ and ops-alerts topic",
            [
                _service_grant("sns.amazonaws.com", sid="AllowSNS"),
            ],
        )
        self.extras_key = _make_key(
            "ExtrasKey",
            config.KMS_EXTRAS_KEY_ALIAS,
            "RCA Bot extras key for ECR repos, Lambda env vars, and misc",
            [
                _service_grant("ecr.amazonaws.com", sid="AllowECR"),
            ],
        )
