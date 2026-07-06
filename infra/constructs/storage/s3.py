"""S3 buckets; event notifications attached lazily after Lambda fleet exists."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from aws_cdk import RemovalPolicy, aws_s3 as s3
from aws_cdk import aws_s3_deployment as s3deploy
from aws_cdk import aws_s3_notifications as s3n
from constructs import Construct

if TYPE_CHECKING:
    pass


class StorageBucketsConstruct(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.config = config
        self.buckets: dict[str, s3.Bucket] = {}

        self.knowledge_docs = s3.Bucket(
            self,
            "KnowledgeDocsBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=False,
            auto_delete_objects=True,
            removal_policy=RemovalPolicy.DESTROY,
        )
        self.buckets["knowledge_docs"] = self.knowledge_docs

        self.config_bucket = s3.Bucket(
            self,
            "CustomerConfigBucket",
            bucket_name=config.CONFIG_BUCKET_NAME,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=False,
            auto_delete_objects=True,
            removal_policy=RemovalPolicy.DESTROY,
        )
        self.buckets["config"] = self.config_bucket

        s3deploy.BucketDeployment(
            self,
            "KnowledgeBucketFolders",
            sources=[
                s3deploy.Source.json_data(
                    f"{config.BEDROCK_KB_S3_PREFIX}.keep", {}
                ),
                s3deploy.Source.json_data(
                    f"{config.S3_TICKET_CLASSIFICATION_PREFIX}.keep", {}
                ),
                s3deploy.Source.json_data(
                    f"{config.S3_TEXTBOT_KB_INPUT_PREFIX}.keep", {}
                ),
            ],
            destination_bucket=self.knowledge_docs,
            prune=False,
        )

    def attach_event_notifications(self, lambda_functions: dict[str, Any]) -> None:
        """Wire S3 → Lambda notifications after both storage and compute exist."""
        data_ingestion_fn = lambda_functions.get(self.config.FN_DATA_INGESTION)
        if data_ingestion_fn:
            self.knowledge_docs.add_event_notification(
                s3.EventType.OBJECT_CREATED_PUT,
                s3n.LambdaDestination(data_ingestion_fn),
                s3.NotificationKeyFilter(prefix=self.config.S3_TICKET_CLASSIFICATION_PREFIX),
            )

        textbot_fn = lambda_functions.get(self.config.FN_DATA_INGESTION_TEXTBOT)
        if textbot_fn:
            self.knowledge_docs.add_event_notification(
                s3.EventType.OBJECT_CREATED,
                s3n.LambdaDestination(textbot_fn),
                s3.NotificationKeyFilter(prefix=self.config.BEDROCK_KB_S3_PREFIX),
            )

        preprocessing_fn = lambda_functions.get(self.config.FN_DATA_INGESTION_TEXTBOT_PREPROCESSING)
        if preprocessing_fn:
            self.knowledge_docs.add_event_notification(
                s3.EventType.OBJECT_CREATED,
                s3n.LambdaDestination(preprocessing_fn),
                s3.NotificationKeyFilter(prefix=self.config.S3_TEXTBOT_KB_INPUT_PREFIX),
            )
