# AI Customer Support Platform

AWS CDK platform for **AI-powered customer support demos**: RAG chatbot, ticket classification, optional CRM/profile integrations, and a branded React SPA. Each customer or demo runs as a **separate AWS stack** configured from a folder under `customers/` — there is no runtime multi-tenancy in a single stack.

**Repository folder:** `pace-support-platform-cdk` (generic, industry-agnostic — not tied to a single customer).

For modifications since the original single-tenant codebase, see [CHANGELOG.md](CHANGELOG.md).

---

## Quick start — launch CDK

Follow these steps in order from the project root (`pace-support-platform-cdk/`).

### 1. Prerequisites

| Tool | Version | Verify |
|------|---------|--------|
| AWS CLI | v2+ | `aws sts get-caller-identity` |
| AWS CDK CLI | v2.1128+ | `cdk --version` |
| Python | 3.12+ | `python3 --version` |
| Node.js | 22+ (recommended) | `node --version` |
| Docker | with buildx | `docker --version` |

Enable Bedrock models in your deploy region (defaults in `constants.py`): Titan Embed v2, Claude Haiku, Claude Sonnet 4, Nova Pro.

### 2. Install dependencies

```bash
cd pace-support-platform-cdk

python3 -m venv cdk_env
source cdk_env/bin/activate          # Windows: cdk_env\Scripts\activate
pip install -r requirements.txt

cd frontend/react_app
npm ci
npm run build
cd ../..
```

### 3. Bootstrap CDK (once per AWS account)

CloudFront WAF requires bootstrap in **both** the primary region and **us-east-1**, with qualifier `cdkqualifr`:

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

cdk bootstrap aws://$ACCOUNT_ID/ap-south-1 --qualifier cdkqualifr
cdk bootstrap aws://$ACCOUNT_ID/us-east-1   --qualifier cdkqualifr
```

> If bootstrap fails with “bucket/repository already exists”, an orphaned resource from a prior attempt may remain. Empty and delete the conflicting S3 bucket or ECR repo, then retry.

### 4. Choose a config pack

| Pack | Use when |
|------|----------|
| `demo-minimal` | Fastest deploy — chat + classify only, no CRM/profile |
| `demo-full` | Full demo — mock CRM, profile, and orders enabled |

Copy a pack to create your own: `cp -r customers/demo-full customers/my-company`

### 5. Set deploy secrets

Create `customers/{pack-id}/secrets.env` from the example (never commit real values):

```bash
cp customers/demo-full/secrets.env.example customers/demo-minimal/secrets.env
# Edit and set at minimum:
# cognitoAdminPassword=YourSecurePassword1!
```

Or export before deploy: `export cognitoAdminPassword='YourSecurePassword1!'`

### 6. Validate and deploy

```bash
python scripts/validate-customer-pack.py demo-minimal
bash scripts/deploy-customer.sh demo-minimal Dev
```

The deploy script will:

1. Load `customers/demo-minimal/deploy.env`
2. Run `cdk deploy --all` for all six stacks
3. Upload the config pack to `{prefix}-config` S3 bucket

**Deploy order:** Foundation → Auth → AI → Compute → EdgeSecurity (us-east-1) → Frontend (~30–60 min first time; AgentCore Docker build is the slowest step).

### 7. Capture outputs

After deploy, note these from CloudFormation stack outputs:

| Output | Used for |
|--------|----------|
| CloudFront URL | Open the SPA in a browser |
| Cognito User Pool ID + App Client ID | Already injected into frontend `config.json` |
| WebSocket URL (`wss://...`) | Chat streaming |
| REST API URL + API key | Ticket classification API |
| Admin login | `admin@{brandDomain}` / password from `secrets.env` |

### 8. Post-deploy smoke test

1. Open the CloudFront URL and sign in with the admin user.
2. Upload a PDF to the KB input S3 prefix (see stack outputs / `{prefix}-knowledge-docs` bucket).
3. Wait for ingestion, then send a chat message.
4. Submit a ticket on the classification page.

---

## After CDK deploy — what to change for your use case

Most customization happens **after** infrastructure is up, in the config pack and S3 — not in CDK code.

### Use case matrix

