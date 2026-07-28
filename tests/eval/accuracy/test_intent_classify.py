"""意图分类准确率评估"""
from __future__ import annotations

import json
import os
from pathlib import Path

_DATA = Path(__file__).parent.parent / "data" / "classify_queries.json"


def _load_queries():
    if not _DATA.exists():
        return []
    with open(_DATA) as f:
        return json.load(f)


class TestIntentClassifyAccuracy:
    """评估意图分类的精确率和召回率（5-class + 多标签）"""

    QUERIES = _load_queries()

    def test_classify_accuracy(self):
        """统计 5 类意图的精确率和召回率"""
        if not self.QUERIES:
            return  # dataset not available

        correct = 0
        total = len(self.QUERIES)
        per_class = {}

        for item in self.QUERIES:
            q = item["query"]
            expected = set(item["intents"])

            # 调用实际的分类函数（会走 harness，需要网络）
            from shared.memory.manager import _classify
            predicted = _classify(q)

            # 统计
            if predicted == expected:
                correct += 1
            for intent in set(predicted) | expected:
                per_class.setdefault(intent, {"tp": 0, "fp": 0, "fn": 0})
            for i in predicted - expected:
                per_class[i]["fp"] += 1
            for i in expected - predicted:
                per_class[i]["fn"] += 1
            for i in predicted & expected:
                per_class[i]["tp"] += 1

        accuracy = correct / total if total else 0
        print(f"\n[accuracy] intent_classify overall_accuracy={accuracy:.3f} ({correct}/{total})")

        # 打印每个类的精确率/召回率
        for intent, counts in sorted(per_class.items()):
            tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
            p = tp / (tp + fp) if (tp + fp) else 0
            r = tp / (tp + fn) if (tp + fn) else 0
            f1 = 2 * p * r / (p + r) if (p + r) else 0
            print(f"[accuracy]   {intent:>12s}  precision={p:.3f}  recall={r:.3f}  f1={f1:.3f}")

        assert accuracy > 0.5, f"intent classify accuracy too low: {accuracy}"
