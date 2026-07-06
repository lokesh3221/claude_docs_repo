# RCA Diagnostic Bot — Deployment Guide

This guide describes the RCA Diagnostic Bot solution, how to deploy it in your AWS account, and what you must configure so incident investigation works for **your** application.

---

## Solution architecture

### Block diagram — runtime data flow

```mermaid
flowchart TB
    subgraph Edge["Edge (public)"]
        User["Operator browser"]
        CF["CloudFront SPA"]
        WAF["WAF Web ACL<br/>(us-east-1)"]
        Cognito["Amazon Cognito<br/>User Pool + TOTP MFA"]
    end

    subgraph Platform["Your AWS account — primary region"]
        subgraph FrontendStack["Frontend stack"]
            S3SPA["S3 SPA bucket<br/>+ config.json"]
        end

        subgraph AuthStack["Auth stack"]
            AdminSecret["Secrets Manager<br/>admin password"]
        end

        subgraph FoundationStack["Foundation stack"]
            S3Cfg["S3 config bucket<br/>app_context.yaml"]
            S3Vec["S3 Vectors index"]
            KB["Bedrock Knowledge Base"]
            DDB["DynamoDB<br/>chat history"]
            VPC["VPC + endpoints"]
            KMS["KMS keys"]
        end

        subgraph ComputeStack["Compute stack"]
            Supervisor["AgentCore supervisor<br/>Claude + diagnose()"]
            Meta["Sub-agent: metadata"]
            CT["Sub-agent: cloudtrail"]
            CW["Sub-agent: cloudwatch"]
            VPCFlow["Sub-agent: vpcflow"]
            RuntimeSecret["Secrets Manager<br/>runtime config"]
            KBLambda["Lambda: KB ingest"]
        end
    end

    subgraph Bedrock["Amazon Bedrock"]
        Claude["Claude inference profile"]
        Embed["Titan embeddings"]
    end

    User -->|"HTTPS"| WAF
    WAF --> CF
    CF --> S3SPA
    User -->|"Sign in"| Cognito
    Cognito -->|"JWT access token"| User
    User -->|"Chat SSE + Bearer JWT"| Supervisor
    Supervisor -->|"InvokeAgentRuntime"| Meta
    Supervisor -->|"InvokeAgentRuntime"| CT
    Supervisor -->|"InvokeAgentRuntime"| CW
    Supervisor -->|"InvokeAgentRuntime"| VPCFlow
    Supervisor --> Claude
    Supervisor -->|"KB retrieve"| KB
    Supervisor --> DDB
    Supervisor --> RuntimeSecret
    Meta --> VPC
    CT --> VPC
    CW --> VPC
    VPCFlow --> VPC
    S3Cfg -->|"upload triggers"| KBLambda
    KBLambda -->|"StartIngestionJob"| KB
    KB --> S3Vec
    KB --> Embed
    AdminSecret --> Cognito
```

### Block diagram — CDK deployment stacks

```mermaid
flowchart LR
    subgraph USE1["us-east-1"]
        WAF["Waf-{stage}"]
    end

    subgraph Primary["Primary region"]
        FND["Foundation-{stage}<br/>VPC · KMS · S3 · KB · DDB"]
        AUTH["Auth-{stage}<br/>Cognito"]
        CMP["Compute-{stage}<br/>AgentCore · ECR · CodeBuild"]
        FE["Frontend-{stage}<br/>CloudFront · SPA"]
    end

    FND --> AUTH
    FND --> CMP
    AUTH --> CMP
    CMP --> FE
    FND --> FE
    AUTH --> FE
    WAF -->|"Web ACL ARN"| FE
```

### ASCII overview (quick reference)

```
┌──────────────┐     JWT      ┌─────────────────────────────────────────────────┐
│   Operator   │─────────────►│  Supervisor AgentCore (VPC)                      │
│   Browser    │◄── SSE ──────│  · diagnose() → Bedrock KB → S3 Vectors         │
└──────┬───────┘              │  · Claude streaming                             │
       │                      │  · invokes metadata / cloudtrail / cloudwatch /   │
       │ HTTPS                │    vpcflow sub-agents                             │
       ▼                      └───────────┬─────────────────────────────────────┘
┌──────────────┐                          │
│  CloudFront  │                          ▼
│  + WAF       │              ┌───────────────────────┐
└──────┬───────┘              │ S3 · DynamoDB · Secrets │
       │                      └───────────────────────┘
       ▼
┌──────────────┐
│   Cognito    │
└──────────────┘

Config path: app_context.yaml ──► S3 config bucket ──► KB ingest Lambda ──► S3 Vectors
```

