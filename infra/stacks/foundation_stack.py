from __future__ import annotations

import aws_cdk as cdk
import constructs
from aws_cdk import Stack

import config
from infra.constructs.database.dynamo import DynamoDbConstruct
from infra.constructs.database.rds import RdsConstruct
from infra.constructs.network.vpc import NetworkConstruct
from infra.constructs.storage.s3 import StorageBucketsConstruct


class FoundationStack(Stack):
    def __init__(
        self,
        scope: constructs.Construct,
        construct_id: str,
        *,
        stage: str,
        env: cdk.Environment,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            termination_protection=(stage == "prod"),
            env=env,
        )

        self._network = NetworkConstruct(self, "Network", config=config)
        self._rds = RdsConstruct(self, "Rds", network=self._network, config=config)
        self._dynamo = DynamoDbConstruct(self, "DynamoDB", config=config)
        self._storage = StorageBucketsConstruct(self, "Storage", config=config)

    @property
    def network(self) -> NetworkConstruct:
        return self._network

    @property
    def rds(self) -> RdsConstruct:
        return self._rds

    @property
    def dynamo(self) -> DynamoDbConstruct:
        return self._dynamo

    @property
    def storage(self) -> StorageBucketsConstruct:
        return self._storage
