
from __future__ import annotations

import os
import re

APP_NAME = os.environ.get("CDK_APP_NAME", "RCA Diagnostic Bot")

APP_SHORT_NAME = os.environ.get("CDK_APP_SHORT_NAME", "rcabot")

BRAND_DOMAIN = os.environ.get("CDK_BRAND_DOMAIN", "example.com")

REGION_NAME = os.environ.get("CDK_DEFAULT_REGION", "ap-south-1")

REGION_CODE = os.environ.get("CDK_REGION_CODE", "")

STAGE = os.environ.get("CDK_STAGE", "dev")

_REGION_CODE_MAP: dict[str, str] = {
    "ap-south-1":     "mu",
    "ap-south-2":     "hy",
    "ap-southeast-1": "sg",
    "ap-southeast-2": "sy",
    "ap-southeast-3": "jk",
    "ap-northeast-1": "ty",
    "ap-northeast-2": "se",
    "ap-northeast-3": "os",
    "ap-east-1":      "hk",
    "us-east-1":      "va",
    "us-east-2":      "oh",
    "us-west-1":      "nc",
    "us-west-2":      "or",
    "eu-west-1":      "ie",
    "eu-west-2":      "lo",
    "eu-west-3":      "pa",
    "eu-central-1":   "fr",
    "eu-central-2":   "zr",
    "eu-north-1":     "st",
    "eu-south-1":     "mi",
    "eu-south-2":     "sp",
    "ca-central-1":   "ca",
    "ca-west-1":      "cw",
    "sa-east-1":      "sb",
    "me-south-1":     "bh",
    "me-central-1":   "ae",
    "af-south-1":     "ct",
    "il-central-1":   "tl",
}

S3_CONFIG_KEY = "config/app_context.yaml"
KB_NAME_SUFFIX = "app-context"
KB_DATA_SOURCE_NAME = "app-context-s3"
S3_VECTORS_INDEX_NAME = "app-context-index"
KB_CONFIG_PREFIX = "config/"

CHAT_HISTORY_TTL_SECONDS = 7 * 24 * 3600

BEDROCK_INFERENCE_PROFILE_ID = "apac.anthropic.claude-sonnet-4-20250514-v1:0"

BEDROCK_FOUNDATION_MODEL_ID = "anthropic.claude-sonnet-4-20250514-v1:0"

BEDROCK_MODEL_ID = BEDROCK_INFERENCE_PROFILE_ID
BEDROCK_EMBED_MODEL_ID = "amazon.titan-embed-text-v2:0"

BEDROCK_EMBED_DIM = 512

AGENTCORE_PORT = 8080
SUBAGENTS = ["metadata", "cloudtrail", "cloudwatch", "vpcflow"]
SUPERVISOR_NAME = "supervisor"
ALL_RUNTIMES = [SUPERVISOR_NAME] + SUBAGENTS

DOCKER_EXCLUDES = [
    ".git",
    ".cursor",
    "cdk.out",
    ".venv",
    "backend/.venv",
    "frontend/node_modules",
    "frontend/dist",
    "frontend/.vite",
    "**/node_modules",
    "**/__pycache__",
    "**/.pytest_cache",
]

PREFIX = APP_SHORT_NAME
ADMIN_EMAIL = ""

USER_POOL_NAME = ""
USER_POOL_CLIENT_NAME = ""
IDENTITY_POOL_NAME = ""

CHAT_HISTORY_TABLE_NAME = ""

RUNTIME_CONFIG_SECRET_NAME = ""
COGNITO_ADMIN_SECRET_NAME = ""

S3_CONFIG_BUCKET_NAME_PREFIX = ""
S3_FRONTEND_BUCKET_NAME_PREFIX = ""
S3_FLOWLOGS_BUCKET_NAME_PREFIX = ""
S3_VECTORS_BUCKET_NAME_PREFIX = ""
S3_BEDROCK_LOGS_BUCKET_NAME_PREFIX = ""

KB_NAME = ""
GUARDRAIL_NAME = ""

CLOUDFRONT_COMMENT = ""
WAF_NAME = ""

CODEBUILD_PROJECT_NAME_PREFIX = ""
KB_INGEST_FUNCTION_NAME = ""
KB_INGEST_DLQ_NAME = ""

VPC_FLOW_LOG_NAME = ""
CLOUDTRAIL_TRAIL_NAME = ""

