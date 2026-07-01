# step4_score_and_log.py
# Score prompts on ClusterWorkload, log payloads to ClusterGovernance.
# Run this repeatedly as your application makes LLM calls.

import uuid, datetime, time
from ibm_watsonx_ai.foundation_models import ModelInference
from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
from ibm_watson_openscale import APIClient as WOSClient
from ibm_watson_openscale.supporting_classes import PayloadRecord
from ibm_watson_openscale.supporting_classes.enums import TargetTypes
from config import (
    WML_CREDENTIALS, WORKLOAD_SPACE_ID, DEPLOYMENT_ID,
    GOVERNANCE_CREDENTIALS, SUBSCRIPTION_ID
)

# ── Set up clients ────────────────────────────────────────────────
model = ModelInference(
    deployment_id=DEPLOYMENT_ID,
    credentials=WML_CREDENTIALS,
    space_id=WORKLOAD_SPACE_ID
)

wos = WOSClient(service_credentials=GOVERNANCE_CREDENTIALS)

# Enable payload logging (safe to call multiple times)
wos.subscriptions.payload_logging.enable(
    subscription_id=SUBSCRIPTION_ID,
    dynamic_schema_update=True
)

# Get payload dataset ID
payload_ds_id = wos.data_sets.list(
    target_target_id=SUBSCRIPTION_ID,
    target_target_type=TargetTypes.SUBSCRIPTION,
    type="payload_logging"
).result.data_sets[0].metadata.id


def score_and_log(context: str, question: str) -> str:
    """Score one prompt and log it to ClusterGovernance. Returns generated text."""
    tx_id = str(uuid.uuid4())

    # [1] Score on ClusterWorkload
    t0 = time.monotonic()
    result = model.generate(
        prompt="",
        params={GenParams.PROMPT_VARIABLES: {"context": context, "question": question}}
    )
    latency_ms = (time.monotonic() - t0) * 1000

    r         = result["results"][0]
    answer    = r["generated_text"]
    in_tok    = r["input_token_count"]
    out_tok   = r["generated_token_count"]

    # [2] Log to ClusterGovernance
    wos.data_sets.store_records(
        data_set_id=payload_ds_id,
        request_body=[PayloadRecord(
            scoring_id=tx_id,
            request={"fields": ["context", "question"], "values": [[context, question]]},
            response={"fields": ["answer"],             "values": [[answer]]},
            response_time=latency_ms,
            metadata={
                "model_id":              "ibm/granite-3-8b-instruct",
                "input_token_count":     in_tok,
                "generated_token_count": out_tok,
                "total_token_count":     in_tok + out_tok,
                "timestamp":             datetime.datetime.utcnow().isoformat() + "Z"
            }
        )],
        background_mode=True
    )

    print(f"[{tx_id[:8]}] in={in_tok} out={out_tok} lat={latency_ms:.0f}ms")
    print(f"  Q: {question}")
    print(f"  A: {answer.strip()}\n")
    return answer


# ── Run 5 sample prompts ──────────────────────────────────────────
SAMPLES = [
    ("The IBM Premier Savings Account pays 4.5% interest for balances above $10,000.",
     "What is the interest rate for balances above $10,000?"),

    ("Term deposits lock funds for 3, 6, or 12 months. Early withdrawal penalty is 0.5%.",
     "What is the early withdrawal penalty for a term deposit?"),

    ("Overdraft protection transfers from savings to checking for a $5 fee per transfer.",
     "How much does each overdraft transfer cost?"),

    ("Investment accounts require a $5,000 minimum. Management fee is 0.75% annually.",
     "What is the annual management fee for investment accounts?"),

    ("Personal loans up to $50,000 are available at 6.9%–14.9% APR for 1–5 year terms.",
     "What is the maximum personal loan amount?"),
]

for context, question in SAMPLES:
    score_and_log(context, question)

print("All 5 samples scored and logged to ClusterGovernance.")
