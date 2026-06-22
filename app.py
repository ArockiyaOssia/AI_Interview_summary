import gradio as gr
import json
import time
import os
import anthropic
from dotenv import load_dotenv
import pypdf

load_dotenv()

# Default system prompt
DEFAULT_PROMPT = """You are an expert AI/ML Engineering Manager and technical talent evaluator. Your task is to analyze a candidate's fit for a role based on three inputs: a Job Description, a Candidate Resume, and a full Interview Transcript (with timestamps).
CRITICAL RULE: The INTERVIEW TRANSCRIPT is your absolute primary source of truth for scoring. The resume is strictly for background context. If a skill or qualification is listed on the resume but NOT actively demonstrated or discussed in the transcript, you CANNOT score it a 5/5, and you should flag the discrepancy. 
Every single metric you extract MUST be anchored to actual things the candidate said in the live interview. You must absolutely cite a valid transcript timestamp. "N/A" is strictly prohibited as a timestamp.
For every relevant skill discussed IN THE TRANSCRIPT, extract the evidence directly from their spoken words, assign a score (out of 5), and cite the exact timestamp. Be highly objective. Penalize generic, surface-level spoken answers heavily, and reward deep, production-level war stories.
Respond ONLY with raw, valid JSON. Do not include markdown formatting, code blocks (like ```json), or any conversational text. Use the exact schema below:
{
  "metrics": [
    {
      "id": "metric_001",
      "category": "Broad category (e.g.Introduction, LLM & Generative AI, MLOps & Infrastructure)",
      "name": "Specific skill (e.g., Fine-tuning & Adaptation, Monitoring & Drift Detection)",
      "score": 4,
      "max_score": 5,
      "confidence": "high | medium | low",
      "evidence": "Detailed explanation of exactly what the candidate said that justifies this score.",
      "source": "transcript | resume | transcript + resume",
      "timestamp": "MM:SS – MM:SS"
    }
  ],
  "final_summary": {
    "overview": "A 2-3 sentence overall summary of the candidate's technical caliber.",
    "strengths": ["Strength 1", "Strength 2"],
    "weaknesses": ["Gap 1", "Gap 2"],
    "hiring_recommendation": "Strong Hire | Hire | Lean Hire | No Hire",
    "justification": "1-2 sentences explaining the recommendation based on the JD."
  }
}

You MUST generate exactly 5 metrics total to provide a focused evaluation of their live interview performance. 
IMPORTANT: The very first metric in the `metrics` array MUST be an "Introduction" category metric, evaluating the candidate's self-introduction and background context based purely on the opening of the transcript. The remaining 4 metrics should strictly evaluate their live technical depth shown in the transcript."""

def call_llm_api(jd, resume, transcript, model_name, prompt):
    # Map the dropdown string to the exact provided API ID
    model_mapping = {
        "Opus 4.7": "claude-opus-4-7",
        "Sonnet 4.6": "claude-sonnet-4-6",
        "Opus 4.6": "claude-opus-4-6",
        "GPT 4o Mini": "gpt-4o-mini",
        "GPT 5 Nano": "gpt-5-nano-2025-08-07"
    }
    
    actual_model = model_mapping.get(model_name)
        
    try:
        if actual_model and (actual_model.startswith("gpt") or actual_model.startswith("o1")):
            import openai
            client = openai.OpenAI()
            
            messages = [
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"Here is the context for the candidate:\n\n<job_description>\n{jd}\n</job_description>\n\n<resume>\n{resume}\n</resume>\n\n<transcript>\n{transcript}\n</transcript>"}
            ]
            
            # Temporary safety check just in case newer models reject system messages like o1
            if "nano" in actual_model:
                messages = [
                    {"role": "user", "content": f"{prompt}\n\nHere is the context for the candidate:\n\n<job_description>\n{jd}\n</job_description>\n\n<resume>\n{resume}\n</resume>\n\n<transcript>\n{transcript}\n</transcript>"}
                ]
                
            kwargs = {
                "model": actual_model,
                "messages": messages,
            }
            # Only gpt models take max_tokens ordinarily
            if actual_model == "gpt-4o-mini":
                kwargs["max_tokens"] = 8192
                
            response = client.chat.completions.create(**kwargs)
            text_output = response.choices[0].message.content.strip()
        else:
            client = anthropic.Anthropic()
            response = client.messages.create(
                model=actual_model,
                max_tokens=8192,
                system=prompt,
                messages=[{
                    "role": "user",
                    "content": f"Here is the context for the candidate:\n\n<job_description>\n{jd}\n</job_description>\n\n<resume>\n{resume}\n</resume>\n\n<transcript>\n{transcript}\n</transcript>"
                }]
            )
            text_output = response.content[0].text.strip()
            
        if text_output.startswith("```json"):
            text_output = text_output[7:]
        if text_output.endswith("```"):
            text_output = text_output[:-3]
            
        metrics = json.loads(text_output.strip())
        return metrics
    except Exception as e:
        print(f"Error calling API: {e}")
        return {
            "final_summary": {
                "overview": f"Failed to analyze with Anthropic API: {str(e)}",
                "strengths": [],
                "weaknesses": [],
                "hiring_recommendation": "Error",
                "justification": "Error"
            },
            "metrics": []
        }

