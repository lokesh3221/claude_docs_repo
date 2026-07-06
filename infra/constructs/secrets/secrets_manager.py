"""Secrets Manager construct — stores all AgentCore / frontend runtime config."""

from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import CfnOutput, Stack, aws_secretsmanager as secretsmanager
from constructs import Construct


class FrontendConfigSecretConstruct(Construct):
    """Creates a Secrets Manager secret holding every env var the AgentCore
    container and frontend need at runtime.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config,
        knowledge_base_id: str,
        ticket_classification_api_url: str,
        ticket_classification_api_key: str,
        sessions_table_name: str,
        cognito_user_pool_id: str,
        cognito_client_id: str,
        websocket_url: str = "",
        config_bucket_name: str = "",
        customer_details_api_url: str = "",
        customer_details_api_key: str = "",
        crm_token_url: str = "",
        crm_case_url: str = "",
        crm_client_id: str = "",
        crm_client_secret: str = "",
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        stack = Stack.of(self)
        region = stack.region

        taxonomy_uri = ""
        if config_bucket_name:
            taxonomy_uri = f"s3://{config_bucket_name}/customers/{config.CUSTOMER_ID}/taxonomy.yaml"

        secret_string_keys = {
            "BRAND_NAME": config.BRAND_NAME,
            "MODEL_ID": config.BEDROCK_AGENT_MODEL_ID,
            "AWS_REGION": region,
            "KNOWLEDGE_BASE_ID": knowledge_base_id,
            "KB_NUM_RESULTS": config.KB_NUM_RESULTS,
            "TICKET_CLASSIFICATION_API_URL": ticket_classification_api_url,
            "TICKET_CLASSIFICATION_API_KEY": ticket_classification_api_key,
            "CUSTOMER_DETAILS_API_URL": customer_details_api_url,
            "CUSTOMER_DETAILS_API_KEY": customer_details_api_key,
            "CRM_TOKEN_URL": crm_token_url,
            "CRM_CASE_URL": crm_case_url,
            "CRM_CLIENT_ID": crm_client_id,
            "CRM_CLIENT_SECRET": crm_client_secret,
            "SPRINKLR_TOKEN_URL": crm_token_url,
            "SPRINKLR_CASE_URL": crm_case_url,
            "SPRINKLR_CLIENT_ID": crm_client_id,
            "SPRINKLR_CLIENT_SECRET": crm_client_secret,
            "SESSIONS_TABLE_NAME": sessions_table_name,
            "SESSION_TIMEOUT_SECONDS": config.SESSION_TIMEOUT_SECONDS,
            "COGNITO_USER_POOL_ID": cognito_user_pool_id,
            "COGNITO_CLIENT_ID": cognito_client_id,
            "PORT": config.AGENTCORE_PORT,
            "CUSTOMER_ID": config.CUSTOMER_ID,
            "CRM_TYPE": config.CRM_TYPE,
            "PROFILE_TYPE": config.PROFILE_TYPE,
            "ORDER_PROVIDER": "mock" if config.CRM_TYPE not in ("none", "") else "none",
            "CONFIG_BUCKET": config_bucket_name,
            "TAXONOMY_S3_URI": taxonomy_uri,
            "VITE_COGNITO_REGION": region,
            "VITE_COGNITO_USER_POOL_ID": cognito_user_pool_id,
            "VITE_COGNITO_CLIENT_ID": cognito_client_id,
            "VITE_TICKET_API_URL": ticket_classification_api_url,
            "VITE_TICKET_API_KEY": ticket_classification_api_key,
            "VITE_WEBSOCKET_BASE_URL": websocket_url,
            "VITE_BRAND_NAME": config.BRAND_NAME,
            "VITE_APP_TITLE": config.APP_TITLE,
            "VITE_FOOTER_TEXT": config.FOOTER_TEXT,
        }

        json_entries = [
            cdk.Fn.join("", ['"FEATURE_FLAGS":', config.FEATURE_FLAGS_JSON]),
            cdk.Fn.join("", ['"VITE_SESSION_FIELDS":', config.SESSION_FIELDS_JSON]),
        ]
        string_entries = [
            cdk.Fn.join("", ['"', k, '":"', v, '"'])
            for k, v in secret_string_keys.items()
        ]
        secret_json = cdk.Fn.join("", [
            "{",
            cdk.Fn.join(",", string_entries + json_entries),
            "}",
        ])

        self.secret = secretsmanager.Secret(
            self,
            "FrontendConfigSecret",
            secret_name=config.SECRETS_MANAGER_FRONTEND_CONFIG_NAME,
            description=f"AgentCore / frontend runtime configuration for {config.BRAND_NAME}",
            secret_string_value=cdk.SecretValue.unsafe_plain_text(secret_json),
            removal_policy=cdk.RemovalPolicy.DESTROY,
        )

        self.secret_arn = self.secret.secret_arn
        self.secret_name = config.SECRETS_MANAGER_FRONTEND_CONFIG_NAME

        CfnOutput(self, "FrontendConfigSecretArn", value=self.secret.secret_arn)
        CfnOutput(self, "FrontendConfigSecretName", value=self.secret_name)
