"""Cognito User Pool and App Client."""

from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import RemovalPolicy, aws_cognito as cognito, aws_iam as iam, custom_resources as cr
from constructs import Construct

from infra.cdk_utils import update_env_file


class CognitoConstruct(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, config, admin_password: str, create_user_pool: bool = True, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        cog_cfg = config.COGNITO_CONFIG
        pool_cfg = cog_cfg["USER_POOL"]
        client_cfg = cog_cfg["APP_CLIENT"]
        admin_cfg = cog_cfg["ADMIN_USER"]
        pw_policy = pool_cfg["password_policy"]
        aliases = pool_cfg["sign_in_aliases"]
        token_cfg = client_cfg["token_validity"]

        self.user_pool = cognito.UserPool(
            self, "UserPool",
            user_pool_name=pool_cfg["name"],
            self_sign_up_enabled=pool_cfg["self_sign_up"],
            sign_in_aliases=cognito.SignInAliases(
                username=aliases.get("username", False),
                email=aliases.get("email", False),
            ),
            password_policy=cognito.PasswordPolicy(
                min_length=pw_policy["min_length"],
                require_uppercase=pw_policy["require_uppercase"],
                require_lowercase=pw_policy["require_lowercase"],
                require_digits=pw_policy["require_digits"],
                require_symbols=pw_policy["require_symbols"],
            ),
            mfa=cognito.Mfa.OFF,
            account_recovery=cognito.AccountRecovery.NONE,
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.user_pool_client = self.user_pool.add_client(
            "AppClient",
            user_pool_client_name=client_cfg["name"],
            generate_secret=client_cfg["generate_secret"],
            auth_flows=cognito.AuthFlow(
                user_password=True,
                user_srp=True,
                admin_user_password=True,
                custom=True,
            ),
            refresh_token_validity=cdk.Duration.days(token_cfg["refresh_token_days"]),
            access_token_validity=cdk.Duration.hours(token_cfg["access_token_hours"]),
            id_token_validity=cdk.Duration.hours(token_cfg["id_token_hours"]),
            enable_token_revocation=True,
            prevent_user_existence_errors=True,
        )

        # Override explicit auth flows via L1 escape hatch
        cfn_client = self.user_pool_client.node.default_child
        if isinstance(cfn_client, cognito.CfnUserPoolClient):
            cfn_client.explicit_auth_flows = client_cfg["auth_flows"]
            cfn_client.auth_session_validity = client_cfg["auth_session_validity"]

        # Always create the user resource so that re-deploying without
        # the password context key doesn't cause CloudFormation to
        # delete the admin user.
        if create_user_pool:
            admin_user = cognito.CfnUserPoolUser(
                self, "AdminUser",
                user_pool_id=self.user_pool.user_pool_id,
                username=admin_cfg["username"],
                message_action="SUPPRESS",
                user_attributes=[
                    cognito.CfnUserPoolUser.AttributeTypeProperty(
                        name="email", value=admin_cfg["email"],
                    ),
                    cognito.CfnUserPoolUser.AttributeTypeProperty(
                        name="email_verified", value="true",
                    ),
                ],
            )

            # Set permanent password only when provided.  If omitted on a
            # later deploy, the AwsCustomResource is removed but the
            # password already set via the API is unaffected.
            if admin_password:
                set_password = cr.AwsCustomResource(
                    self, "AdminUserPassword",
                    install_latest_aws_sdk=False,
                    on_create=cr.AwsSdkCall(
                        service="CognitoIdentityServiceProvider",
                        action="adminSetUserPassword",
                        parameters={
                            "UserPoolId": self.user_pool.user_pool_id,
                            "Username": admin_cfg["username"],
                            "Password": admin_password,
                            "Permanent": True,
                        },
                        physical_resource_id=cr.PhysicalResourceId.of("admin-user-password"),
                    ),
                    policy=cr.AwsCustomResourcePolicy.from_statements([
                        iam.PolicyStatement(
                            actions=["cognito-idp:AdminSetUserPassword"],
                            resources=[self.user_pool.user_pool_arn],
                        ),
                    ]),
                )
                set_password.node.add_dependency(admin_user)

        self.user_pool_id = self.user_pool.user_pool_id
        self.user_pool_client_id = self.user_pool_client.user_pool_client_id
        self.user_pool_arn = self.user_pool.user_pool_arn

        env_entries: dict[str, str] = {}
        env_entries[pool_cfg["env_key"]] = pool_cfg["name"]
        env_entries[client_cfg["env_key"]] = client_cfg["name"]
        env_entries["COGNITO_ADMIN_USERNAME"] = admin_cfg["username"]
        env_entries["COGNITO_ADMIN_EMAIL"] = admin_cfg["email"]
        update_env_file(env_entries)
