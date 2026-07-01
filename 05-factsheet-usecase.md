# 05 — AI Factsheet: Model Use Case and Lifecycle Tracking

## Overview

An **AI Factsheet (Model Use Case)** on ClusterGovernance tracks the entire lifecycle of
the GenAI prompt template — from initial development through validation to production
operation — without requiring any Factsheet software on ClusterWorkload.

This section covers:
1. Creating a **Model Use Case** in the central Watson Knowledge Catalog (WKC)
2. Tracking **lifecycle phases**: Develop → Validate → Operate
3. Recording **model facts** (model ID, prompt parameters, evaluation results)
4. **Linking the WOS Subscription** to the Factsheet for automatic metric collection

> **SDK note (CP4D 5.3.1 / watsonx 2.3.1):** Uses `ibm-aigov-facts-client==3.1.1`.
> The `CloudPakforDataConfig` and `AIGovFactsClient` API are unchanged from 3.0.x
> but now support watsonx 2.x model IDs (e.g., `ibm/granite-3-8b-instruct`) and
> the updated lifecycle state names.

---

## Lifecycle Phase Mapping

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   DEVELOP   │────▶│  VALIDATE   │────▶│   OPERATE   │
│             │     │             │     │             │
│ Prompt Lab  │     │ Evaluation  │     │ Production  │
│ experiments │     │ & testing   │     │ deployment  │
│ Model select│     │ Red-teaming │     │ Monitoring  │
│ Tuning      │     │ Bias check  │     │ Alerting    │
└─────────────┘     └─────────────┘     └─────────────┘
     Phase 1             Phase 2             Phase 3
```

---

## Step 5.1 — Connect AI Factsheet Client to ClusterGovernance

```python
# file: 05_factsheet_usecase.py
# CP4D 5.3.1 / watsonx 2.3.1 — ibm-aigov-facts-client==3.1.1
from ibm_aigov_facts_client import (
    AIGovFactsClient,
    CloudPakforDataConfig
)
from config import (
    GOVERNANCE_CREDENTIALS,
    GOVERNANCE_CATALOG_ID,
    DATA_MART_ID,
    SUBSCRIPTION_ID,
    DEPLOYMENT_ID,
    WORKLOAD_SPACE_ID
)

# ── Connect to AI Factsheets on ClusterGovernance ──────────────────
facts_client = AIGovFactsClient(
    cloud_pak_for_data_configs=CloudPakforDataConfig(
        service_url=GOVERNANCE_CREDENTIALS["url"],
        username=GOVERNANCE_CREDENTIALS["username"],
        api_key=GOVERNANCE_CREDENTIALS["api_key"]
    )
)
print("AI Factsheet client connected to ClusterGovernance.")
```

---

## Step 5.2 — Create a Model Use Case

A **Model Use Case** is the top-level governance artefact — it represents the
business purpose of the AI model and contains all versions and deployments.

```python
# ── Create Model Use Case ──────────────────────────────────────────
use_case_name = "Financial QA Assistant — Prompt Template Governance"

# Check if it already exists
existing = facts_client.model_usecases.list_model_usecases(
    catalog_id=GOVERNANCE_CATALOG_ID
)
existing_case = next(
    (uc for uc in existing if uc.get("metadata", {}).get("name") == use_case_name),
    None
)

if existing_case is None:
    model_usecase = facts_client.model_usecases.create_model_usecase(
        catalog_id=GOVERNANCE_CATALOG_ID,
        name=use_case_name,
        description=(
            "Governance use case for the IBM Granite-based financial QA prompt template. "
            "Deployed on ClusterWorkload (CP4D 5.3.1 / watsonx 2.3.1), "
            "governed centrally on ClusterGovernance. "
            "No governance software on ClusterWorkload."
        ),
        # Risk level: HIGH, MEDIUM, LOW
        risk_level="medium",
        # Custom tags for filtering in WKC
        tags=["genai", "prompt-template", "finance", "cross-cluster", "watsonx-2.3"]
    )
    MODEL_USECASE_ID = model_usecase.get_id()
    print(f"Model Use Case created: {MODEL_USECASE_ID}")
else:
    MODEL_USECASE_ID = existing_case["metadata"]["id"]
    print(f"Model Use Case already exists: {MODEL_USECASE_ID}")

print(f"\nMODEL_USECASE_ID = '{MODEL_USECASE_ID}'")
```

---

## Step 5.3 — Create a Use Case Version (Develop Phase)

Each **version** corresponds to a specific iteration of the prompt template.
Creating a version automatically sets the lifecycle phase to **Develop**.

```python
# ── Create version for the current prompt template iteration ───────
version = facts_client.model_usecases.create_version(
    model_usecase_id=MODEL_USECASE_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    # Minor version — increment major for breaking prompt structure changes
    version="1.0.0",
    description=(
        "Initial version: IBM Granite 3 8B Instruct, "
        "2-variable prompt (context + question), CP4D 5.3.1"
    )
)
VERSION_ID = version.get_id()
print(f"Version created: {VERSION_ID}  (Phase: DEVELOP)")

