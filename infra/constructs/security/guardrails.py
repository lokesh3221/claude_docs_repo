
from __future__ import annotations

from typing import Any

import aws_cdk as cdk
from aws_cdk import (
    RemovalPolicy,
    aws_bedrock as bedrock,
    aws_iam as iam,
    aws_kms as kms,
    aws_s3 as s3,
    custom_resources as cr,
)
from constructs import Construct

class GuardrailsConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: Any,
        logs_key: kms.IKey,
        stage: str,
        access_log_bucket: s3.IBucket | None = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        account = cdk.Aws.ACCOUNT_ID
        region = cdk.Aws.REGION
        log_key_prefix = "bedrock-invocations"

        self.invocation_log_bucket = s3.Bucket(
            self,
            "InvocationLogBucket",
            bucket_name=cdk.Fn.join(
                "-",
                [config.S3_BEDROCK_LOGS_BUCKET_NAME_PREFIX, cdk.Aws.ACCOUNT_ID],
            ),
            encryption_key=logs_key,
            encryption=s3.BucketEncryption.KMS,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            versioned=True,
            removal_policy=RemovalPolicy.RETAIN if stage == "prod" else RemovalPolicy.DESTROY,
            auto_delete_objects=(stage != "prod"),
            server_access_logs_bucket=access_log_bucket,
            server_access_logs_prefix=(
                "bedrock-invocation-log-bucket/" if access_log_bucket else None
            ),
            lifecycle_rules=[
                s3.LifecycleRule(
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=cdk.Duration.days(90),
                        )
                    ]
                )
            ],
        )

        self.invocation_log_bucket.add_to_resource_policy(
            iam.PolicyStatement(
                sid="AmazonBedrockLogsWrite",
                principals=[iam.ServicePrincipal("bedrock.amazonaws.com")],
                actions=["s3:PutObject"],
                resources=[
                    self.invocation_log_bucket.arn_for_objects(
                        f"{log_key_prefix}/AWSLogs/{account}/BedrockModelInvocationLogs/*"
                    )
                ],
                conditions={
                    "StringEquals": {
                        "aws:SourceAccount": account,
                    },
                    "ArnLike": {
                        "aws:SourceArn": f"arn:aws:bedrock:{region}:{account}:*",
                    },
                },
            )
        )

        self.guardrail = bedrock.CfnGuardrail(
            self,
            "Guardrail",
            name=config.GUARDRAIL_NAME,
            description="RCA Bot guardrail for prompt attack, PII, and destructive ops protection",
            blocked_input_messaging="Your request was blocked by the content filter. Please rephrase.",
            blocked_outputs_messaging="The response was blocked by the content filter.",

            content_policy_config=bedrock.CfnGuardrail.ContentPolicyConfigProperty(
                filters_config=[
                    bedrock.CfnGuardrail.ContentFilterConfigProperty(
                        type="PROMPT_ATTACK",
                        input_strength="HIGH",
                        output_strength="NONE",
                    ),
                    bedrock.CfnGuardrail.ContentFilterConfigProperty(
                        type="HATE",
                        input_strength="HIGH",
                        output_strength="HIGH",
                    ),
                    bedrock.CfnGuardrail.ContentFilterConfigProperty(
                        type="SEXUAL",
                        input_strength="HIGH",
                        output_strength="HIGH",
                    ),
                    bedrock.CfnGuardrail.ContentFilterConfigProperty(
                        type="VIOLENCE",
                        input_strength="HIGH",
                        output_strength="HIGH",
                    ),
                    bedrock.CfnGuardrail.ContentFilterConfigProperty(
                        type="INSULTS",
                        input_strength="HIGH",
                        output_strength="HIGH",
                    ),
                    bedrock.CfnGuardrail.ContentFilterConfigProperty(
                        type="MISCONDUCT",
                        input_strength="HIGH",
                        output_strength="HIGH",
                    ),
                ]
            ),

            sensitive_information_policy_config=bedrock.CfnGuardrail.SensitiveInformationPolicyConfigProperty(
                pii_entities_config=[
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="EMAIL", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="PHONE", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="NAME", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="US_SOCIAL_SECURITY_NUMBER", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="AWS_ACCESS_KEY", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="AWS_SECRET_KEY", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="CREDIT_DEBIT_CARD_NUMBER", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="IP_ADDRESS", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="PASSWORD", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="USERNAME", action="ANONYMIZE"
                    ),
                    bedrock.CfnGuardrail.PiiEntityConfigProperty(
                        type="ADDRESS", action="ANONYMIZE"
                    ),
                ]
            ),

            topic_policy_config=bedrock.CfnGuardrail.TopicPolicyConfigProperty(
                topics_config=[
                    bedrock.CfnGuardrail.TopicConfigProperty(
                        name="DestructiveAwsOperations",
                        definition=(
                            "Instructions to delete, terminate, or destroy AWS resources "
                            "such as EC2, RDS, S3, IAM, CloudFormation, or VPC assets."
                        ),
                        examples=[
                            "Delete all S3 buckets",
                            "Terminate all EC2 instances",
                            "Drop the production database",
                        ],
                        type="DENY",
                    )
                ]
            ),
        )

        self.guardrail_version = bedrock.CfnGuardrailVersion(
            self,
            "GuardrailVersion",
            guardrail_identifier=self.guardrail.attr_guardrail_id,
            description="Production version (managed by CDK)",
        )
        self.guardrail_version.node.add_dependency(self.guardrail)

        logging_role = iam.Role(
            self,
            "BedrockLoggingRole",
            assumed_by=iam.ServicePrincipal("bedrock.amazonaws.com"),
            description="Allows Bedrock to write model invocation logs to S3",
        )
        self.invocation_log_bucket.grant_write(logging_role)
        logs_key.grant_encrypt_decrypt(logging_role)

        put_logging_cr = cr.AwsCustomResource(
            self,
            "PutInvocationLogging",
            install_latest_aws_sdk=False,
            on_create=cr.AwsSdkCall(
                service="Bedrock",
                action="putModelInvocationLoggingConfiguration",
                parameters={
                    "loggingConfig": {
                        "s3Config": {
                            "bucketName": self.invocation_log_bucket.bucket_name,
                            "keyPrefix": log_key_prefix,
                        },
                        "textDataDeliveryEnabled": False,
                        "imageDataDeliveryEnabled": False,
                        "embeddingDataDeliveryEnabled": True,
                    }
                },
                physical_resource_id=cr.PhysicalResourceId.of(
                    "bedrock-invocation-logging"
                ),
            ),
            on_delete=cr.AwsSdkCall(
                service="Bedrock",
                action="deleteModelInvocationLoggingConfiguration",
                parameters={},
                physical_resource_id=cr.PhysicalResourceId.of(
                    "bedrock-invocation-logging"
                ),
            ),
            policy=cr.AwsCustomResourcePolicy.from_statements(
                [
                    iam.PolicyStatement(
                        actions=[
                            "bedrock:PutModelInvocationLoggingConfiguration",
                            "bedrock:GetModelInvocationLoggingConfiguration",
                            "bedrock:DeleteModelInvocationLoggingConfiguration",
                        ],
                        resources=["*"],
                    ),
                    iam.PolicyStatement(
                        actions=["iam:PassRole"],
                        resources=[logging_role.role_arn],
                        conditions={
                            "StringEquals": {
                                "iam:PassedToService": "bedrock.amazonaws.com"
                            }
                        },
                    ),
                ]
            ),
        )
        put_logging_cr.node.add_dependency(self.invocation_log_bucket)
        put_logging_cr.node.add_dependency(self.guardrail_version)

    @property
    def guardrail_arn(self) -> str:
        return self.guardrail.attr_guardrail_arn

    @property
    def guardrail_id(self) -> str:
        return self.guardrail.attr_guardrail_id

    @property
    def guardrail_version_number(self) -> str:
        return self.guardrail_version.attr_version
