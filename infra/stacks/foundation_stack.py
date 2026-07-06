from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import CfnOutput, Stack, aws_budgets as budgets, aws_cloudtrail as cloudtrail
from constructs import Construct

import config

from infra.constructs.database.dynamo import DynamoDbConstruct
from infra.constructs.knowledge.app_context_kb import AppContextKnowledgeBaseConstruct
from infra.constructs.network.vpc import NetworkConstruct
from infra.constructs.security.guardrails import GuardrailsConstruct
from infra.constructs.security.kms_keys import KmsKeysConstruct
from infra.constructs.storage.s3 import StorageBucketsConstruct

class FoundationStack(Stack):
    def __init__(
        self,
        scope: Construct,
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

        self._kms = KmsKeysConstruct(self, "KmsKeys", config=config)

        self._storage = StorageBucketsConstruct(
            self,
            "Storage",
            stage=stage,
            config=config,
            data_key=self._kms.data_key,
            logs_key=self._kms.logs_key,
        )

        self._network = NetworkConstruct(
            self,
            "Network",
            config=config,
            flow_log_bucket=self._storage.flow_log_bucket,
        )

        self._dynamo = DynamoDbConstruct(
            self,
            "DynamoDB",
            stage=stage,
            config=config,
            data_key=self._kms.data_key,
        )

        self._knowledge = AppContextKnowledgeBaseConstruct(
            self,
            "AppContextKB",
            stage=stage,
            config=config,
            config_bucket=self._storage.config_bucket,
            data_key=self._kms.data_key,
        )

        self._guardrails = GuardrailsConstruct(
            self,
            "Guardrails",
            config=config,
            logs_key=self._kms.logs_key,
            stage=stage,
            access_log_bucket=self._storage.log_bucket,
        )

        trail = cloudtrail.Trail(
            self,
            "MgmtTrail",
            trail_name=config.CLOUDTRAIL_TRAIL_NAME,
            enable_file_validation=True,
            include_global_service_events=True,
            is_multi_region_trail=False,
            management_events=cloudtrail.ReadWriteType.ALL,
            encryption_key=self._kms.logs_key,
            send_to_cloud_watch_logs=False,
        )

        monthly_budget = self.node.try_get_context("monthlyBudgetUsd")
        if monthly_budget:
            ops_email = self.node.try_get_context("opsEmail")
            notifications = None
            if ops_email:
                subscribers = [
                    budgets.CfnBudget.SubscriberProperty(
                        subscription_type="EMAIL", address=str(ops_email)
                    )
                ]
                notifications = [
                    budgets.CfnBudget.NotificationWithSubscribersProperty(
                        notification=budgets.CfnBudget.NotificationProperty(
                            notification_type="ACTUAL",
                            comparison_operator="GREATER_THAN",
                            threshold=80,
                            threshold_type="PERCENTAGE",
                        ),
                        subscribers=subscribers,
                    ),
                    budgets.CfnBudget.NotificationWithSubscribersProperty(
                        notification=budgets.CfnBudget.NotificationProperty(
                            notification_type="FORECASTED",
                            comparison_operator="GREATER_THAN",
                            threshold=100,
                            threshold_type="PERCENTAGE",
                        ),
                        subscribers=subscribers,
                    ),
                ]
            budgets.CfnBudget(
                self,
                "MonthlyCostBudget",
                budget=budgets.CfnBudget.BudgetDataProperty(
                    budget_type="COST",
                    time_unit="MONTHLY",
                    budget_limit=budgets.CfnBudget.SpendProperty(
                        amount=float(monthly_budget), unit="USD"
                    ),
                ),
                notifications_with_subscribers=notifications,
            )

        CfnOutput(
            self,
            "VpcId",
            value=self._network.vpc_id,
            export_name="RcaBotVpcId",
        )
        CfnOutput(
            self,
            "PrivateAppSubnetIds",
            value=cdk.Fn.join(
                ",",
                [self._network.subnets[name].ref for name in config.PRIVATE_APP_SUBNET_NAMES],
            ),
            description="Comma-separated private app subnet IDs",
        )

    @property
    def kms(self) -> KmsKeysConstruct:
        return self._kms

    @property
    def network(self) -> NetworkConstruct:
        return self._network

    @property
    def config_bucket(self):
        return self._storage.config_bucket

    @property
    def flow_log_bucket(self):
        return self._storage.flow_log_bucket

    @property
    def chat_history_table(self):
        return self._dynamo.chat_history_table

    @property
    def knowledge_base_id(self) -> str:
        return self._knowledge.knowledge_base_id

    @property
    def knowledge_base_data_source_id(self) -> str:
        return self._knowledge.data_source_id

    @property
    def guardrail_arn(self) -> str:
        return self._guardrails.guardrail_arn

    @property
    def guardrail_id(self) -> str:
        return self._guardrails.guardrail_id

    @property
    def guardrail_version(self) -> str:
        return self._guardrails.guardrail_version_number
