"""Small opt-in live retrieval check. No example data is used by the live engine."""

from .engine import search

# Independently identified description papers and relevant prior works.
CASES = {
    "10.12072/ncdc.dprsc.db6686.2024": (
        "10.11922/11-6035.ncdc.2025.0043.zh",
        "10.3390/rs16193727",
    ),
    "10.57760/sciencedb.32459": ("10.16031/j.cghc.202601030",),
}


def evaluate():
    reciprocal = []
    hits = 0
    for doi, expected in CASES.items():
        result = search(doi, expanded=True)
        ranked = [paper.doi for paper in result.papers]
        ranks = [ranked.index(pid) + 1 if pid in ranked else None for pid in expected]
        reciprocal.append(1 / ranks[0] if ranks[0] else 0)
        hits += sum(pid in ranked[:5] for pid in expected)
        print(doi, dict(zip(expected, ranks)), result.warnings)
    print(f"Description MRR: {sum(reciprocal) / len(CASES):.2f}")
    print(f"Known papers retrieved in top five: {hits}/{sum(map(len, CASES.values()))}")


if __name__ == "__main__":
    evaluate()
