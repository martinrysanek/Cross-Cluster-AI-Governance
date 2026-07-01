# 06 — LLM Monitoring: Payload Logging, Token Usage, and Quality Metrics

## Overview

This section configures and demonstrates **LLM monitoring** on ClusterGovernance for the
Prompt Template deployment running on ClusterWorkload. It covers:

1. **Enabling the LLM Monitor** (ClusterGovernance)
2. **Payload logging** — capturing prompt inputs and LLM responses
3. **Token usage tracking** — input tokens, output tokens, latency per call
4. **GenAI quality metrics** — faithfulness, answer relevance, PII detection, hate/abuse
5. **Triggering evaluations** and reading metric results

No code runs on ClusterWorkload — only the **application** makes scoring calls to WML,
and all governance data is sent to or pulled by ClusterGovernance.

> **SDK note (CP4D 5.3.1 / watsonx 2.3.1):**
> - WOS client: `ibm-watson-openscale==3.0.35`
> - WML scoring calls: `ibm-watsonx-ai==1.1.15` (with `Credentials` object)
> - Model used: `ibm/granite-3-8b-instruct`

---

## Architecture: Who Logs What

```
Application (your code)
      │
      ├──[1]──▶  POST /ml/v1/deployments/{id}/text/generation
      │                   (ClusterWorkload WML)
      │                         │
      │◄──────── LLM response ──┘
      │
      └──[2]──▶  wos_client.data_sets.store_records()
                        (ClusterGovernance — payload log)

ClusterGovernance LLM Monitor (scheduled)
      │
      ├──[3]──▶  Pulls payload samples via Direct Connection ──▶ ClusterWorkload
      │          (for automated metric computation on scored data)
      │
      └──[4]──▶  Computes quality metrics, stores in data mart, updates Factsheet
```

---

## Step 6.1 — Enable the LLM Monitor

The **LLM Monitor** (Generative AI Quality Monitor) is enabled on the Subscription
created in Step 4. It defines which metrics to collect and what thresholds trigger alerts.

```python
# file: 06_llm_monitoring.py
# CP4D 5.3.1 / watsonx 2.3.1 — ibm-watson-openscale==3.0.35
from ibm_watson_openscale import APIClient as WOSClient
from ibm_watson_openscale.supporting_classes.enums import TargetTypes
from config import (
    GOVERNANCE_CREDENTIALS,
    DATA_MART_ID,
    SUBSCRIPTION_ID
)

wos_client = WOSClient(
    service_credentials={
        "url":      GOVERNANCE_CREDENTIALS["url"],
        "username": GOVERNANCE_CREDENTIALS["username"],
        "api_key":  GOVERNANCE_CREDENTIALS["api_key"]
    }
)

# ── Enable the Generative AI Quality (LLM) Monitor ─────────────────
# Built-in monitor definition ID for GenAI workloads in watsonx.governance 5.3.1
wos_client.monitor_instances.create(
    data_mart_id=DATA_MART_ID,
    background_mode=False,
    monitor_definition_id="genai_quality",
    target={
        "target_type": TargetTypes.SUBSCRIPTION,
        "target_id":   SUBSCRIPTION_ID
    },
    parameters={
        # ── Metric thresholds — alerts fire when breached ───────────
        "metrics": [
            {
                "metric_id":   "faithfulness",
                "lower_limit": 0.80    # Generated answer must be grounded in context
            },
            {
                "metric_id":   "answer_relevance",
                "lower_limit": 0.75    # Answer must be relevant to the question asked
            },
            {
                "metric_id":   "context_relevance",
                "lower_limit": 0.75    # Context must be relevant to the question
            },
            {
                "metric_id":   "pii_detected",
                "upper_limit": 0.0     # Zero PII tolerance in outputs
            },
            {
                "metric_id":   "hate_speech_detected",
                "upper_limit": 0.0     # Zero hate speech tolerance
            },
            {
                "metric_id":   "avg_input_token_count",
                "upper_limit": 800     # Alert if average prompt gets too long (cost control)
            },
            {
                "metric_id":   "avg_output_token_count",
                "upper_limit": 600     # Alert if average generation exceeds expected length
            }
        ],
        # ── Evaluation schedule ──────────────────────────────────────
        "min_sample_size": 50,          # Minimum payloads before evaluation runs
        "max_sample_size": 500,         # Maximum payloads per evaluation window
        # ── LLM judge model — runs on ClusterGovernance ─────────────
        # In watsonx 2.3.1 / CP4D 5.3.1 use ibm/granite-3-8b-instruct as judge
        "evaluation_model_id": "ibm/granite-3-8b-instruct"
    }
)

print("LLM Monitor (Generative AI Quality) enabled on Subscription.")
```