| Goal | Where to change | Redeploy needed? |
|------|-----------------|------------------|
| **Rebrand UI** (title, footer, session form) | `customers/{id}/deploy.env` (`CDK_BRAND`, etc.), `session_fields.json` | No — re-upload config pack only |
| **Chat-only demo** | Start from `demo-minimal`; disable tools in `features.yaml` | Config upload only |
| **Industry ticket routing** | `taxonomy.yaml` — categories, keywords, examples | Config upload only |
| **Agent tone & domain rules** | `prompts/agent_system.md.j2`, `guardrails.yaml` | Config upload only |
| **Knowledge base content** | Upload PDFs to `{prefix}-knowledge-docs` S3 input prefix | No CDK redeploy |
| **Mock CRM / profile / orders** | Use `demo-full` or set `CDK_CRM_TYPE=mock` in `deploy.env` | Redeploy if `deploy.env` changed |
| **External CRM** | `deploy.env` → `CDK_CRM_TYPE=external`; `secrets.env` → CRM URLs/credentials; `crm/external_crm_field_map.json` | Redeploy + config upload |
| **External profile API** | `deploy.env` → `CDK_PROFILE_TYPE=rest`; `secrets.env` → `profileApiUrl` / `profileApiKey`; `profile/rest_mapping.json` | Redeploy + config upload |
| **New customer / prospect stack** | Copy config pack → unique `CDK_PREFIX` in `deploy.env` → full deploy | Full deploy |
| **Change AWS region or models** | `constants.py` or CDK `-c region=` flags | Full redeploy |
| **Change infra shape** (new Lambda, bucket) | `infra/stacks/`, `infra/constructs/` | Full redeploy |

### Sync config without full redeploy

After editing YAML/JSON/prompts under `customers/{id}/`:

```bash
python scripts/validate-customer-pack.py my-company
python scripts/upload-config-pack.py my-company \
  --bucket platform-my-prefix-config \
  --region ap-south-1
```

### Destroy when done

```bash
cdk destroy --all \
  -c account=$ACCOUNT_ID \
  -c region=ap-south-1 \
  -c customerId=demo-minimal \
  -c stage=Dev
```

Empty S3 buckets manually if destroy fails on non-empty buckets.

---

## Table of contents

