from __future__ import annotations

from typing import Any

import aws_cdk as cdk
from aws_cdk import RemovalPolicy, aws_iam as iam, aws_kms as kms, aws_s3 as s3
from constructs import Construct

class StorageBucketsConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        stage: str,
        config: Any,
        data_key: kms.IKey,
        logs_key: kms.IKey,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        is_prod = stage == "prod"

        self.log_bucket = s3.Bucket(
            self,
            "AccessLogBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            object_ownership=s3.ObjectOwnership.OBJECT_WRITER,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=True,
            removal_policy=RemovalPolicy.RETAIN if is_prod else RemovalPolicy.DESTROY,
            auto_delete_objects=(not is_prod),
            lifecycle_rules=[s3.LifecycleRule(expiration=cdk.Duration.days(400))],
        )

        self.flow_log_bucket = s3.Bucket(
            self,
            "FlowLogBucket",
            bucket_name=cdk.Fn.join(
                "-", [config.S3_FLOWLOGS_BUCKET_NAME_PREFIX, cdk.Aws.ACCOUNT_ID]
            ),
            encryption_key=logs_key,
            encryption=s3.BucketEncryption.KMS,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            enforce_ssl=True,
            versioned=True,
            removal_policy=RemovalPolicy.RETAIN if is_prod else RemovalPolicy.DESTROY,
            auto_delete_objects=(not is_prod),
            server_access_logs_bucket=self.log_bucket,
            server_access_logs_prefix="flow-logs-bucket/",
            lifecycle_rules=[
                s3.LifecycleRule(
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=cdk.Duration.days(90),
                        )
                    ]
                )
            ],
        )

        self.flow_log_bucket.add_to_resource_policy(
            iam.PolicyStatement(
                principals=[iam.ServicePrincipal("delivery.logs.amazonaws.com")],
                actions=["s3:PutObject"],
                resources=[f"{self.flow_log_bucket.bucket_arn}/AWSLogs/*"],
                conditions={
                    "StringEquals": {
                        "s3:x-amz-acl": "bucket-owner-full-control",
                        "aws:SourceAccount": cdk.Aws.ACCOUNT_ID,
                    }
                },
            )
        )
        self.flow_log_bucket.add_to_resource_policy(
            iam.PolicyStatement(
                principals=[iam.ServicePrincipal("delivery.logs.amazonaws.com")],
                actions=["s3:GetBucketAcl"],
                resources=[self.flow_log_bucket.bucket_arn],
                conditions={
                    "StringEquals": {
                        "aws:SourceAccount": cdk.Aws.ACCOUNT_ID,
                    }
                },
            )
        )

        _object_lock_retention = (
            s3.ObjectLockRetention.compliance(cdk.Duration.days(7))
            if is_prod
            else s3.ObjectLockRetention.governance(cdk.Duration.days(7))
        )
        self.config_bucket = s3.Bucket(
            self,
            "ConfigBucket",
            bucket_name=cdk.Fn.join(
                "-", [config.S3_CONFIG_BUCKET_NAME_PREFIX, cdk.Aws.ACCOUNT_ID]
            ),
            encryption_key=data_key,
            encryption=s3.BucketEncryption.KMS,
            versioned=True,
            object_lock_enabled=True,
            object_lock_default_retention=_object_lock_retention,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN if is_prod else RemovalPolicy.DESTROY,
            auto_delete_objects=False,
            server_access_logs_bucket=self.log_bucket,
            server_access_logs_prefix="config-bucket/",
        )
        self.config_bucket.enable_event_bridge_notification()

        self.config_bucket.add_to_resource_policy(
            iam.PolicyStatement(
                sid="DenyBypassGovernanceRetention",
                effect=iam.Effect.DENY,
                principals=[iam.AnyPrincipal()],
                actions=["s3:BypassGovernanceRetention"],
                resources=[f"{self.config_bucket.bucket_arn}/*"],
            )
        )

        self.config_bucket.add_to_resource_policy(
            iam.PolicyStatement(
                sid="DenyForeignAccountWrites",
                effect=iam.Effect.DENY,
                principals=[iam.AnyPrincipal()],
                actions=["s3:PutObject", "s3:DeleteObject"],
                resources=[f"{self.config_bucket.bucket_arn}/*"],
                conditions={
                    "StringNotEquals": {
                        "aws:PrincipalAccount": cdk.Aws.ACCOUNT_ID,
                    }
                },
            )
        )
