from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    aws_certificatemanager as acm,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_kms as kms,
    aws_s3 as s3,
    aws_s3_deployment as s3deploy,
)
from constructs import Construct

_REPO_ROOT = str(Path(__file__).resolve().parents[3])

_BUILD_CMD = (
    "set -eux && "
    "cp -r /asset-input/frontend /tmp/fe && "
    "cd /tmp/fe && npm ci --prefer-offline && npm run build && "
    "cp -r dist/. /asset-output/"
)

_BUILD_CONTEXT_EXCLUDES = [
    ".git",
    ".cursor",
    "cdk.out",
    ".venv",
    "backend",
    "docker",
    "infra",
    "scripts",
    "frontend/node_modules",
    "frontend/dist",
    "frontend/.vite",
]

class ReactFrontendConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: Any,
        stage: str,
        region: str,
        user_pool_id: str,
        user_pool_client_id: str,
        identity_pool_id: str,
        supervisor_runtime_arn: str,
        supervisor_endpoint_arn: str,
        extras_key: kms.IKey,
        logs_key: kms.IKey,
        web_acl_arn: str | None = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        is_prod = stage == "prod"

        cf_log_bucket = s3.Bucket(
            self,
            "CfLogBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            object_ownership=s3.ObjectOwnership.OBJECT_WRITER,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=True,
            removal_policy=RemovalPolicy.RETAIN if is_prod else RemovalPolicy.DESTROY,
            auto_delete_objects=(not is_prod),
            lifecycle_rules=[s3.LifecycleRule(expiration=Duration.days(90))],
        )

        self.spa_bucket = s3.Bucket(
            self,
            "SpaBucket",
            bucket_name=cdk.Fn.join(
                "-", [config.S3_FRONTEND_BUCKET_NAME_PREFIX, cdk.Aws.ACCOUNT_ID]
            ),
            encryption_key=extras_key,
            encryption=s3.BucketEncryption.KMS,
            versioned=True,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            enforce_ssl=True,
            auto_delete_objects=(not is_prod),
            removal_policy=RemovalPolicy.RETAIN if is_prod else RemovalPolicy.DESTROY,
            server_access_logs_bucket=cf_log_bucket,
            server_access_logs_prefix="spa-bucket/",
        )

        geo_allowlist = str(
            self.node.try_get_context("geoRestrictionAllowlist") or "IN"
        )
        self._geo_restriction = None
        if geo_allowlist.strip().upper() != "NONE":
            countries = [c.strip().upper() for c in geo_allowlist.split(",") if c.strip()]
            if countries:
                self._geo_restriction = cloudfront.GeoRestriction.allowlist(*countries)

        custom_domain = self.node.try_get_context("customDomainName")
        acm_cert_arn = self.node.try_get_context("acmCertificateArn")
        certificate = None
        domain_names = None
        if custom_domain and acm_cert_arn:
            certificate = acm.Certificate.from_certificate_arn(
                self, "EdgeCert", str(acm_cert_arn)
            )
            domain_names = [str(custom_domain)]

        oac = cloudfront.S3OriginAccessControl(
            self,
            "OAC",
            description=f"OAC for RCA Bot SPA ({stage})",
            signing=cloudfront.Signing.SIGV4_NO_OVERRIDE,
        )

        headers_policy = cloudfront.ResponseHeadersPolicy(
            self,
            "SecurityHeaders",
            response_headers_policy_name=f"{config.CLOUDFRONT_COMMENT}-headers",
            security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=Duration.days(730),
                    include_subdomains=True,
                    preload=True,
                    override=True,
                ),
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
                xss_protection=cloudfront.ResponseHeadersXSSProtection(
                    protection=True,
                    mode_block=True,
                    override=True,
                ),
                content_security_policy=cloudfront.ResponseHeadersContentSecurityPolicy(
                    content_security_policy=(
                        "default-src 'self'; "
                        "connect-src 'self' https://*.amazonaws.com https://*.amazoncognito.com; "
                        "img-src 'self' data:; "
                        "style-src 'self' 'unsafe-inline'; "
                        "script-src 'self'; "
                        "object-src 'none'; "
                        "base-uri 'self'; "
                        "form-action 'self'; "
                        "frame-ancestors 'none'; "
                        "upgrade-insecure-requests;"
                    ),
                    override=True,
                ),
            ),
            custom_headers_behavior=cloudfront.ResponseCustomHeadersBehavior(
                custom_headers=[

                    cloudfront.ResponseCustomHeader(
                        header="Permissions-Policy",
                        value="camera=(), microphone=(), geolocation=(), payment=(), usb=()",
                        override=True,
                    ),

                    cloudfront.ResponseCustomHeader(
                        header="Cross-Origin-Opener-Policy",
                        value="same-origin",
                        override=True,
                    ),
                    cloudfront.ResponseCustomHeader(
                        header="Cross-Origin-Resource-Policy",
                        value="same-origin",
                        override=True,
                    ),
                ],
            ),
        )

        self.distribution = cloudfront.Distribution(
            self,
            "Distribution",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(
                    self.spa_bucket,
                    origin_access_control=oac,
                ),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                allowed_methods=cloudfront.AllowedMethods.ALLOW_GET_HEAD,
                compress=True,
                response_headers_policy=headers_policy,
            ),
            default_root_object="index.html",
            error_responses=[
                cloudfront.ErrorResponse(
                    http_status=403,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=cdk.Duration.seconds(0),
                ),
                cloudfront.ErrorResponse(
                    http_status=404,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=cdk.Duration.seconds(0),
                ),
            ],
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
            comment=config.CLOUDFRONT_COMMENT,
            certificate=certificate,
            domain_names=domain_names,
            minimum_protocol_version=cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
            enable_ipv6=True,
            enable_logging=True,
            log_bucket=cf_log_bucket,
            log_file_prefix="cf-distribution/",
            web_acl_id=web_acl_arn,
            geo_restriction=self._geo_restriction,
        )

        skip_bundle = (
            os.environ.get("RCA_SKIP_FRONTEND_BUNDLE", "").lower() in ("1", "true", "yes")
            or str(self.node.try_get_context("skipFrontendBundle") or "").lower() == "true"
        )
        if skip_bundle:
            app_source = s3deploy.Source.data(
                "index.html",
                "<!doctype html><title>RCA Bot</title>",
            )
        else:
            app_source = s3deploy.Source.asset(
                _REPO_ROOT,
                exclude=_BUILD_CONTEXT_EXCLUDES,
                bundling=cdk.BundlingOptions(

                    image=cdk.DockerImage.from_registry(
                        "node:20-slim@sha256:2cf067cfed83d5ea958367df9f966191a942351a2df77d6f0193e162b5febfc0"
                    ),
                    command=["bash", "-c", _BUILD_CMD],
                    output_type=cdk.BundlingOutput.NOT_ARCHIVED,
                    environment={"CI": "true"},
                ),
            )

        s3deploy.BucketDeployment(
            self,
            "DeployApp",
            sources=[
                app_source,
                s3deploy.Source.json_data(
                    "config.json",
                    {
                        "region": region,
                        "userPoolId": user_pool_id,
                        "userPoolClientId": user_pool_client_id,
                        "identityPoolId": identity_pool_id,
                        "supervisorRuntimeArn": supervisor_runtime_arn,
                        "supervisorEndpointArn": supervisor_endpoint_arn,
                    },
                ),
            ],
            destination_bucket=self.spa_bucket,
            distribution=self.distribution,
            distribution_paths=["/*", "/config.json"],
            prune=True,
        )

        CfnOutput(
            self,
            "CloudFrontUrl",
            value=f"https://{self.distribution.distribution_domain_name}",
            export_name="RcaBotCloudFrontUrl",
        )
        CfnOutput(
            self,
            "SpaBucketName",
            value=self.spa_bucket.bucket_name,
            export_name="RcaBotSpaBucketName",
        )

    @property
    def cloudfront_url(self) -> str:
        return f"https://{self.distribution.distribution_domain_name}"
