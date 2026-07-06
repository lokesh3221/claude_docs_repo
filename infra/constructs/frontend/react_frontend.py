"""
React frontend deployment construct.

Builds the SPA at synth time, uploads dist/ to S3, injects config.json with
CDK-resolved values, and serves via CloudFront.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    RemovalPolicy,
    aws_certificatemanager as acm,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_iam as iam,
    aws_s3 as s3,
    aws_s3_deployment as s3deploy,
    custom_resources as cr,
)
from constructs import Construct

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_REACT_APP_DIR = _PROJECT_ROOT / "frontend" / "react_app"
_REACT_DIST_DIR = _REACT_APP_DIR / "dist"

def _build_react_app() -> None:
    """Build the React SPA so dist/ is ready for the S3 asset.

    Called lazily inside the constructor — NOT at module import time —
    so that importing this module for other stacks doesn't trigger npm.
    """
    if not (_REACT_APP_DIR / "package.json").exists():
        return
    if (_REACT_DIST_DIR / "index.html").exists():
        return  # already built (e.g. CI pre-build step)
    subprocess.check_call(["npm", "install"], cwd=str(_REACT_APP_DIR))
    subprocess.check_call(["npm", "run", "build"], cwd=str(_REACT_APP_DIR))


class ReactFrontendConstruct(Construct):
    """S3 + CloudFront hosting for the React SPA with runtime config injection."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config,
        ticket_api_url: str = "",
        ticket_api_key: str = "",
        websocket_url: str = "",
        cognito_user_pool_id: str = "",
        cognito_client_id: str = "",
        web_acl_arn: str = "",
        # Optional custom domain + us-east-1 ACM cert ARN (AwsSolutions-CFR4).
        # When both are set the distribution serves on the custom domain with a
        # real TLS 1.2_2021 floor; when omitted it falls back to *.cloudfront.net.
        domain_names: list[str] | None = None,
        certificate_arn: str = "",
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        _build_react_app()

        stack = cdk.Stack.of(self)
        region = stack.region

        self.ui_bucket = s3.Bucket(
            self,
            "UIBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            encryption=s3.BucketEncryption.S3_MANAGED,
            # AwsSolutions-S10: deny non-TLS access via generated bucket policy.
            enforce_ssl=True,
            versioned=False,
            auto_delete_objects=True,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # CloudFront standard logging needs ACLs enabled on the target bucket,
        # so this one uses BUCKET_OWNER_PREFERRED (the UI bucket stays
        # OWNER_ENFORCED). Still private + encrypted + TLS-only.
        self.cf_log_bucket = s3.Bucket(
            self,
            "UICloudFrontLogBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_PREFERRED,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=False,
            auto_delete_objects=True,
            removal_policy=RemovalPolicy.DESTROY,
        )

        response_headers_policy = cloudfront.ResponseHeadersPolicy(
            self,
            "UISecurityHeadersPolicy",
            comment="Security headers for the React SPA",
            security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                content_type_options=cloudfront.ResponseHeadersContentTypeOptions(
                    override=True
                ),
                frame_options=cloudfront.ResponseHeadersFrameOptions(
                    frame_option=cloudfront.HeadersFrameOption.DENY,
                    override=True,
                ),
                referrer_policy=cloudfront.ResponseHeadersReferrerPolicy(
                    referrer_policy=cloudfront.HeadersReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN,
                    override=True,
                ),
                strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=cdk.Duration.days(365),
                    include_subdomains=True,
                    preload=True,
                    override=True,
                ),
                xss_protection=cloudfront.ResponseHeadersXSSProtection(
                    protection=True,
                    mode_block=True,
                    override=True,
                ),
            ),
        )

        existing_distribution_id = (
            stack.node.try_get_context("existingCloudFrontDistributionId") or ""
        ).strip()
        existing_distribution_domain = (
            stack.node.try_get_context("existingCloudFrontDomainName") or ""
        ).strip()
        use_existing = bool(existing_distribution_id and existing_distribution_domain)

        if use_existing:
            distribution = cloudfront.Distribution.from_distribution_attributes(
                self,
                "ExistingDistribution",
                distribution_id=existing_distribution_id,
                domain_name=existing_distribution_domain,
            )
        else:
            # AwsSolutions-CFR4 — a custom domain + us-east-1 ACM cert is required
            # for minimum_protocol_version to actually be enforced. Both are
            # optional (context-driven); when absent we serve on *.cloudfront.net.
            use_custom_domain = bool(certificate_arn and domain_names)
            ui_certificate = (
                acm.Certificate.from_certificate_arn(
                    self, "UICertificate", certificate_arn
                )
                if use_custom_domain
                else None
            )
            geo_allowlist = (getattr(config, "GEO_ALLOWLIST", "IN") or "IN").strip()
            geo_kwargs = {}
            if geo_allowlist.lower() != "none":
                countries = [c.strip().upper() for c in geo_allowlist.split(",") if c.strip()]
                if countries:
                    geo_kwargs["geo_restriction"] = cloudfront.GeoRestriction.allowlist(*countries)

            distribution = cloudfront.Distribution(
                self,
                "UIDistribution",
                default_behavior=cloudfront.BehaviorOptions(
                    origin=origins.S3BucketOrigin.with_origin_access_control(
                        self.ui_bucket
                    ),
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                    cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                    response_headers_policy=response_headers_policy,
                ),
                domain_names=(domain_names if use_custom_domain else None),
                certificate=ui_certificate,
                minimum_protocol_version=cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021,
                web_acl_id=(web_acl_arn or None),
                enable_logging=True,
                log_bucket=self.cf_log_bucket,
                log_includes_cookies=False,
                default_root_object="index.html",
                error_responses=[
                    cloudfront.ErrorResponse(
                        http_status=403,
                        response_http_status=200,
                        response_page_path="/index.html",
                    ),
                    cloudfront.ErrorResponse(
                        http_status=404,
                        response_http_status=200,
                        response_page_path="/index.html",
                    ),
                ],
                **geo_kwargs,
            )
        self.distribution = distribution

        self.ui_bucket.add_to_resource_policy(
            iam.PolicyStatement(
                sid="AllowCloudFrontOAC",
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal("cloudfront.amazonaws.com")],
                actions=["s3:GetObject"],
                resources=[self.ui_bucket.arn_for_objects("*")],
                conditions={
                    "StringEquals": {
                        "AWS:SourceArn": (
                            f"arn:aws:cloudfront::{stack.account}"
                            f":distribution/{distribution.distribution_id}"
                        )
                    }
                },
            )
        )

        ui_deployment = s3deploy.BucketDeployment(
            self,
            "UIDeployment",
            sources=[s3deploy.Source.asset(str(_REACT_DIST_DIR))],
            destination_bucket=self.ui_bucket,
            distribution=distribution,
            distribution_paths=["/*"],
            exclude=["config.json"],
        )

        # The React app fetches /config.json at startup (see ConfigContext.jsx).
        # Keys must match the VITE_* names expected by src/config/env.js.
        config_json_parts = [
            '{\n',
            '  "VITE_COGNITO_REGION": "', region, '",\n',
            '  "VITE_COGNITO_USER_POOL_ID": "', cognito_user_pool_id, '",\n',
            '  "VITE_COGNITO_CLIENT_ID": "', cognito_client_id, '",\n',
            '  "VITE_TICKET_API_URL": "', ticket_api_url or "", '",\n',
            '  "VITE_TICKET_API_KEY": "', ticket_api_key or "", '",\n',
            '  "VITE_WEBSOCKET_BASE_URL": "', websocket_url or "", '",\n',
            '  "VITE_BRAND_NAME": "', config.BRAND_NAME, '",\n',
            '  "VITE_APP_TITLE": "', config.APP_TITLE, '",\n',
            '  "VITE_FOOTER_TEXT": "', config.FOOTER_TEXT, '",\n',
            '  "VITE_SESSION_FIELDS": ', config.SESSION_FIELDS_JSON, '\n',
            '}\n',
        ]
        config_json_body = cdk.Fn.join("", config_json_parts)

        config_upload = cr.AwsCustomResource(
            self,
            "ConfigJsonUpload",
            install_latest_aws_sdk=False,
            on_create=cr.AwsSdkCall(
                service="S3",
                action="putObject",
                parameters={
                    "Bucket": self.ui_bucket.bucket_name,
                    "Key": "config.json",
                    "ContentType": "application/json",
                    "CacheControl": "no-cache, no-store, must-revalidate",
                    "Body": config_json_body,
                },
                physical_resource_id=cr.PhysicalResourceId.of("config-json"),
            ),
            on_update=cr.AwsSdkCall(
                service="S3",
                action="putObject",
                parameters={
                    "Bucket": self.ui_bucket.bucket_name,
                    "Key": "config.json",
                    "ContentType": "application/json",
                    "CacheControl": "no-cache, no-store, must-revalidate",
                    "Body": config_json_body,
                },
                physical_resource_id=cr.PhysicalResourceId.of("config-json"),
            ),
            policy=cr.AwsCustomResourcePolicy.from_statements(
                [
                    iam.PolicyStatement(
                        actions=["s3:PutObject"],
                        resources=[self.ui_bucket.arn_for_objects("config.json")],
                    ),
                ]
            ),
        )
        config_upload.node.add_dependency(ui_deployment)

        cloudfront_https = cdk.Fn.join(
            "", ["https://", distribution.distribution_domain_name]
        )

        CfnOutput(self, "FrontendUIBucket", value=self.ui_bucket.bucket_name)
        CfnOutput(self, "FrontendCloudFrontUrl", value=cloudfront_https)
        CfnOutput(
            self,
            "FrontendDistributionId",
            value=distribution.distribution_id,
        )
