# config.py — fill in your values here, then run the steps in order
# CP4D 5.3.1 / watsonx 2.3.1

from ibm_watsonx_ai import Credentials

# ── ClusterWorkload ───────────────────────────────────────────────
WML_CREDENTIALS = Credentials(
    url="https://cpd-cpd.apps.cluster-workload.example.com",
    username="svc-governance",
    api_key="WORKLOAD_API_KEY_HERE"
)
WORKLOAD_SPACE_ID = "WORKLOAD_SPACE_ID_HERE"

# ── ClusterGovernance ─────────────────────────────────────────────
GOVERNANCE_CREDENTIALS = {
    "url":      "https://cpd-cpd.apps.cluster-governance.example.com",
    "username": "admin",
    "api_key":  "GOVERNANCE_API_KEY_HERE"
}
GOVERNANCE_CATALOG_ID = "GOVERNANCE_CATALOG_ID_HERE"

# ── Filled in automatically as you run each step ──────────────────
DEPLOYMENT_ID       = "FILL_AFTER_STEP1"
DATA_MART_ID        = "FILL_AFTER_STEP2"
SERVICE_PROVIDER_ID = "FILL_AFTER_STEP2"
SUBSCRIPTION_ID     = "FILL_AFTER_STEP2"
MODEL_USECASE_ID    = "FILL_AFTER_STEP3"
VERSION_ID          = "FILL_AFTER_STEP3"
