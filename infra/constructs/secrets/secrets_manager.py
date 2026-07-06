from __future__ import annotations

from typing import Any

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    RemovalPolicy,
    aws_kms as kms,
    aws_secretsmanager as secretsmanager,
)
from constructs import Construct

class RuntimeConfigSecretConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: Any,
        region: str,
        config_bucket_name: str,
        chat_history_table_name: str,
        supervisor_runtime_arn: str,
        metadata_runtime_arn: str,
        cloudtrail_runtime_arn: str,
        cloudwatch_runtime_arn: str,
        vpcflow_runtime_arn: str,
        secrets_key: kms.IKey,
        knowledge_base_id: str = "",
        guardrail_id: str = "",
        guardrail_version: str = "DRAFT",

        allowed_origins: str = "",
        jwt_issuer: str = "",
        jwt_allowed_clients: str = "",
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        runtime_config: dict[str, str] = {
            "AWS_REGION": region,
            "BEDROCK_MODEL_ID": config.BEDROCK_MODEL_ID,
            "MODEL_ID": config.BEDROCK_MODEL_ID,
            "BEDROCK_EMBED_MODEL_ID": config.BEDROCK_EMBED_MODEL_ID,
            "PORT": str(config.AGENTCORE_PORT),
            "S3_BUCKET_NAME": config_bucket_name,
            "S3_CONFIG_KEY": config.S3_CONFIG_KEY,
            "CHAT_HISTORY_TABLE_NAME": chat_history_table_name,
            "CHAT_HISTORY_TTL_SECONDS": str(config.CHAT_HISTORY_TTL_SECONDS),
            "SUPERVISOR_RUNTIME_ARN": supervisor_runtime_arn,
            "METADATA_RUNTIME_ARN": metadata_runtime_arn,
            "CLOUDTRAIL_RUNTIME_ARN": cloudtrail_runtime_arn,
            "CLOUDWATCH_RUNTIME_ARN": cloudwatch_runtime_arn,
            "VPCFLOW_RUNTIME_ARN": vpcflow_runtime_arn,
            "KNOWLEDGE_BASE_ID": knowledge_base_id,
            "GUARDRAIL_ID": guardrail_id,
            "GUARDRAIL_VERSION": guardrail_version,
            "RCA_ALLOWED_ORIGINS": allowed_origins,

            "RCA_JWT_ISSUER": jwt_issuer,
            "RCA_JWT_ALLOWED_CLIENTS": jwt_allowed_clients,
        }
        secret_string = cdk.Stack.of(self).to_json_string(runtime_config)

        self.secret = secretsmanager.CfnSecret(
            self,
            "RuntimeConfigSecret",
            name=config.RUNTIME_CONFIG_SECRET_NAME,
            description="AgentCore runtime env JSON including guardrail ID and version",
            secret_string=secret_string,
            kms_key_id=secrets_key.key_arn,
        )
        self.secret.apply_removal_policy(RemovalPolicy.RETAIN)

        CfnOutput(
            self,
            "RuntimeConfigSecretArn",
            value=self.secret.ref,
            export_name="RcaBotRuntimeConfigSecretArn",
        )

    @property
    def secret_arn(self) -> str:
        return self.secret.ref
