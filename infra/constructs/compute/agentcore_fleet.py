from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import (
    aws_bedrockagentcore as agentcore,
    aws_iam as iam,
    aws_kms as kms,
    aws_s3 as s3,
)
from constructs import Construct

import config
from infra.constructs.compute.agentcore_image_build import AgentCoreImageBuildConstruct
from infra.constructs.network.vpc import NetworkConstruct

class AgentCoreFleetConstruct(Construct):

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config_bucket: s3.IBucket,
        dynamo_table,
        runtime_config_secret_name: str,
        region: str,
        account: str,
        network: NetworkConstruct | None = None,
        agentcore_in_vpc: bool = False,
        image_build: AgentCoreImageBuildConstruct | None = None,
        cognito_user_pool_id: str | None = None,
        cognito_user_pool_client_id: str | None = None,
        knowledge_base_id: str = "",
        guardrail_arn: str = "",
        guardrail_id: str = "",
        secrets_key: kms.IKey | None = None,
        ecr_kms_key: kms.IKey | None = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        if image_build is None:
            raise ValueError("image_build is required (AgentCoreImageBuildConstruct)")

        self._image_build = image_build
        self._runtimes: dict[str, agentcore.CfnRuntime] = {}
        self._endpoints: dict[str, agentcore.CfnRuntimeEndpoint] = {}
        self._exec_roles: dict[str, iam.Role] = {}

        _secret_arn_pattern = (
            f"arn:aws:secretsmanager:{region}:{account}:secret:{runtime_config_secret_name}-*"
        )

        for name in config.ALL_RUNTIMES:
            runtime_name = config.AGENTCORE_RUNTIME_NAMES[name]
            container_uri = image_build.image_uri(name)
            ecr_repo = image_build.repository(name)

            exec_role = iam.Role(
                self,
                f"{name.capitalize()}ExecRole",
                role_name=cdk.Fn.join("-", [config.AGENTCORE_RUNTIME_NAMES[name], "exec"])[:64],
                assumed_by=iam.ServicePrincipal(
                    "bedrock-agentcore.amazonaws.com",
                    conditions={
                        "StringEquals": {"aws:SourceAccount": account},
                        "ArnLike": {

                            "aws:SourceArn": f"arn:aws:bedrock-agentcore:{region}:{account}:*"
                        },
                    },
                ),
            )

            self._add_runtime_baseline_permissions(exec_role, region, account, runtime_name)

            exec_role.add_to_policy(
                iam.PolicyStatement(
                    actions=["ecr:GetAuthorizationToken"],
                    resources=["*"],
                    conditions={"StringEquals": {"aws:RequestedRegion": region}},
                )
            )
            ecr_repo.grant_pull(exec_role)

            if ecr_kms_key is not None:
                ecr_kms_key.grant_decrypt(exec_role)

            exec_role.add_to_policy(
                iam.PolicyStatement(
                    actions=["secretsmanager:GetSecretValue"],
                    resources=[_secret_arn_pattern],
                    conditions={"StringEquals": {"aws:ResourceAccount": account}},
                )
            )
            if secrets_key is not None:
                exec_role.add_to_policy(
                    iam.PolicyStatement(
                        actions=["kms:Decrypt", "kms:DescribeKey"],
                        resources=[secrets_key.key_arn],
                    )
                )

            _bedrock_actions = [
                "bedrock:InvokeModel",
                "bedrock:InvokeModelWithResponseStream",
                "bedrock:Converse",
                "bedrock:ConverseStream",
            ]
            exec_role.add_to_policy(
                iam.PolicyStatement(
                    actions=_bedrock_actions,
                    resources=[
                        f"arn:aws:bedrock:{region}:{account}:inference-profile/{config.BEDROCK_INFERENCE_PROFILE_ID}",
                    ],
                    conditions={"StringEquals": {"aws:ResourceAccount": account}},
                )
            )
            exec_role.add_to_policy(
                iam.PolicyStatement(
                    actions=_bedrock_actions,
                    resources=[
                        f"arn:aws:bedrock:*::foundation-model/{config.BEDROCK_FOUNDATION_MODEL_ID}",
                    ],
                )
            )

            config_bucket.grant_read(exec_role)

            exec_role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "logs:CreateLogStream",
                        "logs:PutLogEvents",
                    ],
                    resources=[
                        f"arn:aws:logs:{region}:{account}:log-group:/aws/bedrock-agentcore/runtimes/*",
                        f"arn:aws:logs:{region}:{account}:log-group:/aws/bedrock-agentcore/runtimes/*:*",
                    ],
                )
            )

            self._add_subagent_permissions(name, exec_role, region, account)

            if name == config.SUPERVISOR_NAME:
                dynamo_table.grant_read_write_data(exec_role)

                if knowledge_base_id:
                    exec_role.add_to_policy(
                        iam.PolicyStatement(
                            actions=["bedrock:Retrieve", "bedrock:RetrieveAndGenerate"],
                            resources=[
                                f"arn:aws:bedrock:{region}:{account}:knowledge-base/{knowledge_base_id}"
                            ],
                            conditions={"StringEquals": {"aws:ResourceAccount": account}},
                        )
                    )
                    if guardrail_arn:
                        exec_role.add_to_policy(
                            iam.PolicyStatement(
                                actions=["bedrock:ApplyGuardrail"],
                                resources=[guardrail_arn],
                            )
                        )

            self._exec_roles[name] = exec_role

            runtime_env = {
                "RUNTIME_CONFIG_SECRET_ID": runtime_config_secret_name,
                "AWS_REGION": region,
                "PORT": str(config.AGENTCORE_PORT),
            }

            if agentcore_in_vpc and network is not None:
                net_cfg = agentcore.CfnRuntime.NetworkConfigurationProperty(
                    network_mode="VPC",
                    network_mode_config=agentcore.CfnRuntime.VpcConfigProperty(
                        subnets=[
                            network.subnets[sn].ref
                            for sn in config.PRIVATE_APP_SUBNET_NAMES
                        ],
                        security_groups=[
                            network.security_groups[
                                config.SG_AGENTCORE_NAME
                            ].attr_group_id
                        ],
                    ),
                )
            else:
                net_cfg = agentcore.CfnRuntime.NetworkConfigurationProperty(
                    network_mode="PUBLIC",
                )

            authorizer_cfg = None
            if (
                cognito_user_pool_id
                and cognito_user_pool_client_id
                and name == config.SUPERVISOR_NAME
            ):
                discovery_url = (
                    f"https://cognito-idp.{region}.amazonaws.com/"
                    f"{cognito_user_pool_id}/.well-known/openid-configuration"
                )
                authorizer_cfg = agentcore.CfnRuntime.AuthorizerConfigurationProperty(
                    custom_jwt_authorizer=agentcore.CfnRuntime.CustomJWTAuthorizerConfigurationProperty(
                        discovery_url=discovery_url,
                        allowed_clients=[cognito_user_pool_client_id],
                    ),
                )

            request_header_cfg = None
            if authorizer_cfg is not None:
                request_header_cfg = agentcore.CfnRuntime.RequestHeaderConfigurationProperty(
                    request_header_allowlist=["Authorization"],
                )

            runtime = agentcore.CfnRuntime(
                self,
                f"{name.capitalize()}Runtime",
                agent_runtime_name=runtime_name,
                agent_runtime_artifact=agentcore.CfnRuntime.AgentRuntimeArtifactProperty(
                    container_configuration=agentcore.CfnRuntime.ContainerConfigurationProperty(
                        container_uri=container_uri,
                    )
                ),
                role_arn=exec_role.role_arn,
                network_configuration=net_cfg,
                protocol_configuration="HTTP",
                authorizer_configuration=authorizer_cfg,
                request_header_configuration=request_header_cfg,
                environment_variables=runtime_env,
                description=f"RCA Bot {name} runtime (managed by CDK)",
            )
            default_policy = exec_role.node.try_find_child("DefaultPolicy")
            if default_policy is not None:
                runtime.node.add_dependency(default_policy)

            build_child = image_build.node.find_child(f"{name.capitalize()}BuildTrigger")
            if build_child is not None:
                runtime.node.add_dependency(build_child)

            self._runtimes[name] = runtime

            endpoint = agentcore.CfnRuntimeEndpoint(
                self,
                f"{name.capitalize()}Endpoint",
                agent_runtime_id=runtime.attr_agent_runtime_id,
                name=f"{config.AGENTCORE_RUNTIME_NAMES[name]}_ep",
            )
            endpoint.node.add_dependency(runtime)
            self._endpoints[name] = endpoint

        sub_resources: list[str] = []
        for sub_name in config.SUBAGENTS:
            runtime = self._runtimes[sub_name]
            sub_resources.append(runtime.attr_agent_runtime_arn)
            sub_resources.append(self._endpoints[sub_name].attr_agent_runtime_endpoint_arn)
            sub_resources.append(
                cdk.Fn.sub(
                    "arn:aws:bedrock-agentcore:${AWS::Region}:${AWS::AccountId}:runtime/${RuntimeId}/runtime-endpoint/DEFAULT",
                    {"RuntimeId": runtime.attr_agent_runtime_id},
                )
            )

        self._exec_roles[config.SUPERVISOR_NAME].add_to_policy(
            iam.PolicyStatement(
                actions=["bedrock-agentcore:InvokeAgentRuntime"],
                resources=sub_resources,
                conditions={"StringEquals": {"aws:ResourceAccount": account}},
            )
        )

    def _add_runtime_baseline_permissions(
        self,
        role: iam.Role,
        region: str,
        account: str,
        runtime_name: str,
    ) -> None:
        role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "logs:DescribeLogStreams",
                    "logs:CreateLogGroup",
                ],
                resources=[
                    f"arn:aws:logs:{region}:{account}:log-group:/aws/bedrock-agentcore/runtimes/*",
                ],
            )
        )
        role.add_to_policy(
            iam.PolicyStatement(
                actions=["logs:DescribeLogGroups"],
                resources=[f"arn:aws:logs:{region}:{account}:log-group:*"],
            )
        )
        role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "xray:PutTraceSegments",
                    "xray:PutTelemetryRecords",
                    "xray:GetSamplingRules",
                    "xray:GetSamplingTargets",
                ],
                resources=["*"],
            )
        )
        role.add_to_policy(
            iam.PolicyStatement(
                actions=["cloudwatch:PutMetricData"],
                resources=["*"],
                conditions={
                    "StringEquals": {"cloudwatch:namespace": "bedrock-agentcore"},
                },
            )
        )
        role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "bedrock-agentcore:GetWorkloadAccessToken",
                    "bedrock-agentcore:GetWorkloadAccessTokenForJWT",
                ],
                resources=[
                    f"arn:aws:bedrock-agentcore:{region}:{account}:"
                    "workload-identity-directory/default",
                    f"arn:aws:bedrock-agentcore:{region}:{account}:"
                    f"workload-identity-directory/default/workload-identity/{runtime_name}-*",
                ],
            )
        )

    def _add_subagent_permissions(
        self,
        name: str,
        role: iam.Role,
        region: str,
        account: str,
    ) -> None:
        conditions = {
            "StringEquals": {
                "aws:ResourceAccount": account,
                "aws:RequestedRegion": region,
            }
        }
        log_group_arns = [
            f"arn:aws:logs:{region}:{account}:log-group:*",
            f"arn:aws:logs:{region}:{account}:log-group:*:*",
        ]

        def _logs_read_statements() -> list[iam.PolicyStatement]:
            return [

                iam.PolicyStatement(
                    actions=[
                        "logs:FilterLogEvents",
                        "logs:GetLogEvents",
                        "logs:DescribeLogStreams",
                        "logs:StartQuery",
                    ],
                    resources=log_group_arns,
                ),

                iam.PolicyStatement(
                    actions=[
                        "logs:DescribeLogGroups",
                        "logs:GetQueryResults",
                        "logs:StopQuery",
                    ],
                    resources=["*"],
                    conditions=conditions,
                ),
            ]

        if name == "metadata":

            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "cloudcontrol:GetResource",
                        "cloudcontrol:ListResources",
                        "cloudcontrol:GetResourceRequestStatus",
                        "cloudcontrol:ListResourceRequests",
                        "cloudformation:GetResource",
                    ],
                    resources=["*"],
                    conditions={
                        "StringEquals": {"aws:ResourceAccount": account},
                    },
                )
            )

            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "cloudtrail:LookupEvents",
                        "tag:GetResources",
                    ],
                    resources=["*"],
                    conditions=conditions,
                )
            )

            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "lambda:GetFunction",
                        "lambda:GetFunctionConfiguration",
                        "lambda:ListTags",
                    ],
                    resources=[f"arn:aws:lambda:{region}:{account}:function:*"],
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(

                    actions=["apigateway:GET"],
                    resources=[f"arn:aws:apigateway:{region}::/*"],
                    conditions={
                        "StringEquals": {"aws:ResourceAccount": account},
                    },
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "dynamodb:DescribeTable",
                        "dynamodb:ListTagsOfResource",
                    ],
                    resources=[f"arn:aws:dynamodb:{region}:{account}:table/*"],
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "rds:DescribeDBClusters",
                        "rds:ListTagsForResource",
                    ],
                    resources=[
                        f"arn:aws:rds:{region}:{account}:cluster:*",
                        f"arn:aws:rds:{region}:{account}:db:*",
                    ],
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=["secretsmanager:DescribeSecret"],
                    resources=[
                        f"arn:aws:secretsmanager:{region}:{account}:secret:*"
                    ],
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=["cognito-idp:DescribeUserPool"],
                    resources=[
                        f"arn:aws:cognito-idp:{region}:{account}:userpool/*"
                    ],
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "cloudfront:GetDistribution",
                        "cloudfront:ListTagsForResource",
                    ],
                    resources=[f"arn:aws:cloudfront::{account}:distribution/*"],
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(

                    actions=[
                        "s3:GetBucketLocation",
                        "s3:GetBucketTagging",
                        "s3:GetBucketVersioning",
                        "s3:GetBucketEncryption",
                        "s3:GetBucketPolicy",
                        "s3:GetBucketPublicAccessBlock",
                        "s3:GetBucketLogging",
                    ],
                    resources=["arn:aws:s3:::*"],
                    conditions={
                        "StringEquals": {"aws:ResourceAccount": account},
                    },
                )
            )
        elif name == "cloudtrail":

            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "cloudtrail:LookupEvents",
                        "cloudtrail:DescribeTrails",
                    ],
                    resources=["*"],
                    conditions=conditions,
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=["cloudtrail:GetTrailStatus"],
                    resources=[f"arn:aws:cloudtrail:{region}:{account}:trail/*"],
                )
            )
            for stmt in _logs_read_statements():
                role.add_to_policy(stmt)
        elif name == "cloudwatch":
            for stmt in _logs_read_statements():
                role.add_to_policy(stmt)

            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "cloudwatch:GetMetricData",
                        "cloudwatch:GetMetricStatistics",
                        "cloudwatch:ListMetrics",
                    ],
                    resources=["*"],
                    conditions=conditions,
                )
            )
        elif name == "vpcflow":
            for stmt in _logs_read_statements():
                role.add_to_policy(stmt)

            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "ec2:DescribeVpcs",
                        "ec2:DescribeFlowLogs",
                        "ec2:DescribeNetworkInterfaces",
                    ],
                    resources=["*"],
                    conditions=conditions,
                )
            )
        elif name == config.SUPERVISOR_NAME:

            role.add_to_policy(
                iam.PolicyStatement(
                    actions=[
                        "cloudcontrol:GetResource",
                        "tag:GetResources",
                    ],
                    resources=["*"],
                    conditions=conditions,
                )
            )

    @property
    def supervisor_runtime_arn(self) -> str:
        return self._runtimes[config.SUPERVISOR_NAME].attr_agent_runtime_arn

    @property
    def supervisor_endpoint_arn(self) -> str:
        return self._endpoints[config.SUPERVISOR_NAME].attr_agent_runtime_endpoint_arn

    @property
    def supervisor_exec_role(self) -> iam.Role:
        return self._exec_roles[config.SUPERVISOR_NAME]

    def runtime_arn(self, name: str) -> str:
        return self._runtimes[name].attr_agent_runtime_arn

    def endpoint_arn(self, name: str) -> str:
        return self._endpoints[name].attr_agent_runtime_endpoint_arn
