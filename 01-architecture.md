# 01 — Architecture

## High-Level Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                   ClusterWorkload                           │
│                                                             │
│  ┌──────────────────────┐   ┌───────────────────────────┐  │
│  │  watsonx.ai Studio   │   │  watsonx.ai Runtime (WML) │  │
│  │                      │   │                           │  │
│  │  ┌────────────────┐  │   │  ┌─────────────────────┐  │  │
│  │  │  Prompt Lab    │──┼───┼─▶│  Prompt Template    │  │  │
│  │  │  (experiment)  │  │   │  │  Deployment         │  │  │
│  │  └────────────────┘  │   │  │  /ml/v1/text/       │  │  │
│  │                      │   │  │  generation         │  │  │
│  └──────────────────────┘   │  └─────────────────────┘  │  │
│                             └───────────────────────────┘  │
└────────────────────────────────┬────────────────────────────┘
                                 │
                    Direct Connection (CP4D cross-cluster)
                    HTTPS — ClusterGovernance → ClusterWorkload
                                 │
┌────────────────────────────────▼────────────────────────────┐
│                   ClusterGovernance                         │
│                                                             │
│  ┌─────────────────┐  ┌────────────────┐  ┌─────────────┐  │
│  │  AI Factsheets  │  │  OpenScale     │  │  OpenPages  │  │
│  │  (Model Use     │  │  (Watson       │  │  (Risk &    │  │
│  │   Case Registry)│  │   OpenScale /  │  │   Compliance│  │
│  │                 │  │   WOS)         │  │   Mgmt)     │  │
│  └────────┬────────┘  └───────┬────────┘  └─────────────┘  │
│           │                   │                             │
│  ┌────────▼───────────────────▼──────────────────────────┐  │
│  │           watsonx.governance Central Hub              │  │
│  │  - Service Provider (points to ClusterWorkload WML)   │  │
│  │  - Subscription (per Prompt Template deployment)      │  │
│  │  - LLM Monitor (token usage, faithfulness, PII, etc.) │  │
│  │  - Model Use Case (lifecycle phases)                  │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Component Roles

### ClusterWorkload

| Component | Purpose |
|---|---|
| **watsonx.ai Studio / Prompt Lab** | Authors prompt templates; experiments with foundation models (e.g., `ibm/granite-3-8b-instruct`) |
| **WML (watsonx.ai Runtime)** | Deploys saved prompt templates as REST endpoints; handles LLM inference requests |
| **Prompt Template Deployment** | Exposes a `/ml/v1/deployments/{id}/text/generation` scoring endpoint; accepts `{parameters}` and returns generated text |

### ClusterGovernance

| Component | Purpose |
|---|---|
| **Service Provider** | References ClusterWorkload's WML instance; enables ClusterGovernance to discover remote deployments |
| **Subscription** | Binds a specific Prompt Template deployment to the governance data mart |
| **LLM Monitor** | Collects prompt/response payloads; computes token usage, latency, PII detection, faithfulness, hate/abuse |
| **AI Factsheets (Model Use Case)** | Tracks lifecycle phases: *Develop → Validate → Operate*; stores model facts automatically |
| **Watson OpenPages** | Optional: maps governance findings to regulatory controls and risk workflows |

## Data Flows

### 1. Scoring Flow (Application → ClusterWorkload)
```
Application ──► POST /ml/v1/text/generation  ──► WML on ClusterWorkload
                                                        │
                                                        ▼
                                               Foundation Model (LLM)
                                                        │
                                                        ▼
Application ◄── Generated text response ◄──────────────┘
```

### 2. Payload Logging Flow (Application → ClusterGovernance)
```
Application ──► wos_client.data_sets.store_records()
                        │
                        ▼
               ClusterGovernance Data Mart
               (payload log: prompt + response + metadata)
```

### 3. Evaluation Flow (ClusterGovernance → ClusterWorkload)
```
ClusterGovernance LLM Monitor
        │
        ├──► Re-scores samples via Direct Connection ──► WML on ClusterWorkload
        │                                                        │
        │◄───────────────── responses ───────────────────────────┘
        │
        └──► Computes: token count, latency, faithfulness, PII, sentiment
             Updates AI Factsheet with metric snapshots
```

## Key Design Decisions

1. **No agent on ClusterWorkload** — The payload logging SDK call is made by the
   consuming application (or a pipeline), not by any agent running on ClusterWorkload.
2. **Pull-based evaluation** — ClusterGovernance pulls data from ClusterWorkload on a
   schedule; ClusterWorkload does not push anything except what the application logs.
3. **Single Service Provider, multiple Subscriptions** — One Service Provider per WML
   instance; one Subscription per Prompt Template deployment.
4. **Lifecycle phases in AI Factsheet** — The use case progresses through phases
   (*Develop → Validate → Operate*) tracked centrally on ClusterGovernance,
   independent of where the model runs.
