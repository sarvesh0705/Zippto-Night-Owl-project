import os
import uuid
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class PendingAction:
    action: str
    arguments: Dict[str, Any]


class AgentService:
    def __init__(self, rag_service, data_service):
        self.rag = rag_service
        self.data = data_service
        self.api_key = os.getenv("OPENAI_API_KEY", "")
        self.chat_model = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.pending: Dict[str, PendingAction] = {}
        self.client = None
        if self.api_key:
            try:
                from openai import OpenAI

                self.client = OpenAI(api_key=self.api_key)
            except Exception:
                self.client = None

    def status(self):
        return {
            "configured": bool(self.client),
            "provider": "OpenAI",
            "model": self.chat_model,
            "memory": "in-process",
            "action_confirmation": True,
        }

    def _session(self, session_id: Optional[str]):
        if not session_id:
            session_id = str(uuid.uuid4())
        session = self.sessions.setdefault(
            session_id,
            {"history": [], "last_filters": {}},
        )
        return session_id, session

    def tools(self):
        return [
            {
                "type": "function",
                "function": {
                    "name": "run_question",
                    "description": "Run one of the 12 business answer queries.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "number": {"type": "integer", "minimum": 1, "maximum": 12}
                        },
                        "required": ["number"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_kpis",
                    "description": "Get cleaned dashboard KPIs with optional filters.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "city": {"type": ["string", "null"]},
                            "hour_band": {"type": ["string", "null"]},
                            "week": {"type": ["string", "null"]},
                            "experiment_group": {"type": ["string", "null"]},
                        },
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_economics",
                    "description": "Get margin by city and hour band.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "city": {"type": ["string", "null"]},
                            "hour_band": {"type": ["string", "null"]},
                        },
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_trends",
                    "description": "Get weekly order or margin trends.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "split": {
                                "type": "string",
                                "enum": ["city", "hour_band", "group"],
                            }
                        },
                        "required": ["split"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "search_documents",
                    "description": "Search project documents and dataset summaries.",
                    "parameters": {
                        "type": "object",
                        "properties": {"query": {"type": "string"}},
                        "required": ["query"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "create_chart",
                    "description": "Create a chart specification for dashboard or text data.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "chart_type": {"type": "string", "enum": ["bar", "line"]},
                            "title": {"type": "string"},
                            "data": {"type": "array"},
                            "x_key": {"type": "string"},
                            "y_key": {"type": "string"},
                        },
                        "required": ["chart_type", "title", "data", "x_key", "y_key"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "send_report_email",
                    "description": "Email the generated PDF report. This action requires confirmation.",
                    "parameters": {"type": "object", "properties": {}},
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "generate_pdf",
                    "description": "Generate the PDF report. This action requires confirmation.",
                    "parameters": {"type": "object", "properties": {}},
                },
            },
        ]

    def _local_answer(self, question: str):
        text = question.lower()
        answers = self.data.answers()["answers"]
        number = None
        number_match = re.search(r"(?:question|q)\s*[:#-]?\s*(\d{1,2})", text)
        if number_match:
            candidate = int(number_match.group(1))
            if 1 <= candidate <= 12:
                number = candidate
        keywords = [
            ("delivered", 1), ("gmv", 2), ("night share", 3),
            ("average order", 4), ("on-time", 5), ("contribution", 6),
            ("city", 7), ("repeat", 8), ("refund", 9),
            ("duplicate", 10), ("utc", 11), ("experiment", 12),
            ("free delivery", 12), ("control", 12),
        ]
        if number is None:
            for keyword, candidate in keywords:
                if keyword in text:
                    number = candidate
                    break
        if number is None:
            return {
                "answer": (
                    "I can answer the 12 configured use-case questions, show cleaned KPIs, "
                    "summarize unit economics and run chart requests. Try a numbered question "
                    "(for example, “Run question 6”) or choose a starter prompt."
                ),
                "sources": [{"name": "questions.sql", "score": 1.0}],
            }

        match = next(
            (answer for answer in answers if answer["question"].startswith(f"Q{number}.")),
            None,
        )
        if not match:
            return {"answer": f"Question {number} is not configured.", "sources": []}

        rows = match["rows"]
        formatted = "\n".join(
            " • " + ", ".join(f"{key}: {value}" for key, value in row.items())
            for row in rows
        )
        chart = None
        if number in {2, 4, 5, 6, 7, 9} and rows:
            x_key = "city" if number in {2, 7} else ("is_night" if number in {4, 5, 6, 9} else "hour_band")
            y_key = next(
                key for key in (
                    "net_gmv", "aov", "on_time_pct", "cm_per_order",
                    "cm_per_night_order", "refund_pct",
                )
                if key in rows[0]
            )
            chart = {
                "type": "bar",
                "title": match["question"],
                "data": rows,
                "xKey": x_key,
                "yKey": y_key,
            }
        return {
            "answer": f"{match['question']}\n\n{formatted}",
            "chart": chart,
            "sources": [{"name": "questions.sql", "score": 1.0}],
        }

    def _execute_tool(self, name: str, arguments: Dict[str, Any]):
        if name == "run_question":
            number = int(arguments["number"])
            answers = self.data.answers()["answers"]
            match = next(
                (answer for answer in answers if answer["question"].startswith(f"Q{number}.")),
                None,
            )
            return match or {"error": "Question not found"}
        if name == "get_kpis":
            return self.data.kpis(
                city=arguments.get("city"),
                hour_band=arguments.get("hour_band"),
                week=arguments.get("week"),
                experiment_group=arguments.get("experiment_group"),
            )
        if name == "get_economics":
            return self.data.economics(
                city=arguments.get("city"),
                hour_band=arguments.get("hour_band"),
            )
        if name == "get_trends":
            return self.data.trends(split=arguments["split"])
        if name == "search_documents":
            return self.rag.retrieve(arguments["query"], limit=5)
        if name == "create_chart":
            return {
                "chart": {
                    "type": arguments["chart_type"],
                    "title": arguments["title"],
                    "data": arguments["data"],
                    "xKey": arguments["x_key"],
                    "yKey": arguments["y_key"],
                }
            }
        if name in {"send_report_email", "generate_pdf"}:
            return {"pending_action": name}
        return {"error": f"Unknown tool: {name}"}

    def query(self, question: str, session_id: Optional[str] = None):
        session_id, session = self._session(session_id)
        if not self.client:
            answer = self._local_answer(question)
            session["history"].extend([
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer["answer"]},
            ])
            answer["session_id"] = session_id
            answer["confirmation"] = None
            return answer
        history = session["history"][-10:]
        messages = [
            {
                "role": "system",
                "content": (
                    "You are the Zippto Night Owl analytics agent. Use tools for facts. "
                    "Do not invent metrics. Explain cleaned, delivered-order definitions. "
                    "When asked for a chart, use create_chart. "
                    "Email and PDF generation are actions that require confirmation; "
                    "call the corresponding tool and never claim they succeeded."
                ),
            },
            *history,
            {"role": "user", "content": question},
        ]
        pending_action = None
        chart = None
        response = self.client.chat.completions.create(
            model=self.chat_model,
            messages=messages,
            tools=self.tools(),
            tool_choice="auto",
        )
        message = response.choices[0].message
        messages.append(message)

        if message.tool_calls:
            tool_results = []
            for tool_call in message.tool_calls:
                import json

                name = tool_call.function.name
                arguments = json.loads(tool_call.function.arguments or "{}")
                result = self._execute_tool(name, arguments)
                if "pending_action" in result:
                    pending_action = result["pending_action"]
                    action_id = str(uuid.uuid4())
                    self.pending[action_id] = PendingAction(
                        action=pending_action,
                        arguments=arguments,
                    )
                if "chart" in result:
                    chart = result["chart"]
                tool_results.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                })

            final = self.client.chat.completions.create(
                model=self.chat_model,
                messages=messages + tool_results,
            )
            answer = final.choices[0].message.content or ""
        else:
            answer = message.content or ""

        session["history"].extend([
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ])
        return {
            "session_id": session_id,
            "answer": answer,
            "chart": chart,
            "confirmation": (
                {
                    "action_id": action_id,
                    "action": pending_action,
                    "message": (
                        "Send the PDF report by email?"
                        if pending_action == "send_report_email"
                        else "Generate the PDF report?"
                    ),
                }
                if pending_action
                else None
            ),
        }

    def confirm(self, action_id: str):
        pending = self.pending.pop(action_id, None)
        if pending is None:
            raise ValueError("Action request expired or was already handled")
        if pending.action == "generate_pdf":
            from email_report import build_report

            build_report()
            return {"completed": True, "action": pending.action, "message": "PDF generated."}
        if pending.action == "send_report_email":
            from email_report import read_config, send_report

            config = read_config()
            send_report(config)
            return {
                "completed": True,
                "action": pending.action,
                "message": f"PDF emailed to {len(config['recipients'])} recipient(s).",
            }
        raise ValueError("Unknown action")
