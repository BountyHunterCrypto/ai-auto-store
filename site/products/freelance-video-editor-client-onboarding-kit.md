# Freelance Video Editor Client Onboarding Kit

# Freelance Video Editor Client Onboarding Kit

## 1. Architecture & File Layout

```text
ve-onboarding-kit/
├── pyproject.toml
├── .env.example
├── schemas/
│   ├── client.schema.json          # Canonical client engagement manifest
│   └── intake-form.schema.json     # JSON Schema for Tally/Typeform/custom intake UI
├── templates/
│   ├── sow.md.j2                   # Statement of Work (rendered to PDF via Pandoc)
│   ├── ingest-spec.md.j2           # Client-facing technical delivery & codec spec
│   ├── kickoff-email.txt.j2        # Automated welcome + credential handoff
│   └── revision-policy.md          # Standardized frame-accurate review rules
├── scripts/
│   ├── onboard.py                  # Idempotent provisioning CLI
│   ├── ingest_gate.sh              # ffprobe + checksum footage validator
│   └── webhook_server.py           # FastAPI listener for Stripe deposit -> unlock storage
└── clients/                        # Per-client state & generated artifacts (gitignored except schema)
```

---

## 2. Setup

### 2.1 System Dependencies

Install runtime binaries (`ffmpeg`/`ffprobe`, `rclone`, `pandoc`, `weasyprint`, `jq`, Python 3.11+):

```bash
# macOS
brew install python@3.11 ffmpeg rclone pandoc weasyprint jq

# Debian / Ubuntu
sudo apt-get update && sudo apt-get install -y \
  python3.11 python3.11-venv ffmpeg rclone pandoc weasyprint jq
```

### 2.2 Python Environment

```toml
# pyproject.toml
[project]
name = "ve-onboarding-kit"
version = "1.0.0"
requires-python = ">=3.11"
dependencies = [
  "boto3>=1.34.0",
  "fastapi>=0.110.0",
  "httpx>=0.27.0",
  "jinja2>=3.1.3",
  "jsonschema>=4.21.1",
  "pydantic>=2.6.0",
  "typer>=0.12.0",
  "uvicorn>=0.29.0",
]
```

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 2.3 Environment Variables & API Scopes

Create `.env` from `.env.example`.

| Variable | Provider | Required Scopes / Permissions |
| :--- | :--- | :--- |
| `STRIPE_API_KEY` | Stripe | `customers:write`, `invoices:write`, `payment_links:write` |
| `STRIPE_WEBHOOK_SECRET` | Stripe | Webhook signing secret for `invoice.paid` |
| `FRAMEIO_TOKEN` | Frame.io | `project.create`, `asset.create`, `team.read`, `collaborator.create` |
| `FRAMEIO_TEAM_ID` | Frame.io | Target workspace Team UUID |
| `R2_ENDPOINT_URL` | Cloudflare R2 / S3 | `https://<account_id>.r2.cloudflarestorage.com` |
| `R2_ACCESS_KEY_ID` | Cloudflare R2 / S3 | Object Read/Write scoped to `ve-client-ingest` bucket |
| `R2_SECRET_ACCESS_KEY` | Cloudflare R2 / S3 | Secret for above key |
| `R2_BUCKET` | Cloudflare R2 / S3 | Bucket name (e.g., `ve-client-ingest`) |
| `NOTION_TOKEN` | Notion | Integration token with `insert_content`, `update_content` on target DB |
| `NOTION_PROJECTS_DB_ID` | Notion | Parent database UUID for client project tracker |
| `SMTP_HOST`, `SMTP_USER`, `SMTP_PASS` | Postmark / SES | Transactional outbound mail credentials |
| `EDITOR_LEGAL_NAME` | Local | Contracting entity name for SOW rendering |
| `LOCAL_EDIT_ROOT` | Local / NAS | Base path for NLE project trees (e.g., `/Volumes/NVMe_RAID/Clients`) |

