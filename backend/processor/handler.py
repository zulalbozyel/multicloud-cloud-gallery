import json
import urllib.parse
import boto3

s3 = boto3.client("s3")

def lambda_handler(event, context):
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
        size = record["s3"]["object"].get("size", 0)
        event_time = record.get("eventTime")

        s3.put_object_tagging(
            Bucket=bucket,
            Key=key,
            Tagging={"TagSet": [{"Key": "processed", "Value": "true"}]}
        )

        print(json.dumps({
            "event": "S3_OBJECT_PROCESSED",
            "bucket": bucket,
            "key": key,
            "size_bytes": size,
            "event_time": event_time
        }))

    return {"status": "processed"}
