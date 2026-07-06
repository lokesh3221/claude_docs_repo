import json
import boto3
import os
from typing import Dict, Any

dynamodb = boto3.resource('dynamodb')
bedrock_agentcore = boto3.client('bedrock-agentcore', region_name=os.environ.get('AWS_REGION', 'ap-south-1'))

table_name = os.environ['DYNAMODB_TABLE_NAME']
table = dynamodb.Table(table_name)

AGENTCORE_RUNTIME_ARN = os.environ.get('AGENTCORE_RUNTIME_ARN')


def get_api_gateway_client(event: Dict[str, Any]):
    """Create API Gateway Management API client for this connection."""
    domain_name  = event['requestContext']['domainName']
    stage        = event['requestContext']['stage']
    endpoint_url = f"https://{domain_name}/{stage}"
    return boto3.client('apigatewaymanagementapi', endpoint_url=endpoint_url)


def send_to_connection(client, connection_id: str, data: Dict[str, Any]) -> bool:
    """
    Send a JSON message to a WebSocket connection.
    Returns False if the client has already disconnected (410 Gone).
    """
    try:
        client.post_to_connection(
            ConnectionId=connection_id,
            Data=json.dumps(data).encode('utf-8')
        )
        return True

    except client.exceptions.GoneException:
        print(f"[Send] Connection {connection_id} is gone (410) — cleaning up")
        try:
            table.delete_item(Key={'connectionId': connection_id})
        except Exception:
            pass
        return False

    except Exception as e:
        print(f"[Send] Error sending to {connection_id}: {e}")
        return False


def handle_text_message(client, connection_id: str, message: Dict[str, Any]) -> None:
    """
    Proxy a text query to the AgentCore Runtime and stream the
    response back word-by-word over the WebSocket.

    Each WebSocket connection carries exactly one request-response cycle:
      $connect  -> auth validated, connection stored in DynamoDB
      $default  -> this function: call AgentCore, stream tokens, send 'done'
      $disconnect -> connection removed from DynamoDB

    Expected inbound message fields:
        query / prompt  (str, required)  the user's question
        session_id      (str, optional)  falls back to connection_id
        reference_id  (str, optional)  customer account / reference id (via context)
        mobile_number (str, optional)  customer mobile number
        auth_token      (str, optional)  Cognito ID token (forwarded to AgentCore)
    """
    query         = (message.get('query') or message.get('prompt', '')).strip()
    session_id    = message.get('session_id') or connection_id
    context       = message.get('context') or {}
    reference_id = (
        message.get('reference_id')
        or context.get('account_id')
        or context.get('reference_id')
        or message.get('vin')
        or context.get('vin')
        or ''
    ).strip()
    mobile_number = (
        message.get('mobile_number')
        or context.get('mobile_number')
        or context.get('mobile')
        or ''
    ).strip()
    auth_token    = (message.get('auth_token') or context.get('auth_token') or '').strip()

    if not query:
        send_to_connection(client, connection_id, {
            'type':  'error',
            'error': 'Missing query parameter',
        })
        return

    print(f"[Text] session={session_id} | query={query[:80]}...")

    try:
        payload_dict = {
            'prompt':     query,
            'session_id': session_id,
            'context':    context,
        }
        if reference_id:
            payload_dict['reference_id'] = reference_id
        if mobile_number: payload_dict['mobile_number'] = mobile_number
        if auth_token:    payload_dict['auth_token']    = auth_token
        payload = json.dumps(payload_dict)

        print(f"[Text] Invoking AgentCore: {AGENTCORE_RUNTIME_ARN}")

        response      = bedrock_agentcore.invoke_agent_runtime(
            agentRuntimeArn=AGENTCORE_RUNTIME_ARN,
            runtimeSessionId=session_id,
            payload=payload,
            qualifier='DEFAULT',
        )

        response_body = response['response'].read()
        response_data = json.loads(response_body)

        print(f"[Text] Response keys: {list(response_data.keys())}")

        if response_data.get('error'):
            print(f"[Text] AgentCore ERROR: {response_data['error']}")
        if response_data.get('auth_failed'):
            print(f"[Text] AgentCore auth failed — answer: {response_data.get('answer', '')}")

        answer         = response_data.get('answer', '')
        ticket_created = response_data.get('ticket_created', False)
        ticket_id      = response_data.get('ticket_id')
        case_number    = response_data.get('case_number')
        close_session  = response_data.get('close_session', False)

        if answer.strip():
            for word in answer.split():
                ok = send_to_connection(client, connection_id, {
                    'type':       'token',
                    'token':      word + ' ',
                    'session_id': session_id,
                })
                if not ok:
                    print("[Text] Client disconnected mid-stream — stopping")
                    return

        print(f"[Text] Done — ticket_created={ticket_created} | close_session={close_session}")
        send_to_connection(client, connection_id, {
            'type':       'done',
            'session_id': session_id,
            'metadata': {
                'ticket_created': ticket_created,
                'ticket_id':      ticket_id,
                'case_number':    case_number,
                'close_session':  close_session,
                'token_count':    len(answer.split()) if answer else 0,
            },
        })

    except Exception as e:
        print(f"[Text] Error calling AgentCore Runtime: {e}")
        import traceback
        traceback.print_exc()
        send_to_connection(client, connection_id, {
            'type':  'error',
            'error': f'Failed to call AgentCore Runtime: {e}',
        })


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    WebSocket $default route handler -- routes inbound messages to the
    AgentCore Runtime.
    """
    connection_id = event['requestContext']['connectionId']

    try:
        resp            = table.get_item(Key={'connectionId': connection_id})
        connection_info = resp.get('Item', {})

        if not connection_info:
            print(f"[Message] Unknown connection: {connection_id}")
            return {'statusCode': 404, 'body': 'Connection not found'}

        body    = event.get('body', '{}')
        message = json.loads(body) if body else {}
        client  = get_api_gateway_client(event)

        if message.get('query') or message.get('prompt'):
            handle_text_message(client, connection_id, message)

        elif message.get('type') == 'ping':
            send_to_connection(client, connection_id, {'type': 'pong'})

        else:
            msg_type = message.get('type', '<none>')
            send_to_connection(client, connection_id, {
                'type':  'error',
                'error': f'Unknown message type: "{msg_type}". Send {{"query": "your question"}} to chat.',
            })

        return {'statusCode': 200, 'body': 'Message processed'}

    except json.JSONDecodeError as e:
        print(f"[Message] Invalid JSON: {e}")
        return {'statusCode': 400, 'body': 'Invalid JSON'}

    except Exception as e:
        print(f"[Message] Error: {e}")
        import traceback
        traceback.print_exc()
        return {'statusCode': 500, 'body': f'Error: {e}'}