KMS_DATA_KEY_ALIAS = ""
KMS_SECRETS_KEY_ALIAS = ""
KMS_SNS_KEY_ALIAS = ""
KMS_LOGS_KEY_ALIAS = ""
KMS_EXTRAS_KEY_ALIAS = ""

AGENTCORE_ECR_NAMES: dict[str, str] = {}
AGENTCORE_LOG_GROUP_NAMES: dict[str, str] = {}
KB_INGEST_LOG_GROUP_NAME = ""

VPCE_S3_GW_NAME = ""
VPCE_DDB_GW_NAME = ""

AGENTCORE_RUNTIME_NAMES: dict[str, str] = {}

VPC_NAME = ""
INTERNET_GATEWAY_NAME = ""
SUBNET_WEB_1A_NAME = ""
SUBNET_WEB_1B_NAME = ""
SUBNET_APP_1A_NAME = ""
SUBNET_APP_1B_NAME = ""
SUBNET_DATA_1A_NAME = ""
SUBNET_DATA_1B_NAME = ""
PUBLIC_ROUTE_TABLE_NAME = ""
PRIVATE_ROUTE_TABLE_1A_NAME = ""
PRIVATE_ROUTE_TABLE_1B_NAME = ""
NACL_WEB_NAME = ""
NACL_APP_NAME = ""
NACL_DATA_NAME = ""
SG_AGENTCORE_NAME = ""
SG_LAMBDA_NAME = ""
SG_ENDPOINTS_NAME = ""
PRIVATE_APP_SUBNET_NAMES: list[str] = []
VPC_CONFIGS: dict = {}

SG_GENERAL_NAME = ""
SG_COMPUTE_NAME = ""
NETWORK_ACL_NAME = ""
PRIVATE_ROUTE_TABLE_NAME = ""

FRONTEND_BUCKET_SUFFIX = "frontend"

STACK_PHYSICAL_PREFIX = APP_SHORT_NAME

def _rn(svc: str, descriptor: str) -> str:
    return f"aws-{REGION_CODE}-{svc}-{APP_SHORT_NAME}-{STAGE}-{descriptor}"

def _rn_bucket(svc: str, descriptor: str) -> str:
    return f"{REGION_CODE}-{svc}-{APP_SHORT_NAME}-{STAGE}-{descriptor}"

def _safe_runtime_name(base: str) -> str:
    sanitized = re.sub(r"[^A-Za-z0-9_]", "_", base)
    if not sanitized[0].isalpha():
        sanitized = f"A{sanitized}"
    return sanitized[:48]

