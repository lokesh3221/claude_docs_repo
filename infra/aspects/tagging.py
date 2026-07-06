"""Mandatory resource tags via CDK Aspect (jsii-compatible).

Not added to `cdk.App` by default: applying tagging Aspects at app scope can
trigger an infinite aspect loop with some `aws-cdk-lib` versions. The stack
applies `cdk.Tags.of(stack)` in `app.py` instead.
You may try `cdk.Aspects.of(stack).add(MandatoryTagsAspect())` on the stack only.
"""

from __future__ import annotations

import aws_cdk as cdk
import jsii
import constants
from constructs import IConstruct


@jsii.implements(cdk.IAspect)
class MandatoryTagsAspect:
    """Applies Project, Environment, ManagedBy to all taggable nodes."""

    def visit(self, node: IConstruct) -> None:
        if cdk.TagManager.is_taggable(node):
            cdk.Tags.of(node).add("Project", constants.APP_NAME)
            cdk.Tags.of(node).add("Environment", constants.DEPLOY_ENV)
            cdk.Tags.of(node).add("ManagedBy", "aws-cdk")
