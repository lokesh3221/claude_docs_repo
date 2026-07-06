from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    Duration,
    Stack,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_ec2 as ec2,
    aws_iam as iam,
    aws_lambda as lambda_,
    aws_logs as logs,
    aws_s3 as s3,
    aws_s3_notifications as s3n,
    aws_sns as sns,
    aws_sns_subscriptions as subs,
    aws_sqs as sqs,
)
from constructs import Construct

import config
from infra.constructs.compute.agentcore_fleet import AgentCoreFleetConstruct
from infra.constructs.compute.agentcore_image_build import AgentCoreImageBuildConstruct
from infra.constructs.secrets.secrets_manager import RuntimeConfigSecretConstruct
from infra.stacks.foundation_stack import FoundationStack

class ComputeStack(Stack):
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

        agentcore_in_vpc = str(self.node.try_get_context("agentcoreInVpc") or "true").lower() == "true"

        self._images = AgentCoreImageBuildConstruct(
            self,
            "AgentImages",
            stage=stage,
            account=self.account,
            region=self.region,
            extras_key=foundation.kms.extras_key,
            logs_key=foundation.kms.logs_key,
        )

        dlq = sqs.Queue(
            self,
            "KbIngestDLQ",
            queue_name=config.KB_INGEST_DLQ_NAME,
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=foundation.kms.sns_key,
            retention_period=Duration.days(14),
            enforce_ssl=True,
        )

        self.alerts_topic = sns.Topic(
            self,
            "OpsAlertsTopic",
            topic_name=f"{config.KB_INGEST_DLQ_NAME}-alerts",
            master_key=foundation.kms.sns_key,
        )
        ops_email = self.node.try_get_context("opsEmail")
        if ops_email:
            self.alerts_topic.add_subscription(subs.EmailSubscription(str(ops_email)))

        dlq_alarm = cloudwatch.Alarm(
            self,
            "KbIngestDLQNotEmptyAlarm",
            alarm_name=f"{config.KB_INGEST_DLQ_NAME}-not-empty",
            alarm_description=(
                "Knowledge-base ingestion messages have landed in the dead-letter "
                "queue; investigate failed Bedrock StartIngestionJob invocations."
            ),
            metric=dlq.metric_approximate_number_of_messages_visible(
                period=Duration.minutes(5),
                statistic="Maximum",
            ),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        dlq_alarm.add_alarm_action(cw_actions.SnsAction(self.alerts_topic))

        kb_ingest_sg = ec2.SecurityGroup.from_security_group_id(
            self,
            "KbIngestSG",
            foundation.network.security_groups[config.SG_LAMBDA_NAME].attr_group_id,
            mutable=False,
        )

        self.kb_ingest_fn = lambda_.Function(
            self,
            "KbIngestFn",
            function_name=config.KB_INGEST_FUNCTION_NAME,
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="handler.handler",
            code=lambda_.Code.from_asset("infra/lambda/kb_ingestion"),
            timeout=Duration.minutes(2),
            memory_size=256,
            reserved_concurrent_executions=2,
            tracing=lambda_.Tracing.ACTIVE,
            dead_letter_queue=dlq,
            log_group=logs.LogGroup(
                self,
                "KbIngestFnLogs",
                retention=logs.RetentionDays.THREE_MONTHS,
                removal_policy=cdk.RemovalPolicy.DESTROY,
                encryption_key=foundation.kms.logs_key,
            ),
            environment={
                "KNOWLEDGE_BASE_ID": foundation.knowledge_base_id,
                "DATA_SOURCE_ID": foundation.knowledge_base_data_source_id,
                "AWS_REGION_NAME": self.region,
            },
            vpc=foundation.network.vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnets=foundation.network.lambda_subnets
            ),
            security_groups=[kb_ingest_sg],
        )
        self.kb_ingest_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "bedrock:StartIngestionJob",
                    "bedrock:GetIngestionJob",
                    "bedrock:ListIngestionJobs",
                ],
                resources=[
                    f"arn:aws:bedrock:{self.region}:{self.account}:knowledge-base/*",
                ],
            )
        )

        kb_ingest_errors_alarm = cloudwatch.Alarm(
            self,
            "KbIngestFnErrorsAlarm",
            alarm_name=f"{config.KB_INGEST_FUNCTION_NAME}-errors",
            alarm_description="Knowledge-base ingestion Lambda is reporting invocation errors.",
            metric=self.kb_ingest_fn.metric_errors(
                period=Duration.minutes(5),
                statistic="Sum",
            ),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        kb_ingest_errors_alarm.add_alarm_action(cw_actions.SnsAction(self.alerts_topic))

        user_pool_id = cdk.Fn.import_value("RcaBotUserPoolId")
        user_pool_client_id = cdk.Fn.import_value("RcaBotUserPoolClientId")

        self._fleet = AgentCoreFleetConstruct(
            self,
            "AgentCoreFleet",
            config_bucket=foundation.config_bucket,
            dynamo_table=foundation.chat_history_table,
            runtime_config_secret_name=config.RUNTIME_CONFIG_SECRET_NAME,
            knowledge_base_id=foundation.knowledge_base_id,
            guardrail_arn=foundation.guardrail_arn,
            guardrail_id=foundation.guardrail_id,
            secrets_key=foundation.kms.secrets_key,
            ecr_kms_key=foundation.kms.extras_key,
            region=self.region,
            account=self.account,
            network=foundation.network,
            agentcore_in_vpc=agentcore_in_vpc,
            image_build=self._images,
            cognito_user_pool_id=user_pool_id,
            cognito_user_pool_client_id=user_pool_client_id,
        )

        jwt_issuer = f"https://cognito-idp.{self.region}.amazonaws.com/{user_pool_id}"

        allowed_origins = str(self.node.try_get_context("rcaAllowedOrigins") or "")
        if allowed_origins.strip() == "*":
            if stage == "prod":
                raise ValueError(
                    "rcaAllowedOrigins='*' is not allowed for stage=prod. Set the "
                    "frontend origin explicitly, e.g. -c rcaAllowedOrigins="
                    "https://dxxxx.cloudfront.net"
                )
            cdk.Annotations.of(self).add_warning(
                "rcaAllowedOrigins='*' allows any website to call the supervisor "
                "with a logged-in user's session. Use the CloudFront origin instead."
            )

        self._config_secret = RuntimeConfigSecretConstruct(
            self,
            "RuntimeConfigSecret",
            config=config,
            region=self.region,
            config_bucket_name=foundation.config_bucket.bucket_name,
            chat_history_table_name=foundation.chat_history_table.table_name,
            supervisor_runtime_arn=self._fleet.supervisor_runtime_arn,
            metadata_runtime_arn=self._fleet.runtime_arn("metadata"),
            cloudtrail_runtime_arn=self._fleet.runtime_arn("cloudtrail"),
            cloudwatch_runtime_arn=self._fleet.runtime_arn("cloudwatch"),
            vpcflow_runtime_arn=self._fleet.runtime_arn("vpcflow"),
            knowledge_base_id=foundation.knowledge_base_id,
            guardrail_id=foundation.guardrail_id,
            guardrail_version=foundation.guardrail_version,
            allowed_origins=allowed_origins,
            jwt_issuer=jwt_issuer,
            jwt_allowed_clients=user_pool_client_id,
            secrets_key=foundation.kms.secrets_key,
        )

        imported_bucket = s3.Bucket.from_bucket_name(
            self,
            "ImportedConfigBucket",
            foundation.config_bucket.bucket_name,
        )
        imported_bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.LambdaDestination(self.kb_ingest_fn),
            s3.NotificationKeyFilter(prefix=config.S3_CONFIG_KEY),
        )

        CfnOutput(
            self,
            "SupervisorRuntimeArn",
            value=self._fleet.supervisor_runtime_arn,
            export_name="RcaBotSupervisorRuntimeArn",
        )
        CfnOutput(
            self,
            "SupervisorEndpointArn",
            value=self._fleet.supervisor_endpoint_arn,
            export_name="RcaBotSupervisorEndpointArn",
        )
        CfnOutput(
            self,
            "ConfigBucketName",
            value=foundation.config_bucket.bucket_name,
            export_name="RcaBotConfigBucketName",
        )

    @property
    def supervisor_runtime_arn(self) -> str:
        return self._fleet.supervisor_runtime_arn

    @property
    def supervisor_endpoint_arn(self) -> str:
        return self._fleet.supervisor_endpoint_arn

    @property
    def runtime_config_secret_arn(self) -> str:
        return self._config_secret.secret_arn
