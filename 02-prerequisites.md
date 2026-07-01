# 02 — Prerequisites

## 1. Software Versions

| Software | Version | Notes |
|---|---|---|
| IBM Cloud Pak for Data (both clusters) | **5.3.1** | Operator-based installation (cpd-cli 14.x) |
| watsonx | **2.3.1** | Included with CP4D 5.3.1 |
| watsonx.ai Studio | **5.3.1** | On ClusterWorkload only |
| watsonx.ai Runtime (WML) | **5.3.1** | On ClusterWorkload only |
| watsonx.governance | **5.3.1** | On ClusterGovernance only |
| AI Factsheets | **5.3.1** | Included with watsonx.governance on ClusterGovernance |
| Python | **3.11+** | On workstation / pipeline runner |

## 2. Python SDK Versions

Install on the **workstation or CI/CD pipeline runner** (NOT required on either cluster):

```bash
pip install ibm-watsonx-ai==1.1.15        # Unified watsonx.ai SDK (replaces ibm-watson-machine-learning)
pip install ibm-watson-openscale==3.0.35  # OpenScale / WOS monitoring client
pip install ibm-aigov-facts-client==3.1.1 # AI Factsheets client
pip install requests==2.32.3              # HTTP calls (payload logging)
pip install pandas==2.2.2                 # Data handling
```

> **Version alignment**: Always align SDK versions with your CP4D release.
> For CP4D 5.3.1 / watsonx 2.3.1 use `ibm-watsonx-ai==1.1.15`, `ibm-watson-openscale==3.0.35`,
> and `ibm-aigov-facts-client==3.1.1`.
>
> **Important migration note**: The `ibm-watson-machine-learning` package is **deprecated** as of
> CP4D 5.x. Use `ibm-watsonx-ai` exclusively. The `Credentials` object replaces the
> plain credentials dictionary in all SDK calls.

## 3. Service Accounts and API Keys

### 3.1 On ClusterWorkload

Create a dedicated service account used **exclusively** for governance integration:

```bash
# Log in to OCP on ClusterWorkload using cpd-cli 14.x
cpd-cli manage login-to-ocp \
  --server=https://api.cluster-workload.example.com:6443 \
  --token=<OCP_TOKEN>

# Create CP4D user (service account)
cpd-cli manage add-cpd-instance-user \
  --username=svc-governance \
  --password=<SECURE_PASSWORD> \
  --role=User \
  --namespace=cpd
```

Then log into CP4D UI on ClusterWorkload and:
1. Go to **Administration → Access control → Users**
2. Assign the `svc-governance` user to the deployment space with **Editor** role
3. Generate an **API key** for `svc-governance`:
   - Profile → API key → Generate new key
   - Save the key as `WORKLOAD_API_KEY`

### 3.2 On ClusterGovernance

Generate an API key for your governance admin user:
- Profile → API key → Generate new key
- Save as `GOVERNANCE_API_KEY`

You also need:
- `GOVERNANCE_CATALOG_ID` — the ID of the Watson Knowledge Catalog where Model Use Cases are stored
  (found in Watson Knowledge Catalog → Catalog settings → Catalog ID)

## 4. Network: Direct Connection

The **Direct Connection** must allow:

| Source | Destination | Port | Protocol | Purpose |
|---|---|---|---|---|
| ClusterGovernance | ClusterWorkload | 443 | HTTPS | Service Provider discovery, scoring re-calls for evaluation |
| Workstation / Pipeline | ClusterWorkload | 443 | HTTPS | Model scoring (inference) |
| Workstation / Pipeline | ClusterGovernance | 443 | HTTPS | Payload logging, subscription management |

### Verify connectivity from ClusterGovernance to ClusterWorkload

```bash
# From a pod on ClusterGovernance (e.g., wos-master pod)
curl -k -o /dev/null -w "%{http_code}" \
  https://cpd-cpd.apps.cluster-workload.example.com/ml/v4/deployments
# Expected: 200 or 401 (401 means reachable but unauthenticated — that is correct)
```

### TLS / Certificate trust

On-premises CP4D clusters often use self-signed certificates.
You must add the ClusterWorkload CA certificate to the ClusterGovernance trust store:

```bash
# Export ClusterWorkload's CA cert (CP4D 5.x uses ibm-nginx-svc TLS secret)
oc get secret -n cpd ibm-nginx-tls-secret -o jsonpath='{.data.tls\.crt}' \
  | base64 -d > workload-ca.crt

# Copy and trust on ClusterGovernance (requires cluster-admin)
oc create configmap workload-ca-bundle \
  --from-file=ca.crt=workload-ca.crt \
  -n cpd

# In Python SDK — pass the CA bundle path in Credentials (preferred)
# See config.py example below
```

## 5. Key IDs to Collect

Before running any scripts, collect and store these values:

```python
# ── ClusterWorkload ──────────────────────────────────────────────
WML_URL             = "https://cpd-cpd.apps.cluster-workload.example.com"
WORKLOAD_USERNAME   = "svc-governance"
WORKLOAD_API_KEY    = "<generated-api-key>"
WORKLOAD_SPACE_ID   = "<deployment-space-uuid>"   # Space where prompt templates are deployed
                                                   # Found: Studio → Spaces → Space settings → ID

# ── ClusterGovernance ────────────────────────────────────────────
GOVERNANCE_URL      = "https://cpd-cpd.apps.cluster-governance.example.com"
GOVERNANCE_USERNAME = "admin"
GOVERNANCE_API_KEY  = "<generated-api-key>"
GOVERNANCE_CATALOG_ID = "<catalog-uuid>"           # WKC catalog for Model Use Cases
                                                   # Found: Catalogs → Settings → Catalog ID
```

## 6. Shared Configuration File

Save as `config.py` in your project — imported by all subsequent scripts:

```python
# config.py — shared configuration for cross-cluster GenAI governance
# CP4D 5.3.1 / watsonx 2.3.1

from ibm_watsonx_ai import Credentials

# ── ClusterWorkload ──────────────────────────────────────────────────────────
WML_CREDENTIALS = Credentials(
    url="https://cpd-cpd.apps.cluster-workload.example.com",
    username="svc-governance",
    api_key="WORKLOAD_API_KEY_HERE"
    # Optionally: verify="path/to/workload-ca.crt" for TLS validation
)
WORKLOAD_SPACE_ID = "WORKLOAD_SPACE_ID_HERE"

# ── ClusterGovernance ────────────────────────────────────────────────────────
# Used by ibm-watson-openscale and ibm-aigov-facts-client
# (these still accept a plain dict for service_credentials)
GOVERNANCE_CREDENTIALS = {
    "url":      "https://cpd-cpd.apps.cluster-governance.example.com",
    "username": "admin",
    "api_key":  "GOVERNANCE_API_KEY_HERE"
}
GOVERNANCE_CATALOG_ID = "GOVERNANCE_CATALOG_ID_HERE"

# Populated during setup (see 04-governance-setup.md)
SERVICE_PROVIDER_ID  = ""
DATA_MART_ID         = ""
SUBSCRIPTION_ID      = ""

# Populated during Prompt Lab setup (see 03-prompt-lab-setup.md)
PROMPT_TEMPLATE_ID   = ""
DEPLOYMENT_ID        = ""
SCORING_URL          = ""
```
