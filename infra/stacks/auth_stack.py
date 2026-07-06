from __future__ import annotations

import aws_cdk as cdk
import constructs
from aws_cdk import Stack

import config
from infra.cdk_utils import _require_context
from infra.constructs.auth.cognito import CognitoConstruct
from infra.stacks.foundation_stack import FoundationStack


class AuthStack(Stack):
    def __init__(
        self,
        scope: constructs.Construct,
        construct_id: str,
        *,
        foundation: FoundationStack,
        stage: str,
        env: cdk.Environment,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            termination_protection=(stage == "prod"),
            env=env,
        )

        self.add_dependency(foundation)

        admin_password = _require_context(self.node, "cognitoAdminPassword")
        self._auth = CognitoConstruct(
            self, "Auth", config=config, admin_password=admin_password, create_user_pool=True,
        )

    @property
    def user_pool(self):
        """The L2 UserPool — consumed by the REST API Cognito authorizer (COG4)."""
        return self._auth.user_pool

    @property
    def user_pool_id(self) -> str:
        return self._auth.user_pool_id

    @property
    def user_pool_client_id(self) -> str:
        return self._auth.user_pool_client_id

    @property
    def user_pool_arn(self) -> str:
        return self._auth.user_pool_arn
