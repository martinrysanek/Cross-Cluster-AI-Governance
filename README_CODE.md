# GenAI Cross-Cluster Governance — Simple Guide

**CP4D 5.3.1 / watsonx 2.3.1**

ClusterWorkload = watsonx.ai Studio + WML (no governance)
ClusterGovernance = watsonx.governance (central)
Connection = Direct Connection (HTTPS)

---

## What This Does

```
ClusterWorkload                          ClusterGovernance
─────────────────────                    ─────────────────────────────────
Prompt Lab                               watsonx.governance
  └─ Prompt Template                       ├─ Service Provider  ←── points to ClusterWorkload WML
       └─ WML Deployment  ◄───────────────  ├─ Subscription      ←── binds deployment to monitoring
            /text/generation               ├─ LLM Monitor       ←── token usage, faithfulness, PII
                  ▲                        └─ AI Factsheet       ←── lifecycle: Develop→Validate→Operate
                  │
Your App ─────────┘
    │
    └──► payload log ──────────────────► ClusterGovernance data mart
```

---

## Install SDKs (workstation only)

```bash
pip install ibm-watsonx-ai==1.1.15
pip install ibm-watson-openscale==3.0.35
pip install ibm-aigov-facts-client==3.1.1
```

---

## Files

| File | What it does |
|---|---|
| [`config.py`](config.py) | All credentials and IDs in one place |
| [`step1_deploy_prompt.py`](step1_deploy_prompt.py) | Deploy prompt template on ClusterWorkload |
| [`step2_governance_setup.py`](step2_governance_setup.py) | Register deployment on ClusterGovernance |
| [`step3_factsheet.py`](step3_factsheet.py) | Create AI Factsheet use case + lifecycle phases |
| [`step4_score_and_log.py`](step4_score_and_log.py) | Score prompts + log payloads to ClusterGovernance |
| [`step5_evaluate.py`](step5_evaluate.py) | Run LLM quality evaluation + print metrics |

Run in order: `step1` → `step2` → `step3` → `step4` → `step5`
