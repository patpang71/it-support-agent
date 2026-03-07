# IT Support Agent

An agentic IT support system built on **AWS Lambda**, **Amazon Bedrock (Claude)**, and **AWS API Gateway**, deployed automatically via an **AWS CodePipeline** defined with the **AWS CDK**.

## Architecture

```
User → API Gateway (POST /support) → Lambda (IT Support Agent) → Bedrock (Claude)
                                           ↕
                              Tools: get_server_health
                                     fetch_recent_logs
                                     restart_service
                                     escalate_to_engineer
```

The Lambda runs an agentic loop: it sends the user's incident message to Claude via the Bedrock Converse API, executes the tools Claude requests, and returns a final resolution summary.

## Project Structure

```
├── bin/
│   └── my-service-app.ts       # CDK app entry point
├── lib/
│   ├── constants.ts            # Shared constants (names, IDs, config)
│   ├── my-service-stack.ts     # Lambda + API Gateway CDK stack
│   └── pipeline-stack.ts       # Self-mutating CodePipeline CDK stack
├── lambdas/
│   └── it-support-lambda/
│       ├── app.py              # Lambda handler + agentic loop (Bedrock)
│       ├── requirements.txt    # Python dependencies
│       └── tests/
│           └── test_app.py     # Unit & integration tests
├── cdk.json                    # CDK configuration
├── package.json                # Node.js / CDK dependencies
└── tsconfig.json               # TypeScript configuration
```

## API

**Endpoint:** `POST /prod/support`

**Request:**
```json
{
  "message": "The payment-server-01 is extremely slow and timing out."
}
```

**Response:**
```json
{
  "message": "The service on the payment-server-01 had high CPU usage at 98%. I have restarted the service, and it should be running more smoothly now. Please check and let me know if further issues arise."
}
```

## Prerequisites

| Tool | Version |
|------|---------|
| Node.js | ≥ 18 |
| npm | ≥ 9 |
| Python | ≥ 3.12 |
| AWS CLI | ≥ 2 (configured with credentials) |
| AWS CDK | ≥ 2.133 (`npm install -g aws-cdk`) |
| Docker | Required for Lambda bundling during `cdk synth` |

## Setup

### 1. Install Node dependencies

```bash
npm install
```

### 2. Configure constants

Edit [lib/constants.ts](lib/constants.ts) and set:

```typescript
GITHUB_OWNER: 'your-github-username',
GITHUB_REPO:  'it-support-agent',
GITHUB_BRANCH: 'main',
GITHUB_CONNECTION_ARN: 'arn:aws:codestar-connections:REGION:ACCOUNT:connection/ID',
```

**Create the GitHub connection** in the AWS Console:
> Developer Tools → Connections → Create connection → GitHub

Copy the resulting ARN into `GITHUB_CONNECTION_ARN`.

### 3. Enable the Bedrock model

In the AWS Console go to **Amazon Bedrock → Model access** and enable:
`Anthropic Claude 3.5 Sonnet`

### 4. Bootstrap CDK (first time only)

```bash
npx cdk bootstrap aws://ACCOUNT_ID/REGION
```

### 5. Deploy the pipeline

```bash
npm run build
npx cdk deploy ItSupportPipelineStack
```

After the first deploy the pipeline is **self-mutating** — every subsequent `git push` to `main` triggers a new build and deployment automatically.

## Local development

### Run Python unit tests

```bash
pip install pytest boto3
python -m pytest lambdas/it-support-lambda/tests/ -v
```

### Synthesise the CDK app locally

```bash
npm run build
npx cdk synth
```

### Invoke the Lambda locally (AWS SAM optional)

```bash
aws lambda invoke \
  --function-name it-support-lambda \
  --payload '{"body":"{\"message\":\"The payment-server-01 is extremely slow.\"}"}' \
  --cli-binary-format raw-in-base64-out \
  response.json && cat response.json
```

## Pipeline overview

```
GitHub (push) → Source → Synth (npm ci + cdk synth) → Self-Mutate → Production Deploy → Smoke Test
```

The pipeline stack uses `aws-cdk-lib/pipelines.CodePipeline` (the modern CDK Pipelines construct).

## IAM permissions

The Lambda execution role is granted **only** the `bedrock:InvokeModel` action scoped to the specific Claude model ARN. No other AWS permissions are required.
