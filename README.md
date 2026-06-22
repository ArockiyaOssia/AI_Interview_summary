# AI Interview Evaluator

An LLM-powered system for structured, evidence-anchored evaluation of technical interviews. The tool ingests a Job Description, a candidate Resume, and a timestamped Interview Transcript, then produces a calibrated scorecard and hiring recommendation grounded strictly in what the candidate *said* during the live interview.

Built to remove the subjectivity and recency bias of manual interview debriefs by enforcing a transcript-first evaluation contract on the model.

---

## Why this exists

Manual interview scoring is noisy: reviewers over-weight the resume, reward confident-but-shallow answers, and rarely cite where a score came from. This system addresses that with three design decisions:

1. **Transcript is the primary source of truth.** A skill listed on the resume but never demonstrated in the transcript *cannot* receive a top score, and the discrepancy is flagged.
2. **Every metric is evidence-anchored.** Each score must cite a valid transcript timestamp (`MM:SS – MM:SS`). `"N/A"` timestamps are rejected by the prompt contract.
3. **Calibrated, not generous.** Generic, surface-level answers are penalized; deep, production-level "war stories" are rewarded.

---

## Features

- **Batch evaluation** — upload multiple Job Descriptions and multiple candidate pairs (Resume + Transcript), evaluate the full matrix in one run.
- **Multi-provider model support** — Anthropic (Claude Opus 4.7 / Opus 4.6 / Sonnet 4.6) and OpenAI (GPT-4o-mini, GPT-5-nano), selectable per run.
- **Structured JSON output** — strict schema with per-skill scores, confidence, evidence, source attribution, and timestamps.
- **Resume parsing** — PDF text extraction via `pypdf`.
- **Streaming UI** — results render incrementally per candidate as each evaluation completes.
- **Editable system prompt** — the evaluation rubric is exposed in the UI for per-run tuning.
- **Visual scorecard** — dark-theme HTML dashboard with score bars, hiring recommendation, strengths/gaps, and timestamped evidence.

---

## Evaluation methodology

The model is constrained to emit exactly **5 metrics** per candidate:

| # | Metric | Source |
|---|--------|--------|
| 1 | **Introduction** — self-introduction & background framing | transcript opening |
| 2–5 | **Live technical depth** — skills actually demonstrated in the interview | transcript (resume = context only) |

Each metric carries: `category`, `name`, `score` (out of 5), `confidence` (high/medium/low), `evidence` (quoted justification), `source` (transcript / resume / both), and a `timestamp`.

The run concludes with a `final_summary`: overview, strengths, weaknesses/gaps, and a calibrated `hiring_recommendation` (`Strong Hire | Hire | Lean Hire | No Hire`) with justification tied back to the JD.

### Output schema

```json
{
  "metrics": [
    {
      "id": "metric_001",
      "category": "LLM & Generative AI",
      "name": "Fine-tuning & Adaptation",
      "score": 4,
      "max_score": 5,
      "confidence": "high",
      "evidence": "Candidate described a LoRA fine-tuning pipeline they shipped...",
      "source": "transcript",
      "timestamp": "12:30 – 15:10"
    }
  ],
  "final_summary": {
    "overview": "...",
    "strengths": ["..."],
    "weaknesses": ["..."],
    "hiring_recommendation": "Hire",
    "justification": "..."
  }
}
```

---

## Architecture

```
Inputs                     Processing                      Output
──────                     ──────────                      ──────
JD (.txt)        ─┐
Resume (.pdf)    ─┼──▶  read_file_content()  ──▶  call_llm_api()  ──▶  JSON
Transcript (.txt)─┘     (pypdf / utf-8)           (Anthropic /          │
                                                   OpenAI)              ▼
                                              format_metrics_to_html() ──▶ Gradio dashboard
```

| Layer | Component |
|-------|-----------|
| UI | Gradio `Blocks` (tabbed: Setup → Analysis) |
| Ingestion | `pypdf` for resumes, UTF-8 read for `.txt` JDs/transcripts |
| Inference | `anthropic` / `openai` SDKs, routed by model selection |
| Rendering | Server-side HTML generation, streamed per candidate |

**Stack:** Python · Gradio · Anthropic SDK · OpenAI SDK · pypdf

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API keys

Create a `.env` file in the project root (gitignored):

```dotenv
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...        # only required if using GPT models
```

Keys are loaded at startup via `python-dotenv`. Both SDKs read their respective keys from the environment automatically.

### 3. Run

```bash
python app.py
```

The app launches on `http://0.0.0.0:7860` by default. Override with `HOST` / `PORT` environment variables.

---

## Usage

1. **Setup tab** — upload one or more Job Descriptions (`.txt`).
2. Add candidate pairs: upload a Resume (PDF) + Transcript (`.txt`), click **Add Candidate Pair**. Repeat for each candidate.
3. *(Optional)* expand **Model & Prompt Settings** to choose a model or edit the evaluation rubric.
4. Click **Batch Evaluate All Candidates** — results stream into the **Analysis & Metrics** tab as each candidate completes.

> Transcripts must include timestamps (`MM:SS`) — they are mandatory for evidence anchoring.

---

## Docker

```bash
docker build -t ai-interview-evaluator .
docker run -p 7860:7860 ai-interview-evaluator
```

> **Note:** the current `Dockerfile` copies `.env` into the image for convenience. Do **not** push that image to a public registry. For shared/production builds, pass secrets at runtime instead:
> ```bash
> docker run -p 7860:7860 \
>   -e ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY \
>   -e OPENAI_API_KEY=$OPENAI_API_KEY \
>   ai-interview-evaluator
> ```

---

## Configuration reference

| Variable | Purpose | Default |
|----------|---------|---------|
| `ANTHROPIC_API_KEY` | Claude model access | — (required) |
| `OPENAI_API_KEY` | GPT model access | — (optional) |
| `HOST` | Bind address | `0.0.0.0` |
| `PORT` | Bind port | `7860` |

---

## Project structure

```
.
├── app.py             # Gradio app, LLM routing, scoring, HTML rendering
├── requirements.txt   # Python dependencies
├── Dockerfile         # Container build
├── .env               # API keys (gitignored)
└── README.md
```

---

## Roadmap

- Export scorecards to PDF / CSV for ATS hand-off
- Persist evaluation runs to a database for cross-candidate comparison
- Configurable metric count and weighting per role
- Inter-model agreement scoring (ensemble evaluation)
- Bias/fairness auditing on aggregate scores

---

## Notes & limitations

- Output quality is bounded by transcript quality — missing or untimestamped transcripts degrade evidence anchoring.
- Scores are model-generated and intended as **decision support**, not an automated hiring decision.
- The model is instructed to return raw JSON; malformed responses fall back to a structured error summary in the UI.