def _vpc_layout(region: str) -> dict:
    return {
        "VPC": {"name": VPC_NAME, "cidr": "10.0.0.0/16"},
        "INTERNET_GATEWAY": {"name": INTERNET_GATEWAY_NAME},

        "NAT_GATEWAYS": [
            {"name": _rn("nat", "1a"), "subnet": SUBNET_WEB_1A_NAME, "key": "nat_1a"},
            {"name": _rn("nat", "1b"), "subnet": SUBNET_WEB_1B_NAME, "key": "nat_1b"},
        ],
        "SUBNETS": [
            {
                "name": SUBNET_WEB_1A_NAME,
                "cidr": "10.0.0.0/20",
                "type": "public",
                "availability_zone": f"{region}a",
            },
            {
                "name": SUBNET_WEB_1B_NAME,
                "cidr": "10.0.16.0/20",
                "type": "public",
                "availability_zone": f"{region}b",
            },
            {
                "name": SUBNET_APP_1A_NAME,
                "cidr": "10.0.32.0/20",
                "type": "private",
                "availability_zone": f"{region}a",
            },
            {
                "name": SUBNET_APP_1B_NAME,
                "cidr": "10.0.48.0/20",
                "type": "private",
                "availability_zone": f"{region}b",
            },
            {
                "name": SUBNET_DATA_1A_NAME,
                "cidr": "10.0.64.0/20",
                "type": "private",
                "availability_zone": f"{region}a",
            },
            {
                "name": SUBNET_DATA_1B_NAME,
                "cidr": "10.0.80.0/20",
                "type": "private",
                "availability_zone": f"{region}b",
            },
        ],

        "ROUTE_TABLES": [
            {
                "name": PUBLIC_ROUTE_TABLE_NAME,
                "type": "public",
                "subnets": [SUBNET_WEB_1A_NAME, SUBNET_WEB_1B_NAME],
            },
            {
                "name": PRIVATE_ROUTE_TABLE_1A_NAME,
                "type": "private",
                "nat_key": "nat_1a",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_DATA_1A_NAME],
            },
            {
                "name": PRIVATE_ROUTE_TABLE_1B_NAME,
                "type": "private",
                "nat_key": "nat_1b",
                "subnets": [SUBNET_APP_1B_NAME, SUBNET_DATA_1B_NAME],
            },
        ],

        "ENDPOINTS": [
            {
                "name": VPCE_S3_GW_NAME,
                "service": f"com.amazonaws.{region}.s3",
                "type": "Gateway",
                "route_tables": [PRIVATE_ROUTE_TABLE_1A_NAME, PRIVATE_ROUTE_TABLE_1B_NAME],
            },
            {
                "name": VPCE_DDB_GW_NAME,
                "service": f"com.amazonaws.{region}.dynamodb",
                "type": "Gateway",
                "route_tables": [PRIVATE_ROUTE_TABLE_1A_NAME, PRIVATE_ROUTE_TABLE_1B_NAME],
            },

            {
                "name": "secretsmanager_endpoint",
                "service": f"com.amazonaws.{region}.secretsmanager",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "bedrock_runtime_endpoint",
                "service": f"com.amazonaws.{region}.bedrock-runtime",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "agentcore_endpoint",
                "service": f"com.amazonaws.{region}.bedrock-agentcore",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "logs_endpoint",
                "service": f"com.amazonaws.{region}.logs",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "sts_endpoint",
                "service": f"com.amazonaws.{region}.sts",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "kms_endpoint",
                "service": f"com.amazonaws.{region}.kms",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "ecr_api_endpoint",
                "service": f"com.amazonaws.{region}.ecr.api",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "ecr_dkr_endpoint",
                "service": f"com.amazonaws.{region}.ecr.dkr",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "ssm_endpoint",
                "service": f"com.amazonaws.{region}.ssm",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "monitoring_endpoint",
                "service": f"com.amazonaws.{region}.monitoring",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "bedrock_agent_endpoint",
                "service": f"com.amazonaws.{region}.bedrock-agent",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "bedrock_agent_runtime_endpoint",
                "service": f"com.amazonaws.{region}.bedrock-agent-runtime",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "cognito_idp_endpoint",
                "service": f"com.amazonaws.{region}.cognito-idp",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "cloudtrail_endpoint",
                "service": f"com.amazonaws.{region}.cloudtrail",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "cloudcontrol_endpoint",
                "service": f"com.amazonaws.{region}.cloudcontrolapi",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "ec2_endpoint",
                "service": f"com.amazonaws.{region}.ec2",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "lambda_endpoint",
                "service": f"com.amazonaws.{region}.lambda",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "rds_endpoint",
                "service": f"com.amazonaws.{region}.rds",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
            {
                "name": "s3_interface_endpoint",
                "service": f"com.amazonaws.{region}.s3",
                "type": "Interface",
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "security_groups": [SG_ENDPOINTS_NAME],
            },
        ],

        "SECURITY_GROUPS": [
            {
                "name": SG_AGENTCORE_NAME,
                "description": "AgentCore containers: self-ref 8080 in, HTTPS-only egress",
                "inbound_rules": [
                    {
                        "ip_protocol": "TCP",
                        "from_port": 8080,
                        "to_port": 8080,
                        "source_sg": SG_AGENTCORE_NAME,
                        "description": "AgentCore self-ref HTTP",
                    },
                ],
                "outbound_rules": [
                    {
                        "ip_protocol": "TCP",
                        "from_port": 443,
                        "to_port": 443,
                        "destination": "10.0.0.0/16",
                        "description": "HTTPS to in-VPC AWS interface endpoints",
                    },
                    {
                        "ip_protocol": "TCP",
                        "from_port": 443,
                        "to_port": 443,
                        "destination": "0.0.0.0/0",
                        "description": "HTTPS via NAT for AgentCore ECR/S3 image refresh",
                    },
                    {
                        "ip_protocol": "TCP",
                        "from_port": 8080,
                        "to_port": 8080,
                        "destination": "10.0.0.0/16",
                        "description": "AgentCore runtime HTTP inside the VPC only",
                    },
                ],
            },
            {
                "name": SG_LAMBDA_NAME,
                "description": "Lambda functions: no inbound, HTTPS-only egress",
                "inbound_rules": [],
                "outbound_rules": [
                    {
                        "ip_protocol": "TCP",
                        "from_port": 443,
                        "to_port": 443,
                        "destination": "10.0.0.0/16",
                        "description": "HTTPS to in-VPC AWS interface endpoints only",
                    },
                ],
            },
            {
                "name": SG_ENDPOINTS_NAME,
                "description": "VPC interface endpoints: HTTPS from compute SGs only",
                "inbound_rules": [
                    {
                        "ip_protocol": "TCP",
                        "from_port": 443,
                        "to_port": 443,
                        "source_sg": SG_AGENTCORE_NAME,
                        "description": "HTTPS from AgentCore",
                    },
                    {
                        "ip_protocol": "TCP",
                        "from_port": 443,
                        "to_port": 443,
                        "source_sg": SG_LAMBDA_NAME,
                        "description": "HTTPS from Lambda",
                    },
                ],
                "outbound_rules": [

                    {
                        "ip_protocol": "TCP",
                        "from_port": 443,
                        "to_port": 443,
                        "destination": "10.0.0.0/16",
                        "description": "HTTPS within the VPC only",
                    },
                ],
            },
        ],

        "NETWORK_ACLS": [

            {
                "name": NACL_WEB_NAME,
                "subnets": [SUBNET_WEB_1A_NAME, SUBNET_WEB_1B_NAME],
                "inbound_rules": [
                    {"rule_number": 45,  "protocol": "TCP", "from_port": 1024,  "to_port": 65535, "cidr": "0.0.0.0/0",   "action": "allow"},
                    {"rule_number": 60,  "protocol": "TCP", "from_port": 443,   "to_port": 443,   "cidr": "10.0.0.0/16", "action": "allow"},
                    {"rule_number": 70,  "protocol": "TCP", "from_port": 1024,  "to_port": 65535, "cidr": "10.0.0.0/16", "action": "allow"},
                    {"rule_number": 100, "protocol": "TCP", "from_port": 22,    "to_port": 22,    "cidr": "0.0.0.0/0",   "action": "deny"},
                    {"rule_number": 110, "protocol": "TCP", "from_port": 3389,  "to_port": 3389,  "cidr": "0.0.0.0/0",   "action": "deny"},
                ],
                "outbound_rules": [
                    {"rule_number": 45,  "protocol": "TCP", "from_port": 443,   "to_port": 443,   "cidr": "0.0.0.0/0",   "action": "allow"},
                    {"rule_number": 60,  "protocol": "TCP", "from_port": 443,   "to_port": 443,   "cidr": "10.0.0.0/16", "action": "allow"},
                    {"rule_number": 100, "protocol": "TCP", "from_port": 1024,  "to_port": 65535, "cidr": "10.0.0.0/16", "action": "allow"},
                ],
            },
            {
                "name": NACL_APP_NAME,
                "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME],
                "inbound_rules": [
                    {"rule_number": 45,  "protocol": "TCP", "from_port": 1024,  "to_port": 65535, "cidr": "0.0.0.0/0",   "action": "allow"},
                    {"rule_number": 50,  "protocol": "TCP", "from_port": 8080,  "to_port": 8080,  "cidr": "10.0.0.0/16", "action": "allow"},
                    {"rule_number": 60,  "protocol": "TCP", "from_port": 443,   "to_port": 443,   "cidr": "10.0.0.0/16", "action": "allow"},
                    {"rule_number": 70,  "protocol": "TCP", "from_port": 1024,  "to_port": 65535, "cidr": "10.0.0.0/16", "action": "allow"},
                    {"rule_number": 100, "protocol": "TCP", "from_port": 22,    "to_port": 22,    "cidr": "0.0.0.0/0",   "action": "deny"},
                    {"rule_number": 110, "protocol": "TCP", "from_port": 3389,  "to_port": 3389,  "cidr": "0.0.0.0/0",   "action": "deny"},
                ],
                "outbound_rules": [
                    {"rule_number": 45,  "protocol": "TCP", "from_port": 443,   "to_port": 443,   "cidr": "0.0.0.0/0",   "action": "allow"},
                    {"rule_number": 50,  "protocol": "TCP", "from_port": 443,   "to_port": 443,   "cidr": "10.0.0.0/16", "action": "allow"},
                    {"rule_number": 60,  "protocol": "TCP", "from_port": 8080,  "to_port": 8080,  "cidr": "10.0.0.0/16", "action": "allow"},
                    {"rule_number": 100, "protocol": "TCP", "from_port": 1024,  "to_port": 65535, "cidr": "10.0.0.0/16", "action": "allow"},
                ],
            },
            {
                "name": NACL_DATA_NAME,
                "subnets": [SUBNET_DATA_1A_NAME, SUBNET_DATA_1B_NAME],
                "inbound_rules": [
                    {"rule_number": 50,  "protocol": "TCP", "from_port": 443,   "to_port": 443,   "cidr": "10.0.32.0/19", "action": "allow"},
                    {"rule_number": 60,  "protocol": "TCP", "from_port": 1024,  "to_port": 65535, "cidr": "10.0.0.0/16",  "action": "allow"},
                    {"rule_number": 100, "protocol": "TCP", "from_port": 22,    "to_port": 22,    "cidr": "0.0.0.0/0",    "action": "deny"},
                    {"rule_number": 110, "protocol": "TCP", "from_port": 3389,  "to_port": 3389,  "cidr": "0.0.0.0/0",    "action": "deny"},
                ],
                "outbound_rules": [
                    {"rule_number": 50,  "protocol": "TCP", "from_port": 443,   "to_port": 443,   "cidr": "10.0.0.0/16", "action": "allow"},
                    {"rule_number": 100, "protocol": "TCP", "from_port": 1024,  "to_port": 65535, "cidr": "10.0.0.0/16", "action": "allow"},
                ],
            },
        ],
    }

