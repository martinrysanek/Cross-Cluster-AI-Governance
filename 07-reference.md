# 07 — Reference, Compatibility, and Troubleshooting

## Key IDs Reference Table

Use this table to track all generated IDs as you work through the guide.
Fill in the values as you complete each step.

| ID Variable | Description | Where to Find | Step |
|---|---|---|---|
| `WML_URL` | CP4D base URL on ClusterWorkload | CP4D admin console | 02 |
| `WORKLOAD_API_KEY` | API key for `svc-governance` on ClusterWorkload | Profile → API key | 02 |
| `WORKLOAD_SPACE_ID` | Deployment space ID on ClusterWorkload | Studio → Spaces → Settings | 02 |
| `PROMPT_TEMPLATE_ID` | WML asset ID of the prompt template | Printed by `03_deploy_prompt_template.py` | 03 |
| `DEPLOYMENT_ID` | WML deployment ID | Printed by `03_deploy_prompt_template.py` | 03 |
| `SCORING_URL` | Full scoring endpoint URL | Printed by `03_deploy_prompt_template.py` | 03 |
| `GOVERNANCE_URL` | CP4D base URL on ClusterGovernance | CP4D admin console | 02 |
| `GOVERNANCE_API_KEY` | API key for governance admin | Profile → API key | 02 |
| `GOVERNANCE_CATALOG_ID` | WKC catalog ID for Model Use Cases | Catalogs → Settings | 02 |
| `DATA_MART_ID` | WOS data mart ID on ClusterGovernance | Printed by `04_governance_setup.py` | 04 |
| `SERVICE_PROVIDER_ID` | WOS Service Provider ID | Printed by `04_governance_setup.py` | 04 |
| `SUBSCRIPTION_ID` | WOS Subscription ID | Printed by `04_governance_setup.py` | 04 |
| `MODEL_USECASE_ID` | AI Factsheet Model Use Case ID | Printed by `05_factsheet_usecase.py` | 05 |
| `VERSION_ID` | AI Factsheet version ID | Printed by `05_factsheet_usecase.py` | 05 |
| `PAYLOAD_DATASET_ID` | WOS payload log dataset ID | Printed by `06_llm_monitoring.py` | 06 |
| `LLM_MONITOR_INSTANCE_ID` | LLM monitor instance ID | Printed by `06_run_evaluation.py` | 06 |

---

## SDK Compatibility Matrix

| CP4D Version | watsonx Version | ibm-watsonx-ai | ibm-watson-openscale | ibm-aigov-facts-client | Python |
|---|---|---|---|---|---|
| **5.3.1** | **2.3.1** | **1.1.15** | **3.0.35** | **3.1.1** | **3.11+** |
| 5.1.x | 2.1.x | 1.0.x | 3.0.33 | 3.1.0 | 3.11+ |
| 4.8.x | 1.1.x | 1.0.x | 3.0.30 | 3.0.30 | 3.10+ |
| 4.7.x | 1.0.x | — | 3.0.27 | 3.0.27 | 3.10+ |

> **Migration from CP4D 4.8.x:** Replace `ibm-watson-machine-learning` with `ibm-watsonx-ai`
> and change `APIClient(credentials_dict)` to `APIClient(credentials=Credentials(...), space_id=...)`.
> All other SDK calls remain backward-compatible.

---

## Complete `config.py` Template

```python
# config.py — fill in all values before running any script
# CP4D 5.3.1 / watsonx 2.3.1

from ibm_watsonx_ai import Credentials

# ── ClusterWorkload ──────────────────────────────────────────────────────────
WML_CREDENTIALS = Credentials(
    url="https://cpd-cpd.apps.cluster-workload.example.com",
    username="svc-governance",
    api_key="FILL_IN"
    # verify="path/to/workload-ca.crt"   # Uncomment for TLS validation
)
WORKLOAD_SPACE_ID    = "FILL_IN"   # UUID of the deployment space
PROMPT_TEMPLATE_ID   = "FILL_IN"   # Set after Step 3
DEPLOYMENT_ID        = "FILL_IN"   # Set after Step 3
SCORING_URL          = "FILL_IN"   # Set after Step 3

# ── ClusterGovernance ────────────────────────────────────────────────────────
# ibm-watson-openscale and ibm-aigov-facts-client accept plain dict credentials
GOVERNANCE_CREDENTIALS = {
    "url":      "https://cpd-cpd.apps.cluster-governance.example.com",
    "username": "admin",
    "api_key":  "FILL_IN"
}
GOVERNANCE_CATALOG_ID    = "FILL_IN"   # WKC catalog UUID
DATA_MART_ID             = "FILL_IN"   # Set after Step 4
SERVICE_PROVIDER_ID      = "FILL_IN"   # Set after Step 4
SUBSCRIPTION_ID          = "FILL_IN"   # Set after Step 4
MODEL_USECASE_ID         = "FILL_IN"   # Set after Step 5
VERSION_ID               = "FILL_IN"   # Set after Step 5
PAYLOAD_DATASET_ID       = "FILL_IN"   # Set after Step 6
LLM_MONITOR_INSTANCE_ID  = "FILL_IN"   # Set after Step 6
```

