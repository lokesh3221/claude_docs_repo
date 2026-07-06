"""us-east-1 edge-security stack — CLOUDFRONT-scope WAFv2 web ACL.

A CloudFront web ACL MUST live in us-east-1, separate from the regional
(ap-south-1) application stacks. This stack creates it there and exposes the
ARN so the FrontendStack can attach it to the distribution
(AwsSolutions-CFR2). Cross-region wiring is handled by
`cross_region_references=True` on both stacks.
"""

from __future__ import annotations

import aws_cdk as cdk
import constructs
from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_wafv2 as wafv2

import config


class EdgeSecurityStack(Stack):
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
            cross_region_references=True,
        )

        web_acl = wafv2.CfnWebACL(
            self,
            "CloudFrontWebAcl",
            name=f"{config.CHATBOT_PREFIX}-cloudfront-waf",
            scope="CLOUDFRONT",
            default_action=wafv2.CfnWebACL.DefaultActionProperty(allow={}),
            visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                cloud_watch_metrics_enabled=True,
                metric_name=f"{config.CHATBOT_PREFIX}-cloudfront-waf",
                sampled_requests_enabled=True,
            ),
            rules=[
                wafv2.CfnWebACL.RuleProperty(
                    name="AWS-AWSManagedRulesCommonRuleSet",
                    priority=1,
                    override_action=wafv2.CfnWebACL.OverrideActionProperty(none={}),
                    statement=wafv2.CfnWebACL.StatementProperty(
                        managed_rule_group_statement=wafv2.CfnWebACL.ManagedRuleGroupStatementProperty(
                            vendor_name="AWS",
                            name="AWSManagedRulesCommonRuleSet",
                        ),
                    ),
                    visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                        cloud_watch_metrics_enabled=True,
                        metric_name="AWSManagedRulesCommonRuleSet",
                        sampled_requests_enabled=True,
                    ),
                ),
                wafv2.CfnWebACL.RuleProperty(
                    name="RateLimitPerIp",
                    priority=2,
                    action=wafv2.CfnWebACL.RuleActionProperty(block={}),
                    statement=wafv2.CfnWebACL.StatementProperty(
                        rate_based_statement=wafv2.CfnWebACL.RateBasedStatementProperty(
                            limit=2000,
                            aggregate_key_type="IP",
                        ),
                    ),
                    visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                        cloud_watch_metrics_enabled=True,
                        metric_name="RateLimitPerIp",
                        sampled_requests_enabled=True,
                    ),
                ),
            ],
        )

        self._web_acl_arn = web_acl.attr_arn
        CfnOutput(self, "CloudFrontWebAclArn", value=self._web_acl_arn)

    @property
    def web_acl_arn(self) -> str:
        return self._web_acl_arn
