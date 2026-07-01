# 03 — Prompt Lab Setup on ClusterWorkload

## Overview

This section covers:
1. Creating a prompt template in **watsonx.ai Studio Prompt Lab**
2. Saving the prompt template to a **Deployment Space**
3. Deploying the prompt template via **WML** to expose a scoring endpoint

All actions in this section happen on **ClusterWorkload**.

> **SDK note (CP4D 5.3.1 / watsonx 2.3.1):** The `ibm-watson-machine-learning` package is
> deprecated. All WML interactions now use `ibm-watsonx-ai` with the `Credentials` object.

---

## Step 3.1 — Create a Prompt Template in Prompt Lab (UI)

1. Log into CP4D on **ClusterWorkload**:
   `https://cpd-cpd.apps.cluster-workload.example.com`

2. Open **watsonx.ai Studio** → Open or create a project.

3. Click **New asset → Prompt Lab** (or **Prompt template editor**).

4. Configure the prompt:

   | Field | Example Value |
   |---|---|
   | **Model** | `ibm/granite-3-8b-instruct` |
   | **Task** | Question Answering / Summarization / Generation |
   | **Decoding** | Greedy |
   | **Max tokens** | 512 |
   | **Min tokens** | 10 |

5. Define your prompt with **input variables** using `{variable_name}` syntax:

   ```
   <|system|>
   You are a helpful assistant that answers questions about financial products.
   Only use the information provided in the context. If the answer is not in
   the context, say "I don't know".
   <|user|>
   CONTEXT:
   {context}

   QUESTION:
   {question}
   <|assistant|>
   ```

6. Test the prompt interactively with sample values.

7. Click **Save** → **Save as prompt template**.
   - Name: `financial-qa-prompt-v1`
   - Description: `Question answering over financial product documentation`

---

## Step 3.2 — Save Prompt Template to Deployment Space (UI)

1. Open the saved prompt template in your project.
2. Click the **three-dot menu (⋮)** → **Promote to space**.
3. Select your deployment space (e.g., `GenAI-Production-Space`).
4. Click **Promote**.

The prompt template is now available in the deployment space.

---

## Step 3.3 — Deploy the Prompt Template via WML (Python)

```python
# file: 03_deploy_prompt_template.py
# CP4D 5.3.1 / watsonx 2.3.1 — uses ibm-watsonx-ai SDK
from ibm_watsonx_ai import APIClient
from config import WML_CREDENTIALS, WORKLOAD_SPACE_ID

# ── Connect to WML on ClusterWorkload ──────────────────────────────
wml_client = APIClient(credentials=WML_CREDENTIALS, space_id=WORKLOAD_SPACE_ID)

# ── List available prompt templates in the space ───────────────────
print("Available Prompt Templates:")
assets = wml_client.repository.get_model_details()
for asset in assets.get("resources", []):
    if asset["entity"].get("type") == "prompt_template":
        print(f"  ID: {asset['metadata']['id']}  Name: {asset['metadata']['name']}")

# ── Store the prompt template (if not already stored from UI) ──────
# Skip this block if the template was promoted via UI (Step 3.2)
prompt_template_meta = {
    wml_client.repository.ModelMetaNames.NAME: "financial-qa-prompt-v1",
    wml_client.repository.ModelMetaNames.TYPE: "prompt_template",
    wml_client.repository.ModelMetaNames.DESCRIPTION:
        "Question answering over financial product documentation",
    wml_client.repository.ModelMetaNames.PROMPT_TEMPLATE: {
        "model_id": "ibm/granite-3-8b-instruct",
        "input_prefix": "",
        "input_suffix": "",
        "instruction": (
            "<|system|>\n"
            "You are a helpful assistant that answers questions about financial products.\n"
            "Only use the information provided in the context. "
            "If the answer is not in the context, say \"I don't know\".\n"
            "<|user|>\n"
            "CONTEXT:\n{context}\n\n"
            "QUESTION:\n{question}\n"
            "<|assistant|>"
        ),
        "input_variables": ["context", "question"],
        "parameters": {
            "decoding_method": "greedy",
            "max_new_tokens":  512,
            "min_new_tokens":  10,
            "repetition_penalty": 1.05
        }
    }
}

stored = wml_client.repository.store_model(
    model=None,          # No model artifact for prompt templates
    meta_props=prompt_template_meta
)
PROMPT_TEMPLATE_ID = stored["metadata"]["id"]
print(f"\nPrompt Template ID: {PROMPT_TEMPLATE_ID}")

# ── Deploy the prompt template ──────────────────────────────────────
deployment_meta = {
    wml_client.deployments.ConfigurationMetaNames.NAME:
        "financial-qa-prompt-v1-deployment",
    wml_client.deployments.ConfigurationMetaNames.DESCRIPTION:
        "Production deployment of financial QA prompt template",
    wml_client.deployments.ConfigurationMetaNames.ONLINE: {}
}

deployment = wml_client.deployments.create(
    artifact_uid=PROMPT_TEMPLATE_ID,
    meta_props=deployment_meta
)

DEPLOYMENT_ID = deployment["metadata"]["id"]
SCORING_URL   = deployment["entity"]["status"]["online_url"]["url"]

print(f"Deployment ID : {DEPLOYMENT_ID}")
print(f"Scoring URL   : {SCORING_URL}")

# ── Save IDs to config (update config.py manually or via script) ───
print("\nUpdate config.py with:")
print(f"  PROMPT_TEMPLATE_ID = '{PROMPT_TEMPLATE_ID}'")
print(f"  DEPLOYMENT_ID      = '{DEPLOYMENT_ID}'")
print(f"  SCORING_URL        = '{SCORING_URL}'")
```