---

## Table of contents

1. [Solution overview](#1-solution-overview)
2. [Architecture](#2-architecture)
3. [Prerequisites](#3-prerequisites)
4. [Deploy the solution](#4-deploy-the-solution)
5. [Configure for your application](#5-configure-for-your-application)
6. [Post-deploy verification](#6-post-deploy-verification)
7. [Day-2 operations](#7-day-2-operations)
8. [Troubleshooting](#8-troubleshooting)

---

## 1. Solution overview

The RCA Diagnostic Bot is an AI-assisted incident investigation console deployed with **AWS CDK**. Operators:

1. Sign in with **Amazon Cognito** (email + mandatory TOTP MFA).
2. Describe a production issue in natural language through a **React web app** on **CloudFront**.
3. Receive streamed analysis from a **supervisor agent** (Claude on Amazon Bedrock) that coordinates specialist sub-agents.

The supervisor orchestrates investigation — it does not call AWS APIs directly. It uses:

| Capability | Purpose |
|------------|---------|
| `diagnose(query)` | Ranks suspect services from your catalogue using **Bedrock Knowledge Base** (backed by **S3 Vectors**) and walks dependency relationships |
| `analyze_service_metadata` | Live AWS resource configuration and recent changes |
| `analyze_cloudtrail` | Change audit and cross-service tracing |
| `analyze_cloudwatch` | Log Insights, metrics, and alarms |
| `analyze_vpc_flow_logs` | Network-layer connectivity and REJECT analysis |

Container images are built **in your AWS account** via CodeBuild during deployment. You do not need Docker on your workstation for a production deploy.

---

## 2. Architecture

```
Browser (CloudFront SPA)
    │ Cognito sign-in → access token JWT
    ▼
Supervisor AgentCore runtime (VPC)
    │ Bedrock Claude + Knowledge Base retrieve (S3 Vectors)
    │ InvokeAgentRuntime → sub-agent runtimes
    ▼
S3 (app_context.yaml) · DynamoDB (chat history) · Secrets Manager
```

### CDK stacks

| Stack | Region | Purpose |
|-------|--------|---------|
| `Waf-{stage}` | us-east-1 | CloudFront WAF Web ACL |
| `Foundation-{stage}` | Your primary region | VPC, KMS, S3, DynamoDB, Bedrock Knowledge Base (S3 Vectors), guardrails |
| `Auth-{stage}` | Primary | Cognito User Pool, admin user |
| `Compute-{stage}` | Primary | AgentCore runtimes (supervisor + 4 sub-agents), ECR/CodeBuild, KB ingest Lambda |
| `Frontend-{stage}` | Primary | SPA hosting, CloudFront, runtime `config.json` |

**First deploy:** approximately 20–30 minutes (VPC, five CodeBuild image builds, CloudFront).

### Service catalogue and vector search

Your application topology is defined in **`backend/app_context.yaml`**. After deploy you upload this file to an S3 config bucket. That upload triggers:

1. **KB ingest Lambda** — starts a Bedrock ingestion job.
2. **S3 Vectors index update** — embeddings of your service catalogue are stored in S3 Vectors.
3. **`diagnose()` at runtime** — the supervisor queries the Knowledge Base to find the most relevant components for an incident description.

---

## 3. Prerequisites

| Requirement | Notes |
|-------------|-------|
| Python 3.12+ | CDK app |
| Node.js 18+ | SPA build (runs inside CDK during deploy) |
| AWS CLI v2 | Target account credentials |
| AWS CDK CLI | `npm install -g aws-cdk@2` or `npx aws-cdk` |
| IAM | CloudFormation, VPC, Cognito, Bedrock, AgentCore, S3, DynamoDB, Lambda, ECR, CloudFront, WAF |
| Bedrock access | Enable your chosen Claude inference profile and Titan embedding model in the deploy region |

Bootstrap **both** your primary region and **us-east-1** (required for CloudFront WAF):

```bash
export CDK_DEFAULT_ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
export CDK_DEFAULT_REGION=<your-primary-region>

npx aws-cdk bootstrap "aws://${CDK_DEFAULT_ACCOUNT}/${CDK_DEFAULT_REGION}" --qualifier rcabotv1
npx aws-cdk bootstrap "aws://${CDK_DEFAULT_ACCOUNT}/us-east-1" --qualifier rcabotv1
```

Change `rcabotv1` in `cdk.json` and `scripts/build_and_deploy.sh` if your organization uses a different bootstrap qualifier.

---

## 4. Deploy the solution

### 4.1 Set deployment parameters

| Parameter | Environment variable | CDK context (`-c`) | Default |
|-----------|---------------------|-------------------|---------|
| AWS account | `CDK_DEFAULT_ACCOUNT` | `account=` | **Required** |
| Primary region | `CDK_DEFAULT_REGION` | `region=` | `ap-south-1` |
| Environment name | `CDK_STAGE` | `stage=` | `dev` |
| Resource name prefix | `CDK_APP_SHORT_NAME` | `appShortName=` | `rcabot` |
| Admin email domain | `CDK_BRAND_DOMAIN` | `brandDomain=` | `example.com` → creates `admin@{domain}` |
| Display name | `CDK_APP_NAME` | `appName=` | `RCA Diagnostic Bot` |

All AWS resource names are derived from the short name, stage, and region code:

```
aws-{region_code}-{service}-{app_short_name}-{stage}-{descriptor}
```

Example with defaults in `ap-south-1` / `dev`: `aws-mu-ddb-rcabot-dev-chat-history`

### 4.2 Install and deploy

```bash
cd RCA_BOT_CDK_V8
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
chmod +x scripts/*.sh

export CDK_DEFAULT_ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
export CDK_DEFAULT_REGION=<your-primary-region>
export CDK_APP_SHORT_NAME=<your-short-name>
export CDK_BRAND_DOMAIN=<your-domain.com>
export CDK_STAGE=dev

./scripts/deploy.sh \
  -c geoRestrictionAllowlist=US,GB \
  -c opsEmail=ops@yourcompany.com
```

For a clean install (destroy existing stacks, bootstrap, redeploy): `./scripts/build_and_deploy.sh`

Optional pre-deploy compliance check: `./scripts/verify_cdk_nag.sh`

### 4.3 Optional deployment settings

| CDK context | Purpose |
|-------------|---------|
| `-c geoRestrictionAllowlist=US,GB,DE` | Restrict CloudFront to ISO country codes (default: `IN`) |
| `-c opsEmail=team@example.com` | Email alerts for Lambda errors, DLQ, and cost budget |
| `-c monthlyBudgetUsd=500` | Monthly AWS Budget with alerts |
| `-c rcaAllowedOrigins=https://your-cloudfront-url` | CORS on supervisor API (auto-pinned after Frontend deploy) |
| `-c customDomainName=` + `-c acmCertificateArn=` | Custom domain for the SPA |
| `-c coiSrcr=` / `-c coiCreatedBy=` / `-c coiCreatedOn=` | Optional governance tags on all stacks |

---

## 5. Configure for your application

This is the section that makes RCA work for **your** environment. Most teams can deploy with configuration changes only — no code changes required.

### 5.1 Required before first investigation

#### A. Service catalogue — `backend/app_context.yaml`

Replace the template placeholders with **your** AWS resources. This file is the primary input for `diagnose()` and all sub-agents.

**Application-level fields** (top of file):

| Field | Purpose |
|-------|---------|
| `application.name` | Display name in diagnose output |
| `application.region` | AWS region of your workload |
| `application.cloudtrail_trail_name` | CloudTrail trail for change analysis |
| `application.cloudtrail_log_group` | Enables CloudTrail Logs Insights in the cloudtrail sub-agent |
| `application.vpc_id` | VPC for flow log analysis |
| `application.vpc_flow_log_group` | CloudWatch log group for VPC flow logs |

**Per-service fields** (under `services:`):

| Field | Required | Purpose |
|-------|----------|---------|
| `type` | Yes | e.g. `compute`, `api`, `database`, `storage`, `auth`, `cdn` |
| `resource_name` | Yes | AWS resource name or ID |
| `description` | Yes | What the component does — used in semantic search |
| `dependencies` | Yes | Other service keys this component depends on |
| `failure_modes` | Yes | Known symptoms — improves matching and RCA output |
| `log_group` | Recommended | CloudWatch log group for the cloudwatch sub-agent |
| `cloud_control_identifier` | Optional | Helps metadata sub-agent resolve the resource |

Example structure:

```yaml
application:
  name: "my-platform"
  description: "Production customer API"
  region: "us-east-1"
  cloudtrail_trail_name: "org-management-trail"
  vpc_id: "vpc-0123456789abcdef0"
  vpc_flow_log_group: "/aws/vpc/flowlogs/my-vpc"

services:
  api-handler:
    type: compute
    resource_name: "my-api-handler"
    description: "Primary REST API Lambda"
    dependencies: [sessions-table]
    log_group: "/aws/lambda/my-api-handler"
    failure_modes:
      - "Timeout — downstream dependency slow"
      - "AccessDenied — IAM or KMS on secrets"
```

**Upload after deploy:**

```bash
STAGE=dev
BUCKET=$(aws cloudformation describe-stacks --stack-name Compute-${STAGE} \
  --query "Stacks[0].Outputs[?OutputKey=='ConfigBucketName'].OutputValue" --output text)

aws s3 cp backend/app_context.yaml "s3://${BUCKET}/config/app_context.yaml"
```

Wait for KB ingestion to complete (CloudWatch log group matching `*-lmb-kb-ingest`). Re-upload whenever your infrastructure changes.

#### B. Deployment identity — `constants.py` or CDK context

| Setting | What to change | Why |
|---------|----------------|-----|
| `CDK_DEFAULT_REGION` / `-c region=` | Your primary AWS region | Bedrock, AgentCore, and all resources deploy here |
| `CDK_APP_SHORT_NAME` / `-c appShortName=` | Unique short token (e.g. `myrca`) | Prefix for every resource name in your account |
| `CDK_BRAND_DOMAIN` / `-c brandDomain=` | Your email domain | Admin login is `admin@{domain}` |
| `CDK_STAGE` / `-c stage=` | `dev`, `staging`, or `prod` | Environment separation |

#### C. Bedrock models — `constants.py`

| Constant | What to change | Why |
|----------|----------------|-----|
| `BEDROCK_INFERENCE_PROFILE_ID` | Inference profile available in your region | LLM for supervisor and sub-agents |
| `BEDROCK_FOUNDATION_MODEL_ID` | Matching foundation model ID | IAM permissions and guardrails |
| `BEDROCK_EMBED_MODEL_ID` | Embedding model (default: Titan v2) | S3 Vectors index for service catalogue |
| `BEDROCK_EMBED_DIM` | Must match embedding model (default: `512`) | S3 Vectors index dimension |

Enable these models in the Amazon Bedrock console before deploy.

#### D. Edge and access controls

| Setting | File / context | What to change | Why |
|---------|----------------|----------------|-----|
| Geo restriction | `-c geoRestrictionAllowlist=` | Your allowed country codes | Controls who can reach the SPA |
| Ops alerts | `-c opsEmail=` | Your operations mailbox | DLQ and error notifications |
| CloudFront domain | `-c customDomainName=` + certificate ARN | Your branded URL | Optional custom hostname |

### 5.2 Recommended customizations

#### Agent prompts

Tune investigation behaviour for your organization:

| File | What to adjust |
|------|----------------|
| `backend/supervisor/prompt.txt` | Response format, timezone wording, which sub-agents to call for common incident types |
| `backend/subagents/metadata/prompt.txt` | What configuration changes matter in your stack |
| `backend/subagents/cloudtrail/prompt.txt` | Relevant change events and audit patterns |
| `backend/subagents/cloudwatch/prompt.txt` | Log patterns and metric interpretation |
| `backend/subagents/vpcflow/prompt.txt` | Network troubleshooting focus |

After prompt changes, redeploy the Compute stack: `cdk deploy Compute-{stage}`

#### Frontend branding

| File | What to adjust |
|------|----------------|
| `frontend/index.html` | Page title |
| `frontend/src/pages/Chat/ChatPage.tsx` | UI labels and styling |

After UI changes: `cdk deploy Frontend-{stage}`

#### Cognito policy

| File | What to adjust |
|------|----------------|
| `infra/constructs/auth/cognito.py` | Password length, MFA settings, token lifetimes |

After auth changes: `cdk deploy Auth-{stage}`

#### VPC layout

| File | What to adjust |
|------|----------------|
| `constants.py` → `_vpc_layout()` | CIDR blocks if `10.0.0.0/16` overlaps existing networks |

After network changes: `cdk deploy Foundation-{stage}` (high impact — plan a maintenance window)

### 5.3 Mapping your architecture to sub-agents

| If your incident involves… | Ensure `app_context.yaml` includes… | Sub-agent used |
|----------------------------|-------------------------------------|----------------|
| Recent deploys or config changes | Resource names, CloudTrail trail | cloudtrail, metadata |
| Errors in application logs | `log_group` per service | cloudwatch |
| IAM or resource misconfiguration | `cloud_control_identifier`, resource names | metadata |
| Timeouts, connection refused, SG issues | `vpc_id`, `vpc_flow_log_group`, dependencies | vpcflow, cloudtrail |
| Unknown symptom | Good descriptions and failure_modes on all services | diagnose → routed by supervisor |

The supervisor selects sub-agents dynamically based on the incident description — you do not configure a fixed investigation sequence.

---

## 6. Post-deploy verification

### Retrieve stack outputs

```bash
STAGE=dev
aws cloudformation describe-stacks --stack-name Frontend-${STAGE} \
  --query "Stacks[0].Outputs" --output table
```

Note the CloudFront URL.

### Retrieve admin password

```bash
REGION=<your-primary-region>
SECRET=$(aws secretsmanager list-secrets --region "$REGION" \
  --query "SecretList[?contains(Name,'cognito-admin')].Name" --output text)

aws secretsmanager get-secret-value --region "$REGION" --secret-id "$SECRET" \
  --query SecretString --output text
```

Sign in at `https://{cloudfront-url}/login` as `admin@{brandDomain}`. Set up TOTP on first login.

### Confirm service catalogue is indexed

1. Upload `app_context.yaml` to the config bucket (see §5.1).
2. Check KB ingest Lambda logs for a successful ingestion job.
3. Start a chat describing a known service — `diagnose()` should return matching components.

---

## 7. Day-2 operations

| Task | Action |
|------|--------|
| Update service map | Edit and re-upload `app_context.yaml` |
| UI change only | `cdk deploy Frontend-{stage}` |
| Agent or prompt change | `cdk deploy Compute-{stage}` |
| Add Cognito users | Create users in the User Pool (self-sign-up is disabled) |
| Roll back config | Use S3 object versioning on the config bucket |
| Destroy environment | `cdk destroy --all` (empty retained buckets in prod first) |

**Useful log groups:**

- AgentCore supervisor: `/aws/bedrock-agentcore/runtimes/aws_*_agc_*_supervisor`
- KB ingest: `*-lmb-kb-ingest`
- CodeBuild: `/aws/codebuild/aws-*-cb-*`

---

## 8. Troubleshooting

| Symptom | Likely cause | Resolution |
|---------|--------------|------------|
| Login fails | Stale `/config.json` | Redeploy Frontend stack |
| Chat fails after login | CORS not pinned | Redeploy Frontend; check RuntimeOrigins Lambda logs |
| No suspect services | `app_context.yaml` not uploaded or KB ingest failed | Upload file; check kb-ingest Lambda logs |
| Metadata sub-agent weak results | Missing `cloud_control_identifier` | Add identifiers in `app_context.yaml` |
| VPC flow "not configured" | Missing flow log group | Set `vpc_flow_log_group` in `app_context.yaml` |
| Sub-agent timeout | Large log volume | Widen the time window in your query; default timeout is 300 s per sub-agent call |
| Bedrock AccessDenied | Model not enabled | Enable inference profile and embedding model in Bedrock console |
| CodeBuild failure | Backend dependency or Docker error | Check CodeBuild logs in CloudWatch |

For agent behaviour details, see `backend/supervisor/prompt.txt` and `backend/subagents/*/prompt.txt`.

---

*RCA_BOT_CDK_V8 — For a concise operational reference, see `README.md` in the same directory.*