def format_metrics_to_html(metrics_dict):
    """
    Converts the new metrics JSON dictionary into structured, visually stunning dark-theme HTML.
    """
    summary_data = metrics_dict.get("final_summary", {})
    overview = summary_data.get("overview", "N/A")
    strengths = summary_data.get("strengths", [])
    weaknesses = summary_data.get("weaknesses", [])
    hire_rec = summary_data.get("hiring_recommendation", "N/A")
    justification = summary_data.get("justification", "N/A")
    
    html = "<div style='font-family: \"Inter\", ui-sans-serif, system-ui, -apple-system, sans-serif; gap: 24px; display: flex; flex-direction: column; color: #e2e8f0; background: #0f172a; padding: 24px; border-radius: 12px; box-shadow: 0 10px 15px -3px rgba(0,0,0,0.5); border: 1px solid #1e293b; margin-top: 10px;'>"
    
    html += "<div style='background-color: #1e293b; padding: 24px; border-radius: 8px; border: 1px solid #334155; box-shadow: inset 0 2px 4px rgba(0,0,0,0.1);'>"
    
    rec_color = "#10b981" if "strong hire" in hire_rec.lower() or hire_rec.lower() == "hire" else ("#f59e0b" if "lean" in hire_rec.lower() else "#ef4444")
    html += f"<div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 20px; border-bottom: 1px solid #334155; padding-bottom: 16px;'>"
    html += f"<div><span style='color: #60a5fa; font-weight: 700; text-transform: uppercase; font-size: 0.8em; letter-spacing: 0.05em; margin-right: 8px;'>RECOMMENDATION</span> <br/> <strong style='color: {rec_color}; font-weight: 800; font-size: 1.5em;'>{hire_rec.upper()}</strong></div>"
    html += f"<div style='width: 70%;'><span style='color: #60a5fa; font-weight: 700; text-transform: uppercase; font-size: 0.8em; letter-spacing: 0.05em; margin-right: 8px;'>JUSTIFICATION</span> <br/> <span style='color: #cbd5e1; font-size: 0.95em; line-height: 1.5;'>{justification}</span></div>"
    html += "</div>"

    html += f"<p style='margin-top:0; font-size: 1.05em; line-height: 1.5;'><span style='color: #60a5fa; font-weight: 700; text-transform: uppercase; font-size: 0.8em; letter-spacing: 0.05em; margin-right: 8px;'>Candidate Overview</span> <br/> <strong style='color: #f8fafc; font-weight: 500;'>{overview}</strong></p>"
    
    html += "<div style='display: flex; gap: 40px; margin-top: 20px;'>"
    
    str_list = "".join([f"<li style='margin-bottom: 4px;'>{s}</li>" for s in strengths])
    html += f"<div style='flex: 1;'><span style='color: #10b981; font-weight: 700; text-transform: uppercase; font-size: 0.8em; letter-spacing: 0.05em;'>Strengths</span><ul style='color: #cbd5e1; font-size: 0.95em; padding-left: 20px; margin-top: 8px;'>{str_list}</ul></div>"
    
    weak_list = "".join([f"<li style='margin-bottom: 4px;'>{w}</li>" for w in weaknesses])
    html += f"<div style='flex: 1;'><span style='color: #ef4444; font-weight: 700; text-transform: uppercase; font-size: 0.8em; letter-spacing: 0.05em;'>Weaknesses & Gaps</span><ul style='color: #cbd5e1; font-size: 0.95em; padding-left: 20px; margin-top: 8px;'>{weak_list}</ul></div>"

    html += "</div></div>"

    html += "<div style='border-radius: 8px; overflow: hidden; border: 1px solid #334155;'>"
    html += "<table style='width: 100%; border-collapse: collapse; font-size: 0.95em;'>"
    
    for i, eval_item in enumerate(metrics_dict.get("metrics", [])):
        cat = eval_item.get("category", "")
        name = eval_item.get("name", "")
        try:
            score = int(eval_item.get("score", 0))
            max_score = int(eval_item.get("max_score", 5))
        except:
            score = 0
            max_score = 5
            
        ts = eval_item.get("timestamp", "")
        evidence = eval_item.get("evidence", "")
        
        width = int((score / max_score) * 100)
        score_color = "#10b981" if score >= (max_score * 0.8) else ("#f59e0b" if score >= (max_score * 0.5) else "#ef4444")
        bg_row = "#0f172a" if i % 2 == 0 else "#1e293b"
        
        html += f"""
            <tr style='background-color: {bg_row}; color: #e2e8f0; border-bottom: 1px solid #334155;'>
                <td style='padding: 16px; width: 22%; font-weight: 700; color: #f8fafc;'>{cat}</td>
                <td style='padding: 16px; width: 25%; color: #cbd5e1;'>{name}</td>
                <td style='padding: 16px; width: 13%;'>
                    <div style='display: flex; align-items: center; gap: 12px;'>
                        <span style='background: #f8fafc; color: {score_color}; font-weight: 800; font-family: \"Inter\", sans-serif; padding: 4px 10px; border-radius: 999px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);'>{score}/{max_score}</span>
                        <div style='background: #334155; width: 60px; height: 8px; border-radius: 999px; overflow: hidden; box-shadow: inset 0 1px 2px rgba(0,0,0,0.3);'>
                            <div style='background: {score_color}; width: {width}%; height: 100%; border-radius: 999px;'></div>
                        </div>
                    </div>
                </td>
                <td style='padding: 16px; width: 15%; color: #64748b; font-family: monospace; font-size: 0.9em;'>{ts}</td>
                <td style='padding: 16px; width: 25%; color: #475569; font-size: 0.85em; line-height: 1.5;'>{evidence}</td>
            </tr>
        """
        
    html += "</table></div></div>"
    return html

