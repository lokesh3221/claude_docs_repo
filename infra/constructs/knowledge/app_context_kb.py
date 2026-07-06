from __future__ import annotations

from typing import Any

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    RemovalPolicy,
    aws_bedrock as bedrock,
    aws_iam as iam,
    aws_kms as kms,
    aws_s3 as s3,
    aws_s3vectors as s3vectors,
)
from constructs import Construct

class AppContextKnowledgeBaseConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        stage: str,
        config: Any,
        config_bucket: s3.IBucket,
        data_key: kms.IKey,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        is_prod = stage == "prod"
        account = cdk.Aws.ACCOUNT_ID
        region = cdk.Aws.REGION

        vector_bucket_name = cdk.Fn.join(
            "-", [config.S3_VECTORS_BUCKET_NAME_PREFIX, account]
        )

        self.vector_bucket = s3vectors.CfnVectorBucket(
            self,
            "VectorBucket",
            vector_bucket_name=vector_bucket_name,
            encryption_configuration=s3vectors.CfnVectorBucket.EncryptionConfigurationProperty(
                sse_type="aws:kms",
                kms_key_arn=data_key.key_arn,
            ),
        )

        self.vector_index = s3vectors.CfnIndex(
            self,
            "VectorIndex",
            vector_bucket_name=vector_bucket_name,
            index_name=config.S3_VECTORS_INDEX_NAME,
            data_type="float32",
            dimension=config.BEDROCK_EMBED_DIM,
            distance_metric="cosine",
            metadata_configuration=s3vectors.CfnIndex.MetadataConfigurationProperty(
                non_filterable_metadata_keys=[
                    "AMAZON_BEDROCK_TEXT",
                    "AMAZON_BEDROCK_METADATA",
                ],
            ),
        )
        self.vector_index.add_dependency(self.vector_bucket)

        embed_model_arn = (
            f"arn:aws:bedrock:{region}::foundation-model/"
            f"{config.BEDROCK_EMBED_MODEL_ID}"
        )

        self.kb_role = iam.Role(
            self,
            "KnowledgeBaseRole",
            role_name=cdk.Fn.join("-", [config.KB_NAME, "role"])[:64],
            assumed_by=iam.ServicePrincipal(
                "bedrock.amazonaws.com",
                conditions={
                    "StringEquals": {
                        "aws:SourceAccount": account,
                    },
                    "ArnLike": {
                        "aws:SourceArn": f"arn:aws:bedrock:{region}:{account}:knowledge-base/*",
                    },
                },
            ),
            description="Bedrock Knowledge Base role for S3 config and S3 Vectors read-only access",
        )

        self.kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject"],
                resources=[f"{config_bucket.bucket_arn}/{config.KB_CONFIG_PREFIX}*"],
                conditions={
                    "StringEquals": {"aws:ResourceAccount": account}
                },
            )
        )
        self.kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:ListBucket"],
                resources=[config_bucket.bucket_arn],
                conditions={
                    "StringLike": {"s3:prefix": [f"{config.KB_CONFIG_PREFIX}*"]},
                    "StringEquals": {"aws:ResourceAccount": account},
                },
            )
        )
        data_key.grant_encrypt_decrypt(self.kb_role)

        self.kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeModel"],
                resources=[embed_model_arn],
            )
        )

        vector_bucket_arn = self.vector_bucket.attr_vector_bucket_arn
        index_arn = self.vector_index.attr_index_arn
        s3vectors_arn_prefix = cdk.Fn.join(
            "/", [f"arn:aws:s3vectors:{region}:{account}:bucket", vector_bucket_name]
        )

        self.kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "s3vectors:CreateIndex",
                    "s3vectors:DescribeIndex",
                    "s3vectors:GetIndex",
                    "s3vectors:PutVectors",
                    "s3vectors:QueryVectors",
                    "s3vectors:GetVectors",
                    "s3vectors:ListVectors",
                    "s3vectors:GetVectorBucket",
                    "s3vectors:ListIndexes",
                ],
                resources=[
                    vector_bucket_arn,
                    cdk.Fn.join("/", [s3vectors_arn_prefix, "index/*"]),
                    index_arn,
                ],
            )
        )

        self.knowledge_base = bedrock.CfnKnowledgeBase(
            self,
            "KnowledgeBase",
            name=config.KB_NAME,
            description="RCA Bot service catalog (app_context.yaml) via S3 Vectors",
            role_arn=self.kb_role.role_arn,
            knowledge_base_configuration=bedrock.CfnKnowledgeBase.KnowledgeBaseConfigurationProperty(
                type="VECTOR",
                vector_knowledge_base_configuration=bedrock.CfnKnowledgeBase.VectorKnowledgeBaseConfigurationProperty(
                    embedding_model_arn=embed_model_arn,
                    embedding_model_configuration=bedrock.CfnKnowledgeBase.EmbeddingModelConfigurationProperty(
                        bedrock_embedding_model_configuration=bedrock.CfnKnowledgeBase.BedrockEmbeddingModelConfigurationProperty(
                            dimensions=config.BEDROCK_EMBED_DIM,
                        )
                    ),
                ),
            ),
            storage_configuration=bedrock.CfnKnowledgeBase.StorageConfigurationProperty(
                type="S3_VECTORS",
                s3_vectors_configuration=bedrock.CfnKnowledgeBase.S3VectorsConfigurationProperty(
                    vector_bucket_arn=vector_bucket_arn,
                    index_arn=index_arn,
                ),
            ),
        )
        self.knowledge_base.node.add_dependency(self.vector_index)
        default_policy = self.kb_role.node.try_find_child("DefaultPolicy")
        if default_policy is not None:
            self.knowledge_base.node.add_dependency(default_policy)

        if is_prod:
            self.knowledge_base.apply_removal_policy(RemovalPolicy.RETAIN)

        self.data_source = bedrock.CfnDataSource(
            self,
            "ConfigDataSource",
            name=config.KB_DATA_SOURCE_NAME,
            knowledge_base_id=self.knowledge_base.attr_knowledge_base_id,
            data_deletion_policy="RETAIN" if is_prod else "DELETE",
            data_source_configuration=bedrock.CfnDataSource.DataSourceConfigurationProperty(
                type="S3",
                s3_configuration=bedrock.CfnDataSource.S3DataSourceConfigurationProperty(
                    bucket_arn=config_bucket.bucket_arn,
                    inclusion_prefixes=[config.KB_CONFIG_PREFIX],
                ),
            ),
            vector_ingestion_configuration=bedrock.CfnDataSource.VectorIngestionConfigurationProperty(
                chunking_configuration=bedrock.CfnDataSource.ChunkingConfigurationProperty(
                    chunking_strategy="FIXED_SIZE",
                    fixed_size_chunking_configuration=bedrock.CfnDataSource.FixedSizeChunkingConfigurationProperty(
                        max_tokens=512,
                        overlap_percentage=20,
                    ),
                )
            ),
            server_side_encryption_configuration=bedrock.CfnDataSource.ServerSideEncryptionConfigurationProperty(
                kms_key_arn=data_key.key_arn,
            ),
        )
        self.data_source.node.add_dependency(self.knowledge_base)

        CfnOutput(
            self,
            "KnowledgeBaseId",
            value=self.knowledge_base.attr_knowledge_base_id,
            export_name="RcaBotKnowledgeBaseId",
        )
        CfnOutput(
            self,
            "KnowledgeBaseDataSourceId",
            value=self.data_source.attr_data_source_id,
            export_name="RcaBotKnowledgeBaseDataSourceId",
        )

    @property
    def knowledge_base_id(self) -> str:
        return self.knowledge_base.attr_knowledge_base_id

    @property
    def data_source_id(self) -> str:
        return self.data_source.attr_data_source_id