def recompute() -> None:  # noqa: C901
    global REGION_CODE, PREFIX, STACK_PHYSICAL_PREFIX
    global ADMIN_EMAIL
    global USER_POOL_NAME, USER_POOL_CLIENT_NAME, IDENTITY_POOL_NAME
    global CHAT_HISTORY_TABLE_NAME
    global RUNTIME_CONFIG_SECRET_NAME, COGNITO_ADMIN_SECRET_NAME
    global S3_CONFIG_BUCKET_NAME_PREFIX, S3_FRONTEND_BUCKET_NAME_PREFIX
    global S3_FLOWLOGS_BUCKET_NAME_PREFIX, S3_VECTORS_BUCKET_NAME_PREFIX
    global S3_BEDROCK_LOGS_BUCKET_NAME_PREFIX
    global KB_NAME, GUARDRAIL_NAME, CLOUDFRONT_COMMENT, WAF_NAME
    global CODEBUILD_PROJECT_NAME_PREFIX, KB_INGEST_FUNCTION_NAME, KB_INGEST_DLQ_NAME
    global VPC_FLOW_LOG_NAME, CLOUDTRAIL_TRAIL_NAME
    global KMS_DATA_KEY_ALIAS, KMS_SECRETS_KEY_ALIAS, KMS_SNS_KEY_ALIAS
    global KMS_LOGS_KEY_ALIAS, KMS_EXTRAS_KEY_ALIAS
    global AGENTCORE_ECR_NAMES, AGENTCORE_LOG_GROUP_NAMES, KB_INGEST_LOG_GROUP_NAME
    global VPCE_S3_GW_NAME, VPCE_DDB_GW_NAME
    global AGENTCORE_RUNTIME_NAMES
    global VPC_NAME, INTERNET_GATEWAY_NAME
    global SUBNET_WEB_1A_NAME, SUBNET_WEB_1B_NAME
    global SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME
    global SUBNET_DATA_1A_NAME, SUBNET_DATA_1B_NAME
    global PUBLIC_ROUTE_TABLE_NAME, PRIVATE_ROUTE_TABLE_1A_NAME, PRIVATE_ROUTE_TABLE_1B_NAME
    global NACL_WEB_NAME, NACL_APP_NAME, NACL_DATA_NAME
    global SG_AGENTCORE_NAME, SG_LAMBDA_NAME, SG_ENDPOINTS_NAME
    global PRIVATE_APP_SUBNET_NAMES, VPC_CONFIGS
    global SG_GENERAL_NAME, SG_COMPUTE_NAME, NETWORK_ACL_NAME, PRIVATE_ROUTE_TABLE_NAME

    if not REGION_CODE:
        REGION_CODE = _REGION_CODE_MAP.get(REGION_NAME, REGION_NAME[:2])

    PREFIX = APP_SHORT_NAME
    STACK_PHYSICAL_PREFIX = APP_SHORT_NAME
    ADMIN_EMAIL = f"admin@{BRAND_DOMAIN}"

    USER_POOL_NAME = _rn("cup", "users")
    USER_POOL_CLIENT_NAME = _rn("cupc", "spa")
    IDENTITY_POOL_NAME = _rn("cip", "users")

    CHAT_HISTORY_TABLE_NAME = _rn("ddb", "chat-history")

    RUNTIME_CONFIG_SECRET_NAME = _rn("sm", "runtime-config")
    COGNITO_ADMIN_SECRET_NAME = _rn("sm", "cognito-admin")

    S3_CONFIG_BUCKET_NAME_PREFIX = _rn_bucket("s3", "app")
    S3_FRONTEND_BUCKET_NAME_PREFIX = _rn_bucket("s3", "frontend")
    S3_FLOWLOGS_BUCKET_NAME_PREFIX = _rn_bucket("s3", "flowlogs")
    S3_VECTORS_BUCKET_NAME_PREFIX = _rn_bucket("s3v", "vectors")
    S3_BEDROCK_LOGS_BUCKET_NAME_PREFIX = _rn_bucket("s3", "bedrock-invlogs")

    KB_NAME = _rn("kb", "app-context")
    GUARDRAIL_NAME = _rn("gr", "default")

    CLOUDFRONT_COMMENT = _rn("cf", "spa")
    WAF_NAME = _rn("waf", "cf")

    CODEBUILD_PROJECT_NAME_PREFIX = _rn("cb", "agentcore-image")
    KB_INGEST_FUNCTION_NAME = _rn("lmb", "kb-ingest")
    KB_INGEST_DLQ_NAME = _rn("sqs", "kb-ingest-dlq")

    VPC_FLOW_LOG_NAME = _rn("flowlog", "vpc")
    CLOUDTRAIL_TRAIL_NAME = _rn("ct", "mgmt")

    KMS_DATA_KEY_ALIAS = _rn("kms", "data")
    KMS_SECRETS_KEY_ALIAS = _rn("kms", "secrets")
    KMS_SNS_KEY_ALIAS = _rn("kms", "sns")
    KMS_LOGS_KEY_ALIAS = _rn("kms", "logs")
    KMS_EXTRAS_KEY_ALIAS = _rn("kms", "extras")

    AGENTCORE_ECR_NAMES = {n: _rn("ecr", n) for n in ALL_RUNTIMES}
    AGENTCORE_LOG_GROUP_NAMES = {n: _rn("cwl", f"agc-{n}") for n in ALL_RUNTIMES}
    KB_INGEST_LOG_GROUP_NAME = _rn("cwl", "lmb-kb-ingest")

    VPCE_S3_GW_NAME = _rn("vpce", "s3-gw")
    VPCE_DDB_GW_NAME = _rn("vpce", "ddb-gw")

    AGENTCORE_RUNTIME_NAMES = {
        n: _safe_runtime_name(_rn("agc", n)) for n in ALL_RUNTIMES
    }

    VPC_NAME = _rn("vpc", "main")
    INTERNET_GATEWAY_NAME = _rn("igw", "main")
    SUBNET_WEB_1A_NAME = _rn("subnet", "web-1a")
    SUBNET_WEB_1B_NAME = _rn("subnet", "web-1b")
    SUBNET_APP_1A_NAME = _rn("subnet", "app-1a")
    SUBNET_APP_1B_NAME = _rn("subnet", "app-1b")
    SUBNET_DATA_1A_NAME = _rn("subnet", "data-1a")
    SUBNET_DATA_1B_NAME = _rn("subnet", "data-1b")
    PUBLIC_ROUTE_TABLE_NAME = _rn("rt", "public")
    PRIVATE_ROUTE_TABLE_1A_NAME = _rn("rt", "private-1a")
    PRIVATE_ROUTE_TABLE_1B_NAME = _rn("rt", "private-1b")
    NACL_WEB_NAME = _rn("nacl", "web")
    NACL_APP_NAME = _rn("nacl", "app")
    NACL_DATA_NAME = _rn("nacl", "data")
    SG_AGENTCORE_NAME = _rn("sg", "agentcore")
    SG_LAMBDA_NAME = _rn("sg", "lambda")
    SG_ENDPOINTS_NAME = _rn("sg", "endpoints")

    SG_GENERAL_NAME = SG_ENDPOINTS_NAME
    SG_COMPUTE_NAME = SG_AGENTCORE_NAME
    NETWORK_ACL_NAME = NACL_APP_NAME
    PRIVATE_ROUTE_TABLE_NAME = PRIVATE_ROUTE_TABLE_1A_NAME

    PRIVATE_APP_SUBNET_NAMES = [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME]

    VPC_CONFIGS = _vpc_layout(REGION_NAME)

recompute()