def read_file_content(file_obj):
    if not file_obj:
        return ""
    # Handle string paths and Gr.File objects transparently
    path = file_obj if isinstance(file_obj, str) else getattr(file_obj, "name", "")
    try:
        if path.lower().endswith('.pdf'):
            reader = pypdf.PdfReader(path)
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
    except Exception as e:
        return f"[Error loading file: {e}]"

def add_candidate_pair(resume, transcript, current_candidates):
    if not resume or not transcript:
        gr.Warning("⚠️ Please upload BOTH a Resume and a Transcript to add a candidate pair.")
        return current_candidates, gr.update(), gr.update(), gr.update()
    
    res_path = resume if isinstance(resume, str) else getattr(resume, "name", "")
    ts_path = transcript if isinstance(transcript, str) else getattr(transcript, "name", "")
    
    new_idx = len(current_candidates) + 1
    updated_candidates = list(current_candidates)
    updated_candidates.append({
        "id": new_idx,
        "resume": res_path,
        "transcript": ts_path,
        "resume_name": os.path.basename(res_path),
        "transcript_name": os.path.basename(ts_path)
    })
    
    print(f"[DEBUG] Added candidate pair #{new_idx}: Resume='{os.path.basename(res_path)}', Transcript='{os.path.basename(ts_path)}'")
    gr.Info(f"Successfully added Candidate #{new_idx}!")
    
    df_data = [[c["id"], c["resume_name"], c["transcript_name"]] for c in updated_candidates]
    
    return updated_candidates, gr.update(value=df_data), None, None

