# 04 — Governance Setup on ClusterGovernance

## Overview

This section registers the remote Prompt Template deployment from ClusterWorkload
into **watsonx.governance on ClusterGovernance** by:

1. Connecting to ClusterGovernance's Watson OpenScale (WOS) data mart
2. Creating a **Service Provider** that points to ClusterWorkload's WML instance
3. Creating a **Subscription** that binds the Prompt Template deployment to monitoring

All Python in this section runs on your **workstation or CI/CD pipeline** — not on either cluster.

> **SDK note (CP4D 5.3.1 / watsonx 2.3.1):** The WOS client (`ibm-watson-openscale==3.0.35`)
> still accepts a plain credentials dict for `service_credentials`. The `ibm-watsonx-ai`
> `Credentials` object is used for ClusterWorkload access only.

---

## Step 4.1 — Connect to ClusterGovernance Data Mart

```python
# file: 04_governance_setup.py
# CP4D 5.3.1 / watsonx 2.3.1
from ibm_watson_openscale import APIClient as WOSClient
from ibm_watson_openscale.supporting_classes.enums import (
    ServiceTypes,
    OperationalSpaceTypes,
    ProblemType,
    InputDataType
)
from config import GOVERNANCE_CREDENTIALS, WML_CREDENTIALS, WORKLOAD_SPACE_ID

# ── Connect to Watson OpenScale on ClusterGovernance ───────────────
# ibm-watson-openscale 3.0.35 — service_credentials accepts a plain dict
wos_client = WOSClient(
    service_credentials={
        "url":      GOVERNANCE_CREDENTIALS["url"],
        "username": GOVERNANCE_CREDENTIALS["username"],
        "api_key":  GOVERNANCE_CREDENTIALS["api_key"]
    }
)

# ── Get the Data Mart ID ───────────────────────────────────────────
# A data mart is the governance storage container within WOS.
# In CP4D, there is typically one data mart per instance.
data_marts = wos_client.data_marts.list().result
DATA_MART_ID = data_marts.data_marts[0].metadata.id
print(f"Data Mart ID: {DATA_MART_ID}")
```

---

## Step 4.2 — Create a Service Provider (Remote WML on ClusterWorkload)

A **Service Provider** tells ClusterGovernance where to find the remote WML instance.
This is the bridge that enables governance to discover and monitor deployments
on ClusterWorkload via the Direct Connection.

```python
# ── Create Service Provider pointing to ClusterWorkload WML ────────
existing_providers = wos_client.service_providers.list().result.service_providers
provider = next(
    (p for p in existing_providers if p.entity.name == "ClusterWorkload-WML-GenAI"),
    None
)

if provider is None:
    print("Creating Service Provider...")
    sp_result = wos_client.service_providers.add(
        name="ClusterWorkload-WML-GenAI",
        description=(
            "Remote WML instance on ClusterWorkload hosting GenAI Prompt Template "
            "deployments. No governance software installed on ClusterWorkload. "
            "CP4D 5.3.1 / watsonx 2.3.1"
        ),
        service_type=ServiceTypes.WATSON_MACHINE_LEARNING,
        # PRODUCTION or PRE_PRODUCTION — determines alerting/lifecycle rules
        operational_space_id=OperationalSpaceTypes.PRODUCTION,
        credentials={
            # WOS Service Provider credentials: pass the URL and API key
            # The WOS SDK sends these to ClusterWorkload via Direct Connection
            "url":      WML_CREDENTIALS.url,
            "username": WML_CREDENTIALS.username,
            "api_key":  WML_CREDENTIALS.api_key
        },
        background_mode=False
    ).result
    SERVICE_PROVIDER_ID = sp_result.metadata.id
    print(f"Service Provider created: {SERVICE_PROVIDER_ID}")
else:
    SERVICE_PROVIDER_ID = provider.metadata.id
    print(f"Service Provider already exists: {SERVICE_PROVIDER_ID}")

print(f"SERVICE_PROVIDER_ID = '{SERVICE_PROVIDER_ID}'")
```

---

## Step 4.3 — Discover the Prompt Template Deployment via Service Provider

