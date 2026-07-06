"""
Infrastructure configuration. Override deployment inputs via CDK context or env vars.
"""

import os
import json

# Deployment inputs — override via CDK context or env vars.

STACK_PHYSICAL_PREFIX = os.environ.get("CDK_PREFIX", "platform-corp")
APP_NAME              = os.environ.get("CDK_APP_NAME", "platform-support")
BRAND_NAME            = os.environ.get("CDK_BRAND", "Support")
BRAND_DOMAIN          = os.environ.get("CDK_BRAND_DOMAIN", "example.internal")
REGION_NAME           = os.environ.get("CDK_DEFAULT_REGION", "ap-south-1")
DEPLOY_ENV            = os.environ.get("CDK_STAGE", "Dev")
CUSTOMER_ID           = os.environ.get("CDK_CUSTOMER_ID", "")
CRM_TYPE              = os.environ.get("CDK_CRM_TYPE", "mock")
PROFILE_TYPE          = os.environ.get("CDK_PROFILE_TYPE", "mock")
GEO_ALLOWLIST         = os.environ.get("CDK_GEO_ALLOWLIST", "IN")
CORS_ALLOW_ORIGIN     = os.environ.get("CDK_CORS_ORIGIN", "*")
APP_TITLE             = os.environ.get("CDK_APP_TITLE", "")
FOOTER_TEXT           = os.environ.get("CDK_FOOTER_TEXT", "")
SESSION_FIELDS_JSON   = os.environ.get("CDK_SESSION_FIELDS", "")
FEATURE_FLAGS_JSON    = os.environ.get("CDK_FEATURE_FLAGS", "")
RDS_MASTER_USERNAME   = "appuser"
BEDROCK_EMBED_MODEL_ID       = "amazon.titan-embed-text-v2:0"
BEDROCK_CONVERSE_MODEL_ID    = "anthropic.claude-3-haiku-20240307-v1:0"
BEDROCK_CLAUDE_SONNET_MODEL_ID = "apac.anthropic.claude-sonnet-4-20250514-v1:0"
BEDROCK_NOVA_PRO_MODEL_ID    = "amazon.nova-pro-v1:0"

# Derived values — recomputed by recompute() after context overrides.


