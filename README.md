# RCA Diagnostic Bot

AWS CDK deployment for an AI-assisted incident investigation console. Operators sign in with Cognito, describe a production issue in natural language, and receive streamed analysis from a supervisor agent (Claude on Bedrock) that coordinates specialist sub-agents for metadata, CloudTrail, CloudWatch, and VPC flow logs.

> **Package layout:** unzip the delivery archive and `cd` into the inner project folder (`RCA_BOT_CDK_V8/`). All paths in this guide are relative to that folder.

The repository is self-contained: application code lives under `backend/` and `frontend/`, infrastructure under `infra/`, and container images under `docker/`. Deploy with CDK only—AgentCore images are built in your account via CodeBuild, not on the deployer's laptop.

> **Security posture.**
> - **Network:** AgentCore runtimes run inside the VPC (`agentcoreInVpc` defaults to `true`; synth fails if disabled without explicit acknowledgement); AWS API traffic uses VPC interface endpoints; HTTPS egress via NAT is limited to AgentCore ECR/S3 image refresh; tiered NACLs add defense-in-depth.
> - **Identity & auth:** Cognito sign-in with required TOTP MFA; the supervisor container validates JWT issuer, audience, and expiry in addition to the gateway's signature check.
> - **Edge:** CloudFront with a CLOUDFRONT-scoped WAF (managed rules + rate limiting), geo restriction, access logging, and strict security response headers.
> - **Data:** customer-managed KMS keys for S3, DynamoDB, Secrets Manager, ECR, CodeBuild, and CloudWatch Logs; HTTPS-only bucket policies everywhere; Object Lock on the knowledge-base config bucket.
> - **Runtime config:** secret built with CloudFormation-escaped JSON on an L1 `CfnSecret` (no plaintext `SecretValue`); CORS is default-deny until pinned to the CloudFront origin.
> - **Containers:** non-root users, explicit `COPY --chown` ownership, digest-pinned base images.
> - **Compliance:** cdk-nag AwsSolutions checks run on every synth; the KB-ingest DLQ alarms to an SNS ops topic; an optional monthly cost budget is available.

---

## Architecture

```
Browser (CloudFront SPA)
    │ Cognito sign-in → Identity Pool → temporary AWS credentials
    ▼
Supervisor AgentCore runtime  ──InvokeAgentRuntime──►  Sub-agent runtimes
    │ Bedrock Claude (APAC inference profile)              (metadata, cloudtrail,
    │ Retrieve (Knowledge Base)                             cloudwatch, vpcflow)
    ▼
S3 (app_context.yaml)  ·  Bedrock KB / S3 Vectors  ·  DynamoDB (chat history)  ·  Secrets Manager
```

**Stacks** (deploy order enforced by CDK):

| Stack | Region | Purpose |
|-------|--------|---------|
| `Waf-{stage}` | us-east-1 | CloudFront WAF Web ACL |
| `Foundation-{stage}` | primary | VPC, KMS, guardrails, S3, DynamoDB, Bedrock Knowledge Base |
| `Auth-{stage}` | primary | Cognito User Pool, Identity Pool, admin user |
| `Compute-{stage}` | primary | AgentCore runtimes, ECR/CodeBuild, runtime secret, KB ingest Lambda |
| `Frontend-{stage}` | primary | SPA bucket, CloudFront, `config.json` |

---

## Prerequisites

| Requirement | Notes |
|-------------|-------|
| Python 3.12+ | CDK app and backend |
| Node.js 18+ | Used only inside CDK bundling for the SPA |
| AWS CLI v2 | Credentials for target account |
| AWS CDK CLI | `npm install -g aws-cdk@2` or `npx aws-cdk` |
| **cdk-nag** | Installed via `pip install -r requirements.txt` (AwsSolutions checks at synth) |
| IAM | CloudFormation, VPC, Cognito, Bedrock, AgentCore, S3, DynamoDB, Lambda, ECR, CloudFront, WAF |
| Bedrock access | Enable your chosen Claude inference profile and Titan embedding model in the deploy region before deploy |
| Docker | Required on the deploy machine for SPA bundling during `cdk deploy` (AgentCore images build in CodeBuild, not locally) |