---

## Step 3.4 — Test the Prompt Template Deployment

```python
# file: 03_test_prompt_deployment.py
# CP4D 5.3.1 / watsonx 2.3.1
import requests
from ibm_watsonx_ai import APIClient
from config import WML_CREDENTIALS, WORKLOAD_SPACE_ID, DEPLOYMENT_ID

wml_client = APIClient(credentials=WML_CREDENTIALS, space_id=WORKLOAD_SPACE_ID)

# Generate a Bearer token for direct HTTP calls
token = wml_client.service_instance.get_token()

# ── Score (call the prompt template with variable values) ───────────
SCORING_PAYLOAD = {
    "parameters": {
        "prompt_variables": {
            "context": (
                "The IBM Premier Savings Account offers an annual interest rate of 4.5% "
                "for balances above $10,000. Withdrawals are limited to 6 per month."
            ),
            "question": "What is the interest rate for the Premier Savings Account?"
        }
    }
}

headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type":  "application/json"
}

response = requests.post(
    f"{WML_CREDENTIALS.url}/ml/v1/deployments/{DEPLOYMENT_ID}/text/generation",
    json=SCORING_PAYLOAD,
    headers=headers,
    verify=True   # Use path to CA bundle: verify="/path/to/workload-ca.crt"
)

result = response.json()
print("Generated text:", result["results"][0]["generated_text"])
print("Input token count:", result["results"][0]["input_token_count"])
print("Generated token count:", result["results"][0]["generated_token_count"])
print("Stop reason:", result["results"][0]["stop_reason"])
```

### Expected Output

```
Generated text: The IBM Premier Savings Account offers an annual interest rate of 4.5%.
Input token count: 95
Generated token count: 17
Stop reason: eos_token
```

---

## Step 3.5 — Alternative: Score via ibm-watsonx-ai ModelInference

The `ibm-watsonx-ai` SDK provides a higher-level `ModelInference` class that simplifies
prompt template scoring without manual HTTP calls:

```python
# file: 03_score_via_model_inference.py
# CP4D 5.3.1 / watsonx 2.3.1
from ibm_watsonx_ai.foundation_models import ModelInference
from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
from config import WML_CREDENTIALS, WORKLOAD_SPACE_ID, DEPLOYMENT_ID

model = ModelInference(
    deployment_id=DEPLOYMENT_ID,
    credentials=WML_CREDENTIALS,
    space_id=WORKLOAD_SPACE_ID
)

response = model.generate(
    prompt="",   # Prompt variables are passed via params for prompt templates
    params={
        GenParams.PROMPT_VARIABLES: {
            "context": (
                "The IBM Premier Savings Account offers an annual interest rate of 4.5% "
                "for balances above $10,000. Withdrawals are limited to 6 per month."
            ),
            "question": "What is the interest rate for the Premier Savings Account?"
        }
    }
)

print("Generated text:", response["results"][0]["generated_text"])
print("Input token count:", response["results"][0]["input_token_count"])
print("Generated token count:", response["results"][0]["generated_token_count"])
```

---

## Summary of ClusterWorkload Artefacts Created

| Artefact | ID Variable | Description |
|---|---|---|
| Prompt Template | `PROMPT_TEMPLATE_ID` | Saved prompt with `{context}` and `{question}` variables; model `ibm/granite-3-8b-instruct` |
| WML Deployment | `DEPLOYMENT_ID` | Online deployment exposing `/ml/v1/deployments/{id}/text/generation` |
| Scoring URL | `SCORING_URL` | Full endpoint URL for inference calls |

Proceed to [04-governance-setup.md](04-governance-setup.md) to register this deployment
on ClusterGovernance.
