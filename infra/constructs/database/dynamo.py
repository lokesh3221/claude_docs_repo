"""DynamoDB tables from config (optional TTL for connection/session tables)."""

from __future__ import annotations

from aws_cdk import RemovalPolicy, aws_dynamodb as dynamodb
from constructs import Construct

from infra.cdk_utils import update_env_file


class DynamoDbConstruct(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.tables: dict[str, dynamodb.Table] = {}
        env_entries: dict[str, str] = {}

        for table_config in config.DYNAMODB_TABLES:
            construct_id_safe = table_config["name"].replace("-", "_")
            pk = table_config["partition_key"]
            attr_type = (
                dynamodb.AttributeType.STRING
                if pk["type"] == "S"
                else dynamodb.AttributeType.NUMBER
            )
            ttl_attr = "ttl" if table_config.get("ttl") else None
            table = dynamodb.Table(
                self,
                construct_id_safe,
                table_name=table_config["name"],
                partition_key=dynamodb.Attribute(name=pk["name"], type=attr_type),
                billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
                table_class=dynamodb.TableClass.STANDARD,
                encryption=dynamodb.TableEncryption.DEFAULT,
                point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(point_in_time_recovery_enabled=False),
                deletion_protection=False,
                removal_policy=RemovalPolicy.DESTROY,
                **({"time_to_live_attribute": ttl_attr} if ttl_attr else {}),
            )
            self.tables[table_config["name"]] = table

            if "env_key" in table_config:
                env_entries[table_config["env_key"]] = table_config["name"]

        update_env_file(env_entries)
