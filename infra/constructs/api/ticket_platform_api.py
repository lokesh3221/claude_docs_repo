"""REST + WebSocket API Gateway for ticket classification."""

from __future__ import annotations

from aws_cdk import (
    Aws, CfnOutput, Duration, Fn, Stack,
    aws_apigateway as apigateway,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_authorizers as apigwv2_authorizers,
    aws_cognito as cognito,
    aws_lambda as _lambda,
    aws_wafv2 as wafv2,
)
from constructs import Construct

from infra.cdk_utils import stable_ticket_api_key


# Browser fetch() from CloudFront needs these on API Gateway error responses too (not only OPTIONS).
def _cors_gateway_headers(allow_origin: str) -> dict:
    return {
        "Access-Control-Allow-Origin": f"'{allow_origin}'",
        "Access-Control-Allow-Headers": "'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token'",
        "Access-Control-Allow-Methods": "'POST,OPTIONS,GET'",
    }


def _add_cors_gateway_responses(api: apigateway.RestApi, allow_origin: str) -> None:
    """So failed requests (403/502/…) still expose CORS headers; otherwise the console shows only a CORS error."""
    for rid, rtype in (
        ("CorsGwDefault4xx", apigateway.ResponseType.DEFAULT_4_XX),
        ("CorsGwDefault5xx", apigateway.ResponseType.DEFAULT_5_XX),
        ("CorsGwIntegrationFailure", apigateway.ResponseType.INTEGRATION_FAILURE),
        ("CorsGwIntegrationTimeout", apigateway.ResponseType.INTEGRATION_TIMEOUT),
        ("CorsGwMissingAuth", apigateway.ResponseType.MISSING_AUTHENTICATION_TOKEN),
        ("CorsGwInvalidApiKey", apigateway.ResponseType.INVALID_API_KEY),
        ("CorsGwAccessDenied", apigateway.ResponseType.ACCESS_DENIED),
    ):
        api.add_gateway_response(rid, type=rtype, response_headers=_cors_gateway_headers(allow_origin))


class TicketPlatformApiConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        lambda_functions: dict,
        config,
        cognito_user_pool: cognito.IUserPool | None = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        stack = Stack.of(self)
        self.ticket_api_key_value = stable_ticket_api_key(stack)
        cors_origin = getattr(config, "CORS_ALLOW_ORIGIN", "*") or "*"

        api = apigateway.RestApi(
            self,
            "TicketClassificationAPI",
            rest_api_name=config.API_GATEWAY_NAME,
            description=config.API_REST_DESCRIPTION,
            deploy=True,
            deploy_options=apigateway.StageOptions(stage_name=config.API_GATEWAY_STAGE),
        )

        ticket_fn = lambda_functions.get(config.FN_TICKET_CLASSIFICATION)
        file_delete_fn = lambda_functions.get(config.FN_FILE_DELETE)
        authorizer_fn = lambda_functions.get(config.FN_WS_AUTHORIZER)

        if not ticket_fn or not file_delete_fn:
            raise ValueError(
                "Required Lambda functions not found. "
                f"Expected: {config.FN_TICKET_CLASSIFICATION}, {config.FN_FILE_DELETE}"
            )

        # AwsSolutions-COG4 / APIG4: every REST method authorizes against the
        # Cognito user pool (JWT in the `Authorization` header). The custom
        # Lambda REQUEST authorizer (authorizer_fn) is retained ONLY for the
        # WebSocket $connect route below, where the token must travel as a
        # query-string parameter that a native Cognito authorizer cannot read.
        cognito_authorizer = None
        if cognito_user_pool is not None:
            cognito_authorizer = apigateway.CognitoUserPoolsAuthorizer(
                self,
                "TicketCognitoAuthorizer",
                cognito_user_pools=[cognito_user_pool],
                authorizer_name=f"{config.API_GATEWAY_NAME}-cognito-authorizer",
                identity_source=apigateway.IdentitySource.header("Authorization"),
                results_cache_ttl=Duration.seconds(300),
            )

        request_validator = apigateway.RequestValidator(
            self,
            "TicketRequestValidator",
            rest_api=api,
            request_validator_name=f"{config.API_GATEWAY_NAME}-request-validator",
            validate_request_body=True,
            validate_request_parameters=True,
        )
        ticket_request_model = api.add_model(
            "TicketRequestModel",
            content_type="application/json",
            model_name="TicketRequest",
            schema=apigateway.JsonSchema(
                schema=apigateway.JsonSchemaVersion.DRAFT4,
                title="TicketRequest",
                type=apigateway.JsonSchemaType.OBJECT,
                required=["description"],
                additional_properties=False,
                properties={
                    "description": apigateway.JsonSchema(
                        type=apigateway.JsonSchemaType.STRING,
                        min_length=1,
                        max_length=10000,
                    ),
                },
            ),
        )

        ticket_resource = api.root.add_resource("Ticket_classification")
        v1_resource = api.root.add_resource("v1")
        classify_v1 = v1_resource.add_resource("classify")
        ticket_method_opts = {
            "api_key_required": True,
            "request_validator": request_validator,
            "request_models": {"application/json": ticket_request_model},
        }
        if cognito_authorizer:
            ticket_method_opts["authorizer"] = cognito_authorizer
            ticket_method_opts["authorization_type"] = apigateway.AuthorizationType.COGNITO
        ticket_resource.add_method(
            "POST",
            apigateway.LambdaIntegration(ticket_fn, proxy=True),
            **ticket_method_opts,
        )
        classify_v1.add_method(
            "POST",
            apigateway.LambdaIntegration(ticket_fn, proxy=True),
            **ticket_method_opts,
        )
        ticket_resource.add_cors_preflight(
            allow_origins=[cors_origin],
            allow_methods=["POST", "OPTIONS"],
            allow_headers=[
                "Content-Type",
                "X-Amz-Date",
                "Authorization",
                "X-Api-Key",
                "X-Amz-Security-Token",
            ],
        )
        classify_v1.add_cors_preflight(
            allow_origins=[cors_origin],
            allow_methods=["POST", "OPTIONS"],
            allow_headers=[
                "Content-Type",
                "X-Amz-Date",
                "Authorization",
                "X-Api-Key",
                "X-Amz-Security-Token",
            ],
        )

        file_delete_resource = api.root.add_resource("File_Delete")
        file_delete_v1 = v1_resource.add_resource("files").add_resource("delete")
        file_delete_method_opts = {"api_key_required": True}
        if cognito_authorizer:
            file_delete_method_opts["authorizer"] = cognito_authorizer
            file_delete_method_opts["authorization_type"] = apigateway.AuthorizationType.COGNITO
        file_delete_resource.add_method(
            "POST",
            apigateway.LambdaIntegration(file_delete_fn, proxy=True),
            **file_delete_method_opts,
        )
        file_delete_v1.add_method(
            "POST",
            apigateway.LambdaIntegration(file_delete_fn, proxy=True),
            **file_delete_method_opts,
        )
        file_delete_resource.add_cors_preflight(
            allow_origins=[cors_origin],
            allow_methods=["POST", "OPTIONS"],
            allow_headers=[
                "Content-Type",
                "X-Amz-Date",
                "Authorization",
                "X-Api-Key",
                "X-Amz-Security-Token",
            ],
        )
        file_delete_v1.add_cors_preflight(
            allow_origins=[cors_origin],
            allow_methods=["POST", "OPTIONS"],
            allow_headers=[
                "Content-Type",
                "X-Amz-Date",
                "Authorization",
                "X-Api-Key",
                "X-Amz-Security-Token",
            ],
        )

        api_key = apigateway.ApiKey(
            self,
            "TicketClassificationApiKey",
            api_key_name=config.API_KEY_NAME,
            description=config.API_KEY_DESCRIPTION,
            value=self.ticket_api_key_value,
        )

        usage_plan = apigateway.UsagePlan(
            self,
            "TicketClassificationUsagePlan",
            name=config.API_USAGE_PLAN_NAME,
            description=config.API_USAGE_PLAN_DESCRIPTION,
            api_stages=[apigateway.UsagePlanPerApiStage(api=api, stage=api.deployment_stage)],
            throttle=apigateway.ThrottleSettings(rate_limit=10, burst_limit=5),
        )
        usage_plan.add_api_key(api_key)

        _add_cors_gateway_responses(api, cors_origin)

        api_web_acl = wafv2.CfnWebACL(
            self,
            "TicketApiWebAcl",
            name=f"{config.API_GATEWAY_NAME}-waf",
            scope="REGIONAL",
            default_action=wafv2.CfnWebACL.DefaultActionProperty(allow={}),
            visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                cloud_watch_metrics_enabled=True,
                metric_name=f"{config.API_GATEWAY_NAME}-waf",
                sampled_requests_enabled=True,
            ),
            rules=[
                wafv2.CfnWebACL.RuleProperty(
                    name="AWS-AWSManagedRulesCommonRuleSet",
                    priority=1,
                    override_action=wafv2.CfnWebACL.OverrideActionProperty(none={}),
                    statement=wafv2.CfnWebACL.StatementProperty(
                        managed_rule_group_statement=wafv2.CfnWebACL.ManagedRuleGroupStatementProperty(
                            vendor_name="AWS",
                            name="AWSManagedRulesCommonRuleSet",
                        ),
                    ),
                    visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                        cloud_watch_metrics_enabled=True,
                        metric_name="AWSManagedRulesCommonRuleSet",
                        sampled_requests_enabled=True,
                    ),
                ),
                wafv2.CfnWebACL.RuleProperty(
                    name="RateLimitPerIp",
                    priority=2,
                    action=wafv2.CfnWebACL.RuleActionProperty(block={}),
                    statement=wafv2.CfnWebACL.StatementProperty(
                        rate_based_statement=wafv2.CfnWebACL.RateBasedStatementProperty(
                            limit=2000,
                            aggregate_key_type="IP",
                        ),
                    ),
                    visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                        cloud_watch_metrics_enabled=True,
                        metric_name="RateLimitPerIp",
                        sampled_requests_enabled=True,
                    ),
                ),
            ],
        )
        wafv2.CfnWebACLAssociation(
            self,
            "TicketApiWebAclAssociation",
            resource_arn=api.deployment_stage.stage_arn,
            web_acl_arn=api_web_acl.attr_arn,
        )

        CfnOutput(
            self,
            "TicketClassificationUrl",
            value=f"{api.url}{config.API_CLASSIFY_PATH}",
        )

        CfnOutput(self, "FileDeleteUrl", value=f"{api.url}File_Delete")

        CfnOutput(self, "ApiKeyId", value=api_key.key_id)

        ws_connect_fn = lambda_functions.get(config.FN_WS_CONNECT)
        ws_disconnect_fn = lambda_functions.get(config.FN_WS_DISCONNECT)
        ws_handler_fn = lambda_functions.get(config.FN_WS_HANDLER)

        if not all([ws_connect_fn, ws_disconnect_fn, ws_handler_fn]):
            raise ValueError(
                "Required WebSocket Lambda functions not found. "
                f"Expected: {config.FN_WS_CONNECT}, "
                f"{config.FN_WS_DISCONNECT}, "
                f"{config.FN_WS_HANDLER}"
            )

        if authorizer_fn:
            _lambda.CfnPermission(
                self,
                "WSAuthorizerInvokePermission",
                action="lambda:InvokeFunction",
                function_name=authorizer_fn.function_name,
                principal="apigateway.amazonaws.com",
                source_arn=Fn.join("", ["arn:aws:execute-api:", Aws.REGION, ":", Aws.ACCOUNT_ID, ":", "*", "/*"]),
            )

        ws_api = apigwv2.CfnApi(
            self,
            "WebSocketAPI",
            name=config.WEBSOCKET_API_NAME,
            protocol_type="WEBSOCKET",
            route_selection_expression="$request.body.action",
        )

        ws_api_id = ws_api.ref

        for fn, label in [
            (ws_connect_fn, "Connect"),
            (ws_disconnect_fn, "Disconnect"),
            (ws_handler_fn, "Handler"),
        ]:
            _lambda.CfnPermission(
                self,
                f"WS{label}InvokePermission",
                action="lambda:InvokeFunction",
                function_name=fn.function_name,
                principal="apigateway.amazonaws.com",
                source_arn=Fn.join("", ["arn:aws:execute-api:", Aws.REGION, ":", Aws.ACCOUNT_ID, ":", ws_api_id, "/*"]),
            )

        ws_authorizer_id = None
        if authorizer_fn:
            authorizer_integration_uri = Fn.join(
                "",
                [
                    "arn:aws:apigateway:",
                    Aws.REGION,
                    ":lambda:path/2015-03-31/functions/",
                    authorizer_fn.function_arn,
                    "/invocations",
                ],
            )
            ws_authorizer = apigwv2.CfnAuthorizer(
                self,
                "WSJwtAuthorizer",
                api_id=ws_api_id,
                authorizer_type="REQUEST",
                name="websocket-jwt-authorizer",
                authorizer_uri=authorizer_integration_uri,
                identity_source=["route.request.querystring.token"],
            )
            ws_authorizer_id = ws_authorizer.ref

        def _make_route(route_key, fn, construct_suffix, authorizer_id=None):
            integration_uri = Fn.join(
                "",
                [
                    "arn:aws:apigateway:",
                    Aws.REGION,
                    ":lambda:path/2015-03-31/functions/",
                    fn.function_arn,
                    "/invocations",
                ],
            )
            integration = apigwv2.CfnIntegration(
                self,
                f"WS{construct_suffix}Integration",
                api_id=ws_api_id,
                integration_type="AWS_PROXY",
                integration_uri=integration_uri,
                content_handling_strategy="CONVERT_TO_TEXT",
            )
            route_kwargs = {
                "api_id": ws_api_id,
                "route_key": route_key,
                "target": f"integrations/{integration.ref}",
            }
            if authorizer_id:
                route_kwargs["authorization_type"] = "CUSTOM"
                route_kwargs["authorizer_id"] = authorizer_id
            else:
                route_kwargs["authorization_type"] = "NONE"
            return apigwv2.CfnRoute(
                self,
                f"WS{construct_suffix}Route",
                **route_kwargs,
            )

        connect_route = _make_route("$connect", ws_connect_fn, "Connect", authorizer_id=ws_authorizer_id)
        disconnect_route = _make_route("$disconnect", ws_disconnect_fn, "Disconnect")
        default_route = _make_route("$default", ws_handler_fn, "Default")


        ws_deployment = apigwv2.CfnDeployment(self, "WebSocketDeployment", api_id=ws_api_id)
        ws_deployment.add_dependency(connect_route)
        ws_deployment.add_dependency(disconnect_route)
        ws_deployment.add_dependency(default_route)

        apigwv2.CfnStage(
            self,
            "WebSocketStage",
            api_id=ws_api_id,
            stage_name=config.API_GATEWAY_STAGE,
            deployment_id=ws_deployment.ref,
            auto_deploy=True,
        )

        ws_url = Fn.join(
            "",
            [
                "wss://",
                ws_api_id,
                ".execute-api.",
                Aws.REGION,
                ".amazonaws.com/",
                config.API_GATEWAY_STAGE,
            ],
        )
        CfnOutput(self, "WebSocketUrl", value=ws_url)

        self.ticket_api_url = f"{api.url}{config.API_CLASSIFY_PATH}"
        self.file_delete_url = f"{api.url}File_Delete"
        self.ws_ticket_url = ws_url
        self.api_key_id = api_key.key_id
