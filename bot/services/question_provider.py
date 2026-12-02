from abc import ABC, abstractmethod

from bot.models.question import Question


class QuestionProvider(ABC):
    @abstractmethod
    def fetch_questions(self, amount: int = 20) -> list[Question]:
        """Fetch questions that can be cached and selected for future days."""
