from __future__ import annotations

from pathlib import Path

import aws_cdk as cdk
import constructs
from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_bedrockagentcore as bedrockagentcore
from aws_cdk import aws_ecr_assets as ecr_assets
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_notifications as s3n

import config
from infra.constructs.api.ticket_platform_api import TicketPlatformApiConstruct
from infra.constructs.compute.lambda_fleet import LambdaFleetConstruct
from infra.constructs.secrets.secrets_manager import FrontendConfigSecretConstruct
from infra.cdk_utils import _require_context
from infra.stacks.ai_stack import AIStack, _agentcore_safe_name
from infra.stacks.auth_stack import AuthStack
from infra.stacks.foundation_stack import FoundationStack

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_AGENTCORE_DIR = _PROJECT_ROOT / "backend" / "agentcore"


class ComputeStack(Stack):
    """Lambda fleet, API Gateway, Secrets Manager config, and AgentCore runtime."""

    def __init__(
        self,
        scope: constructs.Construct,
        construct_id: str,
        *,
        foundation: FoundationStack,
        auth: AuthStack,
        ai: AIStack,
        stage: str,
        env: cdk.Environment,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            termination_protection=(stage == "prod"),
            env=env,
        )

        self.add_dependency(ai)

        fleet = LambdaFleetConstruct(
            self,
            "Lambda",
            vpc=foundation.network.vpc,
            lambda_subnets=foundation.network.lambda_subnets,
            subnet_lookup=foundation.network.subnet_refs,
            rds_secret=foundation.rds.db_secret,
            dynamodb_tables=foundation.dynamo.tables,
            config=config,
            rds_host=foundation.rds.db_endpoint,
            s3_buckets=foundation.storage.buckets,
            security_groups=foundation.network.security_group_refs,
            cognito_user_pool_id=auth.user_pool_id,
            cognito_client_id=auth.user_pool_client_id,
            knowledge_base_id=ai.knowledge_base_id,
            data_source_id=ai.data_source_id,
            agentcore_runtime_arn="",
            agentcore_runtime_endpoint="",
        )
        self._lambda_functions = fleet.lambda_functions

        config_bucket = foundation.storage.buckets["config"]
        for fn_name in (
            config.FN_TICKET_CLASSIFICATION,
            config.FN_DATA_INGESTION_TEXTBOT_PREPROCESSING,
        ):
            fn = fleet.lambda_functions.get(fn_name)
            if fn:
                config_bucket.grant_read(fn)

        imported_bucket = s3.Bucket.from_bucket_name(
            self,
            "ImportedKnowledgeDocsBucket",
            foundation.storage.knowledge_docs.bucket_name,
        )

        data_ingestion_fn = fleet.lambda_functions.get(config.FN_DATA_INGESTION)
        if data_ingestion_fn:
            imported_bucket.add_event_notification(
                s3.EventType.OBJECT_CREATED_PUT,
                s3n.LambdaDestination(data_ingestion_fn),
                s3.NotificationKeyFilter(prefix=config.S3_TICKET_CLASSIFICATION_PREFIX),
            )

        textbot_fn = fleet.lambda_functions.get(config.FN_DATA_INGESTION_TEXTBOT)
        if textbot_fn:
            imported_bucket.add_event_notification(
                s3.EventType.OBJECT_CREATED,
                s3n.LambdaDestination(textbot_fn),
                s3.NotificationKeyFilter(prefix=config.BEDROCK_KB_S3_PREFIX),
            )

        preprocessing_fn = fleet.lambda_functions.get(config.FN_DATA_INGESTION_TEXTBOT_PREPROCESSING)
        if preprocessing_fn:
            imported_bucket.add_event_notification(
                s3.EventType.OBJECT_CREATED,
                s3n.LambdaDestination(preprocessing_fn),
                s3.NotificationKeyFilter(prefix=config.S3_TEXTBOT_KB_INPUT_PREFIX),
            )

        api = TicketPlatformApiConstruct(
            self,
            "TicketPlatformApi",
            lambda_functions=fleet.lambda_functions,
            config=config,
            cognito_user_pool=auth.user_pool,
        )
        self._ticket_api_url = api.ticket_api_url
        self._ticket_api_key = api.ticket_api_key_value
        self._ws_ticket_url = api.ws_ticket_url

        frontend_secret = FrontendConfigSecretConstruct(
            self,
            "FrontendConfigSecret",
            config=config,
            knowledge_base_id=ai.knowledge_base_id,
            ticket_classification_api_url=api.ticket_api_url,
            ticket_classification_api_key=api.ticket_api_key_value,
            websocket_url=api.ws_ticket_url,
            sessions_table_name=foundation.dynamo.tables[config.CHATBOT_CHAT_HISTORY_TABLE].table_name,
            cognito_user_pool_id=auth.user_pool_id,
            cognito_client_id=auth.user_pool_client_id,
            config_bucket_name=foundation.storage.buckets["config"].bucket_name,
            customer_details_api_url=_require_context(self.node, "profileApiUrl")
            or _require_context(self.node, "customerDetailsApiUrl"),
            customer_details_api_key=_require_context(self.node, "profileApiKey")
            or _require_context(self.node, "customerDetailsApiKey"),
            crm_token_url=_require_context(self.node, "crmTokenUrl")
            or _require_context(self.node, "sprinklrTokenUrl"),
            crm_case_url=_require_context(self.node, "crmCaseUrl")
            or _require_context(self.node, "sprinklrCaseUrl"),
            crm_client_id=_require_context(self.node, "crmClientId")
            or _require_context(self.node, "sprinklrClientId"),
            crm_client_secret=_require_context(self.node, "crmClientSecret")
            or _require_context(self.node, "sprinklrClientSecret"),
        )

        docker_image = ecr_assets.DockerImageAsset(
            self,
            "AgentCoreImage",
            directory=str(_AGENTCORE_DIR),
            platform=ecr_assets.Platform.LINUX_ARM64,
        )

        exec_role = iam.Role(
            self,
            "AgentCoreExecRole",
            role_name=f"{config.CHATBOT_PREFIX}-agentcore-exec",
            assumed_by=iam.CompositePrincipal(
                iam.ServicePrincipal("bedrock-agentcore.amazonaws.com"),
                iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            ),
        )

        exec_role.add_to_policy(iam.PolicyStatement(
            actions=["ecr:GetAuthorizationToken"],
            resources=["*"],
        ))
        docker_image.repository.grant_pull(exec_role)

        exec_role.add_to_policy(iam.PolicyStatement(
            actions=["secretsmanager:GetSecretValue"],
            resources=[
                frontend_secret.secret_arn,
                foundation.rds.db_secret.secret_arn,
            ],
        ))

        exec_role.add_to_policy(iam.PolicyStatement(
            actions=[
                "bedrock:InvokeModel",
                "bedrock:InvokeModelWithResponseStream",
                "bedrock:Retrieve",
                "bedrock:RetrieveAndGenerate",
            ],
            resources=[
                f"arn:aws:bedrock:*::foundation-model/*",
                f"arn:aws:bedrock:{self.region}:{self.account}:inference-profile/*",
                f"arn:aws:bedrock:{self.region}:{self.account}:knowledge-base/*",
            ],
        ))

        for table in foundation.dynamo.tables.values():
            table.grant_read_write_data(exec_role)

        foundation.storage.buckets["config"].grant_read(exec_role)

        agentcore_env = {
            "RUNTIME_CONFIG_SECRET_ID": frontend_secret.secret_arn,
            "AWS_REGION": self.region,
        }

        runtime = bedrockagentcore.CfnRuntime(
            self,
            "AgentCoreRuntime",
            agent_runtime_name=_agentcore_safe_name(config.AGENTCORE_RUNTIME_NAME),
            agent_runtime_artifact=bedrockagentcore.CfnRuntime.AgentRuntimeArtifactProperty(
                container_configuration=bedrockagentcore.CfnRuntime.ContainerConfigurationProperty(
                    container_uri=docker_image.image_uri,
                )
            ),
            role_arn=exec_role.role_arn,
            network_configuration=bedrockagentcore.CfnRuntime.NetworkConfigurationProperty(
                network_mode="PUBLIC",
            ),
            protocol_configuration="HTTP",
            environment_variables=agentcore_env,
            description=f"{config.BRAND_NAME} chatbot agent (managed by CDK)",
        )
        runtime.node.add_dependency(frontend_secret.secret)
        default_policy = exec_role.node.try_find_child("DefaultPolicy")
        if default_policy is not None:
            runtime.node.add_dependency(default_policy)

        endpoint = bedrockagentcore.CfnRuntimeEndpoint(
            self,
            "AgentCoreRuntimeEndpoint",
            agent_runtime_id=runtime.attr_agent_runtime_id,
            name=_agentcore_safe_name(config.AGENTCORE_RUNTIME_NAME, suffix="_ep"),
        )
        endpoint.node.add_dependency(runtime)

        runtime_arn = runtime.attr_agent_runtime_arn
        endpoint_arn = endpoint.attr_agent_runtime_endpoint_arn
        CfnOutput(self, "AgentCoreRuntimeArn", value=runtime_arn)
        CfnOutput(self, "AgentCoreRuntimeEndpointArn", value=endpoint_arn)

        if config.FN_WS_HANDLER in fleet.lambda_functions:
            ws_handler = fleet.lambda_functions[config.FN_WS_HANDLER]
            ws_handler.add_environment("AGENTCORE_RUNTIME_ARN", runtime_arn)
            ws_handler.add_environment("AGENTCORE_RUNTIME_ENDPOINT", endpoint_arn)
            ws_handler.add_to_role_policy(
                iam.PolicyStatement(
                    actions=["bedrock-agentcore:InvokeAgentRuntime"],
                    resources=[runtime_arn],
                )
            )
        if config.FN_WS_CONNECT in fleet.lambda_functions:
            fleet.lambda_functions[config.FN_WS_CONNECT].add_environment(
                "AGENTCORE_RUNTIME_ARN", runtime_arn,
            )


    @property
    def ticket_api_url(self) -> str:
        return self._ticket_api_url

    @property
    def ticket_api_key(self) -> str:
        return self._ticket_api_key

    @property
    def ws_ticket_url(self) -> str:
        return self._ws_ticket_url