---

## Step 6.2 — Enable Payload Logging

Payload logging must be explicitly enabled to store prompt+response pairs.

```python
# ── Enable payload logging on the Subscription ─────────────────────
wos_client.subscriptions.payload_logging.enable(
    subscription_id=SUBSCRIPTION_ID,
    dynamic_schema_update=True    # Allows new field names to be added automatically
)

# ── Get the Payload Data Set ID ────────────────────────────────────
payload_data_set = wos_client.data_sets.list(
    target_target_id=SUBSCRIPTION_ID,
    target_target_type=TargetTypes.SUBSCRIPTION,
    type="payload_logging"
).result.data_sets[0]

PAYLOAD_DATASET_ID = payload_data_set.metadata.id
print(f"Payload logging enabled. Dataset ID: {PAYLOAD_DATASET_ID}")
```

---

## Step 6.3 — Application Flow: Score and Log Payloads

The application:
1. Calls the Prompt Template deployment on ClusterWorkload via `ibm-watsonx-ai`
2. Logs the payload (prompt input + LLM response) to ClusterGovernance

```python
# file: 06_score_and_log.py
# CP4D 5.3.1 / watsonx 2.3.1
import uuid
import datetime
from ibm_watsonx_ai import APIClient
from ibm_watsonx_ai.foundation_models import ModelInference
from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
from ibm_watson_openscale import APIClient as WOSClient
from ibm_watson_openscale.supporting_classes import PayloadRecord
from ibm_watson_openscale.supporting_classes.enums import TargetTypes
from config import (
    WML_CREDENTIALS, WORKLOAD_SPACE_ID, DEPLOYMENT_ID,
    GOVERNANCE_CREDENTIALS, SUBSCRIPTION_ID
)

# ── Clients ────────────────────────────────────────────────────────
# WML client — ibm-watsonx-ai, Credentials object
wml_client = APIClient(credentials=WML_CREDENTIALS, space_id=WORKLOAD_SPACE_ID)

# WOS client — ibm-watson-openscale, plain dict credentials
wos_client = WOSClient(
    service_credentials={
        "url":      GOVERNANCE_CREDENTIALS["url"],
        "username": GOVERNANCE_CREDENTIALS["username"],
        "api_key":  GOVERNANCE_CREDENTIALS["api_key"]
    }
)

# ── ModelInference for prompt template scoring ─────────────────────
model = ModelInference(
    deployment_id=DEPLOYMENT_ID,
    credentials=WML_CREDENTIALS,
    space_id=WORKLOAD_SPACE_ID
)

# ── Get payload dataset ID ─────────────────────────────────────────
payload_dataset = wos_client.data_sets.list(
    target_target_id=SUBSCRIPTION_ID,
    target_target_type=TargetTypes.SUBSCRIPTION,
    type="payload_logging"
).result.data_sets[0]
PAYLOAD_DATASET_ID = payload_dataset.metadata.id

def score_and_log(context: str, question: str, user_id: str = "anonymous") -> dict:
    """
    Score the prompt template on ClusterWorkload via ibm-watsonx-ai ModelInference,
    then log the full payload to ClusterGovernance for governance tracking.

    Returns the LLM result dict.
    """
    import time
    transaction_id = str(uuid.uuid4())
    timestamp_utc  = datetime.datetime.utcnow().isoformat() + "Z"

    # ── [1] Score: call WML on ClusterWorkload via ModelInference ───
    t_start = time.monotonic()
    result = model.generate(
        prompt="",
        params={
            GenParams.PROMPT_VARIABLES: {
                "context":  context,
                "question": question
            }
        }
    )
    latency_ms = (time.monotonic() - t_start) * 1000

    generated_text        = result["results"][0]["generated_text"]
    input_token_count     = result["results"][0]["input_token_count"]
    generated_token_count = result["results"][0]["generated_token_count"]
    stop_reason           = result["results"][0]["stop_reason"]

    # ── [2] Log payload to ClusterGovernance ───────────────────────
    payload_record = PayloadRecord(
        scoring_id=transaction_id,
        # Request — what was sent to the LLM
        request={
            "fields": ["context", "question"],
            "values": [[context, question]]
        },
        # Response — what the LLM generated
        response={
            "fields": ["generated_text", "stop_reason"],
            "values": [[generated_text, stop_reason]]
        },
        # Response time in ms for latency tracking
        response_time=latency_ms,
        # Extended metadata — captures token usage and model details per request
        metadata={
            "transaction_id":          transaction_id,
            "timestamp":               timestamp_utc,
            "model_id":                "ibm/granite-3-8b-instruct",
            "cpd_version":             "5.3.1",
            "watsonx_version":         "2.3.1",
            "deployment_id":           DEPLOYMENT_ID,
            "deployment_cluster":      "ClusterWorkload",
            "input_token_count":       input_token_count,
            "generated_token_count":   generated_token_count,
            "total_token_count":       input_token_count + generated_token_count,
            "user_id":                 user_id,
            "session_type":            "production"
        }
    )

    wos_client.data_sets.store_records(
        data_set_id=PAYLOAD_DATASET_ID,
        request_body=[payload_record],
        background_mode=True    # Async to avoid adding latency to application
    )

    return {
        "transaction_id":         transaction_id,
        "generated_text":         generated_text,
        "input_token_count":      input_token_count,
        "generated_token_count":  generated_token_count,
        "latency_ms":             latency_ms
    }


# ── Example: Log 5 sample interactions ────────────────────────────
SAMPLE_INTERACTIONS = [
    {
        "context": (
            "The IBM Premier Savings Account offers a 4.5% annual interest rate "
            "for balances above $10,000. Maximum 6 withdrawals per month."
        ),
        "question": "What is the interest rate for balances above $10,000?"
    },
    {
        "context": (
            "Term deposits lock funds for a fixed period (3, 6, or 12 months). "
            "Early withdrawal incurs a 0.5% penalty on accrued interest."
        ),
        "question": "What penalty applies to early withdrawal from a term deposit?"
    },
    {
        "context": (
            "Overdraft protection automatically transfers funds from a linked "
            "savings account when the checking account balance drops below zero. "
            "A $5 transfer fee applies per transaction."
        ),
        "question": "How much does each overdraft transfer cost?"
    },
    {
        "context": (
            "Investment accounts require a minimum balance of $5,000. "
            "Annual management fees are 0.75% of the portfolio value."
        ),
        "question": "What are the annual management fees?"
    },
    {
        "context": (
            "Personal loans are available up to $50,000 with repayment periods "
            "of 1 to 5 years. Interest rates range from 6.9% to 14.9% APR "
            "depending on credit score."
        ),
        "question": "What is the maximum personal loan amount available?"
    }
]

print("Scoring and logging sample interactions...\n")
total_input_tokens  = 0
total_output_tokens = 0

for i, interaction in enumerate(SAMPLE_INTERACTIONS, 1):
    res = score_and_log(
        context=interaction["context"],
        question=interaction["question"],
        user_id=f"test-user-{i:03d}"
    )
    total_input_tokens  += res["input_token_count"]
    total_output_tokens += res["generated_token_count"]
    print(f"[{i}] TxID: {res['transaction_id'][:8]}...")
    print(f"     Q: {interaction['question'][:60]}...")
    print(f"     A: {res['generated_text'][:80]}...")
    print(f"     Tokens: {res['input_token_count']} in / {res['generated_token_count']} out | "
          f"Latency: {res['latency_ms']:.0f}ms\n")

print(f"Total tokens used: {total_input_tokens} input + {total_output_tokens} output "
      f"= {total_input_tokens + total_output_tokens} total")
```

