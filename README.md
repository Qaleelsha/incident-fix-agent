# Incident Fix Agent

An AI on-call assistant for AWS Lambda. When a function fails, the agent reads its CloudWatch logs and deployed source code, asks Google Gemini for the root cause, and returns a plain-English diagnosis with a corrected version of the code.

Built for the MLH Buildathon at AWS re:Invent 2026.

## The problem

When a Lambda function fails in production, the engineer on call has to open CloudWatch, scroll through log streams, find the traceback, open the source, work out what went wrong, and write a fix. For a simple bug this still takes several minutes, and it usually happens at the worst possible time.

## What it does

1. Pulls the last 60 minutes of logs for a target Lambda function from CloudWatch.
2. Fetches the function's currently deployed source code.
3. Sends both to the Gemini API and asks for a structured diagnosis.
4. Shows the result in a web UI: severity, root cause, fix steps, corrected code, and a diff against the deployed code.

The agent only suggests a fix. It never changes the deployed function, so a human stays in the loop.

## Demo scenario

The repo includes `orders-processor`, a deliberately broken order-processing Lambda. It assumes every order has a `customer.email`, so an order without a customer crashes with `KeyError: 'customer'`.

For that failure, the agent returns:

- **Root cause:** the event is missing the `customer` key, which the code assumes is always present.
- **Severity:** medium
- **Fix steps:** read nested keys safely and handle missing customer fields.
- **Corrected code:** a full replacement `lambda_function.py`, shown next to a diff.

## Architecture

```mermaid
flowchart LR
    A[orders-processor Lambda<br/>fails with KeyError] -->|writes logs| B[CloudWatch Logs]
    U[Streamlit UI] -->|POST via Function URL| C[incident-agent Lambda]
    C -->|FilterLogEvents| B
    C -->|GetFunction: deployed source| A
    C -->|logs + source| D[Google Gemini API]
    D -->|structured JSON diagnosis| C
    C -->|diagnosis| U
```

| Component | Role |
|---|---|
| `orders-processor` | Sample Lambda with an intentional bug |
| CloudWatch Logs | Source of the failure evidence |
| `incident-agent` | Lambda that gathers context and calls Gemini |
| Gemini API | Root-cause analysis, returned as JSON |
| Streamlit app | Front end for triggering the agent and reading the result |

## Tech stack

- **AWS:** Lambda, CloudWatch Logs, IAM, Lambda Function URL (region `ap-southeast-2`)
- **AI:** Google Gemini API, using JSON output mode for a predictable response shape
- **Backend:** Python, boto3, standard library HTTP client
- **Frontend:** Streamlit

## Design decisions

- **Gemini over REST, not the SDK.** The agent Lambda calls the Gemini REST endpoint with the standard library, so there is nothing to package and the deployment is a single pasted file.
- **Structured output.** The prompt asks for fixed keys (`root_cause`, `severity`, `fix_steps`, `corrected_code`) and the API is set to return JSON, so the UI can render the response without parsing free text.
- **Source code in the prompt.** Logs alone show what failed; the source shows why. Sending both lets the model propose a fix that matches the actual code.
- **Least-privilege IAM.** The agent's role can only read logs for one log group and read one function's configuration.
- **Suggest, don't apply.** Automatic remediation is deliberately out of scope for a first version.

## Project structure

```
incident-fix-agent/
├── app.py                         # Streamlit UI
├── agent_lambda/
│   └── lambda_function.py         # incident-agent: logs + source -> Gemini -> diagnosis
├── broken_lambda/
│   └── lambda_function.py         # orders-processor: the intentionally failing function
├── test_gemini.py                 # quick check that the Gemini key and model work
└── README.md
```

## Setup

### Prerequisites

- An AWS account with access to Lambda, CloudWatch and IAM
- A Gemini API key from [Google AI Studio](https://aistudio.google.com)
- Python 3.10 or newer

### 1. Deploy the sample function

1. In Lambda, create a function named `orders-processor` using a current Python runtime.
2. Paste in `broken_lambda/lambda_function.py` and deploy.
3. Create two test events and run each: a good order that succeeds, and a bad order with no `customer` that fails.

```json
{ "order": { "id": "A100", "customer": { "email": "sam@example.com" }, "items": [ { "price": 250, "qty": 2 } ] } }
```

```json
{ "order": { "id": "A101", "items": [ { "price": 250, "qty": 2 } ] } }
```

### 2. Deploy the agent

1. Create a Lambda named `incident-agent` and paste in `agent_lambda/lambda_function.py`.
2. Set the timeout to 60 seconds.
3. Add environment variables:
   - `GEMINI_API_KEY`: your Gemini key
   - `GEMINI_MODEL`: a Gemini model ID available to your key
4. Attach an inline policy to the function's role, replacing the region and account ID:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "logs:FilterLogEvents",
      "Resource": "arn:aws:logs:<region>:<account-id>:log-group:/aws/lambda/orders-processor:*"
    },
    {
      "Effect": "Allow",
      "Action": "lambda:GetFunction",
      "Resource": "arn:aws:lambda:<region>:<account-id>:function:orders-processor"
    }
  ]
}
```

5. Create a Function URL for `incident-agent` and copy it.

### 3. Run the UI

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install streamlit requests

export AGENT_URL="https://<your-function-url>.lambda-url.<region>.on.aws/"
streamlit run app.py
```

Trigger a failure on `orders-processor`, then click **Diagnose latest failure**. The agent only reads the last 60 minutes of logs, so trigger the failure shortly before you diagnose it.

## Limitations

- Handles one target function, set by the `TARGET_FUNCTION` constant in the agent.
- Looks at a fixed 60-minute log window and does not deduplicate repeated errors.
- Diagnoses are model output. They are a starting point for an engineer, not a verified fix.
- The demo Function URL uses no authentication. Put it behind IAM auth or API Gateway before using this on real systems, and keep the Gemini key in Secrets Manager rather than an environment variable.

## Roadmap

- Trigger the agent automatically from a CloudWatch alarm instead of a button.
- Post diagnoses to Slack with the proposed diff.
- Open a pull request with the suggested fix for review.
- Support multiple functions and group repeated errors into one incident.
- Run the proposed fix against saved failing events before suggesting it.

## Author

**Qaleel Sha Backer**
[GitHub](https://github.com/Qaleelsha) · [LinkedIn](https://linkedin.com/in/qaleel-sha-backer)