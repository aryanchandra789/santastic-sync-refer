"""Creates the multi-table DynamoDB schema in DynamoDB Local for local testing."""

import os
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import boto3

from app.adapters.dynamodb_repo import DEFAULT_TABLE_NAMES


def create_tables(endpoint_url: str, region: str = "ap-south-1") -> None:
    client = boto3.client(
        "dynamodb",
        region_name=region,
        endpoint_url=endpoint_url,
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID", "localAccessKey"),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY", "localSecretKey"),
    )
    existing = set(client.list_tables().get("TableNames", []))

    specs = [
        {
            "TableName": DEFAULT_TABLE_NAMES["users"],
            "KeySchema": [{"AttributeName": "user_id", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "email_normalized", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "GSI_UserEmail",
                    "KeySchema": [{"AttributeName": "email_normalized", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["events"],
            "KeySchema": [{"AttributeName": "event_id", "KeyType": "HASH"}],
            "AttributeDefinitions": [{"AttributeName": "event_id", "AttributeType": "S"}],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["participants"],
            "KeySchema": [
                {"AttributeName": "event_id", "KeyType": "HASH"},
                {"AttributeName": "user_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "GSI_UserMemberships",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "event_id", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["prior_year_emails"],
            "KeySchema": [
                {"AttributeName": "registry_scope", "KeyType": "HASH"},
                {"AttributeName": "email_normalized", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "registry_scope", "AttributeType": "S"},
                {"AttributeName": "email_normalized", "AttributeType": "S"},
            ],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["wishlists"],
            "KeySchema": [
                {"AttributeName": "event_id", "KeyType": "HASH"},
                {"AttributeName": "owner_user_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "owner_user_id", "AttributeType": "S"},
            ],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["wishlist_images"],
            "KeySchema": [
                {"AttributeName": "image_id", "KeyType": "HASH"},
                {"AttributeName": "chunk_index", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "image_id", "AttributeType": "S"},
                {"AttributeName": "chunk_index", "AttributeType": "N"},
            ],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["assignment_versions"],
            "KeySchema": [
                {"AttributeName": "event_id", "KeyType": "HASH"},
                {"AttributeName": "version", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "version", "AttributeType": "N"},
            ],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["assignments"],
            "KeySchema": [
                {"AttributeName": "event_id_version", "KeyType": "HASH"},
                {"AttributeName": "giver_user_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id_version", "AttributeType": "S"},
                {"AttributeName": "giver_user_id", "AttributeType": "S"},
            ],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["recovery_cases"],
            "KeySchema": [
                {"AttributeName": "event_id", "KeyType": "HASH"},
                {"AttributeName": "recovery_case_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "recovery_case_id", "AttributeType": "S"},
            ],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["invitations"],
            "KeySchema": [{"AttributeName": "token_hash", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": "token_hash", "AttributeType": "S"},
                {"AttributeName": "event_id", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "GSI_EventInvites",
                    "KeySchema": [{"AttributeName": "event_id", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
        {
            "TableName": DEFAULT_TABLE_NAMES["notifications"],
            "KeySchema": [
                {"AttributeName": "recipient_user_id", "KeyType": "HASH"},
                {"AttributeName": "created_at_notif_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "recipient_user_id", "AttributeType": "S"},
                {"AttributeName": "created_at_notif_id", "AttributeType": "S"},
            ],
        },
    ]

    for spec in specs:
        name = spec["TableName"]
        if name in existing:
            continue
        client.create_table(BillingMode="PAY_PER_REQUEST", **spec)
        print(f"Created DynamoDB table: {name}")


if __name__ == "__main__":
    endpoint = os.environ.get("DYNAMODB_ENDPOINT", "http://127.0.0.1:8001")
    create_tables(endpoint_url=endpoint)