### 2.4 Rclone Remote Initialization

Configure an `rclone` remote named `r2-ingest` matching `.env`:

```bash
rclone config create r2-ingest s3 \
  provider Cloudflare \
  access_key_id "$R2_ACCESS_KEY_ID" \
  secret_access_key "$R2_SECRET_ACCESS_KEY" \
  endpoint "$R2_ENDPOINT_URL" \
  acl private
```

---

## 3. Core Schemas & Templates

### 3.1 Client Manifest Schema (`schemas/client.schema.json`)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ClientOnboardingManifest",
  "type": "object",
  "required": ["client_slug", "company_name", "contact", "project", "billing", "technical"],
  "properties": {
    "client_slug": { "type": "string", "pattern": "^[a-z0-9-]+$" },
    "company_name": { "type": "string" },
    "contact": {
      "type": "object",
      "required": ["name", "email"],
      "properties": {
        "name": { "type": "string" },
        "email": { "type": "string", "format": "email" },
        "slack_channel": { "type": "string" }
      }
    },
    "project": {
      "type": "object",
      "required": ["title", "tier", "start_date", "due_date", "deliverables", "revision_rounds"],
      "properties": {
        "title": { "type": "string" },
        "tier": { "enum": ["fixed_bid", "retainer", "rush"] },
        "start_date": { "type": "string", "format": "date" },
        "due_date": { "type": "string", "format": "date" },
        "revision_rounds": { "type": "integer", "minimum": 1, "maximum": 5 },
        "sla_hours": { "type": "integer", "default": 48 },
        "deliverables": {
          "type": "array",
          "minItems": 1,
          "items": {
            "type": "object",
            "required": ["name", "aspect_ratio", "resolution", "fps", "max_duration_sec"],
            "properties": {
              "name": { "type": "string" },
              "aspect_ratio": { "enum": ["16:9", "9:16", "1:1", "4:5"] },
              "resolution": { "type": "string" },
              "fps": { "type": "number" },
              "max_duration_sec": { "type": "integer" }
            }
          }
        }
      }
    },
    "billing": {
      "type": "object",
      "required": ["currency", "total_cents", "deposit_pct", "billing_model"],
      "properties": {
        "currency": { "type": "string", "default": "usd" },
        "total_cents": { "type": "integer", "minimum": 10000 },
        "deposit_pct": { "type": "integer", "enum": [50, 100] },
        "billing_model": { "enum": ["one_time", "monthly_recurring"] },
        "rush_multiplier": { "type": "number", "default": 1.0 },
        "hourly_overage_cents": { "type": "integer", "default": 15000 }
      }
    },
    "technical": {
      "type": "object",
      "required": ["nle", "expected_codecs", "proxy_workflow", "color_space"],
      "properties": {
        "nle": { "enum": ["resolve", "premiere", "fcpx"] },
        "expected_codecs": { "type": "array", "items": { "type": "string" } },
        "proxy_workflow": { "type": "boolean" },
        "color_space": { "enum": ["Rec.709", "S-Log3", "LogC4", "REDWideGamutRGB"] },
        "audio_lufs_target": { "type": "number", "default": -14.0 }
      }
    }
  }
}
```

### 3.2 Intake Form Schema (`schemas/intake-form.schema.json`)

Use this schema to generate client intake UIs (React JSON Schema Form, Tally webhook mapping, or CLI prompt):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ClientIntakePayload",
  "type": "object",
  "required": ["company_name", "primary_contact_email", "raw_footage_tb_estimate", "camera_profiles", "music_licensing_owner", "brand_kit_url"],
  "properties": {
    "company_name": { "type": "string" },
    "primary_contact_email": { "type": "string", "format": "email" },
    "raw_footage_tb_estimate": { "type": "number", "minimum": 0.01, "maximum": 50 },
    "camera_profiles": {
      "type": "array",
      "items": { "enum": ["Sony FX3/FX6 (S-Log3
