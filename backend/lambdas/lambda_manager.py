import constants


def get_lambda_config():
    """Return Lambda configs using current constants values (after recompute)."""
    return [
        {
            "data-ingestion": {
                "general_config": {
                    "MemorySize": 2048,
                    "Timeout": 870,
                    "Handler": "lambda_function.lambda_handler",
                    "Runtime": "python3.12",
                    "Architectures": "x86_64",
                    "EphemeralStorage": 512,
                },
                "ENVIRONMENT": {
                    "Variables": {
                        "BEDROCK_MODEL_ID": constants.BEDROCK_EMBED_MODEL_ID,
                    }
                },
                "vpc_config": {
                    "SecurityGroupIds": constants.LAMBDA_SECURITY_GROUP_NAMES,
                    "SubnetIds": constants.LAMBDA_VPC_SUBNET_NAMES,
                },
                "layer_config": ["psycopg_dependency"]
            }
        },
        {
            "data-ingestion-textbot": {
                "general_config": {
                    "MemorySize": 10024,
                    "Timeout": 900,
                    "Handler": "lambda_function.lambda_handler",
                    "Runtime": "python3.12",
                    "Architectures": "x86_64",
                    "EphemeralStorage": 512,
                },
                "ENVIRONMENT": {
                    "Variables": {
                        "DATA_SOURCE_ID": "",
                        "KNOWLEDGE_BASE_ID": "",
                    }
                },
                "vpc_config": {
                    "SecurityGroupIds": constants.LAMBDA_SECURITY_GROUP_NAMES,
                    "SubnetIds": constants.LAMBDA_VPC_SUBNET_NAMES,
                }
            }
        },
        {
            "data-ingestion-textbot-preprocessing": {
                "general_config": {
                    "MemorySize": 10028,
                    "Timeout": 900,
                    "Handler": "lambda_function.lambda_handler",
                    "Runtime": "python3.12",
                    "Architectures": "x86_64",
                    "EphemeralStorage": 512,
                },
                "ENVIRONMENT": {
                    "Variables": {
                        "KB_BUCKET_NAME": "",
                        "PROCESS_MODEL_ID": constants.PROCESS_MODEL_ID,
                        "BRAND_NAME": constants.BRAND_NAME,
                        "CUSTOMER_ID": constants.CUSTOMER_ID,
                        "CONFIG_BUCKET": "",
                        "TAXONOMY_S3_URI": "",
                    }
                },
                "vpc_config": {
                    "SecurityGroupIds": [],
                    "SubnetIds": [],
                },
                "layer_config": ["pypdf", "shared_utils"]
            }
        },
        {
            "ticket-classification": {
                "general_config": {
                    "MemorySize": 1024,
                    "Timeout": 60,
                    "Handler": "lambda_function.lambda_handler",
                    "Runtime": "python3.12",
                    "Architectures": "x86_64",
                    "EphemeralStorage": 512,
                },
                "ENVIRONMENT": {
                    "Variables": {
                        "DB_PORT": "5432",
                        "DB_HOST": "",
                        "BEDROCK_MODEL_ID": constants.BEDROCK_EMBED_MODEL_ID,
                        "DB_NAME": "",
                        "VECTOR_DIM": "1024",
                        "secret_name": "",
                        "TABLE_NAME": "",
                        "CONVERSE_MODEL_ID": constants.BEDROCK_CONVERSE_MODEL_ID,
                        "BRAND_NAME": constants.BRAND_NAME,
                        "CUSTOMER_ID": constants.CUSTOMER_ID,
                        "CONFIG_BUCKET": "",
                        "TAXONOMY_S3_URI": "",
                    }
                },
                "vpc_config": {
                    "SecurityGroupIds": constants.LAMBDA_SECURITY_GROUP_NAMES_REVERSED,
                    "SubnetIds": constants.LAMBDA_VPC_SUBNET_NAMES,
                },
                "layer_config": ["psycopg_dependency", "shared_utils"]
            }
        },
        {
            "websocket-connect": {
                "general_config": {
                    "MemorySize": 1280,
                    "Timeout": 63,
                    "Handler": "lambda_function.lambda_handler",
                    "Runtime": "python3.12",
                    "Architectures": "x86_64",
                    "EphemeralStorage": 512,
                },
                "ENVIRONMENT": {
                    "Variables": {
                        "AGENTCORE_RUNTIME_ARN": "",
                        "COGNITO_CLIENT_ID": "",
                        "DYNAMODB_TABLE_NAME": constants.DDB_SESSION_TABLE_NAME,
                        "COGNITO_USER_POOL_ID": "",
                    }
                },
                "vpc_config": {
                    "SecurityGroupIds": constants.LAMBDA_SECURITY_GROUP_NAMES_REVERSED,
                    "SubnetIds": constants.LAMBDA_VPC_SUBNET_NAMES,
                },
                "layer_config": ["cryptography"]
            }
        },
        {
            "websocket-disconnect": {
                "general_config": {
                    "MemorySize": 128,
                    "Timeout": 63,
                    "Handler": "lambda_function.lambda_handler",
                    "Runtime": "python3.12",
                    "Architectures": "x86_64",
                    "EphemeralStorage": 512,
                },
                "ENVIRONMENT": {
                    "Variables": {
                        "DYNAMODB_TABLE_NAME": constants.DDB_SESSION_TABLE_NAME,
                    }
                },
                "vpc_config": {
                    "SecurityGroupIds": constants.LAMBDA_SECURITY_GROUP_NAMES_REVERSED,
                    "SubnetIds": constants.LAMBDA_VPC_SUBNET_NAMES,
                },
                "layer_config": ["psycopg_dependency"]
            }
        },
        {
            "websocket-authorizer": {
                "general_config": {
                    "MemorySize": 256,
                    "Timeout": 10,
                    "Handler": "lambda_function.lambda_handler",
                    "Runtime": "python3.12",
                    "Architectures": "x86_64",
                    "EphemeralStorage": 512,
                },
                "ENVIRONMENT": {
                    "Variables": {
                        "COGNITO_USER_POOL_ID": "",
                        "COGNITO_CLIENT_ID": "",
                    }
                },
                "vpc_config": {
                    "SecurityGroupIds": [],
                    "SubnetIds": [],
                },
                "layer_config": ["cryptography"]
            }
        },
        {
            "websocket-handler": {
                "general_config": {
                    "MemorySize": 1024,
                    "Timeout": 210,
                    "Handler": "lambda_function.lambda_handler",
                    "Runtime": "python3.12",
                    "Architectures": "x86_64",
                    "EphemeralStorage": 512,
                },
                "ENVIRONMENT": {
                    "Variables": {
                        "AGENTCORE_RUNTIME_ARN": "",
                        "AGENTCORE_RUNTIME_ENDPOINT": "",
                        "DYNAMODB_TABLE_NAME": constants.DDB_SESSION_TABLE_NAME,
                    }
                },
                "vpc_config": {
                    "SecurityGroupIds": constants.LAMBDA_SECURITY_GROUP_NAMES,
                    "SubnetIds": constants.LAMBDA_VPC_SUBNET_NAMES,
                },
                "layer_config": ["psycopg_dependency"]
            }
        },
    ]