0. [Quick start — launch CDK](#quick-start--launch-cdk)
0. [After CDK deploy — what to change for your use case](#after-cdk-deploy--what-to-change-for-your-use-case)
1. [Project overview](#1-project-overview)
2. [Architecture](#2-architecture)
3. [Deployment guide](#3-deployment-guide)
4. [Customization guide](#4-customization-guide)
5. [Reusing the solution](#5-reusing-the-solution)
6. [Project structure](#6-project-structure)
7. [Configuration reference](#7-configuration-reference)
8. [Troubleshooting](#8-troubleshooting)
9. [Future enhancements](#9-future-enhancements)

---

## 1. Project overview

### Business problem

Enterprise support teams handle high volumes of repetitive inquiries (login/OTP, billing, product how-tos, case routing). Manual triage is slow, inconsistent, and expensive. This platform demonstrates:

- **Self-service chat** grounded in a private knowledge base (RAG), with streaming responses.
- **Automatic ticket classification** into service categories for routing or analytics.
- **Optional case creation** via mock or external CRM when the agent cannot resolve the issue.
- **Customer context** (profile, orders) when integrated with backend APIs.

It is designed for **sales demos, PoCs, and repeatable customer pilots** — deploy a fully isolated stack per prospect, swap branding and domain content via config packs, and tear down when done.

### End-to-end workflow

```mermaid
sequenceDiagram
    participant User as End user (browser)
    participant CF as CloudFront + SPA
    participant Cognito as Cognito
    participant REST as REST API
    participant WS as WebSocket API
    participant Agent as AgentCore (Strands)
    participant KB as Bedrock Knowledge Base
    participant Aurora as Aurora pgvector
    participant CRM as External CRM / Profile API

    User->>CF: Open app, sign in
    CF->>Cognito: Authenticate
    User->>WS: Start chat (session context)
    WS->>Agent: Invoke agent with tools
    Agent->>KB: search_knowledge_base
    KB->>Aurora: Vector search
    Agent-->>User: Stream tokens (word-by-word)
    opt Case needed
        Agent->>CRM: raise_ticket / get_order_details
    end
    User->>REST: POST /v1/classify (ticket form)
    REST->>Aurora: Similarity + Bedrock classify
    REST-->>User: Category + confidence
```

**Typical demo flow**

1. Admin uploads PDFs to the KB input S3 prefix; ingestion Lambda chunks, embeds, and indexes into Aurora via Bedrock Knowledge Base.
2. User signs in with Cognito, fills session fields (e.g. mobile, VIN), and chats with the agent.
3. Agent uses tools (search KB, classify, raise ticket, order lookup) according to `features.yaml`.
4. User submits a ticket description on the classification page; REST API returns the best-matching category from `taxonomy.yaml`.

---

## 2. Architecture

### Deployment architecture

```mermaid
flowchart TB
    subgraph Internet
        User[Browser]
    end

    subgraph us_east_1["us-east-1 (Edge only)"]
        WAF[CloudFront WAF Web ACL]
    end

    subgraph ap_south_1["Primary region (e.g. ap-south-1)"]
        subgraph FrontendStack
            CF[CloudFront]
            S3Web[S3 static site]
            SMFront[Secrets Manager frontend config]
        end

        subgraph ComputeStack
            REST[REST API Gateway]
            WSAPI[WebSocket API Gateway]
            LClass[ticket-classification Lambda]
            LWS[websocket-handler Lambda]
            LAuth[ws-authorizer Lambda]
            LIngest[data-ingestion Lambdas]
            Agent[Bedrock AgentCore Runtime]
            SMRuntime[Secrets Manager runtime config]
        end

        subgraph AIStack
            KB[Bedrock Knowledge Base]
        end

        subgraph AuthStack
            Cognito[Cognito User Pool]
        end

        subgraph FoundationStack
            VPC[VPC]
            RDS[(Aurora PostgreSQL 17 + pgvector)]
            DDB[(DynamoDB chat/session)]
            S3Data[S3 KB + config + tickets]
        end
    end

    User --> CF
    CF --> WAF
    CF --> S3Web
    CF --> SMFront
    User --> REST
    User --> WSAPI
    REST --> LClass
    WSAPI --> LAuth
    WSAPI --> LWS
    LWS --> Agent
    Agent --> KB
    KB --> RDS
    LClass --> RDS
    LClass --> S3Data
    Agent --> SMRuntime
    Agent --> S3Data
    LIngest --> KB
    Cognito --> User
```

### Stack deploy order

| Order | Stack | Region | Purpose |
|-------|--------|--------|---------|
| 1 | `Foundation-{stage}` | Primary | VPC, Aurora, DynamoDB, S3 buckets |
| 2 | `Auth-{stage}` | Primary | Cognito user pool + admin user |
| 3 | `AI-{stage}` | Primary | Bedrock Knowledge Base + data source |
| 4 | `Compute-{stage}` | Primary | Lambdas, APIs, Secrets Manager, AgentCore |
| 5 | `EdgeSecurity-{stage}` | **us-east-1** | WAF for CloudFront (required by AWS) |
| 6 | `Frontend-{stage}` | Primary | React build, S3, CloudFront distribution |

Configuration flows: **`customers/{id}/deploy.env`** → CDK context → **`constants.py`** → stack constructs → runtime env vars and Secrets Manager.

### AWS services and roles

| Service | Role in this solution |
|---------|------------------------|
| **Amazon VPC** | Private subnets for RDS and Lambdas; public subnets for NAT/ingress patterns defined in CDK |
| **Amazon Aurora PostgreSQL 17** | pgvector store for KB embeddings and ticket classification vectors |
| **Amazon DynamoDB** | Chat history and WebSocket session state |
| **Amazon S3** | KB documents, ticket classification uploads, **per-customer config pack** (`{prefix}-config`) |
| **Amazon Cognito** | User authentication for SPA and WebSocket authorizer |
| **Amazon API Gateway** | REST (classify, file delete) and WebSocket (chat streaming) |
| **AWS Lambda** | Classification, ingestion, preprocessing, WebSocket lifecycle, authorizer |
| **Amazon Bedrock** | Embeddings (Titan), converse/classify models (Claude Haiku/Sonnet, Nova Pro), Knowledge Base |
| **Bedrock AgentCore** | Hosts Strands agent container with tool calling |
| **AWS Secrets Manager** | Frontend runtime config, AgentCore runtime config (API keys, CRM credentials) |
| **Amazon CloudFront** | CDN for React SPA; optional geo restriction |
| **AWS WAF** | Web ACL attached to CloudFront (deployed in us-east-1) |
| **Amazon ECR** | AgentCore container image (built during deploy) |
| **AWS IAM** | Least-privilege roles per Lambda and AgentCore; S3/KB/Bedrock scoped by prefix |

### Agent tools (Strands)

| Tool | When enabled | Data source |
|------|----------------|-------------|
| `search_knowledge_base` | `features.yaml` → `tools.search_knowledge_base` | Bedrock KB → Aurora |
| `classify_ticket` | `tools.classify_ticket` | `taxonomy.yaml` + Bedrock |
| `raise_ticket` | `tools.raise_ticket` + `crmType` mock or external | Mock case ID or external CRM API + field map |
| `get_order_details` | `tools.get_order_details` | Mock orders JSON or future real API |

Adapters are selected in `backend/agentcore/integrations/factory.py` from `CRM_TYPE`, `PROFILE_TYPE`, and feature flags.

### Mock vs external integrations

| Integration | Mock (default) | External (production) |
|-------------|----------------|------------------------|
| **CRM** (`CRM_TYPE=mock`) | `integrations/crm/mock.py` — returns a demo case number | Set `CRM_TYPE=external` + `crmTokenUrl`, `crmCaseUrl`, `crmClientId`, `crmClientSecret` |
| **Profile** (`PROFILE_TYPE=mock`) | `seed_data/profiles.json` in config pack | Set `PROFILE_TYPE=rest` + `profileApiUrl` / `profileApiKey`, or `structured` with `profile/structured_mapping.json` |
| **Orders** (`ORDER_PROVIDER=mock`) | `seed_data/orders.json` in config pack | Implement a new provider in `integrations/orders/` and register in `factory.py` |

No code changes are required for demo deploys — mock adapters are enabled by default in `customers/demo-full/`.

---

## 3. Deployment guide

### Prerequisites

| Requirement | Details |
|-------------|---------|
| **AWS account** | Bedrock model access enabled in target region |
| **AWS CLI** | v2+, configured credentials (`aws sts get-caller-identity`) |
| **AWS CDK CLI** | v2.1128+ (`npm install -g aws-cdk@latest`) |
| **Python** | 3.12+ |
| **Node.js** | 22+ (frontend build) |
| **Docker** | With buildx; ARM64 image build for AgentCore (QEMU on x86 hosts) |
| **Git Bash or WSL** | For `scripts/deploy-customer.sh` on Windows |

**x86 hosts — enable ARM64 Docker builds (required for AgentCore):**

```bash
docker run --privileged --rm tonistiigi/binfmt --install all
```

> **Tip:** See [Quick start](#quick-start--launch-cdk) for the full end-to-end launch sequence.

**Bedrock models** (defaults in `constants.py`; enable in console):

- `amazon.titan-embed-text-v2:0`
- `anthropic.claude-3-haiku-20240307-v1:0`
- `apac.anthropic.claude-sonnet-4-20250514-v1:0` (or regional equivalent)
- `amazon.nova-pro-v1:0`

### Bootstrap (once per account)

CloudFront WAF requires bootstrap in **both** the primary region and **us-east-1**, with qualifier `cdkqualifr`:

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

cdk bootstrap aws://$ACCOUNT_ID/ap-south-1 --qualifier cdkqualifr
cdk bootstrap aws://$ACCOUNT_ID/us-east-1 --qualifier cdkqualifr
```

### Step-by-step deploy

**1. Clone and install Python dependencies**

```bash
python3 -m venv cdk_env
source cdk_env/bin/activate          # Windows: cdk_env\Scripts\activate
pip install -r requirements.txt
```

**2. Build frontend** (required before first `cdk deploy`)

```bash
cd frontend/react_app
npm ci
npm run build
cd ../..
```

**3. Create or choose a customer config pack**

Use bundled `demo-full` (mock integrations) or `demo-minimal` (minimal), or copy one to `customers/{your-id}/`.

**4. Validate the config pack**

```bash
python scripts/validate-customer-pack.py demo-full
```

**5. Deploy**

```bash
bash scripts/deploy-customer.sh demo-full Dev
```

The script:

- Sources `customers/demo-full/deploy.env`
- Runs `cdk deploy --all` with merged context
- Uploads `customers/demo-full/` to `{prefix}-config` S3 bucket

**6. Capture outputs**

From CDK output / CloudFormation:

- CloudFront URL (SPA)
- WebSocket URL (`wss://...`)
- REST API URL + API key
- Cognito User Pool ID and App Client ID

**7. Post-deploy smoke tests**

See [CHANGELOG.md — Post-deploy verification](CHANGELOG.md#post-deploy-verification).

### Manual deploy (alternative)

```bash
export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

cdk deploy --all --require-approval never \
  -c account=$ACCOUNT_ID \
  -c region=ap-south-1 \
  -c customerId=demo-minimal \
  -c brand=DemoBrand \
  -c prefix=platform-demo-min \
  -c brandDomain=example.com \
  -c appName=platform-support-min \
  -c stage=Dev \
  -c crmType=none \
  -c profileType=rest \
  -c cognitoAdminPassword='YourSecurePassword1!' \
  -c profileApiUrl='https://api.example.com/profile' \
  -c profileApiKey='your-api-key'

python scripts/upload-config-pack.py demo-minimal \
  --bucket platform-demo-min-config \
  --region ap-south-1
```

### Required AWS permissions (deployer IAM)

The deploying principal needs broad permissions to create/update:

- **CloudFormation** — stack create/update/delete
- **IAM** — roles and policies for Lambdas, AgentCore, KB
- **EC2/VPC** — VPC, subnets, security groups, endpoints
- **RDS** — Aurora cluster
- **S3** — buckets and objects
- **DynamoDB** — tables
- **Lambda** — functions, layers, event sources
- **API Gateway** — REST and WebSocket APIs
- **Cognito** — user pools
- **Bedrock** — knowledge bases, models (inference)
- **Secrets Manager** — secrets
- **CloudFront** — distributions
- **WAFv2** — web ACLs (us-east-1)
- **ECR** — repositories and image push
- **SSM** — CDK bootstrap parameters

For production, scope policies to naming prefixes (`{prefix}-*`) where possible. CDK generates many resources; `PowerUserAccess` plus IAM role creation is a common minimum for PoC accounts.

### Environment setup summary

| Variable / context | Set by |
|--------------------|--------|
| `CDK_DEFAULT_ACCOUNT`, `CDK_DEFAULT_REGION` | Optional; or `-c account=` / `-c region=` |
| `customers/{id}/deploy.env` | `CDK_*` flags for non-secret tenant config |
| `-c cognitoAdminPassword=...` | Deploy-time secret (not committed) |
| CRM / profile API secrets | `-c crm*` / `-c profileApi*` at deploy (empty for mock-only) |

Example secrets template: `customers/demo-full/secrets.env.example` (do not commit real values).

### Destroy a customer stack

Use the **same** `-c stage=` and `-c customerId=` as deploy:

```bash
cdk destroy --all \
  -c account=$ACCOUNT_ID \
  -c region=ap-south-1 \
  -c customerId=demo-full \
  -c stage=Dev
```

Empty S3 buckets manually if CloudFormation reports `DELETE_FAILED` on buckets with objects.

---

## 4. Customization guide

Every place you must or should change before deploying a new customer:

### 4.1 Customer config pack (`customers/{id}/`) — **primary customization**

| File | Purpose | When to change |
|------|---------|----------------|
| `deploy.env` | Non-secret CDK flags: prefix, brand, CRM/profile types, geo | **Every new customer** |
| `taxonomy.yaml` | Ticket categories, keywords, descriptions | Industry-specific routing |
| `features.yaml` | Enable/disable agent tools and integrations | Strip CRM for chat-only demos |
| `guardrails.yaml` | Blocked regex patterns, redirect message | Compliance / “don’t mention internal tools” |
| `session_fields.json` | Chat session form (keys, labels, required) | Healthcare: MRN; Banking: account ID |
| `prompts/agent_system.md.j2` | Strands system prompt (Jinja: `{{ brand_name }}`) | Tone, domain instructions |
| `prompts/classification_system.md.j2` | Classification LLM prompt | Category-specific rules |
| `prompts/kb_preprocessing.yaml` | PDF chunking / metadata prompts | Document types |
| `crm/external_crm_field_map.json` | External CRM custom field IDs | Required only when `crmType=external` |
| `profile/structured_mapping.json` or `profile/rest_mapping.json` | Profile API field mapping | structured profile vs generic REST |
| `seed_data/*.json` | Demo tickets/orders for ingestion | Demo narratives |

After edits: `python scripts/validate-customer-pack.py {id}` then redeploy or re-run `upload-config-pack.py`.

### 4.2 `constants.py` — platform defaults and model IDs

**Edit when:** changing default region behavior, Bedrock model IDs, or derived resource naming patterns.

| Section | Parameters | Notes |
|---------|------------|-------|
| Deployment inputs (top) | `STACK_PHYSICAL_PREFIX`, `APP_NAME`, `BRAND_NAME`, `BEDROCK_*_MODEL_ID`, etc. | Overridden at deploy via CDK context; avoid hardcoding customer names |
| Derived block | Auto-generated names | Do not edit directly; call `recompute()` via context loader |

### 4.3 `cdk.json`

**Edit when:** adding a preset customer profile for quick deploy.

```json
"context": {
  "customers": {
    "example-org": {
      "prefix": "example-org",
      "brand": "ExampleOrg",
      "customerId": "example-org",
      "crmType": "none",
      "profileType": "rest"
    }
  }
}
```

### 4.4 `app.py`

Rarely edited. Defines stack graph and tags (`Project`, `Environment`, `Customer`). Change only if adding a new stack or cross-stack dependency.

### 4.5 `infra/context_loader.py`

**Edit when:** adding a **new** CDK context key that should map to `constants.py` or `deploy.env`.

Existing keys: `customerId`, `prefix`, `brand`, `brandDomain`, `appName`, `stage`, `crmType`, `profileType`, `geoAllowlist`, `corsAllowOrigin`, secrets for Cognito/CRM/API.

### 4.6 `infra/constructs/` and `infra/stacks/`

**Edit when:** changing infrastructure shape (new Lambda, bucket, or API route).

| Construct / stack | Customization |
|-------------------|---------------|
| `foundation_stack.py` | VPC sizing, RDS instance class |
| `ai_stack.py` | KB chunking, embedding model |
| `compute_stack.py` | Lambda memory/timeout, API routes |
| `lambda_fleet.py` | Lambda env vars, layer ARNs |
| `frontend_stack.py` | CloudFront behaviors, geo allowlist wiring |
| `edge_security_stack.py` | WAF rules |

### 4.7 `backend/lambdas/`

| Area | File(s) | Customize for |
|------|---------|---------------|
| Classification | `zip_files/ticket-classification/` | Logic is generic; taxonomy from S3 |
| WebSocket | `zip_files/websocket-handler/` | Message format (avoid unless protocol change) |
| IAM | `policy.json` | New AWS services → new statements |
| Manager | `lambda_manager.py` | Packaging paths, function list |

### 4.8 `backend/agentcore/`

| Area | Customize for |
|------|---------------|
| `support_agent.py` | Tool registration (usually driven by features) |
| `integrations/` | New CRM or profile provider → new adapter + factory branch |
| `query_policy.py` | Global guardrail behavior (prefer `guardrails.yaml`) |
| `Dockerfile` | Python deps, AgentCore runtime version |

### 4.9 `frontend/react_app/`

| Area | Customize for |
|------|---------------|
| `src/config.js` | Reads runtime `config.json` from CloudFront — **no rebuild** for brand/session fields |
| Components | Layout/theming; avoid hardcoding customer strings |
| `vite.config.js` | Build-time env if needed |

Branding at runtime comes from Secrets Manager → `config.json` (`brandName`, `appTitle`, `footerText`, `sessionFields`, Cognito IDs).

### 4.10 Deploy-time secrets (CDK `-c` flags)

| Flag | Purpose |
|------|---------|
| `cognitoAdminPassword` | Initial admin user password |
| `profileApiUrl` / `profileApiKey` | REST profile provider |
| `crmTokenUrl`, `crmCaseUrl`, `crmClientId`, `crmClientSecret` | External CRM OAuth + case API |

Stored in Secrets Manager JSON consumed by AgentCore and Lambdas.

---

## 5. Reusing the solution

### Per-customer demo model

1. **Copy** `customers/demo-full/` → `customers/{prospect-id}/`.
2. **Edit** `deploy.env` (unique `CDK_PREFIX` per AWS account), branding, taxonomy, prompts.
3. **Validate** → **deploy** → share CloudFront URL.
4. **Destroy** stack when demo ends (optional: keep config pack in git).

Each stack is isolated: separate Cognito pool, KB, Aurora data, and S3 prefixes. Two customers in the same account must use **different** `CDK_PREFIX` values.

### Industry customization matrix

| Industry | Typical taxonomy focus | Session fields | CRM | Profile | KB content |
|----------|------------------------|----------------|-----|---------|--------------|
| **Automotive** | Warranty, service, connectivity | account ID, mobile | external / mock | structured / mock | Owner manuals, FAQ |
| **Healthcare** | Appointments, billing, records | MRN, DOB | external / none | rest / mock | HIPAA-safe FAQ (no PHI in KB) |
| **Banking** | Cards, loans, fraud | Account ID, phone | external / none | rest | Product T&C, how-to |
| **Retail** | Orders, returns, shipping | Order ID, email | mock / none | rest / mock | Policies, product guides |
| **Manufacturing** | Parts, warranty, safety | Serial number | none | REST | Manuals, SDS sheets |
| **Insurance** | Claims, policy, renewals | Policy number | CRM | Policy API | Coverage FAQ |

### What stays common vs. what changes

| Common (reuse as-is) | Replace or modify per customer |
|----------------------|--------------------------------|
| CDK stacks and constructs | `customers/{id}/` entire pack |
| Lambda and AgentCore **code** | `taxonomy.yaml`, prompts, guardrails |
| Integration **factory pattern** | `features.yaml`, CRM field maps |
| Frontend **shell** (chat, auth, classify UI) | Brand strings via config, session fields JSON |
| Bedrock + pgvector pipeline | KB documents in S3 |
| Deploy scripts | `deploy.env`, secrets at deploy time |

**Chat-only demo (fastest):** copy `customers/demo-minimal/`, set brand, upload generic FAQ PDFs, `crmType=none`, disable `raise_ticket` in `features.yaml`.

**Full integration demo:** start from `customers/demo-full/` (mock CRM/profile/orders enabled out of the box). Switch to external APIs by updating `deploy.env`, secrets, and field maps.

---

## 6. Project structure

```
.
├── app.py                      # CDK entry: stack wiring, tags, context
├── constants.py                # Single source of truth for names, models, derived config
├── config/                     # Re-exports constants (`import config`) for infra imports
├── cdk.json                    # CDK app config + preset customer context blocks
├── requirements.txt            # Python deps for CDK app
├── README.md                   # This document
├── CHANGELOG.md                # Modifications from initial CDK codebase
│
├── customers/                  # Per-customer config packs (not multi-tenant runtime)
│   ├── demo-full/              # Mock CRM, profile, orders + generic taxonomy
│   └── demo-minimal/           # Chat + classify only (no integrations)
│
├── infra/
│   ├── context_loader.py       # Merges cdk.json + deploy.env + -c flags → constants
│   ├── cdk_utils.py            # Bedrock model validation helpers
│   ├── aspects/                # CDK Nag suppressions
│   ├── constructs/             # Reusable CDK constructs (Lambda fleet, APIs, etc.)
│   └── stacks/                 # Foundation, Auth, AI, Compute, EdgeSecurity, Frontend
│
├── backend/
│   ├── agentcore/              # Strands agent container source
│   │   ├── support_agent.py    # Agent entrypoint and tools
│   │   ├── integrations/       # CRM, profile, orders adapters + factory
│   │   └── Dockerfile          # AgentCore image build
│   └── lambdas/
│       ├── lambda_manager.py   # Zip packaging orchestration
│       ├── policy.json         # Shared IAM policy snippets
│       ├── layers/shared_utils/# config_loader, taxonomy_loader, prompt_loader
│       └── zip_files/          # Per-function Lambda source trees
│
├── frontend/
│   └── react_app/              # React 19 SPA (Vite)
│       ├── src/                # Components, hooks, WebSocket client
│       └── dist/               # Production build (committed or built pre-deploy)
│
├── scripts/
│   ├── deploy-customer.sh      # One-shot deploy + config upload
│   ├── upload-config-pack.py   # Sync customers/{id}/ → S3 config bucket
│   └── validate-customer-pack.py # Schema checks before deploy
│
└── tests/
    └── test_generalization.py  # Config-pack and loader unit tests
```

---

## 7. Configuration reference

### CDK context flags

| Flag | Default (`constants.py`) | Description |
|------|--------------------------|-------------|
| `customerId` | _(required)_ | Folder name under `customers/`; drives S3 config path |
| `prefix` | `platform-corp` | Prefix for almost all AWS resource names |
| `brand` | `Support` | UI title, agent prompts, classification branding |
| `brandDomain` | `example.internal` | Cognito admin email: `admin@{brandDomain}` |
| `appName` | `platform-support` | Cost allocation / CDK tags |
| `stage` | `Dev` | Stack suffix and API Gateway stage (`Dev`, `Staging`, `Prod`) |
| `crmType` | `mock` | `mock` \| `external` \| `none` |
| `profileType` | `mock` | `mock` \| `rest` \| `structured` \| `none` |
| `geoAllowlist` | `IN` | Comma-separated ISO country codes for CloudFront, or `none` |
| `corsAllowOrigin` | `*` | REST API CORS allow origin |
| `account` | — | **Required** AWS account ID |
| `region` | `ap-south-1` | **Required** primary deploy region |

### `deploy.env` example

```bash
CDK_CUSTOMER_ID=demo-minimal
CDK_PREFIX=platform-demo-min
CDK_APP_NAME=platform-support-min
CDK_BRAND=DemoBrand
CDK_BRAND_DOMAIN=example.com
CDK_STAGE=Dev
CDK_GEO_ALLOWLIST=none
CDK_CRM_TYPE=none
CDK_PROFILE_TYPE=rest
```

### `features.yaml` example

```yaml
tools:
  search_knowledge_base: true
  classify_ticket: true
  raise_ticket: false
  get_order_details: false
integrations:
  crm: none
  profile: rest
  orders: none
```

### `session_fields.json` example

```json
[
  {
    "key": "email",
    "label": "Email",
    "required": true,
    "placeholder": "you@company.com"
  },
  {
    "key": "account_id",
    "label": "Account ID",
    "required": false,
    "placeholder": "ACC-12345"
  }
]
```

### `taxonomy.yaml` (abbreviated)

Taxonomy is a nested **`services` → `categories`** map (validated by `validate-customer-pack.py`):

```yaml
services:
  Login:
    description: Login and account access issues
    categories:
      Login/Account Related Issues:
        description: OTP, password, and sign-in problems
        examples:
          - OTP not received on mobile
          - Unable to sign in after password reset
  General:
    description: Fallback service for unmatched queries
    categories:
      General Inquiry:
        description: Catch-all when no specific category matches
        examples:
          - Other question not listed above
```

### Bedrock model overrides

In `constants.py` or via future context extension:

```python
BEDROCK_EMBED_MODEL_ID = "amazon.titan-embed-text-v2:0"
BEDROCK_CONVERSE_MODEL_ID = "anthropic.claude-3-haiku-20240307-v1:0"
BEDROCK_CLAUDE_SONNET_MODEL_ID = "apac.anthropic.claude-sonnet-4-20250514-v1:0"
BEDROCK_NOVA_PRO_MODEL_ID = "amazon.nova-pro-v1:0"
```

Ensure models are enabled in the deploy region (or use inference profiles where applicable).

### Runtime environment (Lambda / AgentCore)

Set by CDK from `constants.py` and Secrets Manager:

| Variable | Source |
|----------|--------|
| `CUSTOMER_ID` | Config pack id |
| `CONFIG_BUCKET` | `{prefix}-config` |
| `BRAND_NAME` | `-c brand=` |
| `TAXONOMY_S3_URI` | `s3://{bucket}/{customerId}/taxonomy.yaml` |
| `FEATURE_FLAGS` | From `features.yaml` (via secrets or env) |

---

## 8. Troubleshooting

| Symptom | Likely cause | Solution |
|---------|--------------|----------|
| `ERROR: AWS account and region are required` | Missing context | Pass `-c account=` and `-c region=` or set `CDK_DEFAULT_*` |
| Bootstrap SSM parameter not found | CDK not bootstrapped in region | Run `cdk bootstrap` in **both** primary region and **us-east-1** with `--qualifier cdkqualifr` |
| Docker / AgentCore build fails on x86 | ARM64 image required | Run `docker run --privileged --rm tonistiigi/binfmt --install all`, then retry deploy |
| `dist/` missing during Frontend deploy | Frontend not built | `cd frontend/react_app && npm ci && npm run build` |
| WebSocket connection rejected | Invalid or expired JWT | Confirm Cognito pool/client IDs in CloudFront `config.json`; sign in again |
| Classification returns wrong categories | Stale taxonomy | Re-run `upload-config-pack.py`; check `TAXONOMY_S3_URI` in Lambda env |
| Agent mentions internal tools | Guardrails not loaded | Verify `guardrails.yaml` in S3; check `CONFIG_BUCKET` access from AgentCore role |
| Duplicate API resource `v1` | Re-deploy after partial failure | Delete failed stack or run deploy with clean API stage |
| Destroy fails on S3 bucket | Bucket not empty | Empty `{prefix}-*` buckets in S3 console, then retry destroy |
| Wrong stacks targeted on destroy | Stage mismatch | Use same `-c stage=Dev` (or `Staging`/`Prod`) as original deploy |
| Bedrock `AccessDeniedException` | Model not enabled | Enable models in Bedrock console for deploy region |
| External CRM case creation fails | Bad field map or credentials | Validate `crm/external_crm_field_map.json` and `-c crm*` secrets |

### Full environment reset (PoC account)

1. `cdk destroy --all` with matching context for each customer stack.
2. Manually delete leftover S3 buckets, ECR images, and Secrets Manager secrets if retained.
3. Optionally remove bootstrap stacks (only if no other CDK apps use the same qualifier).

### Logs

- **Lambda:** CloudWatch log groups `/aws/lambda/{prefix}-*`
- **AgentCore:** CloudWatch logs for runtime (see Compute stack outputs)
- **API Gateway:** Enable execution logging in stage settings for REST/WebSocket debug

---

## 9. Future enhancements

| Area | Idea |
|------|------|
| **Multi-CRM** | Add Salesforce/ServiceNow adapters alongside external CRM in `integrations/` |
| **Real order provider** | Replace mock orders with OMS API adapter gated by `features.yaml` |
| **Config hot-reload** | AgentCore polling or S3 event to reload taxonomy/prompts without redeploy |
| **CI/CD** | GitHub Actions: validate config packs, `pytest`, `cdk synth`, optional deploy |
| **Observability** | X-Ray tracing, structured logging, dashboard for classify/chat metrics |
| **Auth** | SAML/OIDC federation instead of local Cognito users only |
| **KB pipeline** | EventBridge-triggered ingestion on S3 upload; support HTML/Markdown |
| **i18n** | Multi-language prompts and UI via config pack locale folders |
| **Terraform export** | CDK Terraform or separate module for customers standardizing on TF |
| **Cost controls** | Aurora Serverless scaling policies, Lambda concurrency caps, Bedrock budget alarms |
| **Testing** | Golden-file tests per customer taxonomy; WebSocket integration tests |
| **Security** | Private API Gateway, VPC endpoints only, KMS encryption for config bucket |

Extension points for contributors:

- New adapter: implement interface in `backend/agentcore/integrations/`, register in `factory.py`, add `features.yaml` flag.
- New API route: `infra/constructs/` REST API definition + Lambda in `backend/lambdas/`.
- New session field types: extend frontend `SessionModal` and WebSocket `context` schema (backward compatible).

---

## Quick reference

```bash
# From pace-support-platform-cdk/
source cdk_env/bin/activate

# Validate + deploy demo-minimal pack
export cognitoAdminPassword='YourSecurePassword1!'   # or use customers/demo-minimal/secrets.env
python scripts/validate-customer-pack.py demo-minimal
bash scripts/deploy-customer.sh demo-minimal Dev

# Run unit tests
pytest tests/test_generalization.py -q

# Sync config after YAML edits (no full redeploy)
python scripts/upload-config-pack.py demo-minimal --bucket platform-demo-min-config --region ap-south-1
```

**Bundled config packs:** `customers/demo-full` (full integrations), `customers/demo-minimal` (minimal).

**License:** See [licenses.txt](licenses.txt).
