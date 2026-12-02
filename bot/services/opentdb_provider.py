from __future__ import annotations

import hashlib
import html
import json
import urllib.parse
import urllib.request

from bot.models.question import Question, normalize_answer
from bot.services.question_provider import QuestionProvider


class OpenTDBProvider(QuestionProvider):
    API_URL = "https://opentdb.com/api.php"

    def fetch_questions(self, amount: int = 20) -> list[Question]:
        query = urllib.parse.urlencode({"amount": amount, "type": "multiple"})
        request = urllib.request.Request(
            f"{self.API_URL}?{query}",
            headers={"User-Agent": "DailyTrivia/1.0"},
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return self.parse_payload(payload)

    @classmethod
    def parse_payload(cls, payload: dict) -> list[Question]:
        if payload.get("response_code") != 0:
            raise RuntimeError(
                f"OpenTDB returned response code {payload.get('response_code')}"
            )
        questions = []
        for item in payload.get("results", []):
            text = html.unescape(item["question"]).strip()
            correct = html.unescape(item["correct_answer"]).strip()
            category = html.unescape(item["category"]).strip()
            difficulty = str(item["difficulty"]).lower()
            if not text or not correct or difficulty not in {"easy", "medium", "hard"}:
                continue
            fingerprint = hashlib.sha256(normalize_answer(text).encode("utf-8")).hexdigest()
            questions.append(
                Question(
                    id=fingerprint,
                    fingerprint=fingerprint,
                    provider="opentdb",
                    question_text=text,
                    category=category,
                    difficulty=difficulty,
                    correct_answer=correct,
                )
            )
        return questions
