
from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    Stack,
    aws_iam as iam,
    aws_kms as kms,
    aws_logs as logs,
    aws_wafv2 as wafv2,
)
from constructs import Construct

import config

def build_cloudfront_waf(scope: Construct, construct_id: str, *, stage: str) -> wafv2.CfnWebACL:

    def _managed(vendor: str, name: str, priority: int) -> wafv2.CfnWebACL.RuleProperty:
        return wafv2.CfnWebACL.RuleProperty(
            name=name,
            priority=priority,
            statement=wafv2.CfnWebACL.StatementProperty(
                managed_rule_group_statement=wafv2.CfnWebACL.ManagedRuleGroupStatementProperty(
                    vendor_name=vendor,
                    name=name,
                )
            ),
            override_action=wafv2.CfnWebACL.OverrideActionProperty(none={}),
            visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                cloud_watch_metrics_enabled=True,
                metric_name=name,
                sampled_requests_enabled=True,
            ),
        )

    return wafv2.CfnWebACL(
        scope,
        construct_id,
        name=config.WAF_NAME,
        scope="CLOUDFRONT",
        default_action=wafv2.CfnWebACL.DefaultActionProperty(allow={}),
        visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
            cloud_watch_metrics_enabled=True,
            metric_name=config.WAF_NAME,
            sampled_requests_enabled=True,
        ),
        rules=[

            _managed("AWS", "AWSManagedRulesCommonRuleSet", 0),

            _managed("AWS", "AWSManagedRulesKnownBadInputsRuleSet", 1),

            _managed("AWS", "AWSManagedRulesAmazonIpReputationList", 2),

            _managed("AWS", "AWSManagedRulesAnonymousIpList", 3),

            wafv2.CfnWebACL.RuleProperty(
                name="RateLimitPerIp",
                priority=10,
                statement=wafv2.CfnWebACL.StatementProperty(
                    rate_based_statement=wafv2.CfnWebACL.RateBasedStatementProperty(
                        limit=2000,
                        aggregate_key_type="IP",
                    )
                ),
                action=wafv2.CfnWebACL.RuleActionProperty(block={}),
                visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                    cloud_watch_metrics_enabled=True,
                    metric_name="RateLimitPerIp",
                    sampled_requests_enabled=True,
                ),
            ),
        ],
    )

class WafStack(Stack):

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
            env=env,
            cross_region_references=True,
            termination_protection=(stage == "prod"),
        )

        self._waf = build_cloudfront_waf(self, "CloudFrontWAF", stage=stage)

        waf_logs_key = kms.Key(
            self,
            "WafLogsKey",
            description="RCA Bot WAF logs key (us-east-1)",
            enable_key_rotation=True,
            removal_policy=cdk.RemovalPolicy.RETAIN,
            pending_window=cdk.Duration.days(30),
            policy=iam.PolicyDocument(
                statements=[
                    iam.PolicyStatement(
                        sid="AllowAccountRoot",
                        effect=iam.Effect.ALLOW,
                        principals=[iam.AccountRootPrincipal()],
                        actions=["kms:*"],
                        resources=["*"],
                    ),
                    iam.PolicyStatement(
                        sid="AllowCloudWatchLogs",
                        effect=iam.Effect.ALLOW,
                        principals=[
                            iam.ServicePrincipal(f"logs.{self.region}.amazonaws.com")
                        ],
                        actions=[
                            "kms:Encrypt",
                            "kms:Decrypt",
                            "kms:ReEncrypt*",
                            "kms:GenerateDataKey*",
                            "kms:CreateGrant",
                            "kms:DescribeKey",
                        ],
                        resources=["*"],
                    ),
                ]
            ),
        )

        waf_log_group = logs.LogGroup(
            self,
            "WafLogGroup",
            log_group_name=f"aws-waf-logs-{config.WAF_NAME}",
            retention=logs.RetentionDays.THREE_MONTHS,
            removal_policy=(
                cdk.RemovalPolicy.RETAIN if stage == "prod" else cdk.RemovalPolicy.DESTROY
            ),
            encryption_key=waf_logs_key,
        )
        wafv2.CfnLoggingConfiguration(
            self,
            "WafLogging",
            resource_arn=self._waf.attr_arn,
            log_destination_configs=[
                cdk.Stack.of(self).format_arn(
                    service="logs",
                    resource="log-group",
                    resource_name=waf_log_group.log_group_name,
                    arn_format=cdk.ArnFormat.COLON_RESOURCE_NAME,
                )
            ],
            redacted_fields=[
                wafv2.CfnLoggingConfiguration.FieldToMatchProperty(
                    single_header={"Name": "authorization"}
                ),
                wafv2.CfnLoggingConfiguration.FieldToMatchProperty(
                    single_header={"Name": "cookie"}
                ),
            ],
        )

        CfnOutput(
            self,
            "WebAclArn",
            value=self._waf.attr_arn,
            export_name="RcaBotWebAclArn",
        )

    @property
    def web_acl_arn(self) -> str:
        return self._waf.attr_arn