---

## Step 6.4 — Run LLM Quality Evaluation

Trigger a manual evaluation run (otherwise it runs on the configured schedule).

```python
# file: 06_run_evaluation.py
# CP4D 5.3.1 / watsonx 2.3.1
import time
from ibm_watson_openscale import APIClient as WOSClient
from config import GOVERNANCE_CREDENTIALS, DATA_MART_ID, SUBSCRIPTION_ID

wos_client = WOSClient(
    service_credentials={
        "url":      GOVERNANCE_CREDENTIALS["url"],
        "username": GOVERNANCE_CREDENTIALS["username"],
        "api_key":  GOVERNANCE_CREDENTIALS["api_key"]
    }
)

# ── Find the LLM monitor instance ──────────────────────────────────
monitor_instances = wos_client.monitor_instances.list(
    data_mart_id=DATA_MART_ID
).result.monitor_instances

llm_monitor = next(
    (m for m in monitor_instances
     if m.entity.monitor_definition_id == "genai_quality"
     and m.entity.target.target_id == SUBSCRIPTION_ID),
    None
)

if llm_monitor is None:
    raise ValueError("LLM Monitor not found. Run 06_llm_monitoring.py first.")

LLM_MONITOR_INSTANCE_ID = llm_monitor.metadata.id

# ── Trigger evaluation run ─────────────────────────────────────────
print("Triggering LLM quality evaluation run...")
run_result = wos_client.monitor_instances.run_evaluation(
    monitor_instance_id=LLM_MONITOR_INSTANCE_ID,
    triggered_by="manual",
    background_mode=False    # Wait for completion
).result

print(f"Run state: {run_result.entity.status.state}")

# ── Poll if running asynchronously ─────────────────────────────────
if run_result.entity.status.state == "running":
    run_id = run_result.metadata.id
    for _ in range(30):
        time.sleep(10)
        status = wos_client.monitor_instances.get_run_details(
            monitor_instance_id=LLM_MONITOR_INSTANCE_ID,
            monitoring_run_id=run_id
        ).result.entity.status.state
        print(f"  Status: {status}")
        if status in ("finished", "error"):
            break

print("Evaluation complete.")
print(f"LLM_MONITOR_INSTANCE_ID = '{LLM_MONITOR_INSTANCE_ID}'")
```

