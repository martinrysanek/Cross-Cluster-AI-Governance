# step3_factsheet.py
# Create AI Factsheet Model Use Case on ClusterGovernance.
# Tracks lifecycle: Develop → Validate → Operate
# Run ONCE after step2. Copy printed IDs into config.py.

from ibm_aigov_facts_client import AIGovFactsClient, CloudPakforDataConfig
from config import (
    GOVERNANCE_CREDENTIALS, GOVERNANCE_CATALOG_ID,
    DATA_MART_ID, SUBSCRIPTION_ID, DEPLOYMENT_ID, WORKLOAD_SPACE_ID
)

facts = AIGovFactsClient(
    cloud_pak_for_data_configs=CloudPakforDataConfig(
        service_url=GOVERNANCE_CREDENTIALS["url"],
        username=GOVERNANCE_CREDENTIALS["username"],
        api_key=GOVERNANCE_CREDENTIALS["api_key"]
    )
)

# ── 1. Create Model Use Case ──────────────────────────────────────
usecase = facts.model_usecases.create_model_usecase(
    catalog_id=GOVERNANCE_CATALOG_ID,
    name="Financial QA Assistant",
    description="GenAI prompt template — governed from ClusterGovernance, runs on ClusterWorkload",
    risk_level="medium",
    tags=["genai", "prompt-template", "finance", "cross-cluster"]
)
MODEL_USECASE_ID = usecase.get_id()
print(f"Model Use Case ID: {MODEL_USECASE_ID}")

# ── 2. Create version → starts in DEVELOP phase ───────────────────
version = facts.model_usecases.create_version(
    model_usecase_id=MODEL_USECASE_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    version="1.0.0",
    description="IBM Granite 3 8B Instruct, CP4D 5.3.1"
)
VERSION_ID = version.get_id()
print(f"Version ID: {VERSION_ID}  (phase: DEVELOP)")

# ── 3. Record model facts ─────────────────────────────────────────
facts.model_usecases.update_version(
    model_usecase_id=MODEL_USECASE_ID,
    version_id=VERSION_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    facts={
        "foundation_model_id":  "ibm/granite-3-8b-instruct",
        "prompt_variables":     "context, question",
        "decoding_method":      "greedy",
        "max_new_tokens":       256,
        "deployment_cluster":   "ClusterWorkload",
        "cpd_version":          "5.3.1",
        "watsonx_version":      "2.3.1",
        "author":               "data-science-team"
    }
)

# ── 4. Attach WOS subscription to Factsheet ───────────────────────
facts.export_facts.export_facts(
    model_entry_id=MODEL_USECASE_ID,
    catalog_id=GOVERNANCE_CATALOG_ID,
    deployment_details={
        "deployment_id":   DEPLOYMENT_ID,
        "deployment_name": "financial-qa-deployment",
        "space_id":        WORKLOAD_SPACE_ID
    },
    data_mart_id=DATA_MART_ID,
    subscription_id=SUBSCRIPTION_ID
)
print("Subscription linked to Factsheet.")

# ── 5. Advance lifecycle: DEVELOP → VALIDATE → OPERATE ───────────
facts.model_usecases.update_lifecycle(
    model_usecase_id=MODEL_USECASE_ID, version_id=VERSION_ID,
    catalog_id=GOVERNANCE_CATALOG_ID, state="validate"
)
print("Phase: VALIDATE")

# After testing is done, uncomment to go live:
# facts.model_usecases.update_lifecycle(
#     model_usecase_id=MODEL_USECASE_ID, version_id=VERSION_ID,
#     catalog_id=GOVERNANCE_CATALOG_ID, state="operate"
# )
# print("Phase: OPERATE")

print("\n>>> Update config.py:")
print(f"    MODEL_USECASE_ID = {repr(MODEL_USECASE_ID)}")
print(f"    VERSION_ID       = {repr(VERSION_ID)}")