---

## Script Execution Order

```
01  (no script — architecture reference)
02  (no script — prerequisites setup)
03  python 03_deploy_prompt_template.py     → sets PROMPT_TEMPLATE_ID, DEPLOYMENT_ID, SCORING_URL
03  python 03_test_prompt_deployment.py     → verifies WML endpoint is reachable
03  python 03_score_via_model_inference.py  → optional higher-level scoring test
04  python 04_governance_setup.py           → sets DATA_MART_ID, SERVICE_PROVIDER_ID, SUBSCRIPTION_ID
05  python 05_factsheet_usecase.py          → sets MODEL_USECASE_ID, VERSION_ID
06  python 06_llm_monitoring.py             → sets PAYLOAD_DATASET_ID, LLM_MONITOR_INSTANCE_ID
06  python 06_score_and_log.py              → scores + logs 5 sample payloads
06  python 06_run_evaluation.py             → triggers LLM quality evaluation
06  python 06_read_metrics.py               → prints metric results
06  python 06_token_usage_report.py         → prints token usage report
```

---

## Troubleshooting

### T1 — Service Provider fails to connect to ClusterWorkload

**Error:**
```
ServiceProviderError: Unable to connect to Watson Machine Learning service
```

**Checklist:**
- [ ] Verify `WML_CREDENTIALS.url` is the **CP4D base URL**, not the WML sub-route
  - Correct:   `https://cpd-cpd.apps.cluster-workload.example.com`
  - Incorrect: `https://cpd-cpd.apps.cluster-workload.example.com/ml/v4`
- [ ] Confirm Direct Connection network route is open (port 443)
- [ ] Run connectivity test: `curl -k https://<WML_URL>/ml/v4/deployments` from ClusterGovernance pod
- [ ] Verify TLS certificate trust (see [02-prerequisites.md](02-prerequisites.md) Step 4)
- [ ] Check that `svc-governance` API key has not expired

---

### T2 — `list_assets` returns empty or wrong deployments

**Error:**
```python
[]  # No deployments returned
```

**Checklist:**
- [ ] Confirm `WORKLOAD_SPACE_ID` matches the space where the prompt template was promoted/deployed
  - Find it: Studio → Spaces → *your space* → Settings → Space ID
- [ ] Confirm the prompt template deployment status is `ready`:
  ```python
  wml_client.deployments.get_details(DEPLOYMENT_ID)["entity"]["status"]["state"]
  # Should be: "ready"
  ```
- [ ] Confirm `svc-governance` user has **Editor** or **Admin** role in the deployment space

---

### T3 — `APIClient` import error after upgrading to ibm-watsonx-ai

**Error:**
```
ImportError: cannot import name 'APIClient' from 'ibm_watson_machine_learning'
```

**Cause:** You are still importing from the deprecated `ibm_watson_machine_learning` package.

**Fix:**
```python
# Old (CP4D 4.x)
from ibm_watson_machine_learning import APIClient

# New (CP4D 5.x / watsonx 2.x)
from ibm_watsonx_ai import APIClient, Credentials
```

Also update the client instantiation:
```python
# Old
client = APIClient({"url": ..., "username": ..., "api_key": ...})
client.set.default_space(SPACE_ID)

# New
client = APIClient(credentials=Credentials(url=..., username=..., api_key=...), space_id=SPACE_ID)
```

---

### T4 — Subscription creation fails with `asset_type` error

**Error:**
```
SubscriptionError: Invalid asset_type 'prompt_template'
```

**Possible cause:** ibm-watson-openscale version older than 3.0.28.

**Fix:**
```bash
pip install --upgrade ibm-watson-openscale==3.0.35
```

If still failing on CP4D 5.3.1, use `"model"` as `asset_type` with
`"problem_type": "text_generation"` in `asset_properties` as a fallback.

---

### T5 — Payload logging fails silently (background_mode=True)

**Symptom:** No records appear in the payload dataset after `store_records()`.

