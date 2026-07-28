"""BGE embedding 基准测试"""
from __future__ import annotations

import os
import numpy as np

_SAMPLES = [
    "coding: 在VS Code中写Python代码解决bug",
    "browsing: 查看文档了解API用法",
    "meeting: 项目进度会议",
    "reading: 阅读技术文章了解前端框架",
    "idle: 休息",
    "coding: 修复数据库连接池泄漏的bug",
    "browsing: 浏览GitHub开源项目",
    "meeting: 产品需求评审会议",
    "coding: 写单元测试",
    "other: 整理工作笔记和TODO列表",
]


class TestEmbeddingBenchmark:
    def setup_method(self):
        self._setup_done = False
        self.vec_512 = None

    def test_bge_load(self, benchmark):
        """BGE 模型懒加载（仅首次调用时加载 ONNX）"""
        from shared.memory.embedding import encode
        # 确保 DATA_DIR 指向有模型的位置
        if not os.getenv("BGE_MODEL_DIR"):
            os.environ.setdefault("BGE_MODEL_DIR", "data/models/bge-small-zh-v1.5")
        result = benchmark(encode, "test")
        assert len(result) == 512, f"expected 512 dim, got {len(result)}"
        self.vec_512 = result

    def test_bge_encode_short(self, benchmark):
        """短文本编码（~10 tokens）"""
        from shared.memory.embedding import encode
        benchmark(encode, "coding: 写代码")

    def test_bge_encode_medium(self, benchmark):
        """中等文本编码（~30 tokens）"""
        from shared.memory.embedding import encode
        benchmark(encode, _SAMPLES[0])

    def test_bge_encode_batch(self, benchmark):
        """批量编码 10 条"""
        from shared.memory.embedding import encode_batch
        benchmark(encode_batch, _SAMPLES)

    def test_bge_serialize_roundtrip(self, benchmark):
        """序列化 + 反序列化 512 维向量"""
        from shared.memory.embedding import encode, serialize, deserialize
        vec = encode("test")
        data = serialize(vec)
        def roundtrip():
            return deserialize(data)
        result = benchmark(roundtrip)
        assert len(result) == 512
        assert abs(result[0] - vec[0]) < 1e-6
