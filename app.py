from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import aws_cdk as cdk

import constants
import config
from infra.cdk_nag import apply_cdk_nag
from infra.cdk_utils import validate_bedrock_models
from infra.stacks.auth_stack import AuthStack
from infra.stacks.compute_stack import ComputeStack
from infra.stacks.foundation_stack import FoundationStack
from infra.stacks.frontend_stack import FrontendStack
from infra.stacks.waf_stack import WafStack

def _apply_context_overrides(app: cdk.App, region: str) -> None:
    mapping = {
        "prefix":          "STACK_PHYSICAL_PREFIX",
        "appName":         "APP_NAME",
        "brandDomain":     "BRAND_DOMAIN",
        "appShortName":    "APP_SHORT_NAME",
        "regionCode":      "REGION_CODE",
        "stage":           "STAGE",
    }
    for ctx_key, attr in mapping.items():
        v = app.node.try_get_context(ctx_key)
        if v:
            setattr(constants, attr, str(v))

    constants.REGION_NAME = str(region)

def _enforce_agentcore_network_posture(app: cdk.App) -> None:
    in_vpc = str(app.node.try_get_context("agentcoreInVpc") or "true").lower() == "true"
    if in_vpc:
        return

    ack = str(app.node.try_get_context("acknowledgePublicAgentcore") or "false").lower() == "true"
    if not ack:
        sys.exit(
            "agentcoreInVpc is false: AgentCore sub-agent runtimes would be publicly "
            "reachable. Set agentcoreInVpc=true (the default), or, only after confirming "
            "JWT authorization is enforced on every public runtime, re-run with "
            "-c acknowledgePublicAgentcore=true."
        )
    cdk.Annotations.of(app).add_warning(
        "agentcoreInVpc=false: sub-agent runtimes are deployed publicly. Verify JWT "
        "authorization on every runtime; VPC isolation is the recommended posture."
    )

def main() -> None:
    app = cdk.App()

    _enforce_agentcore_network_posture(app)

    stage = str(app.node.try_get_context("stage") or os.environ.get("CDK_STAGE", "dev"))
    account = app.node.try_get_context("account") or os.environ.get("CDK_DEFAULT_ACCOUNT")
    region = app.node.try_get_context("region") or os.environ.get("CDK_DEFAULT_REGION")

    if not account or not region:
        sys.exit(
            "Set account and region: cdk deploy -c account=<id> -c region=<name> "
            "or export CDK_DEFAULT_ACCOUNT and CDK_DEFAULT_REGION."
        )

    _apply_context_overrides(app, str(region))
    constants.STAGE = stage
    constants.recompute()
    config.refresh()

    validate_bedrock_models(str(region), config)

    env = cdk.Environment(account=str(account), region=str(region))
    us_east_env = cdk.Environment(account=str(account), region="us-east-1")

    waf = WafStack(app, f"Waf-{stage}", stage=stage, env=us_east_env)
    foundation = FoundationStack(app, f"Foundation-{stage}", stage=stage, env=env)
    auth = AuthStack(app, f"Auth-{stage}", foundation=foundation, stage=stage, env=env)
    compute = ComputeStack(app, f"Compute-{stage}", foundation=foundation, stage=stage, env=env)
    compute.add_dependency(auth)
    frontend = FrontendStack(
        app,
        f"Frontend-{stage}",
        compute=compute,
        auth=auth,
        foundation=foundation,
        stage=stage,
        web_acl_arn=waf.web_acl_arn,
        env=env,
    )

    optional_tags = {
        "IT-COI_SRCR": app.node.try_get_context("coiSrcr"),
        "IT-COI_CREATEDBY": app.node.try_get_context("coiCreatedBy") or "aws-cdk",
        "IT-COI_CREATEDON": app.node.try_get_context("coiCreatedOn"),
    }

    for stack in (waf, foundation, auth, compute, frontend):
        cdk.Tags.of(stack).add("Project", config.APP_NAME)
        cdk.Tags.of(stack).add("Environment", stage)
        cdk.Tags.of(stack).add("AppShortName", config.APP_SHORT_NAME)
        cdk.Tags.of(stack).add("ManagedBy", "aws-cdk")
        for key, value in optional_tags.items():
            if value:
                cdk.Tags.of(stack).add(key, str(value))

    stacks = [waf, foundation, auth, compute, frontend]

    apply_cdk_nag(app, stacks)

    app.synth()

if __name__ == "__main__":
    main()
