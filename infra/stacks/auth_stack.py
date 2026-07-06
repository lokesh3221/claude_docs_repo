from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import Stack
from constructs import Construct

import config
from infra.constructs.auth.cognito import CognitoConstruct
from infra.constructs.security.kms_keys import KmsKeysConstruct
from infra.stacks.foundation_stack import FoundationStack

class AuthStack(Stack):
    def __init__(
        self,
        scope: Construct,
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

        self._cognito = CognitoConstruct(
            self,
            "Cognito",
            config=config,
            stage=stage,
            secrets_key=foundation.kms.secrets_key,
            logs_key=foundation.kms.logs_key,
        )

    @property
    def user_pool_id(self) -> str:
        return self._cognito.user_pool_id

    @property
    def user_pool_client_id(self) -> str:
        return self._cognito.user_pool_client_id

    @property
    def identity_pool_id(self) -> str:
        return self._cognito.identity_pool_id

    @property
    def auth_role(self):
        return self._cognito.auth_role
