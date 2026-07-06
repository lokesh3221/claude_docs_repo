"""Bedrock Knowledge Base backed by Aurora PostgreSQL and S3 data source."""

from __future__ import annotations

from pathlib import Path

from aws_cdk import CfnOutput, CustomResource, Duration, Stack
from aws_cdk import aws_bedrock as bedrock
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as _lambda
from aws_cdk import custom_resources as cr
from constructs import Construct


_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_PSYCOPG_LAYER = _PROJECT_ROOT / "backend" / "lambdas" / "layers" / "psycopg_dependency.zip"
_DB_BOOTSTRAP_DIR = _PROJECT_ROOT / "backend" / "lambdas" / "zip_files" / "db-bootstrap"


class BedrockKnowledgeBaseConstruct(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, network, rds, storage, config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        stack = Stack.of(self)
        embed_model_arn = f"arn:aws:bedrock:{stack.region}::foundation-model/{config.BEDROCK_MODEL_ID}"
        bootstrap_security_group_names = [
            config.SG_DATA_INGESTION_NAME,
            config.SG_GENERAL_NAME,
        ]
        missing_security_groups = [
            name for name in bootstrap_security_group_names if name not in network.security_group_refs
        ]
        if missing_security_groups:
            available_security_groups = ", ".join(sorted(network.security_group_refs))
            missing_names = ", ".join(missing_security_groups)
            raise KeyError(
                "Missing Bedrock KB bootstrap security groups: "
                f"{missing_names}. Available security groups: {available_security_groups}"
            )

        bootstrap_layer = _lambda.LayerVersion(
            self,
            "BedrockKbBootstrapPsycopgLayer",
            code=_lambda.Code.from_asset(str(_PSYCOPG_LAYER)),
            compatible_runtimes=[_lambda.Runtime.PYTHON_3_12],
        )

        bootstrap_fn = _lambda.Function(
            self,
            "BedrockKbDbBootstrapFn",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="index.handler",
            code=_lambda.Code.from_asset(str(_DB_BOOTSTRAP_DIR)),
            timeout=Duration.minutes(5),
            memory_size=512,
            vpc=network.vpc,
            vpc_subnets=ec2.SubnetSelection(subnets=network.lambda_subnets),
            security_groups=[network.security_group_refs[name] for name in bootstrap_security_group_names],
            layers=[bootstrap_layer],
        )
        rds.db_secret.grant_read(bootstrap_fn)

        bootstrap_provider = cr.Provider(
            self,
            "BedrockKbDbBootstrapProvider",
            on_event_handler=bootstrap_fn,
        )
        bootstrap = CustomResource(
            self,
            "BedrockKbDbBootstrap",
            service_token=bootstrap_provider.service_token,
            properties={
                "SecretArn": rds.db_secret.secret_arn,
                "Host": rds.db_endpoint,
                "Port": str(rds.db_port),
                "DatabaseName": config.BEDROCK_KB_DATABASE_NAME,
                "AppDatabaseName": config.RDS_CONFIGS["CLUSTER"]["database_name"],
            },
        )
        # The cluster endpoint DNS only resolves once a writer instance is
        # healthy.  Force CloudFormation to finish the instance before
        # invoking the bootstrap Lambda.
        bootstrap.node.add_dependency(rds.db_instance)

        kb_role = iam.Role(
            self,
            "BedrockKnowledgeBaseRole",
            assumed_by=iam.ServicePrincipal("bedrock.amazonaws.com"),
        )
        kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeModel"],
                resources=[embed_model_arn],
            )
        )
        kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"],
                resources=[rds.db_secret.secret_arn],
            )
        )
        kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=["rds:DescribeDBClusters", "rds:DescribeDBInstances"],
                resources=["*"],
            )
        )
        kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "rds-data:ExecuteStatement",
                    "rds-data:BatchExecuteStatement",
                ],
                resources=[rds.cluster_arn],
            )
        )
        kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject", "s3:ListBucket"],
                resources=[
                    storage.knowledge_docs.bucket_arn,
                    storage.knowledge_docs.arn_for_objects("*"),
                ],
            )
        )

        self.knowledge_base = bedrock.CfnKnowledgeBase(
            self,
            "BedrockKnowledgeBase",
            name=config.BEDROCK_KNOWLEDGE_BASE_NAME,
            role_arn=kb_role.role_arn,
            knowledge_base_configuration=bedrock.CfnKnowledgeBase.KnowledgeBaseConfigurationProperty(
                type="VECTOR",
                vector_knowledge_base_configuration=bedrock.CfnKnowledgeBase.VectorKnowledgeBaseConfigurationProperty(
                    embedding_model_arn=embed_model_arn,
                ),
            ),
            storage_configuration=bedrock.CfnKnowledgeBase.StorageConfigurationProperty(
                type="RDS",
                rds_configuration=bedrock.CfnKnowledgeBase.RdsConfigurationProperty(
                    credentials_secret_arn=rds.db_secret.secret_arn,
                    database_name=config.BEDROCK_KB_DATABASE_NAME,
                    resource_arn=rds.cluster_arn,
                    table_name=config.BEDROCK_KB_TABLE_NAME,
                    field_mapping=bedrock.CfnKnowledgeBase.RdsFieldMappingProperty(
                        metadata_field=config.BEDROCK_KB_METADATA_FIELD,
                        primary_key_field=config.BEDROCK_KB_PRIMARY_KEY_FIELD,
                        text_field=config.BEDROCK_KB_TEXT_FIELD,
                        vector_field=config.BEDROCK_KB_VECTOR_FIELD,
                    ),
                ),
            ),
        )
        self.knowledge_base.node.add_dependency(bootstrap.node.default_child)

        self.data_source = bedrock.CfnDataSource(
            self,
            "BedrockKnowledgeBaseDataSource",
            knowledge_base_id=self.knowledge_base.attr_knowledge_base_id,
            name=config.BEDROCK_DATA_SOURCE_NAME,
            data_source_configuration=bedrock.CfnDataSource.DataSourceConfigurationProperty(
                type="S3",
                s3_configuration=bedrock.CfnDataSource.S3DataSourceConfigurationProperty(
                    bucket_arn=storage.knowledge_docs.bucket_arn,
                    inclusion_prefixes=[config.BEDROCK_KB_S3_PREFIX],
                ),
            ),
        )
        self.data_source.node.add_dependency(self.knowledge_base)

        self.knowledge_base_id = self.knowledge_base.attr_knowledge_base_id
        self.data_source_id = self.data_source.attr_data_source_id

        CfnOutput(self, "BedrockKnowledgeBaseId", value=self.knowledge_base_id)
        CfnOutput(self, "BedrockKnowledgeBaseDataSourceId", value=self.data_source_id)
