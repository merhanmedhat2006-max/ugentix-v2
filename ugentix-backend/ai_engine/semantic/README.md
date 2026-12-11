# ai_engine/semantic - semantic and evidence layer

The layer that lets UGENTIX say *what* a piece of customer or market evidence is, *where it came from*, and
*what it contradicts* - without training a model and without inventing data.

Nothing in this package modifies an existing file. It is a new, self-contained package plus its tests.

## What is here

| Module | What it does |
| --- | --- |
| `embeddings.py` | One embedding interface. Neural (`sentence-transformers`, pre-trained, inference only) when it can load; deterministic TF-IDF otherwise (scikit-learn, or an in-repo pure-Python TF-IDF). Reports which backend is in use and why. |
| `similarity.py` | Cosine search and retrieval, nearest neighbours, near-duplicate grouping, corpus centroid. |
| `evidence.py` | `EvidenceItem` (claim, source URL, retrieval date, confidence, limitations, verified/inferred) and `EvidenceStore` (de-duplication, filtering, stats, JSON round-trip, semantic search). |
| `contradiction.py` | Deterministic disagreement detection: same metric with different numbers, prices in claim text, negation between similar claims, antonym pairs. Suggests a winner (verified > inferred, then confidence, then newer) and says why. |
| `segmentation.py` | Unsupervised clustering of customer-evidence text into candidate segments (HDBSCAN, else scikit-learn agglomerative, else a deterministic greedy cosine pass), with labels from each cluster's own vocabulary and clearly-labelled ICP hypotheses. |
| `capabilities.py` | Which services, credentials and packages are configured, and what degrades without them. Never returns or prints a secret value. |

## Use

```python
from ai_engine.semantic import (EvidenceItem, EvidenceStore, capability_report,
                               contradiction_report, fit_backend, segment_texts)

items = [
    EvidenceItem(claim="The Pro plan costs $9 per month", source_url="https://example.com/pricing",
                 retrieved_at="2026-12-01", confidence=0.9, status="verified", metric="price", value=9),
    EvidenceItem(claim="The Pro plan costs $19 per month, per a review",
                 source_url="https://example.org/review", retrieved_at="2026-11-02",
                 confidence=0.6, status="inferred", limitations=["single blog post"]),
]
store = EvidenceStore(items)
backend = fit_backend([i.claim for i in store])          # neural if it loads, TF-IDF otherwise
print(backend.info.summary())                            # says which backend produced the numbers

for hit in store.search("does the page show a price?", k=2, backend=backend):
    print(hit.score, hit.text, hit.metadata["source_url"])

print(contradiction_report(store.all(), backend=backend))  # both ids + a suggested winner

result = segment_texts([i.claim for i in store], ids=[i.id for i in store], backend=backend)
print(result.method, [s.as_dict() for s in result.segments])
print(result.icp_hypotheses())                            # status: "inferred", with limitations
print(capability_report().text_report())
```

Run the demo (prints the capability report, the backend in use, retrieval, contradictions and segments):

```bash
cd ugentix-backend && python -m ai_engine.semantic
```

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `UGENTIX_EMBEDDING_BACKEND` | `auto` | `auto`, `neural`, or `tfidf`. `auto` uses sentence-transformers when the package and model load, otherwise TF-IDF. |
| `UGENTIX_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Any sentence-transformers model. `BAAI/bge-m3` (the multilingual model in the spec) works but is ~2.2 GB. |
| `UGENTIX_EMBEDDING_DEVICE` | `cpu` | `cpu`, `cuda`, `mps`. |
| `UGENTIX_EMBEDDING_BATCH` | `32` | Neural batch size. |
| `UGENTIX_EMBEDDING_MAX_SEQ` | `256` | Neural max sequence length. |
| `UGENTIX_EMBEDDING_OFFLINE` | `0` | `1` forbids model downloads (also honors `HF_HUB_OFFLINE`). |

`scikit-learn` and `hdbscan` are optional: without them the same code runs on the pure-Python TF-IDF and
the greedy cosine clusterer, and the result names the path it took. `requirements.txt` is unchanged, so
this package adds no mandatory dependency to the project.

## What this layer does not do

- It does not train, fine-tune or fit a neural model. The neural path is inference on a pre-trained model.
- It does not fetch evidence from the web. Callers add items with a real source URL; the store refuses
  anything else. A search or extraction client belongs to the market-intelligence stage.
- It does not decide that a segment is a market. Segments are clusters of retrieved text, and the ICP
  hypotheses built from them are marked `inferred` with their limitations, so a report can label them.
- Contradiction detection is lexical and numeric, not logical. It surfaces disagreements for a human; it
  does not settle them.

## Tests

```bash
cd ugentix-backend && python -m pytest tests/test_semantic_*.py -q
```

The TF-IDF and clustering tests always run. The neural tests run when `sentence-transformers` and its
model are actually available, and skip with a message when they are not.
