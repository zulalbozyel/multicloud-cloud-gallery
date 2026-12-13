import base64
import json
import os
import uuid
from datetime import datetime, timezone
import boto3
from botocore.config import Config
import firebase_admin
from firebase_admin import credentials, firestore
import jwt
from jwt import PyJWKClient

AWS_REGION = os.environ.get("AWS_REGION", "eu-north-1")
secrets_client = boto3.client("secretsmanager", region_name=AWS_REGION)
s3_client = boto3.client(
    "s3",
    region_name=AWS_REGION,
    endpoint_url=f"https://s3.{AWS_REGION}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)

SECRET_ARN = os.environ["APP_SECRET_ARN"]
BUCKET_NAME = os.environ["UPLOAD_BUCKET_NAME"]

_cached_secrets = None
_db = None

def get_secrets():
    global _cached_secrets
    if not _cached_secrets:
        resp = secrets_client.get_secret_value(SecretId=SECRET_ARN)
        _cached_secrets = json.loads(resp["SecretString"])
    return _cached_secrets

def get_db():
    global _db
    if not _db:
        secrets = get_secrets()
        raw_creds = secrets["FIREBASE_SERVICE_ACCOUNT_JSON"]
        firebase_creds = json.loads(raw_creds) if isinstance(raw_creds, str) else raw_creds
        if not firebase_admin._apps:
            cred = credentials.Certificate(firebase_creds)
            firebase_admin.initialize_app(cred)
        _db = firestore.client()
    return _db

def verify_entra_token(auth_header):
    if not auth_header or not auth_header.startswith("Bearer "):
        raise ValueError("Missing or invalid Authorization header")
    token = auth_header.split(" ")[1]
    secrets = get_secrets()
    client_id = secrets["ENTRA_CLIENT_ID"]
    jwks_url = "https://login.microsoftonline.com/common/discovery/v2.0/keys"
    jwks_client = PyJWKClient(jwks_url)
    signing_key = jwks_client.get_signing_key_from_jwt(token)
    return jwt.decode(token, signing_key.key, algorithms=["RS256"], audience=client_id, options={"verify_iss": False})

ALLOWED_ORIGINS = {
    "https://zulal-multicloud-app.web.app",
    "https://zulal-multicloud-app.firebaseapp.com",
}

def response(status_code, body, origin=None):
    allow_origin = origin if origin in ALLOWED_ORIGINS else "https://zulal-multicloud-app.web.app"
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": allow_origin,
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,POST,OPTIONS"
        },
        "body": json.dumps(body)
    }

def lambda_handler(event, context):
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    origin = headers.get("origin")
    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    if method == "OPTIONS":
        return response(200, {"message": "OK"}, origin)

    try:
        user = verify_entra_token(headers.get("authorization"))
        user_email = user.get("preferred_username") or user.get("email") or user.get("sub")
    except Exception as e:
        return response(401, {"error": f"Unauthorized: {str(e)}"}, origin)

    try:
        db = get_db()

        if method == "GET":
            docs = db.collection("files").order_by("uploaded_at", direction=firestore.Query.DESCENDING).limit(20).stream()
            items = []
            for doc in docs:
                data = doc.to_dict()
                data["download_url"] = s3_client.generate_presigned_url(
                    "get_object", Params={"Bucket": BUCKET_NAME, "Key": data["s3_key"]}, ExpiresIn=300
                )
                items.append(data)
            return response(200, {"items": items}, origin)

        if method == "POST":
            body = json.loads(event.get("body") or "{}")
            filename = body.get("filename", "file.bin")
            content_type = body.get("content_type", "application/octet-stream")
            file_b64 = body.get("file_base64")
            if not file_b64:
                return response(400, {"error": "file_base64 is required"}, origin)

            file_bytes = base64.b64decode(file_b64)
            file_id = str(uuid.uuid4())
            s3_key = f"uploads/{file_id}-{filename}"

            s3_client.put_object(Bucket=BUCKET_NAME, Key=s3_key, Body=file_bytes, ContentType=content_type)

            record = {
                "id": file_id,
                "filename": filename,
                "s3_key": s3_key,
                "size_bytes": len(file_bytes),
                "uploaded_by": user_email,
                "uploaded_at": datetime.now(timezone.utc).isoformat()
            }
            db.collection("files").document(file_id).set(record)
            return response(201, {"message": "Uploaded successfully", "item": record}, origin)

        return response(405, {"error": "Method not allowed"}, origin)
    except Exception as e:
        print(f"Unhandled error: {repr(e)}")
        return response(500, {"error": f"Server error: {str(e)}"}, origin)
