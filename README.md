# IBM watsonx.governance — GenAI Cross-Cluster Governance Guide

## Overview

This guide describes how to implement **centralized GenAI governance** for an AI workload
running on a separate cluster (**ClusterWorkload**), governed from a dedicated
**ClusterGovernance** cluster using IBM watsonx.governance — with **no governance software
installed on ClusterWorkload**.

## Scenario

| Cluster | Software Installed | Role |
|---|---|---|
| **ClusterWorkload** | watsonx.ai Studio, watsonx.ai Runtime (WML) | Hosts GenAI workloads, Prompt Lab prompts, LLM deployments |
| **ClusterGovernance** | watsonx.governance (incl. AI Factsheets, OpenScale/Watson OpenPages) | Central governance, monitoring, risk & compliance |

- **No** AI Factsheet, **no** watsonx.governance components on ClusterWorkload.
- Clusters are connected via a **Direct Connection** (IBM Cloud Pak for Data cross-cluster).
- The governance lifecycle (use case tracking, model evaluation, LLM monitoring) is driven
  entirely **from ClusterGovernance**.

## Use Case

> A prompt-based GenAI application is built in **watsonx.ai Studio Prompt Lab** on
> ClusterWorkload. The prompt is saved, versioned, and deployed as a **Prompt Template
> deployment** via WML. ClusterGovernance tracks the entire lifecycle — from experimentation
> to production — collects prompt payloads, monitors LLM usage (token counts, latency,
> model versions), and enforces governance thresholds.

## Document Structure

| File | Description |
|---|---|
| [01-architecture.md](01-architecture.md) | Architecture diagram and component roles |
| [02-prerequisites.md](02-prerequisites.md) | Prerequisites, credentials, network setup |
| [03-prompt-lab-setup.md](03-prompt-lab-setup.md) | Creating and deploying a Prompt Template on ClusterWorkload |
| [04-governance-setup.md](04-governance-setup.md) | Registering the deployment on ClusterGovernance (Service Provider, Subscription) |
| [05-factsheet-usecase.md](05-factsheet-usecase.md) | AI Factsheet / Model Use Case: tracking lifecycle phases |
| [06-llm-monitoring.md](06-llm-monitoring.md) | LLM monitoring — payload logging, token usage, quality metrics |
| [07-reference.md](07-reference.md) | Key IDs reference, SDK versions, troubleshooting |

## Quick Start

```bash
# 1. Install required Python SDKs (on your workstation / pipeline runner)
pip install ibm-watsonx-ai==1.1.15           # Unified watsonx.ai SDK (replaces ibm-watson-machine-learning)
pip install ibm-watson-openscale==3.0.35     # Watson OpenScale / WOS monitoring client
pip install ibm-aigov-facts-client==3.1.1    # AI Factsheets client
pip install requests==2.32.3                 # HTTP calls (payload logging)
pip install pandas==2.2.2                    # Data handling
```

Follow the guides in order: `01` → `02` → `03` → `04` → `05` → `06`.

---

*IBM Cloud Pak for Data version: **5.3.1** | watsonx version: **2.3.1** | watsonx.governance version: **5.3.1***