```python
# ── List deployments visible through the Service Provider ──────────
print("\nDiscovering deployments on ClusterWorkload via Service Provider...")

assets_response = wos_client.service_providers.list_assets(
    service_provider_id=SERVICE_PROVIDER_ID,
    deployment_space_id=WORKLOAD_SPACE_ID
).result

print(f"\nFound {len(assets_response.resources)} deployment(s):")
for asset in assets_response.resources:
    name  = asset.get("entity", {}).get("name", "N/A")
    aid   = asset.get("entity", {}).get("asset", {}).get("asset_id", "N/A")
    did   = asset.get("metadata", {}).get("id", "N/A")
    atype = asset.get("entity", {}).get("asset", {}).get("asset_type", "N/A")
    print(f"  [{atype}] Name: {name} | Asset ID: {aid} | Deployment ID: {did}")

# ── Select the target deployment ───────────────────────────────────
TARGET_DEPLOYMENT_NAME = "financial-qa-prompt-v1-deployment"
target = next(
    (a for a in assets_response.resources
     if a.get("entity", {}).get("name") == TARGET_DEPLOYMENT_NAME),
    None
)

if target is None:
    raise ValueError(
        f"Deployment '{TARGET_DEPLOYMENT_NAME}' not found on ClusterWorkload. "
        "Check WORKLOAD_SPACE_ID and deployment name."
    )

ASSET_ID      = target["entity"]["asset"]["asset_id"]
DEPLOYMENT_ID = target["metadata"]["id"]
SCORING_URL   = (
    target.get("entity", {})
          .get("status", {})
          .get("online_url", {})
          .get("url", "")
)

print(f"\nTarget deployment resolved:")
print(f"  ASSET_ID      = '{ASSET_ID}'")
print(f"  DEPLOYMENT_ID = '{DEPLOYMENT_ID}'")
print(f"  SCORING_URL   = '{SCORING_URL}'")
```

---

## Step 4.4 — Create a Subscription for the Prompt Template Deployment

A **Subscription** is the core governance object that links a deployment to the
ClusterGovernance data mart and enables monitoring.

```python
# ── Check if subscription already exists ───────────────────────────
existing_subs = wos_client.subscriptions.list().result.subscriptions
subscription = next(
    (s for s in existing_subs
     if s.entity.asset.asset_id == ASSET_ID),
    None
)

if subscription is None:
    print("\nCreating Subscription...")
    sub_result = wos_client.subscriptions.add(
        data_mart_id=DATA_MART_ID,
        service_provider_id=SERVICE_PROVIDER_ID,

        # ── Asset: the prompt template stored in WML ────────────────
        asset={
            "asset_id":   ASSET_ID,
            "asset_type": "prompt_template",   # key distinction for GenAI workloads
            "name":       "financial-qa-prompt-v1",
            "url":        SCORING_URL,
            "problem_type": ProblemType.TEXT_GENERATION
        },

        # ── Deployment: the WML online deployment ───────────────────
        deployment={
            "deployment_id":    DEPLOYMENT_ID,
            "deployment_type":  "online",
            "name":             "financial-qa-prompt-v1-deployment",
            "url":              SCORING_URL,
            "scoring_endpoint": {"url": SCORING_URL}
        },

        # ── Asset properties specific to GenAI / LLM workloads ──────
        asset_properties={
            "problem_type":     ProblemType.TEXT_GENERATION,
            "input_data_type":  InputDataType.UNSTRUCTURED_TEXT,
            # For Prompt Template deployments (watsonx 2.3.1 / granite-3):
            "model_id":         "ibm/granite-3-8b-instruct",
            "prompt_variables": ["context", "question"]
        },

        background_mode=False
    ).result

    SUBSCRIPTION_ID = sub_result.metadata.id
    print(f"Subscription created: {SUBSCRIPTION_ID}")
else:
    SUBSCRIPTION_ID = subscription.metadata.id
    print(f"Subscription already exists: {SUBSCRIPTION_ID}")

print(f"\nSUBSCRIPTION_ID = '{SUBSCRIPTION_ID}'")
print(f"\nUpdate config.py:")
print(f"  DATA_MART_ID        = '{DATA_MART_ID}'")
print(f"  SERVICE_PROVIDER_ID = '{SERVICE_PROVIDER_ID}'")
print(f"  SUBSCRIPTION_ID     = '{SUBSCRIPTION_ID}'")
```

---

## Step 4.5 — Verify the Subscription

```python
# ── Get subscription details ───────────────────────────────────────
details = wos_client.subscriptions.get(subscription_id=SUBSCRIPTION_ID).result

print(f"\nSubscription: {details.entity.asset.name}")
print(f"  Status:           {details.entity.status.state}")
print(f"  Problem type:     {details.entity.asset.problem_type}")
print(f"  Service provider: {details.entity.service_provider_id}")
print(f"  Data mart:        {details.entity.data_mart_id}")
```

### Expected Output

```
Subscription: financial-qa-prompt-v1
  Status:           active
  Problem type:     text_generation
  Service provider: <SERVICE_PROVIDER_ID>
  Data mart:        <DATA_MART_ID>
```

---

## Summary of Objects Created on ClusterGovernance

| Object | ID Variable | Purpose |
|---|---|---|
| Data Mart | `DATA_MART_ID` | Storage container for all governance data |
| Service Provider | `SERVICE_PROVIDER_ID` | Points to ClusterWorkload WML; uses Direct Connection |
| Subscription | `SUBSCRIPTION_ID` | Binds the Prompt Template deployment to monitoring |

Proceed to [05-factsheet-usecase.md](05-factsheet-usecase.md) to create the
**AI Factsheet Model Use Case** and track lifecycle phases.
