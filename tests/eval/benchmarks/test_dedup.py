"""三级去重管道基准测试（POC）

验证 run_all 骨架的 pipeline 工作：
  1. pytest-benchmark 捕获 deup 函数延迟
  2. 结果输出到 JSON → 被 run_all 读取
  3. 被报告生成器渲染

运行：
  docker compose exec memory pip install pytest-benchmark PyYAML jinja2
  docker compose exec memory python -m tests.eval.run_all --phases benchmarks
"""
from __future__ import annotations

import numpy as np
from PIL import Image


# ---------------------------------------------------------------------------
# 测试数据 — 合成 64x64 随机 RGB 图
# ---------------------------------------------------------------------------

def _make_image(seed: int = 0) -> Image.Image:
    rng = np.random.RandomState(seed)
    arr = (rng.rand(64, 64, 3) * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def _make_different_pairs(n: int = 100):
    """生成 N 对重复 + N 对不同 = 2N 张图。
    前 N 张是不同图，后 N 张是前 N 张的副本（重复场景）。"""
    originals = [_make_image(i) for i in range(n)]
    duplicates = [o.copy() for o in originals]
    return originals + duplicates  # total 2n


# ---------------------------------------------------------------------------
# Dedup 基准
# ---------------------------------------------------------------------------

class TestDedupBenchmark:
    phash_speedup = None

    def setup_method(self):
        """一次性预计算所有 phash 值（纯模块基准，不涉及 DB）。"""
        from src.dedup import phash
        if TestDedupBenchmark.phash_speedup is None:
            TestDedupBenchmark.phash_speedup = phash(_make_image(999))

    def test_phash_single(self, benchmark):
        """pHash: 单张图片计算感知哈希"""
        img = _make_image(42)
        from src.dedup import phash
        result = benchmark(phash, img)
        assert result is not None

    def test_hamming_distance(self, benchmark):
        """pHash: 双图汉明距离"""
        from src.dedup import phash, hamming_distance
        a = phash(_make_image(101))
        b = phash(_make_image(202))
        benchmark(hamming_distance, a, b)

    def test_histogram_single(self, benchmark):
        """直方图：单张图片计算 RGB 直方图"""
        from src.dedup import histogram
        img = _make_image(99)
        result = benchmark(histogram, img)
        assert len(result) > 0

    def test_cosine_similarity(self, benchmark):
        """直方图：双图余弦相似度"""
        from src.dedup import histogram, cosine_similarity
        a = histogram(_make_image(10))
        b = histogram(_make_image(20))
        result = benchmark(cosine_similarity, a, b)
        assert 0.0 <= result <= 1.0

    def test_dedup_pipeline(self, benchmark):
        """三级去重流水线：全链路"""
        from src.dedup import DedupPipeline
        pipe = DedupPipeline()
        imgs = _make_different_pairs(20)
        # 测试：全部 40 张图片依次通过去重
        def run():
            last = None
            for img in imgs:
                last = pipe.check(img)
            return last
        last = benchmark(run)
        assert last is not None