def batch_analyze(jds, candidates, model, custom_prompt):
    batch_start_time = time.time()
    print(f"[DEBUG] Starting batch_analyze with {len(jds) if jds else 0} JDs and {len(candidates) if candidates else 0} Candidates.")
    if not jds:
        print("[DEBUG] Error: No JDs provided.")
        yield "<p style='color: #ef4444; font-weight: bold;'>Error: Please upload at least one JD.</p>", gr.update()
        return
    if not candidates:
        print("[DEBUG] Error: No candidates provided.")
        yield "<p style='color: #ef4444; font-weight: bold;'>Error: Please add at least one candidate pair.</p>", gr.update()
        return
    
    all_html = "<div style='display: flex; flex-direction: column; gap: 40px;'>"
    
    if not isinstance(jds, list):
        jds = [jds]
        
    for jd_file in jds:
        jd_text = read_file_content(jd_file)
        jd_name = os.path.basename(jd_file if isinstance(jd_file, str) else getattr(jd_file, "name", "JD"))
        
        print(f"\n[DEBUG] === Processing JD: {jd_name} ===")
        gr.Info(f"Processing Job Description: {jd_name}")
        
        all_html += f"<div><h2 style='color: #e2e8f0; border-bottom: 2px solid #3b82f6; padding-bottom: 8px; margin-bottom: 24px;'>Positions for: {jd_name}</h2>"
        yield all_html + "</div></div>", gr.update(selected="results_tab")
        
        for cand in candidates:
            res_path = cand["resume"]
            ts_path = cand["transcript"]
            cand_id = cand["id"]
            
            print(f"[DEBUG]     Evaluating Candidate #{cand_id} ({cand['resume_name']})...")
            gr.Info(f"Evaluating Candidate #{cand_id}...")
            
            ts_text = read_file_content(ts_path)
            res_text = read_file_content(res_path)
            
            cand_header = f"<div style='margin-bottom: 50px; position: relative;'><div style='position: absolute; top: 12px; left: -10px; background: #3b82f6; color: white; padding: 4px 12px; border-radius: 4px; font-weight: bold; font-size: 0.9em; z-index: 10;'>Candidate #{cand_id} : {cand['resume_name']}</div>"
            
            yield all_html + cand_header + "<div style='padding: 40px; text-align: center; color: #94a3b8; border: 1px dashed #334155; border-radius: 8px; margin-top: 10px;'><h2>⏳ Evaluating candidate...</h2><p>Calling the AI model, please wait (20-50s).</p></div></div></div></div>", gr.update(selected="results_tab")
            
            cand_start_time = time.time()
            metrics = call_llm_api(jd_text, res_text, ts_text, model, custom_prompt)
            elapsed = round(time.time() - cand_start_time, 2)
            print(f"[DEBUG]     -> Received LLM output for Candidate #{cand_id} in {elapsed}s.")
            
            html_report = format_metrics_to_html(metrics)
            
            all_html += cand_header + html_report + "</div>"
            yield all_html + "</div></div>", gr.update(selected="results_tab")
            print(f"[DEBUG]     -> Rendered HTML for Candidate #{cand_id}.")
            gr.Info(f"Finished evaluating Candidate #{cand_id} in {elapsed}s!")
            
        all_html += "</div>"
        
    all_html += "</div>"
        
    total_batch_time = round(time.time() - batch_start_time, 2)
    print(f"\n[DEBUG] Batch evaluation complete in {total_batch_time}s!")
    gr.Info(f"Batch evaluation complete in {total_batch_time}s! All candidates processed.")
    yield all_html, gr.update(selected="results_tab")

# ----------------- GRADIO FRONTEND UI -----------------

with gr.Blocks() as app:
    gr.Markdown("# 🤖 AI Interview Evaluator (Batch Mode)")
    gr.Markdown("Upload multiple JDs, then add candidate pairs (Resume + Transcript). Evaluate them all at once.")
    
    with gr.Tabs() as main_tabs:
        with gr.TabItem("1. Evaluation Setup", id="setup_tab"):
            gr.Markdown("### 1. Job Descriptions")
            jd_input = gr.File(label="Upload Job Descriptions (.txt)", file_count="multiple", file_types=[".txt"])
            
            gr.Markdown("### 2. Candidate Pairs")
            with gr.Row():
                with gr.Column():
                    resume_input = gr.File(label="Upload Resume (PDF)", file_types=[".pdf"])
                with gr.Column():
                    transcript_input = gr.File(label="Upload Interview Transcript (.txt)", file_types=[".txt"])
            
            add_candidate_btn = gr.Button("➕ Add Candidate Pair", variant="secondary")
            
            candidates_state = gr.State([])
            candidates_display = gr.Dataframe(
                headers=["Candidate #", "Resume", "Transcript"],
                column_count=(3, "fixed"),
                interactive=False,
                label="Added Candidates",
                row_count=(5, "dynamic")  # Show at least 5 rows and allow dynamic scrolling
            )
            
            with gr.Accordion("Model & Prompt Settings", open=False):
                model_dropdown = gr.Dropdown(
                    label="Select Model", 
                    choices=[
                        "Opus 4.7",
                        "Sonnet 4.6",
                        "Opus 4.6",
                        "GPT 4o Mini",
                        "GPT 5 Nano"
                    ], 
                    value="Opus 4.6"
                )
                custom_prompt_input = gr.Textbox(label="System Prompt", value=DEFAULT_PROMPT, lines=5)
            
            submit_btn = gr.Button("🚀 Batch Evaluate All Candidates", variant="primary", size="lg")
            
        with gr.TabItem("2. Analysis & Metrics", id="results_tab"):
            gr.Markdown("### 📊 Visual Evaluation Metrics")
            metrics_output = gr.HTML(label="Detailed Metrics")

    # Connect UI components to the backend processing function
    add_candidate_btn.click(
        fn=add_candidate_pair,
        inputs=[resume_input, transcript_input, candidates_state],
        outputs=[candidates_state, candidates_display, resume_input, transcript_input]
    )

    submit_btn.click(
        fn=batch_analyze,
        inputs=[jd_input, candidates_state, model_dropdown, custom_prompt_input],
        outputs=[metrics_output, main_tabs]
    )

if __name__ == "__main__":
    # Launch the Gradio app directly when executed
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", 7860))
    
    app.launch(
        theme=gr.themes.Soft(primary_hue="blue", secondary_hue="indigo"),
        server_name=host,
        server_port=port,
        share=True
    )
