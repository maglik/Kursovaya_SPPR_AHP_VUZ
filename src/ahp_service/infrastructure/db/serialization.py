"""Сериализация доменных объектов в JSON для хранения в БД."""

from __future__ import annotations

import json
from typing import Any

from ahp_service.domain.ahp.consistency import ConsistencyReport
from ahp_service.domain.ahp.matrix import PairwiseMatrix
from ahp_service.domain.ahp.primitives import PriorityVector
from ahp_service.domain.ahp.result import AlternateScore, RankingResult


def dump_matrix(matrix: PairwiseMatrix) -> str:
    return json.dumps(matrix.to_dict(), ensure_ascii=False)


def load_matrix(payload: str) -> PairwiseMatrix:
    return PairwiseMatrix.from_dict(json.loads(payload))


def dump_result(result: RankingResult | None) -> str | None:
    if result is None:
        return None
    data = {
        "method": result.method,
        "is_consistent": result.is_consistent,
        "criteria_weights": {
            "labels": list(result.criteria_weights.labels),
            "weights": list(result.criteria_weights.weights),
        },
        "criteria_consistency": result.criteria_consistency.as_dict(),
        "local_priorities": [
            {"code": code, "labels": list(vector.labels), "weights": list(vector.weights)}
            for code, vector in result.local_priorities
        ],
        "local_consistency": [
            {"code": code, **report.as_dict()} for code, report in result.local_consistency
        ],
        "scores": [
            {
                "alternative_id": item.alternative_id,
                "alternative_name": item.alternative_name,
                "score": item.score,
                "rank": item.rank,
                "contributions": [list(pair) for pair in item.contributions],
            }
            for item in result.scores
        ],
    }
    return json.dumps(data, ensure_ascii=False)


def load_result(payload: str | None) -> RankingResult | None:
    if not payload:
        return None
    data = json.loads(payload)
    criteria_weights = PriorityVector(
        labels=tuple(data["criteria_weights"]["labels"]),
        weights=tuple(data["criteria_weights"]["weights"]),
    )
    criteria_consistency = _load_consistency(data["criteria_consistency"])
    local_priorities = tuple(
        (
            entry["code"],
            PriorityVector(labels=tuple(entry["labels"]), weights=tuple(entry["weights"])),
        )
        for entry in data["local_priorities"]
    )
    local_consistency = tuple(
        (entry["code"], _load_consistency(entry)) for entry in data["local_consistency"]
    )
    scores = tuple(
        AlternateScore(
            alternative_id=entry["alternative_id"],
            alternative_name=entry["alternative_name"],
            score=entry["score"],
            rank=entry["rank"],
            contributions=tuple((pair[0], pair[1]) for pair in entry["contributions"]),
        )
        for entry in data["scores"]
    )
    return RankingResult(
        method=data["method"],
        criteria_weights=criteria_weights,
        criteria_consistency=criteria_consistency,
        local_priorities=local_priorities,
        local_consistency=local_consistency,
        scores=scores,
        is_consistent=data["is_consistent"],
    )


def _load_consistency(data: dict[str, Any]) -> ConsistencyReport:
    return ConsistencyReport(
        order=int(data["order"]),
        lambda_max=float(data["lambda_max"]),
        consistency_index=float(data["consistency_index"]),
        consistency_ratio=float(data["consistency_ratio"]),
        random_index=float(data["random_index"]),
        is_consistent=bool(data["is_consistent"]),
    )