Bootstrap **both** the deployment region and **us-east-1** (WAF for CloudFront). This step is **required** before the first `cdk deploy` — deploy will fail with `SSM parameter /cdk-bootstrap/rcabotv1/version not found` if skipped:

```bash
export CDK_DEFAULT_ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
export CDK_DEFAULT_REGION=ap-south-1

npx aws-cdk bootstrap "aws://${CDK_DEFAULT_ACCOUNT}/${CDK_DEFAULT_REGION}" --qualifier rcabotv1
npx aws-cdk bootstrap "aws://${CDK_DEFAULT_ACCOUNT}/us-east-1" --qualifier rcabotv1
```

---

## Configuration

Edit `constants.py` or pass CDK context before deploy. All AWS resource names are derived from:

```
aws-{region_code}-{service_code}-{app_short_name}-{stage}-{descriptor}
```

Example: `aws-mu-agc-rcabot-dev-supervisor`

| Input | Env var | CDK context | Default |
|-------|---------|-------------|---------|
| Short app name | `CDK_APP_SHORT_NAME` | `-c appShortName=` | `rcabot` |
| Stage | `CDK_STAGE` | `-c stage=` | `dev` |
| Admin email domain | `CDK_BRAND_DOMAIN` | `-c brandDomain=` | `example.com` |
| Region code in names | `CDK_REGION_CODE` | `-c regionCode=` | auto from region |
| Deploy region | `CDK_DEFAULT_REGION` | `-c region=` | `ap-south-1` |
| Account | `CDK_DEFAULT_ACCOUNT` | `-c account=` | required |

Other settings in `constants.py`: Bedrock model IDs, embedding dimension (512), chat TTL, S3 config key (`config/app_context.yaml`).

**AgentCore networking:** `agentcoreInVpc` in `cdk.json` (default `true`) runs the runtimes in private app subnets. Synth fails closed if it is set to `false` unless you explicitly accept the exposure with `-c acknowledgePublicAgentcore=true` after confirming JWT authorization on every public runtime.

### Optional hardening / operations context

| Input | CDK context | Effect |
|-------|-------------|--------|
| Ops alert endpoint | `-c opsEmail=team@example.com` | Subscribes email to the DLQ/Lambda-error SNS alarm topic and the cost budget |
| CloudFront geo allowlist | `-c geoRestrictionAllowlist=US,GB,IN` | Restricts the distribution to the listed ISO-3166 country codes |
| Monthly cost budget | `-c monthlyBudgetUsd=500` | Creates an AWS Budget (alerts at 80% actual / 100% forecast when `opsEmail` is set) |
| Public AgentCore opt-in | `-c acknowledgePublicAgentcore=true` | Required to synth when `agentcoreInVpc=false` |
| Skip SPA bundle (synth only) | `-c skipFrontendBundle=true` / `RCA_SKIP_FRONTEND_BUNDLE=1` | Substitutes a placeholder so `cdk synth`/cdk-nag run without a Docker daemon; **never use for a real deploy** — unset the env var before `cdk deploy` |

---

## Deploy

```bash
cd RCA_BOT_CDK_V8
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
chmod +x scripts/*.sh

export CDK_DEFAULT_ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
export CDK_DEFAULT_REGION=ap-south-1

# Optional but recommended before first deploy
./scripts/verify_cdk_nag.sh

npx aws-cdk deploy --all --require-approval broadening \
  -c account="$CDK_DEFAULT_ACCOUNT" \
  -c region="$CDK_DEFAULT_REGION" \
  -c stage=dev \
  -c appShortName=rcabot \
  -c brandDomain=example.com
```

Or use the helper script:

```bash
./scripts/deploy.sh
```

Fresh install (destroy + bootstrap + deploy): `./scripts/build_and_deploy.sh`

If a previous deploy failed, delete stacks in `ROLLBACK_COMPLETE` or `CREATE_FAILED` before redeploying:

```bash
aws cloudformation delete-stack --stack-name Compute-dev   # repeat for other failed stacks
```

Deploy takes roughly 20–30 minutes on first run (VPC, CodeBuild for five container images, CloudFront).

**Non-interactive deploy** (CI, scripts, or terminals without a TTY): pass `--require-approval never` to `deploy.sh` or `cdk deploy`. The default `--require-approval broadening` prompts for confirmation when IAM or security-group changes are detected.

For full configuration guidance (service catalogue, Bedrock models, prompts, branding), see **`DEVELOPER_HANDOFF.md`**.

---

## Security and compliance (cdk-nag)

This solution runs **[cdk-nag](https://github.com/cdklabs/cdk-nag)** AwsSolutions checks on every `cdk synth` and `cdk deploy`. Findings that are accepted for this reference architecture are documented as suppressions in `infra/cdk_nag.py` and recorded in each CloudFormation template under the `cdk_nag` metadata key for your security review.

```bash
# Verify no unresolved AwsSolutions findings before deploy
export CDK_DEFAULT_ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
export CDK_DEFAULT_REGION=ap-south-1
./scripts/verify_cdk_nag.sh
```

| Control | Where to customize |
|---------|-------------------|
| Cognito MFA | `infra/constructs/auth/cognito.py` |
| CloudFront geo restriction | `-c geoRestrictionAllowlist=US,GB` (implemented in `infra/constructs/frontend/cloudfront.py`) |
| Ops alerting / cost budget | `-c opsEmail=…`, `-c monthlyBudgetUsd=…` |
| Accepted-risk suppressions | `infra/cdk_nag.py` |

### Defense-in-depth notes

- **API auth:** the supervisor runtime is fronted by an AgentCore CustomJWTAuthorizer (Cognito OIDC discovery + client allowlist) that validates token signatures. The container additionally validates issuer, audience/client, and expiry (`docker/supervisor/session_auth.py`) and binds every session to the Cognito `sub`, failing closed when runtime config is present.
- **Runtime config secret:** assembled with CloudFormation-aware JSON serialization (escaped literals + `Fn::Join` tokens) on an L1 `CfnSecret`, KMS-encrypted with a customer-managed key — no plaintext `SecretValue` construction.
- **Observability:** all Lambdas set log retention; the KB-ingest DLQ and Lambda errors publish CloudWatch alarms to an (optionally email-subscribed) SNS topic.
- **Account-level controls:** organization CloudTrail and AWS Config are expected to be enabled centrally (landing-zone prerequisite) rather than redefined per stack to avoid recorder/trail conflicts.

To disable checks temporarily (not recommended): `-c cdkNagEnabled=false` or `export CDK_NAG_ENABLED=0`.  
For verbose rule output during investigation: `-c cdkNagVerbose=true` or `export CDK_NAG_VERBOSE=1`.

---

## Post-deploy

### 1. Stack outputs

```bash
STAGE=dev
aws cloudformation describe-stacks --stack-name Frontend-${STAGE} \
  --query "Stacks[0].Outputs" --output table
aws cloudformation describe-stacks --stack-name Compute-${STAGE} \
  --query "Stacks[0].Outputs" --output table
```

Note the CloudFront URL, config bucket name, and Cognito IDs.

### 2. Admin password

The Auth stack creates `admin@<brandDomain>` and stores a generated password in Secrets Manager:

```bash
REGION=ap-south-1
SECRET=$(aws secretsmanager list-secrets --region "$REGION" \
  --query "SecretList[?contains(Name,'cognito-admin')].Name" --output text)

aws secretsmanager get-secret-value --region "$REGION" --secret-id "$SECRET" \
  --query SecretString --output text | python3 -c \
  "import sys,json; d=json.load(sys.stdin); print(d.get('password', d))"
```

Sign in at `https://<cloudfront-domain>/login`. Cognito may prompt for a new password on first login (minimum 14 characters per pool policy). **Set up TOTP MFA** when prompted — MFA is required for all users.

### 3. Service catalogue

Customize `backend/app_context.yaml` with your AWS resource IDs, log groups, dependencies, and failure modes. Upload to the config bucket:

```bash
BUCKET=$(aws cloudformation describe-stacks --stack-name Compute-${STAGE} \
  --query "Stacks[0].Outputs[?OutputKey=='ConfigBucketName'].OutputValue" --output text)

aws s3 cp backend/app_context.yaml "s3://${BUCKET}/config/app_context.yaml"
```

This triggers **Knowledge Base ingestion** — the kb-ingest Lambda starts a Bedrock ingestion job that syncs the YAML into the S3 Vectors index used by `diagnose()` and supervisor retrieval.

Watch progress:

```bash
aws logs tail "/aws/lambda/aws-mu-lmb-rcabot-${STAGE}-kb-ingest" --follow
```

Re-upload whenever your infrastructure changes.

---

## Day-2 operations

| Task | Command |
|------|---------|
| UI-only change | `cdk deploy Frontend-${STAGE}` |
| Agent/runtime change | `cdk deploy Compute-${STAGE}` (rebuilds images) |
| Roll back config | S3 object versioning on the config bucket |
| Destroy | `cdk destroy --all` (empty retained buckets first in prod) |

**Sub-agent invoke timeout:** supervisor waits up to 300 seconds per sub-agent call (`RCA_SUBAGENT_READ_TIMEOUT_SECONDS` in `backend/subagents/transport.py`).

**Stream idle timeout:** supervisor SSE idle gap defaults to 600 s; the SPA aborts after 660 s without events.

---

## Data residency

The default model is the APAC inference profile `apac.anthropic.claude-sonnet-4-20250514-v1:0`. When deployed to `ap-south-1`, Bedrock may route inference to other APAC regions (e.g. `ap-southeast-1`, `ap-northeast-1`). Review with your compliance team before regulated deployments. To pin to a single region later, switch `BEDROCK_MODEL_ID` in `constants.py` when a regional Sonnet 4 model is available in your target region.

---

## Troubleshooting

| Symptom | What to check |
|---------|----------------|
| Login fails | `/config.json` on CloudFront matches Auth stack outputs; use email `admin@<brandDomain>` |
| Chat fails after login | Identity pool linked to user pool; auth role allows supervisor `InvokeAgentRuntime` only |
| Chat hangs / no AI response | AgentCore ECR image pulls use NAT egress — web/app NACLs must allow HTTPS to `0.0.0.0/0` and ephemeral return traffic; redeploy `Foundation-{stage}` then retry chat |
| No suspect services | `app_context.yaml` uploaded; KB ingestion job succeeded |
| Metadata falls back to YAML | Metadata exec role needs `cloudformation:GetResource` (included in current CDK) |
| Sub-agent errors | CloudWatch log groups `/aws/bedrock-agentcore/runtimes/aws_*_agc_*` |
| CodeBuild failure | `/aws/codebuild/aws-mu-cb-*` logs |
| Compute stack fails on redeploy | Orphaned Secrets Manager secret from a prior failed deploy (e.g. `aws-*-sm-*-{stage}-runtime-config`) — delete the secret, then `cdk deploy Compute-{stage}` |
| `SSM parameter /cdk-bootstrap/rcabotv1/version not found` | Run `cdk bootstrap` in both primary region and `us-east-1` with `--qualifier rcabotv1` before deploy |
| Deploy stops waiting for approval | Default `--require-approval broadening` needs an interactive terminal; use `--require-approval never` in CI or scripts |

Agent behaviour and tool prompts: `backend/supervisor/prompt.txt`, `backend/subagents/*/prompt.txt`.

---

## Repository layout

```
app.py, constants.py, cdk.json     CDK entry and deployment inputs
infra/cdk_nag.py                   AwsSolutions checks and documented suppressions
backend/                           Supervisor, sub-agents, app_context template
frontend/                          React SPA (Vite, Tailwind, Amplify)
docker/                            AgentCore and Lambda container definitions
infra/                             CDK stacks and constructs
scripts/                           deploy.sh, build_and_deploy.sh, verify_cdk_nag.sh
```

