# Changelog

All notable changes to this project are documented here.

---

## 0.2.0 — Platform generalization (2026-06-24)

### Added

- **Per-customer config packs** under `customers/{id}/` (taxonomy, prompts, guardrails, CRM maps, session fields, features)
- **S3 config bucket** (`{prefix}-config`) synced via `scripts/upload-config-pack.py`
- **Deploy tooling**: `scripts/deploy-customer.sh`, `scripts/validate-customer-pack.py`
- **P**
- **Runtime branding**: `VITE_BRAND_`*, dyn**luggable adapters**: CRM (Sprinklr/none), profile (SVOC/REST/none), orders (mock/none) via `integrations/factory.py`amic session form, context payload on WebSocket
- **Versioned API paths**: `/v1/classify`, `/v1/files/delete` (legacy paths retained)
- **CDK customer context** in `cdk.json` and `infra/context_loader.py` (`-c customerId=`)
- **Unit tests** in `tests/test_generalization.py`
- Example tenants: `customers/reference` (full stack), `customers/acme` (minimal)

### Changed

- Platform defaults are generic (`platform-corp`, `Support`, `example.internal`) — no tenant names in source code
- Taxonomy and prompts load from S3/local config pack, not hardcoded Python
- Secrets Manager schema extended: `CUSTOMER_ID`, `CRM_TYPE`, `PROFILE_TYPE`, `FEATURE_FLAGS`, `CONFIG_BUCKET`
- Geo allowlist, CORS origin, and stage naming parameterized
- Agent tools gated by `features.yaml`

### Removed

- `backend/lambdas/zip_files/ticket-classification/tickets_data.py` (940-line hardcoded taxonomy)
- Embedded seed ticket JSON from Lambda zip (moved to `customers/reference/seed_data/`)
- Tenant-specific defaults and documentation split across multiple markdown files

---

## 0.1.0 — Initial release (2026-06-03)

- Six-stack CDK deployment (Foundation, Auth, AI, Compute, EdgeSecurity, Frontend)
- AI chatbot with Bedrock Knowledge Base RAG and Strands Agent on AgentCore
- Real-time WebSocket streaming with word-by-word responses
- Ticket classification REST API with pgvector similarity search
- React 19 SPA with Cognito auth and CloudFront CDN
- Sprinklr CRM integration for case creation
- PDF preprocessing pipeline for knowledge base ingestion

---

## Post-deploy smoke checks

After deploying a customer stack, verify:

**Classification** (`POST /v1/classify`):

- OTP/login issues → expected service category from that customer's `taxonomy.yaml`
- Unknown description → graceful fallback category

**Chat** (WebSocket):

- KB question → short answer, no internal tool names
- Guardrail trigger (CRM/tool mention) → redirect message from `guardrails.yaml`
- Session form fields match `session_fields.json`

**Rebrand**: UI shows `-c brand=` value on landing, login, ticket, and footer pages.