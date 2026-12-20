"""The Daily Engineering Classroom: one new topic every day, picked from the reader's role and skills.

Topics follow a fixed syllabus, so a reader moves through a new topic each morning (day 1, day 2, ...).
The AI writes the lesson (simple story, architecture diagram, example request/response or code, quiz),
and the architecture diagram is drawn as a real image with Mermaid.
"""
from __future__ import annotations

import base64
import json
import re
from datetime import date, datetime

import requests

ROLE_SYLLABUS = [
    (("ai", "ml", "machine learning", "llm", "genai", "data scientist"), [
        "How a large language model answers a prompt", "Prompt engineering basics", "Tokens and context windows",
        "Embeddings explained", "Vector databases", "RAG: retrieval-augmented generation",
        "LangChain: chains, prompts and models", "LangGraph: nodes, edges and state", "Tool calling (function calling)",
        "Building an AI agent loop", "Agent memory: short-term and long-term", "Multi-agent systems",
        "Evaluating LLM apps", "Guardrails and safe AI outputs", "Serving a model with FastAPI",
        "Streaming responses", "Fine-tuning vs RAG", "MCP: Model Context Protocol", "Observability for AI apps",
        "Cost and latency tuning for LLM apps"]),
    (("data",), [
        "ETL vs ELT", "Data warehouse vs data lake", "Batch vs streaming", "Apache Kafka basics", "Apache Spark basics",
        "SQL window functions", "Data modeling: star schema", "Orchestration with Airflow", "Data quality checks",
        "Partitioning and file formats (Parquet)", "Change data capture", "dbt basics"]),
    (("devops", "sre", "platform", "reliability", "cloud"), [
        "CI/CD pipelines", "Docker images and containers", "Kubernetes pods and deployments", "Kubernetes services",
        "Infrastructure as code with Terraform", "Monitoring, logs and traces", "SLIs, SLOs and error budgets",
        "Blue-green and canary deployments", "Secrets management", "Autoscaling", "Incident response",
        "Load balancers"]),
    (("front", "ui", "react", "web"), [
        "How a browser renders a page", "React components and props", "React state and hooks", "Calling an API from React",
        "CSS layout: flexbox and grid", "Web performance basics", "Accessibility basics", "Authentication in web apps"]),
    (("api", "backend", "java", "software", "developer", "engineer", "full stack"), [
        "How an HTTP request works", "REST API design", "Testing APIs with Postman", "HTTP methods and status codes",
        "Authentication: API keys, OAuth and JWT", "Databases: SQL vs NoSQL", "Caching with Redis",
        "Message queues", "Microservices vs monolith", "Rate limiting", "Writing good unit tests", "Git branching"]),
]

SKILL_TOPICS = {
    "python": ["Python virtual environments and pip", "Python async/await", "Python decorators", "Python type hints"],
    "gcp": ["GCP core services map", "Cloud Run", "Vertex AI basics", "BigQuery basics"],
    "google cloud": ["GCP core services map", "Cloud Run", "Vertex AI basics", "BigQuery basics"],
    "aws": ["AWS core services map", "AWS Lambda", "Amazon S3", "Amazon Bedrock basics"],
    "azure": ["Azure core services map", "Azure Functions", "Azure OpenAI basics"],
    "langgraph": ["LangGraph: nodes, edges and state", "LangGraph checkpoints and memory", "LangGraph human-in-the-loop"],
    "langchain": ["LangChain: chains, prompts and models", "LangChain retrievers"],
    "kubernetes": ["Kubernetes pods and deployments", "Kubernetes services", "Helm charts"],
    "docker": ["Docker images and containers", "Docker Compose"],
    "kafka": ["Apache Kafka basics", "Kafka consumer groups"],
    "postman": ["Testing APIs with Postman", "Postman collections and environments"],
    "sql": ["SQL joins", "SQL window functions", "Database indexes"],
    "react": ["React components and props", "React state and hooks"],
    "fastapi": ["Serving a model with FastAPI", "FastAPI dependency injection"],
}