# ── Record initial model facts for this version ────────────────────
facts_client.model_usecases.update_version(
    model_usecase_id=MODEL_USECASE_ID,
    version_id=VERSION_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    facts={
        # Foundation model details — watsonx 2.3.1 model IDs
        "foundation_model_id":       "ibm/granite-3-8b-instruct",
        "foundation_model_provider": "IBM",
        "foundation_model_version":  "3.0",
        "prompt_template_name":      "financial-qa-prompt-v1",
        "deployment_cluster":        "ClusterWorkload",
        "deployment_id":             DEPLOYMENT_ID,
        "deployment_space_id":       WORKLOAD_SPACE_ID,
        "cpd_version":               "5.3.1",
        "watsonx_version":           "2.3.1",
        # Prompt parameters
        "decoding_method":           "greedy",
        "max_new_tokens":            512,
        "min_new_tokens":            10,
        "repetition_penalty":        1.05,
        # Prompt variables
        "prompt_variables":          "context, question",
        "prompt_format":             "granite-chat (system/user/assistant tags)",
        # Development metadata
        "author":                    "data-science-team",
        "use_case_domain":           "Financial Services",
        "intended_use":              "Customer-facing QA over product documentation",
        "date_developed":            "2025-07-01"
    }
)
print("Model facts recorded for version 1.0.0")
```

---

## Step 5.4 — Advance to Validate Phase

After internal testing and red-teaming, advance the lifecycle phase to **Validate**.

```python
# ── Record evaluation/testing facts before advancing phase ─────────
facts_client.model_usecases.update_version(
    model_usecase_id=MODEL_USECASE_ID,
    version_id=VERSION_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    facts={
        # Test results (manually recorded or from automated pipeline)
        "evaluation_method":         "human_evaluation + automated_metrics",
        "test_dataset_name":         "financial-qa-testset-v1",
        "test_dataset_size":         250,
        "faithfulness_score":        0.93,
        "answer_relevance_score":    0.90,
        "context_relevance_score":   0.94,
        "pii_detected_in_test":      False,
        "red_team_conducted":        True,
        "red_team_outcome":          "No critical vulnerabilities found",
        "evaluated_by":              "ml-ops-team",
        "evaluation_date":           "2025-07-15"
    }
)

# ── Transition to VALIDATE phase ───────────────────────────────────
facts_client.model_usecases.update_lifecycle(
    model_usecase_id=MODEL_USECASE_ID,
    version_id=VERSION_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    state="validate"       # Options: develop | validate | operate | retired
)
print("Lifecycle phase advanced to: VALIDATE")
```

---

## Step 5.5 — Attach WOS Subscription (Link Monitoring to Factsheet)

This links the **WOS Subscription** (created in Step 4) to the Factsheet version,
enabling automatic flow of monitoring metrics into the AI Factsheet.

```python
# ── Export/attach facts from WOS monitoring to the Factsheet ───────
# For CP4D 5.3.1 on-prem, use the explicit deployment_details dict
# instead of a CRN string (CRN format changed in watsonx 2.x)
facts_client.export_facts.export_facts(
    model_entry_id=MODEL_USECASE_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    deployment_details={
        "deployment_id":   DEPLOYMENT_ID,
        "deployment_name": "financial-qa-prompt-v1-deployment",
        "space_id":        WORKLOAD_SPACE_ID
    },
    data_mart_id=DATA_MART_ID,
    subscription_id=SUBSCRIPTION_ID
)
print("WOS Subscription linked to AI Factsheet.")
print("Monitoring metrics will now appear in the Model Use Case on ClusterGovernance.")
```

---

## Step 5.6 — Advance to Operate Phase (Go Live)

When the model passes validation and is released to production:

```python
# ── Record deployment facts ─────────────────────────────────────────
facts_client.model_usecases.update_version(
    model_usecase_id=MODEL_USECASE_ID,
    version_id=VERSION_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    facts={
        "production_deployment_date":  "2025-07-20",
        "deployed_by":                 "ml-ops-team",
        "governance_approved_by":      "ai-governance-committee",
        "monitoring_enabled":          True,
        "monitoring_cluster":          "ClusterGovernance",
        "cpd_version_production":      "5.3.1",
        "watsonx_version_production":  "2.3.1",
        "compliance_framework":        "EU AI Act - Limited Risk",
        "data_residency":              "EU (ClusterWorkload: DE region)"
    }
)

# ── Transition to OPERATE phase ─────────────────────────────────────
facts_client.model_usecases.update_lifecycle(
    model_usecase_id=MODEL_USECASE_ID,
    version_id=VERSION_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    state="operate"
)
print("Lifecycle phase advanced to: OPERATE")
print("Model is now in production governance on ClusterGovernance.")
```

---

## Step 5.7 — View and Query Factsheet Facts

```python
# ── Read all facts for the version ──────────────────────────────────
version_details = facts_client.model_usecases.get_version(
    model_usecase_id=MODEL_USECASE_ID,
    version_id=VERSION_ID,
    catalog_id=GOVERNANCE_CATALOG_ID
)

print(f"\n=== Factsheet Summary ===")
print(f"Use Case:  {use_case_name}")
print(f"Version:   1.0.0")
print(f"Phase:     {version_details.get_lifecycle_state()}")
print(f"Risk:      {version_details.get_risk_level()}")

print("\nRecorded Facts:")
for key, value in version_details.get_facts().items():
    print(f"  {key}: {value}")
```

---

## Factsheet Lifecycle Summary Table

| Phase | Trigger | Key Facts Recorded |
|---|---|---|
| **DEVELOP** | Version created | Model ID (`ibm/granite-3-8b-instruct`), prompt structure, parameters, author |
| **VALIDATE** | Team completes testing | Faithfulness score, red-team results, test dataset |
| **OPERATE** | Governance approval | Production date, approver, compliance framework, CP4D/watsonx versions |
| **RETIRED** | Model decommissioned | Retirement date, replacement model reference |

---

Proceed to [06-llm-monitoring.md](06-llm-monitoring.md) for **LLM monitoring** —
payload logging, token usage tracking, and quality metric evaluation.
