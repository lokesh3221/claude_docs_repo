"""Lambda fleet wired from local source folders, lambda_manager metadata, and least-privilege policy.json."""

from __future__ import annotations

import json
from pathlib import Path

from aws_cdk import Duration, Size, Stack, aws_ec2 as ec2, aws_iam as iam, aws_lambda as _lambda, aws_s3 as s3
from constructs import Construct

from backend.lambdas.lambda_manager import get_lambda_config


_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_LAYERS_DIR = _PROJECT_ROOT / "backend" / "lambdas" / "layers"
_LAMBDAS_DIR = _PROJECT_ROOT / "backend" / "lambdas" / "zip_files"
_POLICY_FILE = _PROJECT_ROOT / "backend" / "lambdas" / "policy.json"


def _folder_to_function_name(folder_name: str, prefix: str) -> str:
    return f"{prefix}_{folder_name.replace('-', '_')}"


class LambdaFleetConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        vpc,
        lambda_subnets: list[ec2.ISubnet],
        subnet_lookup: dict[str, ec2.ISubnet],
        rds_secret,
        dynamodb_tables: dict,
        config,
        rds_host: str,
        s3_buckets: dict[str, s3.IBucket],
        security_groups: dict[str, ec2.ISecurityGroup],
        cognito_user_pool_id: str = "",
        cognito_client_id: str = "",
        knowledge_base_id: str = "",
        data_source_id: str = "",
        agentcore_runtime_arn: str = "",
        agentcore_runtime_endpoint: str = "",
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.vpc = vpc
        self.lambda_subnets = lambda_subnets
        self.subnet_lookup = subnet_lookup
        self.rds_secret = rds_secret
        self.dynamodb_tables = dynamodb_tables
        self.config = config
        self.rds_host = rds_host
        self.s3_buckets = s3_buckets
        self.security_groups = security_groups
        self.cognito_user_pool_id = cognito_user_pool_id
        self.cognito_client_id = cognito_client_id
        self.knowledge_base_id = knowledge_base_id
        self.data_source_id = data_source_id
        self.agentcore_runtime_arn = agentcore_runtime_arn
        self.agentcore_runtime_endpoint = agentcore_runtime_endpoint
        self.lambda_functions: dict[str, _lambda.Function] = {}
        self.lambda_layers: dict[str, _lambda.LayerVersion] = {}
        self.lambda_settings = {
            folder_name: cfg
            for item in get_lambda_config()
            for folder_name, cfg in item.items()
        }
        self.policy_templates = self._load_policy_templates()

        self._create_layers()
        self._create_lambda_functions()

    def _load_policy_templates(self) -> dict:
        with open(_POLICY_FILE, encoding="utf-8") as fh:
            return json.load(fh)

    def _create_layers(self) -> None:
        shared_dir = _LAYERS_DIR / "shared_utils"
        if shared_dir.is_dir():
            layer = _lambda.LayerVersion(
                self,
                "shared_utils",
                layer_version_name="shared_utils",
                code=_lambda.Code.from_asset(str(shared_dir)),
                compatible_runtimes=[
                    _lambda.Runtime.PYTHON_3_10,
                    _lambda.Runtime.PYTHON_3_11,
                    _lambda.Runtime.PYTHON_3_12,
                ],
                description="Shared taxonomy, config, and prompt loaders",
            )
            self.lambda_layers["shared_utils"] = layer

        if not _LAYERS_DIR.exists():
            return
        for filename in _LAYERS_DIR.iterdir():
            if filename.suffix != ".zip":
                continue
            layer_name = filename.stem.replace(" ", "_")
            layer = _lambda.LayerVersion(
                self,
                layer_name,
                layer_version_name=layer_name,
                code=_lambda.Code.from_asset(str(filename)),
                compatible_runtimes=[
                    _lambda.Runtime.PYTHON_3_10,
                    _lambda.Runtime.PYTHON_3_11,
                    _lambda.Runtime.PYTHON_3_12,
                ],
                description=f"Layer for {layer_name}",
            )
            self.lambda_layers[layer_name] = layer

    def _create_lambda_functions(self) -> None:
        if not _LAMBDAS_DIR.exists():
            return

        for folder in sorted(_LAMBDAS_DIR.iterdir()):
            if not folder.is_dir():
                continue

            folder_name = folder.name
            folder_cfg = self.lambda_settings.get(folder_name)
            if not folder_cfg:
                continue

            function_name = _folder_to_function_name(folder_name, self.config.STACK_PHYSICAL_PREFIX)
            layer_names = folder_cfg.get("layer_config", [])
            layers = [
                self.lambda_layers[name]
                for name in layer_names
                if name in self.lambda_layers
            ]

            role = self._create_lambda_role(function_name, folder_name)
            environment = self._build_environment(folder_name, folder_cfg)
            sg_refs = [
                self.security_groups[name]
                for name in folder_cfg.get("vpc_config", {}).get("SecurityGroupIds", [])
                if name in self.security_groups
            ]
            subnet_refs = [
                self.subnet_lookup[subnet_name]
                for subnet_name in folder_cfg.get("vpc_config", {}).get("SubnetIds", [])
                if subnet_name in self.subnet_lookup
            ]

            general_cfg = folder_cfg["general_config"]
            runtime_name = general_cfg.get("Runtime", "python3.12")
            runtime_map = {
                "python3.10": _lambda.Runtime.PYTHON_3_10,
                "python3.11": _lambda.Runtime.PYTHON_3_11,
                "python3.12": _lambda.Runtime.PYTHON_3_12,
            }
            runtime = runtime_map[runtime_name]
            architecture = _lambda.Architecture.X86_64
            if str(general_cfg.get("Architectures", "x86_64")).lower() == "arm64":
                architecture = _lambda.Architecture.ARM_64

            fn_kwargs = {
                "runtime": runtime,
                "handler": general_cfg.get("Handler", "lambda_function.lambda_handler"),
                "code": _lambda.Code.from_asset(str(folder), exclude=["*.yml", "*.yaml"]),
                "role": role,
                "environment": environment,
                "timeout": Duration.seconds(int(general_cfg.get("Timeout", 120))),
                "memory_size": int(general_cfg.get("MemorySize", 1024)),
                "layers": layers,
                "architecture": architecture,
            }
            ephemeral_storage = general_cfg.get("EphemeralStorage")
            if ephemeral_storage:
                fn_kwargs["ephemeral_storage_size"] = Size.mebibytes(int(ephemeral_storage))

            if sg_refs and subnet_refs:
                fn_kwargs["vpc"] = self.vpc
                fn_kwargs["security_groups"] = sg_refs
                fn_kwargs["vpc_subnets"] = ec2.SubnetSelection(subnets=subnet_refs)

            fn = _lambda.Function(
                self,
                function_name,
                function_name=function_name,
                **{k: v for k, v in fn_kwargs.items() if v is not None},
            )
            self.lambda_functions[function_name] = fn

        self._ensure_stub_lambdas()

    def _build_environment(self, folder_name: str, folder_cfg: dict) -> dict[str, str]:
        env = {
            "PYTHONPATH": "/var/task:/opt/python:/opt/python/lib/python3.12/site-packages",
        }
        if folder_name in {
            "data-ingestion",
            "ticket-classification",
        }:
            env.update(
                {
                    "DB_HOST": self.rds_host,
                    "DB_NAME": self.config.RDS_CONFIGS["CLUSTER"]["database_name"],
                    "DB_PORT": str(self.config.RDS_CONFIGS["CLUSTER"]["port"]),
                    "secret_name": self.rds_secret.secret_arn,
                    "TABLE_NAME": self.config.TABLE_NAME,
                    "BEDROCK_MODEL_ID": self.config.BEDROCK_MODEL_ID,
                    "CONVERSE_MODEL_ID": self.config.CONVERSE_MODEL_ID,
                    "VECTOR_DIM": self.config.VECTOR_DIM,
                }
            )
        requested = folder_cfg.get("ENVIRONMENT", {}).get("Variables", {})
        session_table = self.dynamodb_tables.get(self.config.DDB_SESSION_TABLE_NAME)
        for key, value in requested.items():
            resolved = self._resolve_env_value(key, value, session_table)
            if resolved is not None:
                env[key] = resolved
        return env

    def _resolve_env_value(self, key: str, value: str, session_table) -> str | None:
        if key == "KB_BUCKET_NAME":
            bucket = self.s3_buckets.get("knowledge_docs")
            return bucket.bucket_name if bucket else value
        if key == "DB_HOST":
            return self.rds_host
        if key == "DB_NAME":
            return self.config.RDS_CONFIGS["CLUSTER"]["database_name"]
        if key == "DB_PORT":
            return str(self.config.RDS_CONFIGS["CLUSTER"]["port"])
        if key == "secret_name":
            return self.rds_secret.secret_arn
        if key == "TABLE_NAME":
            return self.config.TABLE_NAME
        if key == "BEDROCK_MODEL_ID":
            return self.config.BEDROCK_MODEL_ID
        if key == "CONVERSE_MODEL_ID":
            return self.config.CONVERSE_MODEL_ID
        if key == "VECTOR_DIM":
            return self.config.VECTOR_DIM
        if key == "DYNAMODB_TABLE_NAME" and session_table:
            return session_table.table_name
        if key == "COGNITO_REGION":
            return Stack.of(self).region
        if key == "COGNITO_USER_POOL_ID":
            return self.cognito_user_pool_id
        if key == "COGNITO_CLIENT_ID":
            return self.cognito_client_id
        if key == "KNOWLEDGE_BASE_ID":
            return self.knowledge_base_id or value
        if key == "DATA_SOURCE_ID":
            return self.data_source_id or value
        if key == "AGENTCORE_RUNTIME_ARN":
            return self.agentcore_runtime_arn or value
        if key == "AGENTCORE_RUNTIME_ENDPOINT":
            return self.agentcore_runtime_endpoint or value
        if key == "BRAND_NAME":
            return self.config.BRAND_NAME
        if key == "CUSTOMER_ID":
            return self.config.CUSTOMER_ID
        if key == "CONFIG_BUCKET":
            config_bucket = self.s3_buckets.get("config")
            return config_bucket.bucket_name if config_bucket else value
        if key == "TAXONOMY_S3_URI":
            config_bucket = self.s3_buckets.get("config")
            if config_bucket:
                return f"s3://{config_bucket.bucket_name}/customers/{self.config.CUSTOMER_ID}/taxonomy.yaml"
            return value
        return str(value) if value is not None else None

    def _create_lambda_role(self, function_name: str, folder_name: str) -> iam.Role:
        role = iam.Role(
            self,
            f"{function_name}Role",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
        )
        role.add_managed_policy(
            iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole")
        )
        if self.lambda_settings[folder_name].get("vpc_config", {}).get("SubnetIds"):
            role.add_managed_policy(
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaVPCAccessExecutionRole")
            )
        for statement in self._resolve_policy_statements(folder_name):
            role.add_to_policy(statement)
        return role

    def _resolve_policy_statements(self, folder_name: str) -> list[iam.PolicyStatement]:
        stack = Stack.of(self)
        session_table = self.dynamodb_tables.get(self.config.DDB_SESSION_TABLE_NAME)
        bucket = self.s3_buckets.get("knowledge_docs")
        config_bucket = self.s3_buckets.get("config")
        substitutions = {
            "region": stack.region,
            "account": stack.account,
            "rds_secret_arn": self.rds_secret.secret_arn,
            "session_table_arn": session_table.table_arn if session_table else "*",
            "knowledge_bucket_arn": bucket.bucket_arn if bucket else "*",
            "knowledge_bucket_objects_arn": f"{bucket.bucket_arn}/*" if bucket else "*",
            "config_bucket_arn": config_bucket.bucket_arn if config_bucket else "*",
            "config_bucket_objects_arn": f"{config_bucket.bucket_arn}/*" if config_bucket else "*",
            "ticket_classification_prefix_arn": f"{bucket.bucket_arn}/{self.config.S3_TICKET_CLASSIFICATION_PREFIX}*" if bucket else "*",
            "textbot_input_prefix_arn": f"{bucket.bucket_arn}/{self.config.S3_TEXTBOT_KB_INPUT_PREFIX}*" if bucket else "*",
            "textbot_output_prefix_arn": f"{bucket.bucket_arn}/{self.config.BEDROCK_KB_S3_PREFIX}*" if bucket else "*",
            "textbot_temp_prefix_arn": f"{bucket.bucket_arn}/temp/*" if bucket else "*",
            "embed_model_arn": f"arn:aws:bedrock:{stack.region}::foundation-model/{self.config.BEDROCK_MODEL_ID}",
            "converse_model_arn": f"arn:aws:bedrock:{stack.region}::foundation-model/{self.config.CONVERSE_MODEL_ID}",
            "process_model_arn": f"arn:aws:bedrock:{stack.region}::foundation-model/{self.config.PROCESS_MODEL_ID}",
            "execute_api_connections_arn": f"arn:aws:execute-api:{stack.region}:{stack.account}:*/*/@connections/*",
            "agentcore_runtime_arn": self.agentcore_runtime_arn or f"arn:aws:bedrock-agentcore:{stack.region}:{stack.account}:runtime/*",
            "knowledge_base_arn": (
                f"arn:aws:bedrock:{stack.region}:{stack.account}:knowledge-base/{self.knowledge_base_id}"
                if self.knowledge_base_id else f"arn:aws:bedrock:{stack.region}:{stack.account}:knowledge-base/*"
            ),
            "data_source_arn": (
                f"arn:aws:bedrock:{stack.region}:{stack.account}:knowledge-base/"
                f"{self.knowledge_base_id}/data-source/{self.data_source_id}"
                if self.knowledge_base_id and self.data_source_id
                else f"arn:aws:bedrock:{stack.region}:{stack.account}:knowledge-base/*/data-source/*"
            ),
        }
        statements = []
        for item in self.policy_templates.get(folder_name, {}).get("Statement", []):
            resources = [self._substitute_resource(resource, substitutions) for resource in item["Resource"]]
            statements.append(
                iam.PolicyStatement(
                    sid=item.get("Sid"),
                    effect=iam.Effect.ALLOW if item.get("Effect", "Allow") == "Allow" else iam.Effect.DENY,
                    actions=item["Action"],
                    resources=resources,
                )
            )
        return statements

    def _substitute_resource(self, value: str, substitutions: dict[str, str]) -> str:
        result = value
        for key, replacement in substitutions.items():
            result = result.replace(f"${{{key}}}", replacement)
        return result

    def _ensure_stub_lambdas(self) -> None:
        """Create placeholder Lambdas for functions not yet in zip_files/ so downstream
        references (API Gateway routes, etc.) resolve during initial deployment."""
        stub_dir = _LAMBDAS_DIR / "stub-handler"
        for function_name in self.config.REQUIRED_LAMBDA_STUB_NAMES:
            if function_name in self.lambda_functions:
                continue
            fn = _lambda.Function(
                self,
                f"Stub{function_name}",
                function_name=function_name,
                runtime=_lambda.Runtime.PYTHON_3_12,
                handler="lambda_function.lambda_handler",
                code=_lambda.Code.from_asset(str(stub_dir)),
                timeout=Duration.seconds(30),
            )
            self.lambda_functions[function_name] = fn