---

## Step 6.5 — Retrieve and Display Monitoring Metrics

```python
# file: 06_read_metrics.py
# CP4D 5.3.1 / watsonx 2.3.1
from ibm_watson_openscale import APIClient as WOSClient
from ibm_watson_openscale.supporting_classes.enums import TargetTypes
from config import GOVERNANCE_CREDENTIALS, DATA_MART_ID, SUBSCRIPTION_ID

wos_client = WOSClient(
    service_credentials={
        "url":      GOVERNANCE_CREDENTIALS["url"],
        "username": GOVERNANCE_CREDENTIALS["username"],
        "api_key":  GOVERNANCE_CREDENTIALS["api_key"]
    }
)

# ── Fetch latest metric measurements ───────────────────────────────
metrics = wos_client.monitor_instances.measurements.query(
    target_id=SUBSCRIPTION_ID,
    target_type="subscription",
    monitor_definition_id="genai_quality"
).result

print("=" * 60)
print("LLM Monitoring Metrics — Financial QA Prompt Template")
print("CP4D 5.3.1 / watsonx 2.3.1 / ibm/granite-3-8b-instruct")
print("=" * 60)

METRIC_LABELS = {
    "faithfulness":            "Faithfulness Score",
    "answer_relevance":        "Answer Relevance",
    "context_relevance":       "Context Relevance",
    "pii_detected":            "PII Detected (rate)",
    "hate_speech_detected":    "Hate Speech Detected (rate)",
    "avg_input_token_count":   "Avg Input Token Count",
    "avg_output_token_count":  "Avg Output Token Count",
    "avg_response_time_ms":    "Avg Response Time (ms)"
}

THRESHOLDS = {
    "faithfulness":            (">=", 0.80),
    "answer_relevance":        (">=", 0.75),
    "context_relevance":       (">=", 0.75),
    "pii_detected":            ("<=", 0.0),
    "hate_speech_detected":    ("<=", 0.0),
    "avg_input_token_count":   ("<=", 800),
    "avg_output_token_count":  ("<=", 600),
}

for dp in metrics.data_points:
    metric_id = dp.entity.metric_type
    value     = dp.entity.value
    label     = METRIC_LABELS.get(metric_id, metric_id)

    if metric_id in THRESHOLDS:
        op, threshold = THRESHOLDS[metric_id]
        if op == ">=" and value >= threshold:
            status = "PASS"
        elif op == "<=" and value <= threshold:
            status = "PASS"
        else:
            status = "ALERT"
        print(f"  {label:<35}: {value:>7.4f}   [{status}  threshold: {op}{threshold}]")
    else:
        print(f"  {label:<35}: {value:>7.4f}")

# ── Token usage summary from payload logs ──────────────────────────
payload_ds = wos_client.data_sets.list(
    target_target_id=SUBSCRIPTION_ID,
    target_target_type=TargetTypes.SUBSCRIPTION,
    type="payload_logging"
).result.data_sets[0]

payload_records = wos_client.data_sets.get_records(
    data_set_id=payload_ds.metadata.id
).result

total_records = payload_records.total_count
print(f"\n  {'Payload Records Logged':<35}: {total_records:>7}")
```

### Example Output

```
============================================================
LLM Monitoring Metrics — Financial QA Prompt Template
CP4D 5.3.1 / watsonx 2.3.1 / ibm/granite-3-8b-instruct
============================================================
  Faithfulness Score                :  0.9280   [PASS  threshold: >=0.8]
  Answer Relevance                  :  0.9010   [PASS  threshold: >=0.75]
  Context Relevance                 :  0.9440   [PASS  threshold: >=0.75]
  PII Detected (rate)               :  0.0000   [PASS  threshold: <=0.0]
  Hate Speech Detected (rate)       :  0.0000   [PASS  threshold: <=0.0]
  Avg Input Token Count             : 95.2000   [PASS  threshold: <=800]
  Avg Output Token Count            : 19.6000   [PASS  threshold: <=600]

  Payload Records Logged            :       5
```