**Fix:** Set `background_mode=False` during testing to surface errors:
```python
wos_client.data_sets.store_records(
    data_set_id=PAYLOAD_DATASET_ID,
    request_body=[payload_record],
    background_mode=False   # ← change to False temporarily
)
```

Common root causes:
- `scoring_id` (transaction ID) must be a valid UUID format
- `request.fields` and `request.values` must be non-empty lists
- The payload dataset schema may have been created with different field names

---

### T6 — LLM Monitor evaluation returns no metrics

**Symptom:** `metrics.data_points` is empty after running evaluation.

**Checklist:**
- [ ] At least `min_sample_size` (default: 50) payload records must be logged
  - Check: `wos_client.data_sets.get_records(data_set_id=PAYLOAD_DATASET_ID).result.total_count`
- [ ] The LLM judge model (`ibm/granite-3-8b-instruct`) must be deployed on ClusterGovernance
  - In CP4D 5.3.1, watsonx foundation models are available via the WML service on ClusterGovernance
  - Verify: `wml_governance_client.foundation_models.get_model_specs("ibm/granite-3-8b-instruct")`
- [ ] Check monitor run error details:
  ```python
  run_details = wos_client.monitor_instances.get_run_details(
      monitor_instance_id=LLM_MONITOR_INSTANCE_ID,
      monitoring_run_id=run_id
  ).result
  print(run_details.entity.status.failure_reason)
  ```

---

### T7 — AI Factsheet `export_facts` fails

**Error:**
```
FactsExportError: deployment CRN not found
```

**Fix for CP4D 5.3.1:** The CRN format changed in watsonx 2.x. Use `deployment_details` dict:

```python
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
```

---

### T8 — TLS / Certificate errors on direct scoring calls

**Error:**
```
requests.exceptions.SSLError: certificate verify failed
```

**Options (in order of preference):**

1. **Best (production):** Pass CA bundle path in `Credentials`:
   ```python
   WML_CREDENTIALS = Credentials(
       url="https://...",
       username="svc-governance",
       api_key="...",
       verify="/path/to/workload-ca.crt"
   )
   ```

2. **Also valid:** Pass to `requests` directly:
   ```python
   import requests
   session = requests.Session()
   session.verify = "/path/to/workload-ca.crt"
   ```

3. **Development only:** Suppress TLS verification (not for production):
   ```python
   import urllib3
   urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
   WML_CREDENTIALS = Credentials(..., verify=False)
   ```

---

### T9 — `ModelInference` not found in ibm-watsonx-ai

**Error:**
```
ImportError: cannot import name 'ModelInference' from 'ibm_watsonx_ai'
```

**Fix:** In `ibm-watsonx-ai==1.1.15` the import path is:
```python
from ibm_watsonx_ai.foundation_models import ModelInference
```

For parameter names:
```python
from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
```

---

## Useful API Reference URLs

Replace `<CLUSTER_URL>` with the appropriate cluster base URL.

| Endpoint | Purpose |
|---|---|
| `GET <GOVERNANCE_URL>/openscale/{instance_id}/v2/service_providers` | List all Service Providers |
| `GET <GOVERNANCE_URL>/openscale/{instance_id}/v2/subscriptions` | List all Subscriptions |
| `GET <GOVERNANCE_URL>/openscale/{instance_id}/v2/data_marts` | List Data Marts |
| `GET <GOVERNANCE_URL>/openscale/{instance_id}/v2/monitor_instances` | List Monitor Instances |
| `POST <GOVERNANCE_URL>/openscale/{instance_id}/v2/monitor_instances/{id}/run` | Trigger evaluation |
| `GET <WORKLOAD_URL>/ml/v4/deployments/{id}` | Get deployment details |
| `POST <WORKLOAD_URL>/ml/v1/deployments/{id}/text/generation` | Score prompt template |
| `GET <GOVERNANCE_URL>/wx/v1/foundation_model_specs` | List available foundation models (watsonx 2.3.1) |

---

## Document Navigation

| | |
|---|---|
| [← README](README.md) | Overview |
| [← 06-llm-monitoring.md](06-llm-monitoring.md) | LLM Monitoring |
| [01-architecture.md →](01-architecture.md) | Architecture |
| [02-prerequisites.md →](02-prerequisites.md) | Prerequisites |
| [03-prompt-lab-setup.md →](03-prompt-lab-setup.md) | Prompt Lab Setup |
| [04-governance-setup.md →](04-governance-setup.md) | Governance Setup |
| [05-factsheet-usecase.md →](05-factsheet-usecase.md) | AI Factsheet |
| [06-llm-monitoring.md →](06-llm-monitoring.md) | LLM Monitoring |