def recompute():
    """Recompute all derived values from the current module-level inputs."""
    global _P, ADMIN_EMAIL
    global BEDROCK_MODEL_ID, CONVERSE_MODEL_ID, PROCESS_MODEL_ID
    global API_GATEWAY_NAME, API_GATEWAY_STAGE, API_REST_DESCRIPTION
    global API_USAGE_PLAN_NAME, API_USAGE_PLAN_DESCRIPTION
    global API_KEY_NAME, API_KEY_DESCRIPTION, WEBSOCKET_API_NAME
    global FN_DATA_INGESTION, FN_DATA_INGESTION_TEXTBOT
    global FN_DATA_INGESTION_TEXTBOT_PREPROCESSING
    global FN_TICKET_CLASSIFICATION, FN_FILE_DELETE
    global FN_WS_AUTHORIZER, FN_WS_CONNECT, FN_WS_DISCONNECT, FN_WS_HANDLER
    global REQUIRED_LAMBDA_STUB_NAMES
    global CHATBOT_PREFIX, AGENTCORE_RUNTIME_NAME, AGENTCORE_RUNTIME_ARN
    global AGENTCORE_PORT, KB_NUM_RESULTS, SESSION_TIMEOUT_SECONDS
    global BEDROCK_AGENT_MODEL_ID
    global BEDROCK_KNOWLEDGE_BASE_NAME, BEDROCK_DATA_SOURCE_NAME
    global BEDROCK_KB_DATABASE_NAME, BEDROCK_KB_TABLE_NAME
    global BEDROCK_KB_VECTOR_FIELD, BEDROCK_KB_TEXT_FIELD
    global BEDROCK_KB_METADATA_FIELD, BEDROCK_KB_PRIMARY_KEY_FIELD
    global BEDROCK_KB_S3_PREFIX, S3_TICKET_CLASSIFICATION_PREFIX
    global S3_TEXTBOT_KB_INPUT_PREFIX
    global SECRETS_MANAGER_FRONTEND_CONFIG_NAME
    global COGNITO_CONFIG
    global DDB_CHAT_TABLE_NAME, DDB_SESSION_TABLE_NAME
    global Table_chat_name, Table_session_name, CHATBOT_CHAT_HISTORY_TABLE
    global DYNAMODB_TABLES
    global VPC_NAME, INTERNET_GATEWAY_NAME
    global SUBNET_WEB_1A_NAME, SUBNET_WEB_1B_NAME
    global SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME
    global SUBNET_DB_1A_NAME, SUBNET_DB_1B_NAME
    global PUBLIC_ROUTE_TABLE_NAME, PRIVATE_ROUTE_TABLE_NAME
    global NETWORK_ACL_NAME
    global SG_RDS_DB_NAME, SG_GENERAL_NAME, SG_DATA_INGESTION_NAME
    global RDS_CLUSTER_ID, RDS_INSTANCE_ID, RDS_SUBNET_GROUP_NAME
    global LAMBDA_VPC_SUBNET_NAMES, LAMBDA_SECURITY_GROUP_NAMES
    global LAMBDA_SECURITY_GROUP_NAMES_REVERSED, PRIVATE_APP_SUBNET_NAMES
    global VPC_CONFIGS, RDS_CONFIGS
    global TABLE_NAME, VECTOR_DIM
    global CONFIG_BUCKET_NAME, API_CLASSIFY_PATH, API_FILE_DELETE_PATH
    global APP_TITLE, FOOTER_TEXT, SESSION_FIELDS_JSON, FEATURE_FLAGS_JSON

    _P = STACK_PHYSICAL_PREFIX  # shorthand for f-strings
    ADMIN_EMAIL = f"admin@{BRAND_DOMAIN}"

    if not APP_TITLE:
        APP_TITLE = f"{BRAND_NAME} Support Platform"
    if not FOOTER_TEXT:
        FOOTER_TEXT = f"{BRAND_NAME} — Internal Use Only"
    if not SESSION_FIELDS_JSON:
        SESSION_FIELDS_JSON = (
            '[{"key":"mobile_number","label":"Mobile Number","required":true,'
            '"placeholder":"e.g. 5550100100"},'
            '{"key":"account_id","label":"Account ID","required":false,'
            '"placeholder":"ACC-000000"}]'
        )
    if not FEATURE_FLAGS_JSON:
        FEATURE_FLAGS_JSON = json.dumps({
            "tools": {
                "search_knowledge_base": True,
                "classify_ticket": True,
                "raise_ticket": CRM_TYPE != "none",
                "get_order_details": CRM_TYPE != "none",
            },
            "integrations": {
                "crm": CRM_TYPE,
                "profile": PROFILE_TYPE,
                "orders": "mock" if CRM_TYPE not in ("none", "") else "none",
            },
        })

    # Aliases consumed by Lambda code and CDK constructs
    BEDROCK_MODEL_ID  = BEDROCK_EMBED_MODEL_ID
    CONVERSE_MODEL_ID = BEDROCK_CONVERSE_MODEL_ID
    PROCESS_MODEL_ID  = BEDROCK_CLAUDE_SONNET_MODEL_ID


    API_GATEWAY_NAME       = f"{_P}-ticket-apigw"
    API_GATEWAY_STAGE      = DEPLOY_ENV
    API_REST_DESCRIPTION   = "API for ticket classification service"
    API_USAGE_PLAN_NAME    = f"{_P}-ticket-usage-plan"
    API_USAGE_PLAN_DESCRIPTION = "Usage plan for ticket classification API"
    API_KEY_NAME           = f"{_P}-ticket-api-key"
    API_KEY_DESCRIPTION    = "API key for ticket classification service"
    WEBSOCKET_API_NAME     = f"{_P}-ticket-websocket"
    API_CLASSIFY_PATH      = "v1/classify"
    API_FILE_DELETE_PATH   = "v1/files/delete"
    CONFIG_BUCKET_NAME     = f"{_P}-config"


    FN_DATA_INGESTION                    = f"{_P}_data_ingestion"
    FN_DATA_INGESTION_TEXTBOT            = f"{_P}_data_ingestion_textbot"
    FN_DATA_INGESTION_TEXTBOT_PREPROCESSING = f"{_P}_data_ingestion_textbot_preprocessing"
    FN_TICKET_CLASSIFICATION             = f"{_P}_ticket_classification"
    FN_FILE_DELETE                       = f"{_P}_file_delete"
    FN_WS_AUTHORIZER                    = f"{_P}_websocket_authorizer"
    FN_WS_CONNECT                       = f"{_P}_websocket_connect"
    FN_WS_DISCONNECT                    = f"{_P}_websocket_disconnect"
    FN_WS_HANDLER                       = f"{_P}_websocket_handler"

    REQUIRED_LAMBDA_STUB_NAMES = [
        FN_TICKET_CLASSIFICATION,
        FN_FILE_DELETE,
        FN_WS_CONNECT,
        FN_WS_DISCONNECT,
        FN_WS_HANDLER,
    ]


    TABLE_NAME = "ticket_knowledge_base"
    VECTOR_DIM = "1024"


    CHATBOT_PREFIX              = f"{_P}-chatbot"
    AGENTCORE_RUNTIME_NAME      = f"{_P}_textbot"
    AGENTCORE_RUNTIME_ARN       = ""
    AGENTCORE_PORT              = "8080"
    KB_NUM_RESULTS              = "5"
    SESSION_TIMEOUT_SECONDS     = "1800"
    BEDROCK_AGENT_MODEL_ID      = BEDROCK_CLAUDE_SONNET_MODEL_ID


    BEDROCK_KNOWLEDGE_BASE_NAME  = f"{_P}-textbot"
    BEDROCK_DATA_SOURCE_NAME     = f"{_P}-textbot-source"
    BEDROCK_KB_DATABASE_NAME     = "postgres"
    BEDROCK_KB_TABLE_NAME        = "bedrock_integration.bedrock_kb"
    BEDROCK_KB_VECTOR_FIELD      = "embedding"
    BEDROCK_KB_TEXT_FIELD         = "chunks"
    BEDROCK_KB_METADATA_FIELD    = "metadata"
    BEDROCK_KB_PRIMARY_KEY_FIELD = "id"
    BEDROCK_KB_S3_PREFIX         = "Textbot_KB/"
    S3_TICKET_CLASSIFICATION_PREFIX = "Ticket_classification/"
    S3_TEXTBOT_KB_INPUT_PREFIX   = "Textbot_KB_Input/"


    SECRETS_MANAGER_FRONTEND_CONFIG_NAME = f"{_P}-ui-frontend-config"


    COGNITO_CONFIG = {
        "ADMIN_USER": {
            "username": "admin",
            "email": ADMIN_EMAIL,
        },
        "USER_POOL": {
            "name": f"{_P}-user-pool",
            "self_sign_up": False,
            "sign_in_aliases": {"username": True, "email": True},
            "mfa": "OFF",
            "password_policy": {
                "min_length": 8,
                "require_uppercase": True,
                "require_lowercase": True,
                "require_digits": True,
                "require_symbols": True,
            },
            "env_key": "COGNITO_USER_POOL_NAME",
        },
        "APP_CLIENT": {
            "name": f"{_P}-web",
            "generate_secret": False,
            "auth_flows": [
                "ALLOW_USER_AUTH",
                "ALLOW_USER_PASSWORD_AUTH",
                "ALLOW_USER_SRP_AUTH",
                "ALLOW_ADMIN_USER_PASSWORD_AUTH",
                "ALLOW_CUSTOM_AUTH",
                "ALLOW_REFRESH_TOKEN_AUTH",
            ],
            "token_validity": {
                "access_token_hours": 1,
                "id_token_hours": 1,
                "refresh_token_days": 30,
            },
            "auth_session_validity": 3,
            "env_key": "COGNITO_CLIENT_NAME",
        },
    }


    DDB_CHAT_TABLE_NAME    = f"{_P}-chatbot-chat-history"
    DDB_SESSION_TABLE_NAME = f"{_P}-session"

    # Backward-compatible aliases
    Table_chat_name    = DDB_CHAT_TABLE_NAME
    Table_session_name = DDB_SESSION_TABLE_NAME
    CHATBOT_CHAT_HISTORY_TABLE = DDB_CHAT_TABLE_NAME

    DYNAMODB_TABLES = [
        {
            "name": DDB_CHAT_TABLE_NAME,
            "partition_key": {"name": "sessionId", "type": "S"},
            "env_key": "DYNAMODB_TABLE_CHAT_HISTORY",
        },
        {
            "name": DDB_SESSION_TABLE_NAME,
            "partition_key": {"name": "connectionId", "type": "S"},
            "ttl": True,
            "env_key": "DYNAMODB_TABLE_SESSION",
        },
    ]


    VPC_NAME               = _P
    INTERNET_GATEWAY_NAME  = f"{_P}-igw"
    SUBNET_WEB_1A_NAME     = f"{_P}-web-subnet-1a"
    SUBNET_WEB_1B_NAME     = f"{_P}-web-subnet-1b"
    SUBNET_APP_1A_NAME     = f"{_P}-app-subnet-1a"
    SUBNET_APP_1B_NAME     = f"{_P}-app-subnet-1b"
    SUBNET_DB_1A_NAME      = f"{_P}-db-subnet-1a"
    SUBNET_DB_1B_NAME      = f"{_P}-db-subnet-1b"
    PUBLIC_ROUTE_TABLE_NAME  = f"{_P}-public-rt"
    PRIVATE_ROUTE_TABLE_NAME = f"{_P}-private-rt"
    NETWORK_ACL_NAME       = f"{_P}-nacl"
    SG_RDS_DB_NAME         = f"{_P}-rds-db-sg"
    SG_GENERAL_NAME        = f"{_P}-sq-general"
    SG_DATA_INGESTION_NAME = f"{_P}-data-ingestion-sg"
    RDS_CLUSTER_ID         = f"{_P}-rds-db"
    RDS_INSTANCE_ID        = f"{_P}-rds-db-instance-1"
    RDS_SUBNET_GROUP_NAME  = f"{_P}-rds-subnet-group"

    LAMBDA_VPC_SUBNET_NAMES          = [SUBNET_APP_1B_NAME, SUBNET_APP_1A_NAME]
    LAMBDA_SECURITY_GROUP_NAMES      = [SG_DATA_INGESTION_NAME, SG_GENERAL_NAME]
    LAMBDA_SECURITY_GROUP_NAMES_REVERSED = [SG_GENERAL_NAME, SG_DATA_INGESTION_NAME]
    PRIVATE_APP_SUBNET_NAMES         = [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME]

    VPC_CONFIGS = {
        "VPC": {
            "name": VPC_NAME,
            "cidr": "10.0.0.0/16",
            "env_key": "VPC_NAME",
        },
        "INTERNET_GATEWAY": {"name": INTERNET_GATEWAY_NAME},
        "NAT_GATEWAY": {
            "name": f"{_P}_NATGATE",
            "subnet": SUBNET_WEB_1B_NAME,
        },
        "SUBNETS": [
            {"name": SUBNET_WEB_1A_NAME, "cidr": "10.0.0.0/20",  "type": "public",  "availability_zone": "ap-south-1a", "env_key": "SUBNET_WEB_1A"},
            {"name": SUBNET_WEB_1B_NAME, "cidr": "10.0.16.0/20", "type": "public",  "availability_zone": "ap-south-1b", "env_key": "SUBNET_WEB_1B"},
            {"name": SUBNET_APP_1A_NAME, "cidr": "10.0.32.0/20", "type": "private", "availability_zone": "ap-south-1a", "env_key": "SUBNET_APP_1A"},
            {"name": SUBNET_APP_1B_NAME, "cidr": "10.0.48.0/20", "type": "private", "availability_zone": "ap-south-1b", "env_key": "SUBNET_APP_1B"},
            {"name": SUBNET_DB_1A_NAME,  "cidr": "10.0.64.0/20", "type": "private", "availability_zone": "ap-south-1a", "env_key": "SUBNET_DB_1A"},
            {"name": SUBNET_DB_1B_NAME,  "cidr": "10.0.80.0/20", "type": "private", "availability_zone": "ap-south-1b", "env_key": "SUBNET_DB_1B"},
        ],
        "ROUTE_TABLES": [
            {"name": PUBLIC_ROUTE_TABLE_NAME,  "type": "public",  "subnets": [SUBNET_WEB_1A_NAME, SUBNET_WEB_1B_NAME]},
            {"name": PRIVATE_ROUTE_TABLE_NAME, "type": "private", "subnets": [SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME, SUBNET_DB_1A_NAME, SUBNET_DB_1B_NAME]},
        ],
        "ENDPOINTS": [
            {"name": "s3_bucket_endpoint",         "service": f"com.amazonaws.{REGION_NAME}.s3",                "type": "Gateway",   "route_tables": [PUBLIC_ROUTE_TABLE_NAME, PRIVATE_ROUTE_TABLE_NAME]},
            {"name": "dynamodb_gateway_endpoint",  "service": f"com.amazonaws.{REGION_NAME}.dynamodb",          "type": "Gateway",   "route_tables": [PRIVATE_ROUTE_TABLE_NAME]},
            {"name": "agentcore_endpoint",         "service": f"com.amazonaws.{REGION_NAME}.bedrock-agentcore", "type": "Interface", "subnets": [SUBNET_APP_1A_NAME], "security_groups": [SG_GENERAL_NAME]},
            {"name": "rds_data_endpoint",          "service": f"com.amazonaws.{REGION_NAME}.rds-data",          "type": "Interface", "subnets": [SUBNET_DB_1A_NAME],  "security_groups": [SG_GENERAL_NAME]},
            {"name": "secrets_manager_endpoint",   "service": f"com.amazonaws.{REGION_NAME}.secretsmanager",    "type": "Interface", "subnets": [SUBNET_DB_1A_NAME],  "security_groups": [SG_GENERAL_NAME]},
        ],
        "SECURITY_GROUPS": [
            {
                "name": SG_RDS_DB_NAME,
                "description": "RDS - allow 5432 from Lambda SG",
                "env_key": "SG_RDS_DB",
                "inbound_rules":  [
                    {"ip_protocol": "TCP", "from_port": 5432, "to_port": 5432, "source_sg": SG_DATA_INGESTION_NAME, "description": "Lambda to RDS"},
                    {"ip_protocol": "TCP", "from_port": 5432, "to_port": 5432, "cidr": "10.0.0.0/16", "description": "VPC CIDR to RDS"},
                ],
                # AWS-0104: RDS does not initiate internet egress — scope to VPC only.
                "outbound_rules": [{"ip_protocol": "-1", "from_port": 0, "to_port": 65535, "destination": "10.0.0.0/16", "description": "VPC internal only"}],
            },
            {
                "name": SG_GENERAL_NAME,
                "description": "General - HTTPS inbound, VPC internal, all outbound",
                "env_key": "SG_GENERAL",
                "inbound_rules": [
                    # AwsSolutions-EC23: 443 ingress scoped to the VPC CIDR (interface VPC
                    # endpoints / internal callers only) instead of 0.0.0.0/0. No public
                    # inbound is required because this SG fronts only VPC endpoints + Lambdas.
                    {"ip_protocol": "TCP", "from_port": 443, "to_port": 443, "cidr": "10.0.0.0/16", "description": "HTTPS from within VPC"},
                    {"ip_protocol": "-1", "from_port": 0, "to_port": 65535, "cidr": "10.0.0.0/16", "description": "VPC internal"},
                ],
                # AWS-0104: scope egress to required paths only — HTTPS out for
                # external API calls (CRM, profile API) + AWS service/VPC
                # endpoints, and PostgreSQL to RDS within the VPC. No all-traffic.
                "outbound_rules": [
                    {"ip_protocol": "TCP", "from_port": 443, "to_port": 443, "destination": "0.0.0.0/0", "description": "HTTPS to external APIs and AWS services"},
                    {"ip_protocol": "TCP", "from_port": 5432, "to_port": 5432, "destination": "10.0.0.0/16", "description": "PostgreSQL to RDS within VPC"},
                ],
            },
            {
                "name": SG_DATA_INGESTION_NAME,
                "description": "Lambda - allow 5432 from RDS SG",
                "env_key": "SG_DATA_INGESTION",
                "inbound_rules":  [{"ip_protocol": "TCP", "from_port": 5432, "to_port": 5432, "source_sg": SG_RDS_DB_NAME, "description": "RDS to Lambda"}],
                # AWS-0104: HTTPS out for external API calls + AWS endpoints, and
                # PostgreSQL to RDS within the VPC. No all-traffic 0.0.0.0/0.
                "outbound_rules": [
                    {"ip_protocol": "TCP", "from_port": 443, "to_port": 443, "destination": "0.0.0.0/0", "description": "HTTPS to external APIs and AWS services"},
                    {"ip_protocol": "TCP", "from_port": 5432, "to_port": 5432, "destination": "10.0.0.0/16", "description": "PostgreSQL to RDS within VPC"},
                ],
            },
        ],
        "NETWORK_ACL": {
            "name": NETWORK_ACL_NAME,
            "env_key": "NACL",
            "subnets": [SUBNET_WEB_1A_NAME, SUBNET_WEB_1B_NAME, SUBNET_APP_1A_NAME, SUBNET_APP_1B_NAME, SUBNET_DB_1A_NAME, SUBNET_DB_1B_NAME],
        },
    }


    RDS_CONFIGS = {
        "CLUSTER": {
            "cluster_id": RDS_CLUSTER_ID,
            "engine": "aurora-postgresql",
            "engine_version": "17.4",
            "database_name": "dev",
            "master_username": RDS_MASTER_USERNAME,
            "port": 5432,
            "storage_encrypted": True,
            "deletion_protection": False,
            "iam_auth": True,
            "backup_retention_days": 7,
            "env_key": "RDS_CLUSTER_ID",
        },
        "INSTANCE": {
            "instance_id": RDS_INSTANCE_ID,
            "instance_class": "db.serverless",
            "env_key": "RDS_INSTANCE_ID",
        },
        "SERVERLESS_V2": {"min_capacity": 0.5, "max_capacity": 128},
        "SUBNET_GROUP": {
            "name": RDS_SUBNET_GROUP_NAME,
            "description": "Subnets for Aurora PostgreSQL cluster",
            "subnets": [SUBNET_DB_1A_NAME, SUBNET_DB_1B_NAME],
        },
        "SECURITY_GROUP": SG_RDS_DB_NAME,
    }


# Compute defaults on first import
recompute()
