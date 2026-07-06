from __future__ import annotations

from pathlib import Path
from typing import Any

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    aws_cognito as cognito,
    aws_iam as iam,
    aws_kms as kms,
    aws_lambda as lambda_,
    aws_logs as logs,
    aws_secretsmanager as secretsmanager,
    custom_resources as cr,
)
from constructs import Construct

_LAMBDA_DIR = str(Path(__file__).resolve().parents[2] / "lambda" / "admin_user_password")

class CognitoConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: Any,
        stage: str,
        secrets_key: kms.IKey,
        logs_key: kms.IKey,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        is_prod = stage == "prod"

        self.admin_password_secret = secretsmanager.Secret(
            self,
            "AdminPasswordSecret",
            secret_name=config.COGNITO_ADMIN_SECRET_NAME,
            description="RCA Bot Cognito admin user password (auto-generated)",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                secret_string_template='{"username": "' + config.ADMIN_EMAIL + '"}',
                generate_string_key="password",
                password_length=24,
                exclude_punctuation=False,
                exclude_characters='"@/\\',
            ),
            encryption_key=secrets_key,
            removal_policy=RemovalPolicy.RETAIN if is_prod else RemovalPolicy.DESTROY,
        )

        self.user_pool = cognito.UserPool(
            self,
            "UserPool",
            user_pool_name=config.USER_POOL_NAME,
            self_sign_up_enabled=False,
            sign_in_aliases=cognito.SignInAliases(email=True),
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(required=True, mutable=True),
            ),
            password_policy=cognito.PasswordPolicy(
                min_length=14,
                require_uppercase=True,
                require_lowercase=True,
                require_digits=True,
                require_symbols=True,
            ),

            mfa=cognito.Mfa.REQUIRED,
            mfa_second_factor=cognito.MfaSecondFactor(sms=False, otp=True),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            standard_threat_protection_mode=cognito.StandardThreatProtectionMode.FULL_FUNCTION,
            feature_plan=cognito.FeaturePlan.PLUS,
            removal_policy=RemovalPolicy.RETAIN if is_prod else RemovalPolicy.DESTROY,
        )

        self.user_pool_client = self.user_pool.add_client(
            "AppClient",
            user_pool_client_name=config.USER_POOL_CLIENT_NAME,
            generate_secret=False,
            auth_flows=cognito.AuthFlow(
                user_srp=True,
                user_password=False,
            ),
            refresh_token_validity=Duration.days(30),
            access_token_validity=Duration.hours(1),
            id_token_validity=Duration.hours(1),
            enable_token_revocation=True,
            prevent_user_existence_errors=True,
        )

        admin_user = cognito.CfnUserPoolUser(
            self,
            "AdminUser",
            user_pool_id=self.user_pool.user_pool_id,
            username=config.ADMIN_EMAIL,
            message_action="SUPPRESS",
            user_attributes=[
                cognito.CfnUserPoolUser.AttributeTypeProperty(
                    name="email", value=config.ADMIN_EMAIL
                ),
                cognito.CfnUserPoolUser.AttributeTypeProperty(
                    name="email_verified", value="true"
                ),
            ],
        )

        set_pw_role = iam.Role(
            self,
            "SetPasswordRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
        )
        set_pw_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "logs:CreateLogGroup",
                    "logs:CreateLogStream",
                    "logs:PutLogEvents",
                ],
                resources=[
                    f"arn:aws:logs:{cdk.Aws.REGION}:{cdk.Aws.ACCOUNT_ID}:log-group:/aws/lambda/*"
                ],
            )
        )
        set_pw_role.add_to_policy(
            iam.PolicyStatement(
                actions=["cognito-idp:AdminSetUserPassword"],
                resources=[self.user_pool.user_pool_arn],
            )
        )

        set_pw_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "secretsmanager:GetSecretValue",
                    "secretsmanager:DescribeSecret",
                ],
                resources=[self.admin_password_secret.secret_arn],
            )
        )

        set_pw_role.add_to_policy(
            iam.PolicyStatement(
                actions=["kms:Decrypt", "kms:DescribeKey"],
                resources=[secrets_key.key_arn],
                conditions={
                    "StringEquals": {
                        "kms:ViaService": cdk.Fn.join(
                            ".",
                            ["secretsmanager", cdk.Aws.REGION, "amazonaws.com"],
                        )
                    }
                },
            )
        )

        set_pw_fn = lambda_.Function(
            self,
            "SetPasswordFn",
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="handler.handler",
            code=lambda_.Code.from_asset(_LAMBDA_DIR),
            timeout=Duration.seconds(60),
            role=set_pw_role,
            reserved_concurrent_executions=1,
            tracing=lambda_.Tracing.ACTIVE,

            log_group=logs.LogGroup(
                self,
                "SetPasswordFnLogs",
                retention=logs.RetentionDays.THREE_MONTHS,
                removal_policy=RemovalPolicy.DESTROY,
                encryption_key=logs_key,
            ),
            environment={
                "ADMIN_EMAIL": config.ADMIN_EMAIL,
                "USER_POOL_ID": self.user_pool.user_pool_id,
                "SECRET_ID": self.admin_password_secret.secret_name,
            },
        )

        set_pw_cr = cr.Provider(
            self,
            "SetPasswordProvider",
            on_event_handler=set_pw_fn,
        )
        set_pw_resource = cdk.CustomResource(
            self,
            "SetPasswordResource",
            service_token=set_pw_cr.service_token,
            properties={"UserPoolId": self.user_pool.user_pool_id},
        )
        set_pw_resource.node.add_dependency(admin_user)
        set_pw_resource.node.add_dependency(self.admin_password_secret)

        self.identity_pool = cognito.CfnIdentityPool(
            self,
            "IdentityPool",
            identity_pool_name=config.IDENTITY_POOL_NAME,
            allow_unauthenticated_identities=False,
            cognito_identity_providers=[
                cognito.CfnIdentityPool.CognitoIdentityProviderProperty(
                    client_id=self.user_pool_client.user_pool_client_id,
                    provider_name=self.user_pool.user_pool_provider_name,
                    server_side_token_check=True,
                )
            ],
        )

        self.auth_role = iam.Role(
            self,
            "IdentityPoolAuthRole",
            assumed_by=iam.FederatedPrincipal(
                "cognito-identity.amazonaws.com",
                conditions={
                    "StringEquals": {
                        "cognito-identity.amazonaws.com:aud": self.identity_pool.ref,
                    },
                    "ForAnyValue:StringLike": {
                        "cognito-identity.amazonaws.com:amr": "authenticated",
                    },
                },
                assume_role_action="sts:AssumeRoleWithWebIdentity",
            ),
        )

        unauth_role = iam.Role(
            self,
            "IdentityPoolUnauthRole",
            assumed_by=iam.FederatedPrincipal(
                "cognito-identity.amazonaws.com",
                conditions={
                    "StringEquals": {
                        "cognito-identity.amazonaws.com:aud": self.identity_pool.ref,
                    },
                    "ForAnyValue:StringLike": {
                        "cognito-identity.amazonaws.com:amr": "unauthenticated",
                    },
                },
                assume_role_action="sts:AssumeRoleWithWebIdentity",
            ),
        )
        unauth_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.DENY,
                actions=["*"],
                resources=["*"],
            )
        )

        cognito.CfnIdentityPoolRoleAttachment(
            self,
            "IdentityPoolRoleAttachment",
            identity_pool_id=self.identity_pool.ref,
            roles={
                "authenticated": self.auth_role.role_arn,
                "unauthenticated": unauth_role.role_arn,
            },
        )

        self.user_pool_id = self.user_pool.user_pool_id
        self.user_pool_client_id = self.user_pool_client.user_pool_client_id
        self.identity_pool_id = self.identity_pool.ref

        CfnOutput(self, "UserPoolId", value=self.user_pool_id, export_name="RcaBotUserPoolId")
        CfnOutput(self, "UserPoolClientId", value=self.user_pool_client_id, export_name="RcaBotUserPoolClientId")
        CfnOutput(self, "IdentityPoolId", value=self.identity_pool_id, export_name="RcaBotIdentityPoolId")
        CfnOutput(self, "AdminPasswordSecretArn", value=self.admin_password_secret.secret_arn, export_name="RcaBotAdminPasswordSecretArn")