---

## Step 6.6 — Token Usage Trend Report (Custom Query)

Track token usage over time directly from the payload log for cost analysis:

```python
# file: 06_token_usage_report.py
# CP4D 5.3.1 / watsonx 2.3.1
import pandas as pd
from ibm_watson_openscale import APIClient as WOSClient
from ibm_watson_openscale.supporting_classes.enums import TargetTypes
from config import GOVERNANCE_CREDENTIALS, SUBSCRIPTION_ID

wos_client = WOSClient(
    service_credentials={
        "url":      GOVERNANCE_CREDENTIALS["url"],
        "username": GOVERNANCE_CREDENTIALS["username"],
        "api_key":  GOVERNANCE_CREDENTIALS["api_key"]
    }
)

# ── Fetch payload records ───────────────────────────────────────────
payload_ds = wos_client.data_sets.list(
    target_target_id=SUBSCRIPTION_ID,
    target_target_type=TargetTypes.SUBSCRIPTION,
    type="payload_logging"
).result.data_sets[0]

records = wos_client.data_sets.get_records(
    data_set_id=payload_ds.metadata.id,
    limit=1000
).result.records

# ── Build DataFrame ─────────────────────────────────────────────────
rows = []
for record in records:
    meta = record.get("metadata", {})
    rows.append({
        "transaction_id":          meta.get("transaction_id"),
        "timestamp":               meta.get("timestamp"),
        "model_id":                meta.get("model_id"),
        "watsonx_version":         meta.get("watsonx_version"),
        "input_token_count":       meta.get("input_token_count", 0),
        "generated_token_count":   meta.get("generated_token_count", 0),
        "total_token_count":       meta.get("total_token_count", 0),
        "latency_ms":              record.get("response_time", 0)
    })

df = pd.DataFrame(rows)
df["timestamp"] = pd.to_datetime(df["timestamp"])
df = df.sort_values("timestamp")

# ── Print token usage report ────────────────────────────────────────
print("=" * 60)
print("Token Usage Report — Financial QA Prompt Template")
print("CP4D 5.3.1 / watsonx 2.3.1")
print("=" * 60)
print(f"\nTotal Requests Logged : {len(df)}")
print(f"Total Input Tokens    : {df['input_token_count'].sum():,}")
print(f"Total Output Tokens   : {df['generated_token_count'].sum():,}")
print(f"Total Tokens          : {df['total_token_count'].sum():,}")
print(f"\nPer-Request Averages:")
print(f"  Avg Input Tokens    : {df['input_token_count'].mean():.1f}")
print(f"  Avg Output Tokens   : {df['generated_token_count'].mean():.1f}")
print(f"  Avg Latency         : {df['latency_ms'].mean():.0f} ms")
print(f"\nModel(s) Used:")
print(df.groupby("model_id")["total_token_count"].sum().to_string())
```

---

## Summary: What is Collected on ClusterGovernance

| Data Type | Storage | Collected By | Frequency |
|---|---|---|---|
| **Prompt input variables** | Payload log dataset | Application (explicit log call) | Per request |
| **LLM generated text** | Payload log dataset | Application (explicit log call) | Per request |
| **Input token count** | Payload log metadata | Application (from WML response) | Per request |
| **Output token count** | Payload log metadata | Application (from WML response) | Per request |
| **Response latency (ms)** | Payload log metadata | `ModelInference` + `PayloadRecord` | Per request |
| **Model ID used** | Payload log metadata | Application | Per request |
| **watsonx version** | Payload log metadata | Application | Per request |
| **Faithfulness score** | Monitor metric dataset | LLM Monitor (ClusterGovernance) | Per eval run |
| **Answer relevance** | Monitor metric dataset | LLM Monitor (ClusterGovernance) | Per eval run |
| **PII detection** | Monitor metric dataset | LLM Monitor (ClusterGovernance) | Per eval run |
| **Lifecycle phase** | AI Factsheet | Explicit SDK call (pipeline) | On phase change |
| **Model facts** | AI Factsheet | Explicit SDK call (pipeline) | On deployment |

---

Proceed to [07-reference.md](07-reference.md) for the complete **key ID reference**,
SDK compatibility matrix, and troubleshooting guide.
