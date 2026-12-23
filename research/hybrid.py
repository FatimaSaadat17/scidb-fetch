"""Local semantic retrieval with lexical/semantic rank fusion and diversity."""

from functools import lru_cache

MODEL = "minishlab/potion-base-8M"


@lru_cache(maxsize=1)
def load_model():
    from model2vec import StaticModel

    return StaticModel.from_pretrained(MODEL)


def rerank(question, rows, lexical, encoder):
    """Fuse BM25 and cosine ranks, then suppress repetitive passages with MMR."""
    import numpy as np

    vectors = np.asarray(
        encoder([question] + [r[2].split(" · ", 1)[-1] for r in rows]), dtype=float
    )
    if (
        vectors.ndim != 2
        or len(vectors) != len(rows) + 1
        or not np.isfinite(vectors).all()
    ):
        raise ValueError("Invalid embedding batch")
    vectors /= np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)
    docs = vectors[1:]
    similarity = docs @ vectors[0]
    lexical_order = sorted(lexical, key=lambda row: -row[0])
    ranks = {
        (id(p), topic, text): i
        for i, (_, p, topic, text) in enumerate(lexical_order, 1)
    }
    fused = {}
    for position, index in enumerate(np.argsort(-similarity, kind="stable"), 1):
        p, topic, text = rows[index]
        rank = ranks.get((id(p), topic, text))
        semantic = similarity[index] >= 0.42
        if not rank and not semantic:
            continue
        fused[index] = (1 / (10 + rank) if rank else 0) + (
            1 / (10 + position) if semantic else 0
        )
    selected = []
    while fused and len(selected) < 6:

        def score(i):
            redundancy = max((docs[i] @ docs[j] for j in selected), default=0)
            return fused[i] - 0.035 * max(0, redundancy)

        best = max(fused, key=score)
        selected.append(best)
        yield (fused.pop(best), *rows[best])
