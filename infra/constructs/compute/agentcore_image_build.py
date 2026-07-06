
from __future__ import annotations

from pathlib import Path

import aws_cdk as cdk
from aws_cdk import (
    CustomResource,
    Duration,
    RemovalPolicy,
    aws_codebuild as codebuild,
    aws_ecr as ecr,
    aws_iam as iam,
    aws_kms as kms,
    aws_lambda as lambda_,
    aws_logs as logs,
    aws_s3_assets as s3_assets,
)
from constructs import Construct, IConstruct

import config

_REPO_ROOT = str(Path(__file__).resolve().parents[3])
_BUILDSPEC = str(Path(__file__).resolve().parents[2] / "codebuild" / "agentcore-image.buildspec.yml")

class AgentCoreImageBuildConstruct(Construct):

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        stage: str,
        account: str,
        region: str,
        extras_key: kms.IKey,
        logs_key: kms.IKey,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        is_prod = stage == "prod"

        self._image_uris: dict[str, str] = {}
        self._repositories: dict[str, ecr.Repository] = {}

        source = s3_assets.Asset(
            self,
            "Source",
            path=_REPO_ROOT,
            exclude=list(config.DOCKER_EXCLUDES),
        )
        image_tag = source.asset_hash[:12]

        codebuild_role = iam.Role(
            self,
            "CodeBuildRole",
            role_name=cdk.Fn.join("-", [config.CODEBUILD_PROJECT_NAME_PREFIX, "role"])[:64],
            assumed_by=iam.ServicePrincipal("codebuild.amazonaws.com"),
        )
        source.grant_read(codebuild_role)
        codebuild_role.add_to_policy(
            iam.PolicyStatement(
                actions=["ecr:GetAuthorizationToken"],
                resources=["*"],
            )
        )
        codebuild_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "logs:CreateLogGroup",
                    "logs:CreateLogStream",
                    "logs:PutLogEvents",
                ],
                resources=[
                    f"arn:aws:logs:{region}:{account}:log-group:/aws/codebuild/{config.CODEBUILD_PROJECT_NAME_PREFIX}*"
                ],
            )
        )

        trigger_role = iam.Role(
            self,
            "TriggerRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
        )
        trigger_role.add_to_policy(
            iam.PolicyStatement(
                actions=["logs:CreateLogStream", "logs:PutLogEvents"],
                resources=[
                    f"arn:aws:logs:{region}:{account}:log-group:/aws/lambda/*"
                ],
            )
        )
        trigger_role.add_to_policy(
            iam.PolicyStatement(
                actions=["logs:CreateLogGroup"],
                resources=[
                    f"arn:aws:logs:{region}:{account}:*"
                ],
            )
        )

        trigger_fn = lambda_.Function(
            self,
            "TriggerFn",
            function_name=cdk.Fn.join("-", [config.CODEBUILD_PROJECT_NAME_PREFIX, "trigger"])[:64],
            runtime=lambda_.Runtime.PYTHON_3_14,
            handler="handler.handler",
            code=lambda_.Code.from_asset(
                str(Path(__file__).resolve().parents[2] / "lambda" / "codebuild_trigger")
            ),
            timeout=Duration.seconds(900),
            memory_size=256,
            role=trigger_role,
            reserved_concurrent_executions=1,
            tracing=lambda_.Tracing.ACTIVE,

            log_group=logs.LogGroup(
                self,
                "TriggerFnLogs",
                retention=logs.RetentionDays.THREE_MONTHS,
                removal_policy=RemovalPolicy.DESTROY,
                encryption_key=logs_key,
            ),
        )
        trigger_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "codebuild:StartBuild",
                    "codebuild:BatchGetBuilds",
                    "codebuild:BatchGetProjects",
                    "codebuild:ListBuildsForProject",
                ],
                resources=[
                    f"arn:aws:codebuild:{region}:{account}:project/{config.CODEBUILD_PROJECT_NAME_PREFIX}*"
                ],
            )
        )

        targets = {n: f"docker/{n}/Dockerfile" for n in config.ALL_RUNTIMES}
        prev_trigger: IConstruct | None = None

        for name, dockerfile in targets.items():
            repo_name = config.AGENTCORE_ECR_NAMES.get(name, f"{config.PREFIX}-{name}-{stage}")
            repo = ecr.Repository(
                self,
                f"{name.capitalize()}Repo",
                repository_name=repo_name,
                image_scan_on_push=True,
                image_tag_mutability=ecr.TagMutability.IMMUTABLE,
                encryption=ecr.RepositoryEncryption.KMS,
                encryption_key=extras_key,
                lifecycle_rules=[
                    ecr.LifecycleRule(
                        rule_priority=1,
                        description="Retain 10 most recent images",
                        max_image_count=10,
                        tag_status=ecr.TagStatus.ANY,
                    )
                ],
                removal_policy=RemovalPolicy.RETAIN if is_prod else RemovalPolicy.DESTROY,
                empty_on_delete=(not is_prod),
            )
            repo.grant_pull_push(codebuild_role)
            self._repositories[name] = repo

            image_uri = f"{repo.repository_uri}:{image_tag}"
            self._image_uris[name] = image_uri

            project_name = cdk.Fn.join("-", [config.CODEBUILD_PROJECT_NAME_PREFIX, name])
            codebuild_role.add_to_policy(
                iam.PolicyStatement(
                    actions=["codebuild:StartBuild", "codebuild:BatchGetBuilds", "codebuild:BatchGetProjects"],
                    resources=[
                        f"arn:aws:codebuild:{region}:{account}:project/{config.CODEBUILD_PROJECT_NAME_PREFIX}*"
                    ],
                )
            )

            project = codebuild.Project(
                self,
                f"{name.capitalize()}Build",
                project_name=cdk.Fn.join("-", [config.CODEBUILD_PROJECT_NAME_PREFIX, name]),
                role=codebuild_role,

                encryption_key=extras_key,
                source=codebuild.Source.s3(
                    bucket=source.bucket,
                    path=source.s3_object_key,
                ),
                environment=codebuild.BuildEnvironment(
                    build_image=codebuild.LinuxArmBuildImage.AMAZON_LINUX_2_STANDARD_3_0,
                    compute_type=codebuild.ComputeType.LARGE,
                    privileged=True,
                ),
                environment_variables={
                    "AWS_DEFAULT_REGION": codebuild.BuildEnvironmentVariable(value=region),
                    "AWS_ACCOUNT_ID": codebuild.BuildEnvironmentVariable(value=account),
                    "DOCKERFILE_PATH": codebuild.BuildEnvironmentVariable(value=dockerfile),
                    "IMAGE_URI": codebuild.BuildEnvironmentVariable(value=image_uri),
                },
                build_spec=codebuild.BuildSpec.from_asset(_BUILDSPEC),
                timeout=Duration.minutes(45),
            )

            build_trigger = CustomResource(
                self,
                f"{name.capitalize()}BuildTrigger",
                service_token=trigger_fn.function_arn,
                properties={
                    "ProjectName": project.project_name,
                    "WaitForCompletion": True,
                    "SourceHash": source.asset_hash,
                },
            )
            build_trigger.node.add_dependency(project)
            if prev_trigger is not None:
                build_trigger.node.add_dependency(prev_trigger)
            prev_trigger = build_trigger

    def image_uri(self, name: str) -> str:
        return self._image_uris[name]

    def repository(self, name: str) -> ecr.Repository:
        return self._repositories[name]
