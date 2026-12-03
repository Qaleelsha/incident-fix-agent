import io
import json
import os
import time
import urllib.request
import zipfile

import boto3

TARGET_FUNCTION = "orders-processor"
LOG_GROUP = f"/aws/lambda/{TARGET_FUNCTION}"

logs_client = boto3.client("logs")
lambda_client = boto3.client("lambda")


def get_recent_logs(minutes=60, limit=100):
    start_ms = int((time.time() - minutes * 60) * 1000)
    response = logs_client.filter_log_events(
        logGroupName=LOG_GROUP, startTime=start_ms, limit=limit
    )
    return "".join(event["message"] for event in response["events"])


def get_source_code():
    # The code of a deployed function comes as a zip behind a temporary URL
    info = lambda_client.get_function(FunctionName=TARGET_FUNCTION)
    with urllib.request.urlopen(info["Code"]["Location"]) as resp:
        archive = zipfile.ZipFile(io.BytesIO(resp.read()))
    return archive.read("lambda_function.py").decode()


def ask_gemini(logs, source):
    prompt = f"""You are an on-call engineer. A Lambda function is failing.

Source code:
{source}

Recent CloudWatch logs:
{logs}

Return JSON with exactly these keys:
- root_cause: one or two plain-English sentences
- severity: "low", "medium" or "high"
- fix_steps: list of short steps
- corrected_code: the full corrected lambda_function.py
"""
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    model = os.environ["GEMINI_MODEL"]
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": os.environ["GEMINI_API_KEY"],
        },
    )
    with urllib.request.urlopen(request, timeout=40) as resp:
        data = json.load(resp)
    parts = data["candidates"][0]["content"]["parts"]
    return json.loads("".join(p.get("text", "") for p in parts))


def lambda_handler(event, context):
    logs = get_recent_logs()
    if "Traceback" not in logs and "ERROR" not in logs:
        return {"statusCode": 200, "body": json.dumps({"status": "no errors found"})}

    diagnosis = ask_gemini(logs, get_source_code())
    return {"statusCode": 200, "body": json.dumps(diagnosis)}
