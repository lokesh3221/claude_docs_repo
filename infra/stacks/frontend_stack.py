from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    CustomResource,
    Duration,
    RemovalPolicy,
    Stack,
    aws_iam as iam,
    aws_lambda as lambda_,
    aws_logs as logs,
)
from constructs import Construct

import config
from infra.constructs.frontend.cloudfront import ReactFrontendConstruct
from infra.stacks.auth_stack import AuthStack
from infra.stacks.compute_stack import ComputeStack

class FrontendStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        compute: ComputeStack,
        auth: AuthStack,
        foundation,
        stage: str,
        web_acl_arn: str | None = None,
        env: cdk.Environment,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            termination_protection=(stage == "prod"),
            cross_region_references=True,
            env=env,
        )

        self.add_dependency(compute)

        self._frontend = ReactFrontendConstruct(
            self,
            "ReactFrontend",
            config=config,
            stage=stage,
            region=self.region,
            user_pool_id=auth.user_pool_id,
            user_pool_client_id=auth.user_pool_client_id,
            identity_pool_id=auth.identity_pool_id,
            supervisor_runtime_arn=compute.supervisor_runtime_arn,
            supervisor_endpoint_arn=compute.supervisor_endpoint_arn,
            extras_key=foundation.kms.extras_key,
            logs_key=foundation.kms.logs_key,
            web_acl_arn=web_acl_arn,
        )

        origins_fn_logs = logs.LogGroup(
            self,
            "RuntimeOriginsFnLogs",
            retention=logs.RetentionDays.THREE_MONTHS,
            removal_policy=RemovalPolicy.DESTROY,
            encryption_key=foundation.kms.logs_key,
        )

        origins_role = iam.Role(
            self,
            "RuntimeOriginsRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
        )
        origins_fn_logs.grant_write(origins_role)
        origins_role.add_to_policy(
            iam.PolicyStatement(
                actions=["secretsmanager:GetSecretValue", "secretsmanager:PutSecretValue"],
                resources=[compute.runtime_config_secret_arn],
            )
        )
        foundation.kms.secrets_key.grant_encrypt_decrypt(origins_role)

        origins_fn = lambda_.Function(
            self,
            "RuntimeOriginsFn",
            runtime=lambda_.Runtime.PYTHON_3_14,
            handler="handler.handler",
            code=lambda_.Code.from_asset("infra/lambda/runtime_secret_origins"),
            timeout=Duration.seconds(30),
            memory_size=128,
            reserved_concurrent_executions=1,
            tracing=lambda_.Tracing.ACTIVE,
            role=origins_role,
            log_group=origins_fn_logs,
        )

        CustomResource(
            self,
            "RuntimeAllowedOrigins",
            service_token=origins_fn.function_arn,
            properties={
                "SecretArn": compute.runtime_config_secret_arn,
                "AllowedOrigins": self._frontend.cloudfront_url,
            },
        )

        CfnOutput(
            self,
            "FrontendUrl",
            value=self._frontend.cloudfront_url,
            export_name="RcaBotFrontendUrl",
        )

    @property
    def cloudfront_url(self) -> str:
        return self._frontend.cloudfront_url
