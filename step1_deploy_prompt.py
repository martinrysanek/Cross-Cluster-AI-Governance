# step1_deploy_prompt.py
# Deploy a Prompt Template on ClusterWorkload via WML.
# Run this ONCE. Copy the printed IDs into config.py.

from ibm_watsonx_ai import APIClient
from config import WML_CREDENTIALS, WORKLOAD_SPACE_ID

client = APIClient(credentials=WML_CREDENTIALS, space_id=WORKLOAD_SPACE_ID)

# ── 1. Store the prompt template ──────────────────────────────────
stored = client.repository.store_model(
    model=None,
    meta_props={
        client.repository.ModelMetaNames.NAME: "financial-qa-prompt-v1",
        client.repository.ModelMetaNames.TYPE: "prompt_template",
        client.repository.ModelMetaNames.DESCRIPTION: "Financial QA prompt template",
        client.repository.ModelMetaNames.PROMPT_TEMPLATE: {
            "model_id": "ibm/granite-3-8b-instruct",
            "instruction": (
                "<|system|>\n"
                "You are a helpful assistant. Answer using only the context below.\n"
                "<|user|>\n"
                "Context: {context}\n"
                "Question: {question}\n"
                "<|assistant|>"
            ),
            "input_variables": ["context", "question"],
            "parameters": {
                "decoding_method": "greedy",
                "max_new_tokens": 256,
                "min_new_tokens": 5
            }
        }
    }
)
template_id = stored["metadata"]["id"]
print(f"Prompt Template ID: {template_id}")

# ── 2. Deploy the prompt template ─────────────────────────────────
deployment = client.deployments.create(
    artifact_uid=template_id,
    meta_props={
        client.deployments.ConfigurationMetaNames.NAME: "financial-qa-deployment",
        client.deployments.ConfigurationMetaNames.ONLINE: {}
    }
)

deployment_id = deployment["metadata"]["id"]
scoring_url   = deployment["entity"]["status"]["online_url"]["url"]

print(f"\nDeployment ID : {deployment_id}")
print(f"Scoring URL   : {scoring_url}")
print("\n>>> Update config.py: DEPLOYMENT_ID =", repr(deployment_id))
