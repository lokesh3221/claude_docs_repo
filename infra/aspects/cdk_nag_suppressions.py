"""cdk-nag setup and documented suppressions.

The suppressions here are intentionally stack-scoped so the first nag report is
usable for this existing internal/dev-oriented CDK app. Keep each reason
specific enough that future reviewers can decide whether to fix or continue
accepting the finding.
"""

from __future__ import annotations

import aws_cdk as cdk
from cdk_nag import AwsSolutionsChecks, NagSuppressions


def _apply_checks(stack: cdk.Stack) -> None:
    cdk.Aspects.of(stack).add(AwsSolutionsChecks(verbose=True))


def apply_cdk_nag(stack_by_name: dict[str, cdk.Stack]) -> None:
    """Attach AwsSolutions checks and suppress expected findings per stack."""
    for stack in stack_by_name.values():
        _apply_checks(stack)

    foundation = stack_by_name["foundation"]
    NagSuppressions.add_stack_suppressions(
        foundation,
        [
            {
                "id": "AwsSolutions-VPC3",
                "reason": (
                    "The stack creates an explicit allow-all Network ACL to "
                    "mirror the default VPC subnet behavior while keeping subnet "
                    "and routing resources fully controlled as L1 constructs."
                ),
            },
            {
                "id": "AwsSolutions-VPC7",
                "reason": (
                    "VPC Flow Logs are not enabled in the baseline deployment to "
                    "avoid creating log storage and retention resources before a "
                    "customer logging destination is selected."
                ),
            },
            {
                "id": "AwsSolutions-S1",
                "reason": (
                    "Server access logging is not enabled for the internal "
                    "knowledge-document bucket because this deployment is "
                    "destroyable and currently optimized for development use."
                ),
            },
            {
                "id": "AwsSolutions-DDB3",
                "reason": (
                    "Point-in-time recovery is not enabled for chat/session "
                    "tables because the stored data is operational and "
                    "ephemeral for this internal deployment."
                ),
            },
            {
                "id": "AwsSolutions-RDS10",
                "reason": (
                    "Deletion protection is intentionally disabled because the "
                    "README documents full stack destroy behavior for non-prod "
                    "environments."
                ),
            },
            {
                "id": "AwsSolutions-RDS11",
                "reason": (
                    "Aurora PostgreSQL uses the standard PostgreSQL port 5432 "
                    "to match Lambda client configuration and pgvector tooling."
                ),
            },
            {
                "id": "AwsSolutions-RDS13",
                "reason": (
                    "Aurora engine lifecycle controls are managed explicitly by "
                    "the configured engine version and deployment process."
                ),
            },
            {
                "id": "AwsSolutions-IAM4",
                "reason": (
                    "CDK-generated custom resources for S3 deployment and "
                    "auto-delete behavior use AWS managed Lambda execution "
                    "policies."
                ),
            },
            {
                "id": "AwsSolutions-IAM5",
                "reason": (
                    "CDK-generated custom resources require wildcard access to "
                    "manage generated S3 deployment objects during stack create, "
                    "update, and destroy."
                ),
            },
            {
                "id": "AwsSolutions-L1",
                "reason": (
                    "The Lambda runtime for CDK-generated S3 bucket deployment "
                    "custom resources is controlled by the AWS CDK library "
                    "version rather than this application's Lambda settings."
                ),
            },
        ],
    )

    auth = stack_by_name["auth"]
    NagSuppressions.add_stack_suppressions(
        auth,
        [
            {
                "id": "AwsSolutions-COG2",
                "reason": (
                    "MFA is intentionally disabled for the seeded internal "
                    "administrator login flow in this deployment."
                ),
            },
            {
                "id": "AwsSolutions-COG3",
                "reason": (
                    "Cognito advanced security mode is not enabled to avoid "
                    "additional account configuration and cost for this "
                    "internal baseline deployment."
                ),
            },
            {
                "id": "AwsSolutions-COG8",
                "reason": (
                    "The Cognito user pool is not configured for the Plus feature "
                    "plan in this baseline deployment to avoid additional account "
                    "configuration and cost."
                ),
            },
            {
                "id": "AwsSolutions-IAM5",
                "reason": (
                    "The Cognito admin password custom resource needs scoped SDK "
                    "permissions against CDK-generated Cognito resources."
                ),
            },
            {
                "id": "AwsSolutions-IAM4",
                "reason": (
                    "The CDK-generated Cognito admin password custom-resource "
                    "Lambda uses the AWS managed basic execution policy."
                ),
            },
            {
                "id": "AwsSolutions-L1",
                "reason": (
                    "The Lambda runtime for the CDK-generated Cognito admin "
                    "password custom resource is controlled by the AWS CDK "
                    "custom-resource framework."
                ),
            },
        ],
    )

    ai = stack_by_name["ai"]
    NagSuppressions.add_stack_suppressions(
        ai,
        [
            {
                "id": "AwsSolutions-IAM4",
                "reason": (
                    "The Bedrock knowledge-base database bootstrap Lambda uses "
                    "AWS managed Lambda execution and VPC access policies."
                ),
            },
            {
                "id": "AwsSolutions-IAM5",
                "reason": (
                    "The Bedrock knowledge-base role and bootstrap resources use "
                    "generated RDS, S3, Secrets Manager, and Bedrock ARNs that "
                    "require wildcard or tokenized resource patterns."
                ),
            },
            {
                "id": "AwsSolutions-EC23",
                "reason": (
                    "The bootstrap Lambda reuses the internal VPC security group "
                    "model so it can reach Aurora and AWS service endpoints."
                ),
            },
            {
                "id": "AwsSolutions-L1",
                "reason": (
                    "The knowledge-base bootstrap Lambda and its CDK provider use "
                    "the Python runtime supported by the current application and "
                    "AWS CDK custom-resource framework."
                ),
            },
        ],
    )

    compute = stack_by_name["compute"]
    NagSuppressions.add_stack_suppressions(
        compute,
        [
            {
                "id": "AwsSolutions-IAM4",
                "reason": (
                    "Application Lambdas use AWS managed basic execution and VPC "
                    "access policies generated by CDK for standard Lambda "
                    "operation."
                ),
            },
            {
                "id": "AwsSolutions-IAM5",
                "reason": (
                    "Compute resources need wildcard or tokenized ARNs for "
                    "Bedrock model invocation, AgentCore runtime invocation, ECR "
                    "authorization, generated API Gateway connection ARNs, and "
                    "CDK-managed custom resources."
                ),
            },
            {
                "id": "AwsSolutions-L1",
                "reason": (
                    "Application Lambdas are configured for Python 3.12, which is "
                    "the runtime used by the source code and packaged Lambda "
                    "layers in this repository."
                ),
            },
            {
                "id": "AwsSolutions-APIG1",
                "reason": (
                    "REST API access logging is not enabled in the current "
                    "baseline; operational logging is handled primarily through "
                    "Lambda logs."
                ),
            },
            {
                "id": "AwsSolutions-COG4",
                "reason": (
                    "CORS OPTIONS preflight methods intentionally omit a Cognito "
                    "authorizer because browsers send OPTIONS without JWT "
                    "credentials. All data POST methods (Ticket_classification, "
                    "v1/classify, File_Delete, v1/files/delete) require both the "
                    "native Cognito User Pool authorizer and an API key."
                ),
            },
            {
                "id": "AwsSolutions-APIG4",
                "reason": (
                    "WebSocket authorization is enforced once, at the $connect "
                    "route, by the custom Lambda REQUEST authorizer (validating "
                    "the Cognito JWT passed as a query-string token). The "
                    "$disconnect and $default routes operate only on an "
                    "already-authorized connection and therefore cannot — and "
                    "per AWS guidance should not — re-run an authorizer. All REST "
                    "methods use a native Cognito User Pool authorizer."
                ),
            },
            {
                "id": "AwsSolutions-APIG6",
                "reason": (
                    "API Gateway execution logging is not enabled in the current "
                    "baseline; Lambda and application logs are used for request "
                    "diagnostics."
                ),
            },
            {
                "id": "AwsSolutions-APIG7",
                "reason": (
                    "X-Ray tracing is not enabled for API Gateway in this "
                    "baseline deployment."
                ),
            },
            {
                "id": "AwsSolutions-SMG4",
                "reason": (
                    "The frontend and AgentCore runtime configuration secret "
                    "contains deployment-provided API settings; automatic "
                    "rotation is not configured because the external credential "
                    "rotation process is managed outside this CDK app."
                ),
            },
        ],
    )

    frontend = stack_by_name["frontend"]
    NagSuppressions.add_stack_suppressions(
        frontend,
        [
            {
                "id": "AwsSolutions-S1",
                "reason": (
                    "Server access logging is not enabled for the private "
                    "frontend UI bucket or the CloudFront access-log bucket "
                    "itself in this baseline deployment."
                ),
            },
            {
                "id": "AwsSolutions-CFR4",
                "reason": (
                    "minimum_protocol_version is set to TLS_V1_2_2021 on the "
                    "distribution and is actively enforced when a custom domain + "
                    "us-east-1 ACM certificate are supplied via the "
                    "customDomainName / acmCertificateArn CDK context "
                    "(constructs/frontend/react_frontend.py). This suppression "
                    "covers only the fallback case where no custom domain is "
                    "configured and the distribution serves on the default "
                    "*.cloudfront.net certificate, whose viewer security policy "
                    "is managed by CloudFront and cannot be overridden."
                ),
            },
            {
                "id": "AwsSolutions-IAM4",
                "reason": (
                    "CDK-generated deployment and custom-resource Lambdas use "
                    "AWS managed Lambda execution policies."
                ),
            },
            {
                "id": "AwsSolutions-IAM5",
                "reason": (
                    "CDK-generated frontend deployment and config upload custom "
                    "resources require wildcard access to generated S3 objects "
                    "and CloudFront invalidation resources."
                ),
            },
            {
                "id": "AwsSolutions-L1",
                "reason": (
                    "The Lambda runtime for CDK-generated frontend deployment and "
                    "config upload custom resources is controlled by the AWS CDK "
                    "library version rather than this application."
                ),
            },
        ],
    )
