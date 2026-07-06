
"""
Lambda handler for WebSocket $disconnect route
Removes connections from DynamoDB
"""

import json
import boto3
import os
from typing import Dict, Any

dynamodb = boto3.resource('dynamodb')
table_name = os.environ['DYNAMODB_TABLE_NAME']
table = dynamodb.Table(table_name)


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle WebSocket disconnections.
    
    Args:
        event: API Gateway WebSocket event
        context: Lambda context
        
    Returns:
        Response with statusCode
    """
    connection_id = event['requestContext']['connectionId']
    
    try:
        table.delete_item(
            Key={'connectionId': connection_id}
        )
        
        print(f"[Disconnect] Removed connection: {connection_id}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Disconnected'
            })
        }
        
    except Exception as e:
        print(f"[Disconnect] Error: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'message': 'Failed to disconnect',
                'error': str(e)
            })
        }
