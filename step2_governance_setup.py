# step2_governance_setup.py
# Register the remote WML deployment on ClusterGovernance.
# Creates: Service Provider → Subscription
# Run ONCE. Copy the printed IDs into config.py.

from ibm_watson_openscale import APIClient as WOSClient
from ibm_watson_openscale.supporting_classes.enums import (
    ServiceTypes, OperationalSpaceTypes, ProblemType, InputDataType
)
from config import GOVERNANCE_CREDENTIALS, WML_CREDENTIALS, WORKLOAD_SPACE_ID, DEPLOYMENT_ID

wos = WOSClient(service_credentials=GOVERNANCE_CREDENTIALS)

# ── 1. Get Data Mart ID ───────────────────────────────────────────
DATA_MART_ID = wos.data_marts.list().result.data_marts[0].metadata.id
print(f"Data Mart ID: {DATA_MART_ID}")

# ── 2. Create Service Provider (points to ClusterWorkload WML) ────
sp = wos.service_providers.add(
    name="ClusterWorkload-WML",
    description="Remote WML on ClusterWorkload — no governance installed there",
    service_type=ServiceTypes.WATSON_MACHINE_LEARNING,
    operational_space_id=OperationalSpaceTypes.PRODUCTION,
    credentials={
        "url":      WML_CREDENTIALS.url,
        "username": WML_CREDENTIALS.username,
        "api_key":  WML_CREDENTIALS.api_key
    },
    background_mode=False
).result
SERVICE_PROVIDER_ID = sp.metadata.id
print(f"Service Provider ID: {SERVICE_PROVIDER_ID}")

# ── 3. Discover the deployment on ClusterWorkload ─────────────────
assets = wos.service_providers.list_assets(
    service_provider_id=SERVICE_PROVIDER_ID,
    deployment_space_id=WORKLOAD_SPACE_ID
).result.resources

target = next(a for a in assets if a["metadata"]["id"] == DEPLOYMENT_ID)
ASSET_ID    = target["entity"]["asset"]["asset_id"]
SCORING_URL = target["entity"]["status"]["online_url"]["url"]
print(f"Asset ID: {ASSET_ID}")

# ── 4. Create Subscription ────────────────────────────────────────
sub = wos.subscriptions.add(
    data_mart_id=DATA_MART_ID,
    service_provider_id=SERVICE_PROVIDER_ID,
    asset={
        "asset_id":     ASSET_ID,
        "asset_type":   "prompt_template",
        "name":         "financial-qa-prompt-v1",
        "url":          SCORING_URL,
        "problem_type": ProblemType.TEXT_GENERATION
    },
    deployment={
        "deployment_id":    DEPLOYMENT_ID,
        "deployment_type":  "online",
        "name":             "financial-qa-deployment",
        "url":              SCORING_URL,
        "scoring_endpoint": {"url": SCORING_URL}
    },
    asset_properties={
        "problem_type":     ProblemType.TEXT_GENERATION,
        "input_data_type":  InputDataType.UNSTRUCTURED_TEXT,
        "model_id":         "ibm/granite-3-8b-instruct",
        "prompt_variables": ["context", "question"]
    },
    background_mode=False
).result
SUBSCRIPTION_ID = sub.metadata.id
print(f"Subscription ID: {SUBSCRIPTION_ID}")

print("\n>>> Update config.py:")
print(f"    DATA_MART_ID        = {repr(DATA_MART_ID)}")
print(f"    SERVICE_PROVIDER_ID = {repr(SERVICE_PROVIDER_ID)}")
print(f"    SUBSCRIPTION_ID     = {repr(SUBSCRIPTION_ID)}")
