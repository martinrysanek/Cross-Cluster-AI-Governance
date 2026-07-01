# step5_evaluate.py
# Enable LLM Monitor, trigger evaluation, print quality metrics + token usage.
# Run after step4 (needs at least 50 payload records for a full evaluation run).

import time
from ibm_watson_openscale import APIClient as WOSClient
from ibm_watson_openscale.supporting_classes.enums import TargetTypes
from config import GOVERNANCE_CREDENTIALS, DATA_MART_ID, SUBSCRIPTION_ID

wos = WOSClient(service_credentials=GOVERNANCE_CREDENTIALS)

# ── 1. Enable LLM Monitor ─────────────────────────────────────────
wos.monitor_instances.create(
    data_mart_id=DATA_MART_ID,
    background_mode=False,
    monitor_definition_id="genai_quality",
    target={"target_type": TargetTypes.SUBSCRIPTION, "target_id": SUBSCRIPTION_ID},
    parameters={
        "metrics": [
            {"metric_id": "faithfulness",         "lower_limit": 0.80},
            {"metric_id": "answer_relevance",     "lower_limit": 0.75},
            {"metric_id": "context_relevance",    "lower_limit": 0.75},
            {"metric_id": "pii_detected",         "upper_limit": 0.00},
            {"metric_id": "hate_speech_detected", "upper_limit": 0.00},
            {"metric_id": "avg_input_token_count",  "upper_limit": 800},
            {"metric_id": "avg_output_token_count", "upper_limit": 600},
        ],
        "min_sample_size":     50,
        "evaluation_model_id": "ibm/granite-3-8b-instruct"
    }
)
print("LLM Monitor enabled.")

# ── 2. Find monitor instance ──────────────────────────────────────
instances = wos.monitor_instances.list(data_mart_id=DATA_MART_ID).result.monitor_instances
monitor_id = next(
    m.metadata.id for m in instances
    if m.entity.monitor_definition_id == "genai_quality"
    and m.entity.target.target_id == SUBSCRIPTION_ID
)

# ── 3. Trigger evaluation run ─────────────────────────────────────
print("Running evaluation...")
run = wos.monitor_instances.run_evaluation(
    monitor_instance_id=monitor_id,
    triggered_by="manual",
    background_mode=False
).result

if run.entity.status.state == "running":
    for _ in range(30):
        time.sleep(10)
        state = wos.monitor_instances.get_run_details(
            monitor_instance_id=monitor_id,
            monitoring_run_id=run.metadata.id
        ).result.entity.status.state
        print(f"  {state}")
        if state in ("finished", "error"):
            break

# ── 4. Print quality metrics ──────────────────────────────────────
metrics = wos.monitor_instances.measurements.query(
    target_id=SUBSCRIPTION_ID,
    target_type="subscription",
    monitor_definition_id="genai_quality"
).result

LIMITS = {
    "faithfulness":           (">=", 0.80),
    "answer_relevance":       (">=", 0.75),
    "context_relevance":      (">=", 0.75),
    "pii_detected":           ("<=", 0.00),
    "hate_speech_detected":   ("<=", 0.00),
    "avg_input_token_count":  ("<=", 800),
    "avg_output_token_count": ("<=", 600),
}

print("\n" + "=" * 56)
print("LLM Quality Metrics — ibm/granite-3-8b-instruct")
print("=" * 56)
for dp in metrics.data_points:
    mid = dp.entity.metric_type
    val = dp.entity.value
    if mid in LIMITS:
        op, limit = LIMITS[mid]
        ok = (val >= limit) if op == ">=" else (val <= limit)
        flag = "PASS" if ok else "ALERT"
        print(f"  {mid:<32} {val:>7.4f}  [{flag}  {op}{limit}]")
    else:
        print(f"  {mid:<32} {val:>7.4f}")

# ── 5. Print token usage summary ─────────────────────────────────
payload_ds_id = wos.data_sets.list(
    target_target_id=SUBSCRIPTION_ID,
    target_target_type=TargetTypes.SUBSCRIPTION,
    type="payload_logging"
).result.data_sets[0].metadata.id

records = wos.data_sets.get_records(
    data_set_id=payload_ds_id, limit=1000
).result.records

total_in = total_out = 0
for rec in records:
    m = rec.get("metadata", {})
    total_in  += m.get("input_token_count",     0)
    total_out += m.get("generated_token_count", 0)

print(f"\n  Total requests   : {len(records)}")
print(f"  Total in tokens  : {total_in:,}")
print(f"  Total out tokens : {total_out:,}")
print(f"  Total tokens     : {total_in + total_out:,}")