GENERAL = ["How the internet works", "What an API is", "Cloud computing basics", "What AI really is",
           "Spreadsheets to databases", "Cybersecurity basics", "How search engines work", "Git basics"]


def syllabus(profile: dict) -> list[str]:
    role = f" {(profile.get('role') or '').lower()} "
    base = next((topics for keys, topics in ROLE_SYLLABUS if any(k in role for k in keys)), [])
    extra: list[str] = []
    for s in (profile.get("tech_stack") or "").lower().split(","):
        for key, topics in SKILL_TOPICS.items():
            if key in s:
                extra += topics
    # Interleave role topics with skill topics so the reader sees both.
    merged, seen = [], set()
    for i in range(max(len(base), len(extra))):
        for lst in (base, extra):
            if i < len(lst) and lst[i] not in seen:
                seen.add(lst[i])
                merged.append(lst[i])
    return merged or GENERAL


def lesson_day(profile: dict, today: date) -> int:
    """Day 1 is the reader's first paper; without a sign-up date, use the calendar."""
    start = profile.get("created_at")
    if start:
        try:
            return max(0, (today - datetime.fromisoformat(str(start).replace("Z", "+00:00")).date()).days) + 1
        except ValueError:
            pass
    return today.toordinal()


def topic_for(profile: dict, today: date) -> tuple[str, str, int]:
    topics = syllabus(profile)
    day = lesson_day(profile, today)
    return topics[(day - 1) % len(topics)], topics[day % len(topics)], day


PROMPT = """You are a friendly senior engineer teaching a short daily lesson in a morning newspaper.
Student: {role}, {exp} years of experience. Skills: {stack}.
Today's topic: "{topic}".

Teach it in very simple English, like explaining to a smart friend over tea. Be technically accurate.
Match the depth to the student's experience: basics first, then one practical tip they can use at work.

Return JSON only:
{{
  "title": "catchy lesson title, max 10 words",
  "story": "2-3 sentences: a simple real-life story or analogy that introduces the idea",
  "concept": "3-5 sentences: what it is and how it works",
  "diagram": {{
    "title": "short diagram title",
    "nodes": [{{"id": "A", "label": "max 4 words"}}],
    "edges": [{{"from": "A", "to": "B", "label": "max 3 words or empty"}}]
  }},
  "example": {{
    "title": "what the example shows",
    "kind": "http or code",
    "input_label": "e.g. REQUEST or CODE",
    "input": "a short, realistic HTTP request (method, URL, headers, JSON body) or code snippet, max 14 lines",
    "output_label": "e.g. RESPONSE or OUTPUT",
    "output": "what comes back, max 10 lines"
  }},
  "steps": ["3-5 short steps: how to try it yourself today"],
  "real_world": "1-2 sentences: where companies use this in real products",
  "tip": "one practical pro tip",
  "quiz": [
    {{"q": "question", "options": ["A", "B", "C", "D"], "answer": 0, "why": "1 sentence explanation"}}
  ]
}}
The diagram must have 4-7 nodes and show the architecture or flow of the topic. Node ids are single letters.
The quiz must have exactly 3 questions with 4 options each; "answer" is the index of the correct option.
Use only fake example values (example.com, demo keys like "YOUR_API_KEY"); never real secrets.
"""


def _clean_label(s: str, n: int) -> str:
    return re.sub(r'[\[\]{}()<>"|;#`]', " ", str(s or "")).strip()[:n] or "?"


