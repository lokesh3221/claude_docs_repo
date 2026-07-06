from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(_ROOT))

import aws_cdk as cdk

import config
from infra.aspects.cdk_nag_suppressions import apply_cdk_nag
from infra.cdk_utils import validate_bedrock_models
from infra.context_loader import apply_context_overrides, resolve_stage
from infra.stacks.ai_stack import AIStack
from infra.stacks.auth_stack import AuthStack
from infra.stacks.compute_stack import ComputeStack
from infra.stacks.edge_security_stack import EdgeSecurityStack
from infra.stacks.foundation_stack import FoundationStack
from infra.stacks.frontend_stack import FrontendStack


def main() -> None:
    app = cdk.App()

    apply_context_overrides(app)

    stage = resolve_stage(app)
    account = app.node.try_get_context("account") or os.environ.get("CDK_DEFAULT_ACCOUNT")
    region = app.node.try_get_context("region") or os.environ.get("CDK_DEFAULT_REGION")

    if not account or not region:
        sys.exit(
            "ERROR: AWS account and region are required.\n"
            "Provide via CDK context (-c account=... -c region=...) "
            "or set CDK_DEFAULT_ACCOUNT / CDK_DEFAULT_REGION env vars."
        )

    env = cdk.Environment(account=account, region=region)
    env_us_east_1 = cdk.Environment(account=account, region="us-east-1")

    validate_bedrock_models(region, config)

    foundation = FoundationStack(app, f"Foundation-{stage}", stage=stage, env=env)
    auth = AuthStack(app, f"Auth-{stage}", foundation=foundation, stage=stage, env=env)
    ai = AIStack(app, f"AI-{stage}", foundation=foundation, auth=auth, stage=stage, env=env)
    compute = ComputeStack(app, f"Compute-{stage}", foundation=foundation, auth=auth, ai=ai, stage=stage, env=env)
    edge = EdgeSecurityStack(app, f"EdgeSecurity-{stage}", stage=stage, env=env_us_east_1)
    frontend = FrontendStack(
        app,
        f"Frontend-{stage}",
        compute=compute,
        auth=auth,
        stage=stage,
        env=env,
        edge_web_acl_arn=edge.web_acl_arn,
    )
    frontend.add_dependency(edge)

    apply_cdk_nag(
        {
            "foundation": foundation,
            "auth": auth,
            "ai": ai,
            "compute": compute,
            "edge": edge,
            "frontend": frontend,
        }
    )

    for stack in [foundation, auth, ai, compute, edge, frontend]:
        cdk.Tags.of(stack).add("Project", config.APP_NAME)
        cdk.Tags.of(stack).add("Environment", stage)
        cdk.Tags.of(stack).add("Customer", config.CUSTOMER_ID)
        cdk.Tags.of(stack).add("ManagedBy", "aws-cdk")

    app.synth()


if __name__ == "__main__":
    main()
