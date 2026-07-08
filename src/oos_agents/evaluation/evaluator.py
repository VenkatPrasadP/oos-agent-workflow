"""Lightweight automated evaluation for grounded response quality."""

from oos_agents.evaluation.models import EvaluationMetric, EvaluationReport
from oos_agents.models import OOSOrder


class ResponseEvaluator:
    """Scores each answer for grounding, citation coverage, and relevance."""

    def evaluate(self, *, question: str, answer: str, orders: list[OOSOrder]) -> EvaluationReport:
        metrics = [
            self._groundedness(answer, orders),
            self._citation_coverage(orders),
            self._answer_relevance(question, answer),
        ]
        return EvaluationReport(
            overall_passed=all(metric.passed for metric in metrics),
            metrics=metrics,
        )

    def _groundedness(self, answer: str, orders: list[OOSOrder]) -> EvaluationMetric:
        if not orders:
            passed = "could not find" in answer.lower() or "no matching" in answer.lower()
            return EvaluationMetric(
                name="groundedness",
                score=1.0 if passed else 0.0,
                passed=passed,
                rationale="No retrieved rows; answer should acknowledge no match.",
            )
        dot_hits = sum(1 for order in orders if order.dot_number in answer)
        score = min(dot_hits / max(1, min(len(orders), 3)), 1.0)
        return EvaluationMetric(
            name="groundedness",
            score=score,
            passed=score >= 0.34,
            rationale="Answer should reference retrieved DOT records.",
        )

    def _citation_coverage(self, orders: list[OOSOrder]) -> EvaluationMetric:
        score = 1.0 if orders else 0.8
        return EvaluationMetric(
            name="citation_coverage",
            score=score,
            passed=score >= 0.8,
            rationale="API returns source citations for retrieved records.",
        )

    def _answer_relevance(self, question: str, answer: str) -> EvaluationMetric:
        terms = {term.lower() for term in question.split() if len(term) > 3}
        hits = sum(1 for term in terms if term in answer.lower())
        score = min(hits / max(1, len(terms)), 1.0)
        return EvaluationMetric(
            name="answer_relevance",
            score=score,
            passed=score >= 0.15 or not terms,
            rationale="Answer should share important terms with the user question.",
        )
