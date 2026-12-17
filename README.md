# TextileOS

**AI-Powered Smart Textile Manufacturing, Business Intelligence & Dual-Modality (Text + Voice) Management System**

> **Project Type:** 3rd-Year B.Tech (AIML) Real-World Industrial Consultancy Project & IEEE Research Study  
> **Client Domain:** Wholesale T-Shirt Manufacturing (Cutting, Printing, Stitching, Finishing, Packing) & Bulk Exports (Kerala)

---

## At a Glance: Everything We Are Going to Build

1. **Manager & Stage-Lead App (Light-Theme Flutter + React Web):** Log new orders in 3 fields (`Order-First, Bill-Later`), clone repeat orders in 1 tap, update Cutting/Printing/Stitching/Packing with `+50`/`+100`/`Done` buttons, auto-generate final bills, and queue updates offline in SQLite (`Drift`).
2. **Owner App (Tamil Text + Voice Agent):** Give the factory owner a simple Tamil screen + voice/text chatbot to check live production, delays, and `₹` balances and trigger actions (rush flags, payment reminders) without needing English.
3. **Full Voice + Text Control Across the App:** Every screen action works by **either tapping/typing normally or speaking naturally** in Tamil/English, backed by a **1-tap / voice confirmation gate** before saving writes.
4. **FastAPI Backend + MCP Server + PostgreSQL:** Central ACID database (`customers`, `orders`, `production_stages`, `fabric_stock`, `payments`, `audit_logs`) with JWT RBAC and an **MCP Tool Server** so every `₹` figure and count comes from verified SQL—never LLM guesses.
5. **Cold-Start XGBoost ML + Google OR-Tools:** Pre-train delay and credit-risk models on public garment/invoice datasets + synthetic high/low weekly workload data on Day 0, then retrain automatically as daily app usage grows; use OR-Tools to cut fabric scrap and simulate rush schedules.
6. **Factory Pilot & IEEE Research Paper:** Deploy on real workflows, benchmark Before vs. After metrics, and write the IEEE paper.

---

## 1. Problem Statement

The client factory operates manually without existing digital records and faces four core bottlenecks:

1. **Production Delays:** No live visibility across cutting, printing, stitching, finishing, and packing stages—causing missed wholesale dispatch deadlines.
2. **Delayed Customer Payments & Credit Risk:** Buyers often take stock with a partial advance (e.g., `₹1,00,000` paid on a `₹3,00,000` order) while the remaining `₹2,00,000` stays overdue without automated tracking or risk alerts.
3. **English Barrier & Manager Dependency:** The factory owner does not read English software dashboards and relies on managers for daily status.
4. **Fabric Wastage:** Cloth scrap is only tallied monthly after losses occur, with no layout optimization.

---

## 2. Explicit Scope & Design Constraints

To ensure the system works cleanly on a real shop floor without brittle overhead:

- **No Cameras / YOLO Hardware:** Zero shop-floor camera rigs or edge vision hardware.
- **No Mandatory Bill OCR Scanning:** Bills are frequently printed *after* work completes; tracking starts at order confirmation (`Order-First, Bill-Later`), not post-work billing.
- **No Barcodes:** Stage leads log progress via quick 1-tap cards or speech.
- **No Rule-Based ML Hacks:** Starts with public garment/invoice datasets + synthetic workload-swing data, transitioning to real factory data.
- **100% Light-Theme UI Only:** Crisp white and soft-slate interfaces with high-contrast Indian Rupee (`₹`) indicators for effortless readability.
- **Zero-Hallucination Financial Guardrail:** All `₹` balances and production counts are computed strictly by SQL on PostgreSQL—the LLM only translates verified database results into friendly Tamil or English.

---

## 3. Dual-Modality Solution (Text/Tap + Full Voice Control)

Every feature in **TextileOS** works seamlessly in **both** normal tap/text mode and **voice-alone agentic mode**:

### A. Manager & Stage-Lead App (Light-Theme Flutter Mobile + React Web)
- **Fast Tap-First Entry (Zero OCR):**
  - **Order-First (3 Fields):** Log `Buyer + Quantity + Due Date` in ~12 seconds; link or auto-generate the final bill at completion.
  - **1-Tap Repeat Order Templates:** Duplicate buyer specs, GSM, sizes, and rates in one tap.
  - **Tap Stage Counters:** `+50`, `+100`, and `Done` buttons per active batch across Cutting, Printing, Stitching, and Packing.
  - **Auto-Generated Final Bill:** Pre-fills quantities, rates, and advances into ready-to-print/export summaries.
- **Voice-to-Action:** Speak a natural Tamil or English command (*"New Kerala order 1,000 black round-neck, ₹1 lakh advance"* or *"Add 500 stitching to #104"*), and the AI parses it into an app action with a **1-tap / voice confirmation** before committing.

### B. Owner App (Tamil Text + Voice-First Agent)
- **Tamil Visual KPI Home:** Live overview of today's T-shirts, pending orders, delay risks, and `₹` dues in Tamil.
- **Compact Tamil Chatbot & Voice Agent:** Speak or tap quick chips in Tamil (e.g., *"யார் பணம் தர வேண்டும்?"* / *"இன்று எத்தனை ஆர்டர் முடிந்தது?"*) to both **query live DB metrics** and **trigger actions** (flag rush orders, approve WhatsApp/SMS payment reminders).

---

## 4. System Architecture

```mermaid
flowchart LR
    subgraph Client["1. Light-Theme Client Apps (Text + Tap + Voice)"]
        M["Manager / Lead App\n(Flutter + Offline SQLite)"]
        W["Manager Web Portal\n(React Light UI)"]
        O["Owner App\n(Flutter Tamil Voice + Chat)"]
    end

    subgraph Core["2. Backend, Security & MCP Layer"]
        API["Python FastAPI\n(JWT RBAC + Event Dedup)"]
        MCP["MCP Tool Server\n(Validated Tools + 1-Tap Confirm)"]
        DB["PostgreSQL Database\n(Orders, Stages, Stock, ₹ Ledger, Audit)"]
    end

    subgraph AI["3. AI, ML & Optimization Engine"]
        ASR["Tamil/EN Speech\n(Whisper / Indic ASR + Indic TTS)"]
        ML["Cold-Start XGBoost\n(Delay & Credit Risk)"]
        OPT["Google OR-Tools\n(Cutting Layout & Rush Scheduling)"]
    end

    M <-->|Offline Queue Sync| API
    W <--> API
    O <--> ASR
    ASR <--> MCP
    API <--> MCP
    MCP <--> DB
    DB <--> ML
    DB <--> OPT
```

### Offline-First Mobile Sync (`Flutter + SQLite / Drift`)
- Every floor tap (`+50`, `+100`, `Done`) and queued voice memo is stored locally in **SQLite (`Drift`)** with a unique `client_event_id` (UUID).
- When Wi-Fi or mobile signal returns, the background queue syncs idempotently to FastAPI—guaranteeing **zero lost counts and zero duplicate updates**.
- Live AI queries use the server when online and fall back to the latest local snapshot (badged *"Last synced X min ago"*) when offline.

### Secure Backend & MCP (Model Context Protocol)
- **FastAPI + JWT RBAC:** Enforces distinct permissions for `Owner`, `Manager`, and `Stage Lead`.
- **MCP Server:** Exposes typed, parameterized tools (`create_order`, `update_stage`, `record_payment`, `query_dues`, `run_cutting_optimizer`, `navigate_screen`) so voice and text commands invoke the exact same safe backend logic as UI buttons.
- **Confirmation Gate & Audit Trail:** Write and financial mutations require 1-tap/voice confirmation and log every edit with user ID and timestamp.

---

## 5. Zero-Data Cold-Start ML & Optimization Pipeline

Because the factory has no historical digital data and experiences fluctuating **high-load vs. low-load weeks**, ML models transition smoothly in three stages:

1. **Day 0 (Pre-Training):** Train baseline **XGBoost** delay and payment-risk models on public garment productivity and B2B invoice-payment datasets augmented with **synthetic factory data** modeling weekly workload swings (`500–2,000` T-shirt weeks) and partial advances.
2. **Weeks 1–5 (Daily Logging + Weighted Blending):** Every app tap, order, and payment builds the real PostgreSQL dataset. Using rolling workload features (`active WIP`, `7-day order load`, `stage backlog`, `worker count`), a scheduled weekly/threshold job (`50–100` new rows) retrains XGBoost with **3x–5x sample weight on real records**.
3. **Week 6+ (100% Real Rolling Retraining):** Phase out synthetic data once sufficient real completed orders accumulate; promote updated models only when validation metrics beat the active model.
4. **Fabric & Schedule Optimization (`Google OR-Tools`):** Computes optimal cloth-cutting layouts to minimize scrap and simulates urgent-order scheduling impact.

---

## 6. Tech Stack & Development Hardware Notes

| Layer | Technology |
| :--- | :--- |
| **Mobile Apps** | Flutter (Android, Light Theme, `Drift` SQLite offline storage) |
| **Web Portal** | React (Light-Theme Manager Portal, Exports & Billing Prep) |
| **Backend & Protocol** | Python FastAPI, MCP Server, JWT RBAC, Firebase Cloud Messaging |
| **Database** | PostgreSQL (ACID-compliant central store + daily backups) |
| **Speech & Language AI** | Cloud Tamil/EN ASR + Indic TTS + LLM with strict SQL tool grounding |
| **ML & Optimization** | XGBoost / Scikit-learn (with SHAP explainability), Google OR-Tools |

### Local Development Hardware Guidance
- **Ryzen 7 5825U / 8 GB RAM / Integrated Graphics (No CUDA):** Fully capable of running FastAPI, PostgreSQL, React, XGBoost, OR-Tools, and Flutter builds. Use **cloud APIs** for Speech/LLM (avoid heavy local LLMs) and test Flutter directly on a **physical Android phone via USB debugging** (avoid heavy Android emulators).
- **Optional RTX 3050 System:** Recommended only if testing local GPU speech inference (`faster-whisper`), Docker stacks, or Android Emulators alongside the IDE.

---

## 7. 4-Phase (12-Week) Implementation Roadmap

| Phase | Timeline | Deliverables |
| :--- | :--- | :--- |
| **Phase 1: Core DB & Secure API** | **Weeks 1–3** | PostgreSQL schema (`customers`, `orders`, `stages`, `fabric_stock`, `payments`, `audit_logs`), `client_event_id` deduplication, FastAPI REST APIs, and JWT RBAC. |
| **Phase 2: Light-Theme UI & Offline Sync** | **Weeks 4–6** | Light-theme Flutter app + React web portal (`Order-First 3 Fields`, `Repeat Order`, `+50/+100` stage cards, `₹` ledger, auto-bill prep) with local SQLite (`Drift`) offline queue. |
| **Phase 3: Text + Voice Agentic Layer (MCP)** | **Weeks 7–9** | Persistent Mic + Text bar across screens; Tamil/EN ASR + TTS; FastAPI MCP Server connecting speech/text commands to navigation, SQL queries, and 1-tap confirmed writes. |
| **Phase 4: Cold-Start ML, OR-Tools & Pilot** | **Weeks 10–12** | Public/synthetic Day-0 XGBoost + rolling retraining pipeline, OR-Tools cutting optimizer, factory pilot testing, Before-vs-After evaluation, and IEEE paper draft. |

---

## 8. IEEE Research & Evaluation Plan

- **Working Paper Title:** *"TextileOS: Voice-Driven Agentic MCP Execution and Cold-Start Machine Learning for Vernacular SME Textile Manufacturing"*
- **Metrics Evaluated (Manual Baseline vs. TextileOS Pilot):**
  - Manager daily data-entry time (`seconds per update`)
  - On-time wholesale dispatch rate (`%`) & XGBoost delay prediction precision/recall
  - Overdue payment ageing & collection turnaround (`₹` recovered)
  - Fabric scrap percentage (with OR-Tools cutting optimization)
  - Tamil + textile code-mixed query accuracy (`exact SQL-match %`)

---

## Related Project Artifacts

- **8-Slide Faculty Proposal Presentation:** `TextileOS_Project_Proposal_Final.pptx` (visual proposal deck prepared for faculty approval)
