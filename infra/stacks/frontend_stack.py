from __future__ import annotations

import aws_cdk as cdk
import constructs
from aws_cdk import Stack

import config
from infra.constructs.frontend.react_frontend import ReactFrontendConstruct
from infra.stacks.auth_stack import AuthStack
from infra.stacks.compute_stack import ComputeStack


class FrontendStack(Stack):
    def __init__(
        self,
        scope: constructs.Construct,
        construct_id: str,
        *,
        compute: ComputeStack,
        auth: AuthStack,
        stage: str,
        env: cdk.Environment,
        edge_web_acl_arn: str = "",
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            termination_protection=(stage == "prod"),
            env=env,
            # The CloudFront WAF web ACL is created in us-east-1 (EdgeSecurityStack);
            # cross_region_references lets this ap-south-1 stack consume its ARN.
            cross_region_references=True,
        )

        # Optional custom domain + us-east-1 ACM cert (AwsSolutions-CFR4),
        # supplied at deploy time, e.g.:
        #   cdk deploy Frontend-dev -c customDomainName=chat.example.com \
        #       -c acmCertificateArn=arn:aws:acm:us-east-1:<acct>:certificate/<id>
        # customDomainName may be a comma-separated list of aliases. When either
        # is omitted, the distribution falls back to the default *.cloudfront.net.
        domain_ctx = (self.node.try_get_context("customDomainName") or "").strip()
        domain_names = [d.strip() for d in domain_ctx.split(",") if d.strip()] or None
        certificate_arn = (self.node.try_get_context("acmCertificateArn") or "").strip()

        ReactFrontendConstruct(
            self,
            "ReactFrontend",
            config=config,
            ticket_api_url=compute.ticket_api_url,
            ticket_api_key=compute.ticket_api_key,
            websocket_url=compute.ws_ticket_url,
            cognito_user_pool_id=auth.user_pool_id,
            cognito_client_id=auth.user_pool_client_id,
            web_acl_arn=edge_web_acl_arn,
            domain_names=domain_names,
            certificate_arn=certificate_arn,
        )