def mermaid_url(diagram: dict, color: str = "#b3261e") -> str:
    """Build a Mermaid flowchart from validated nodes/edges and return a rendered PNG URL (mermaid.ink)."""
    nodes = [(re.sub(r"\W", "", str(n.get("id", ""))) or f"N{i}", _clean_label(n.get("label"), 40))
             for i, n in enumerate(diagram.get("nodes") or [])][:8]
    ids = {i for i, _ in nodes}
    if len(nodes) < 3:
        return ""
    lines = ["flowchart TD" if len(nodes) > 4 else "flowchart LR"]  # tall layout stays readable on phones
    lines += [f'  {i}["{label}"]' for i, label in nodes]
    for e in diagram.get("edges") or []:
        a, b = re.sub(r"\W", "", str(e.get("from", ""))), re.sub(r"\W", "", str(e.get("to", "")))
        if a in ids and b in ids:
            lab = _clean_label(e.get("label"), 24) if str(e.get("label") or "").strip() else ""
            lines.append(f"  {a} -->|{lab}| {b}" if lab else f"  {a} --> {b}")
    lines.append(f"  classDef d fill:#fffdf7,stroke:{color},stroke-width:2px,color:#111,font-size:22px")
    lines.append(f"  class {','.join(i for i, _ in nodes)} d")
    code = "\n".join(lines)
    enc = base64.urlsafe_b64encode(code.encode()).decode().rstrip("=")
    return f"https://mermaid.ink/img/{enc}?type=png&bgColor=fffdf7"


def image_works(url: str) -> bool:
    try:
        r = requests.get(url, timeout=25)
        return r.status_code == 200 and r.headers.get("content-type", "").startswith("image")
    except Exception:
        return False


def answer_link(site_url: str, q: dict, chosen: int) -> str:
    data = {"q": q["q"], "o": q["options"], "c": chosen, "a": q["answer"], "w": q.get("why", "")}
    enc = base64.urlsafe_b64encode(json.dumps(data, ensure_ascii=False).encode()).decode().rstrip("=")
    return f"{site_url.rstrip('/')}/answer.html#{enc}"


def validate(data: dict, site_url: str) -> dict | None:
    if not isinstance(data, dict) or not data.get("title") or not data.get("concept"):
        return None
    t = lambda v, n: str(v or "").strip()[:n]
    quiz = []
    for q in data.get("quiz") or []:
        opts = [t(o, 140) for o in (q.get("options") or [])][:4]
        a = q.get("answer")
        if len(opts) == 4 and isinstance(a, int) and 0 <= a < 4 and q.get("q"):
            item = {"q": t(q["q"], 240), "options": opts, "answer": a, "why": t(q.get("why"), 240)}
            item["links"] = [answer_link(site_url, item, i) for i in range(4)]
            quiz.append(item)
    ex = data.get("example") if isinstance(data.get("example"), dict) else {}
    diagram = data.get("diagram") if isinstance(data.get("diagram"), dict) else {}
    nodes = [_clean_label(n.get("label"), 40) for n in diagram.get("nodes") or [] if isinstance(n, dict)]
    return {
        "title": t(data["title"], 100), "story": t(data.get("story"), 500), "concept": t(data["concept"], 900),
        "diagram_title": t(diagram.get("title"), 80), "diagram_url": mermaid_url(diagram), "diagram_nodes": nodes[:7],
        "example": {"title": t(ex.get("title"), 120), "input_label": t(ex.get("input_label") or "REQUEST", 20),
                    "input": t(ex.get("input"), 1200), "output_label": t(ex.get("output_label") or "RESPONSE", 20),
                    "output": t(ex.get("output"), 900)} if ex.get("input") else None,
        "steps": [t(s, 160) for s in data.get("steps") or []][:5],
        "real_world": t(data.get("real_world"), 300), "tip": t(data.get("tip"), 240), "quiz": quiz[:3],
    }


def build_lesson(editor, profile: dict, today: date, site_url: str, check_image: bool = True) -> dict | None:
    topic, tomorrow, day = topic_for(profile, today)
    prompt = PROMPT.format(role=profile.get("role") or "professional", exp=profile.get("experience_years") or "some",
                           stack=profile.get("tech_stack") or "general", topic=topic)
    lesson = validate(editor._call(prompt), site_url)
    if not lesson:
        return None
    if check_image and lesson["diagram_url"] and not image_works(lesson["diagram_url"]):
        print("  ! diagram image did not render; using the box diagram instead")
        lesson["diagram_url"] = ""
    return {**lesson, "topic": topic, "tomorrow": tomorrow, "day": day}
