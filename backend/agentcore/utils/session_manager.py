#!/usr/bin/env python3

import os
import boto3
from datetime import datetime, timedelta
from typing import Dict, Optional

REGION = os.environ["AWS_REGION"]
SESSIONS_TABLE = os.environ["SESSIONS_TABLE_NAME"]
SESSION_TIMEOUT_SEC = int(os.environ["SESSION_TIMEOUT_SECONDS"])
MAX_HISTORY = 20

_dynamodb = boto3.resource("dynamodb", region_name=REGION)


class SessionManager:
    def __init__(self):
        self.table = _dynamodb.Table(SESSIONS_TABLE)

    def create_session(self, session_id: str) -> None:
        now = datetime.utcnow()
        ttl = int((now + timedelta(hours=2)).timestamp())
        self.table.put_item(Item={
            "sessionId":           session_id,
            "conversationHistory": [],
            "customerInfo":        None,
            "lastActivity":        now.isoformat(),
            "createdAt":           now.isoformat(),
            "messageCount":        0,
            "ttl":                 ttl,
        })
        print(f"[Session] Created: {session_id}", flush=True)

    def get_session(self, session_id: str) -> Optional[Dict]:
        try:
            resp = self.table.get_item(Key={"sessionId": session_id})
        except Exception as exc:
            print(f"[Session] DynamoDB get_item error: {exc}", flush=True)
            return None

        if "Item" not in resp:
            return None

        session = resp["Item"]

        last_activity    = datetime.fromisoformat(session["lastActivity"])
        timeout_deadline = datetime.utcnow() - timedelta(seconds=SESSION_TIMEOUT_SEC)

        if last_activity < timeout_deadline:
            print(f"[Session] Expired: {session_id}", flush=True)
            self.delete_session(session_id)
            return None

        return session

    def add_message(self, session_id: str, role: str, content: str) -> None:
        message = {
            "role":      role,
            "content":   content,
            "timestamp": datetime.utcnow().isoformat(),
        }

        session = self.get_session(session_id)
        if not session:
            print(f"[Session] Cannot add message — session not found: {session_id}", flush=True)
            return

        history = session.get("conversationHistory", [])
        history.append(message)
        history = history[-MAX_HISTORY:]

        now = datetime.utcnow()
        ttl = int((now + timedelta(hours=2)).timestamp())

        self.table.update_item(
            Key={"sessionId": session_id},
            UpdateExpression=(
                "SET conversationHistory = :h, "
                "    lastActivity = :la, "
                "    messageCount = messageCount + :one, "
                "    #ttl = :ttl"
            ),
            ExpressionAttributeNames={"#ttl": "ttl"},
            ExpressionAttributeValues={
                ":h":   history,
                ":la":  now.isoformat(),
                ":one": 1,
                ":ttl": ttl,
            },
        )

    def set_customer_info(self, session_id: str, info: dict) -> None:
        try:
            self.table.update_item(
                Key={"sessionId": session_id},
                UpdateExpression="SET customerInfo = :ci",
                ExpressionAttributeValues={":ci": info},
            )
        except Exception as exc:
            print(f"[Session] Error storing customer info: {exc}", flush=True)

    def get_customer_info(self, session_id: str) -> Optional[dict]:
        session = self.get_session(session_id)
        return session.get("customerInfo") if session else None

    def terminate_session(self, session_id: str, reason: str = "user_request") -> None:
        try:
            self.table.update_item(
                Key={"sessionId": session_id},
                UpdateExpression=(
                    "SET terminated = :t, "
                    "    terminationReason = :r, "
                    "    lastActivity = :la"
                ),
                ExpressionAttributeValues={
                    ":t":  True,
                    ":r":  reason,
                    ":la": datetime.utcnow().isoformat(),
                },
            )
            print(f"[Session] Terminated: {session_id} (reason={reason})", flush=True)
        except Exception as exc:
            print(f"[Session] Error terminating session: {exc}", flush=True)

    def delete_session(self, session_id: str) -> None:
        try:
            self.table.delete_item(Key={"sessionId": session_id})
            print(f"[Session] Deleted: {session_id}", flush=True)
        except Exception as exc:
            print(f"[Session] Error deleting session: {exc}", flush=True)


session_manager = SessionManager()
