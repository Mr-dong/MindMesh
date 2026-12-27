"""Evaluate synthetic personal-memory retrieval with optional local Ollama embeddings."""

import argparse
import json
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh
from mindmesh.semantic import DEFAULT_EMBEDDING_URL, EmbeddingError, make_embedder, sync_index

DATASET = Path(__file__).resolve().parents[1] / "benchmarks" / "retrieval_v1.json"


def evaluate(memory, dataset, k, expected_mode, details=False):
    hits, reciprocal, negatives, rejected, elapsed = 0, 0.0, 0, 0, 0.0
    failures, cases = [], []
    queries = [(query, item["key"]) for item in dataset["memories"] for query in item["queries"]]
    queries.extend((query, None) for query in dataset["unanswerable"])
    for query, expected in queries:
        start = time.perf_counter()
        result = memory.search(query, limit=k)
        elapsed += time.perf_counter() - start
        mode = result["retrieval"]["mode"]
        if mode != expected_mode:
            raise EmbeddingError(f"expected {expected_mode} retrieval, got {mode}")
        keys = [row["key"] for row in result["memories"]]
        rank = keys.index(expected) + 1 if expected is not None and expected in keys else 0
        if expected is None:
            negatives += 1
            rejected += not keys
        elif rank:
            hits += 1
            reciprocal += 1 / rank
        if (expected is None and keys) or (expected is not None and not rank):
            failures.append({"query": query, "expected": expected, "returned": keys})
        if details:
            cases.append({"query": query, "expected": expected, "returned": keys})
    positives = len(queries) - negatives
    report = {"queries": len(queries), "positive_queries": positives, "negative_queries": negatives,
              f"recall@{k}": hits / positives, f"mrr@{k}": reciprocal / positives,
              "negative_rejection_rate": rejected / negatives,
              "mean_query_ms": round(1000 * elapsed / len(queries), 2), "failures": failures}
    if details:
        report["cases"] = cases
    return report


def run_benchmark(k=3, embedder=None, details=False):
    if type(k) is not int or not 1 <= k <= 20:
        raise ValueError("k must be between 1 and 20")
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    with TemporaryDirectory() as directory:
        path = Path(directory) / "synthetic.sqlite3"
        lexical = MindMesh.local(path, namespace="benchmark", agent_id="personal", clock=lambda: 1700000000)
        for item in dataset["memories"]:
            lexical.remember(item["text"], key=item["key"], source="synthetic benchmark")
        results = {"lexical": evaluate(lexical, dataset, k, "lexical", details)}
        if embedder is not None:
            hybrid = MindMesh.local(path, namespace="benchmark", agent_id="personal", embedder=embedder,
                                    clock=lambda: 1700000000)
            start = time.perf_counter()
            index = sync_index(hybrid._store, "benchmark", "personal", limit=10000)
            if index["pending"]:
                raise EmbeddingError("benchmark index is incomplete")
            results["index_ms"] = round(1000 * (time.perf_counter() - start), 2)
            results["hybrid"] = evaluate(hybrid, dataset, k, "hybrid", details)
        return {"dataset": dataset["name"], "k": k, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--model", help="optional local Ollama embedding model")
    parser.add_argument("--url", default=DEFAULT_EMBEDDING_URL)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        report = run_benchmark(args.k, make_embedder(args.model, args.url), args.details)
    except (ValueError, EmbeddingError) as exc:
        parser.exit(2, f"Benchmark failed: {exc}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
