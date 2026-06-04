"""
Hybrid Recommendation Engine.

Combines scores from:
  1. LSTM (sequence behavior prediction)  — weight w1
  2. Knowledge Graph (Neo4j traversal)    — weight w2
  3. RAG (semantic similarity via FAISS)  — weight w3

Formula:
  final_score = w1 * lstm_score + w2 * graph_score + w3 * rag_score
"""
import logging

from .train_ai import lstm_service
from .graph_service import neo4j_service
from .rag_service import rag_service

logger = logging.getLogger(__name__)

# Default weights
W_LSTM = 0.4
W_GRAPH = 0.35
W_RAG = 0.25


def _normalize_scores(scored_list, max_score=None):
    """Normalize scores to [0, 1] range."""
    if not scored_list:
        return {}
    if max_score is None:
        max_score = max(s for _, s in scored_list) if scored_list else 1.0
    if max_score == 0:
        max_score = 1.0
    return {pid: score / max_score for pid, score in scored_list}


def hybrid_recommend(user_id=None, product_sequence=None, query=None,
                     limit=10, exclude_ids=None,
                     w1=W_LSTM, w2=W_GRAPH, w3=W_RAG):
    """
    Produce hybrid recommendations combining LSTM, Graph, and RAG scores.

    Args:
        user_id: customer ID (for graph-based recs)
        product_sequence: list of recent product IDs (for LSTM)
        query: search query text (for RAG semantic search)
        limit: number of results
        exclude_ids: product IDs to exclude
        w1, w2, w3: weights for LSTM, Graph, RAG respectively

    Returns:
        list of dicts: [{product_id, score, sources: {lstm, graph, rag}}]
    """
    exclude_ids = set(exclude_ids or [])
    all_scores = {}  # pid → {lstm: x, graph: y, rag: z}

    def _init_entry(pid):
        if pid not in all_scores:
            all_scores[pid] = {'lstm': 0.0, 'graph': 0.0, 'rag': 0.0}

    # ── 1. LSTM predictions ──────────────────────────────────────────
    if product_sequence:
        lstm_results = lstm_service.predict(product_sequence, top_k=limit * 3, exclude_ids=exclude_ids)
        lstm_normalized = _normalize_scores(lstm_results)
        for pid, score in lstm_normalized.items():
            _init_entry(pid)
            all_scores[pid]['lstm'] = score
        logger.info(f"LSTM returned {len(lstm_results)} predictions")
    else:
        logger.info("No product sequence — skipping LSTM")

    # ── 2. Graph-based recommendations ───────────────────────────────
    if user_id:
        graph_results = neo4j_service.get_user_recommendations(user_id, limit=limit * 3)
        graph_normalized = _normalize_scores(graph_results)
        for pid, score in graph_normalized.items():
            if pid not in exclude_ids:
                _init_entry(pid)
                all_scores[pid]['graph'] = score
        logger.info(f"Graph returned {len(graph_results)} recommendations")
    else:
        logger.info("No user_id — skipping Graph")

    # ── 3. RAG semantic search ───────────────────────────────────────
    if query:
        rag_results = rag_service.search(query, top_k=limit * 3)
        rag_normalized = _normalize_scores([(m['id'], s) for m, s in rag_results])
        for pid, score in rag_normalized.items():
            if pid not in exclude_ids:
                _init_entry(pid)
                all_scores[pid]['rag'] = score
        logger.info(f"RAG returned {len(rag_results)} results")
    else:
        logger.info("No query — skipping RAG")

    # ── Combine with weighted formula ────────────────────────────────
    combined = []
    for pid, sources in all_scores.items():
        if pid in exclude_ids:
            continue
        final_score = (w1 * sources['lstm'] +
                       w2 * sources['graph'] +
                       w3 * sources['rag'])
        combined.append({
            'product_id': pid,
            'score': round(final_score, 4),
            'sources': {
                'lstm': round(sources['lstm'], 4),
                'graph': round(sources['graph'], 4),
                'rag': round(sources['rag'], 4),
            }
        })

    # Sort by final score descending
    combined.sort(key=lambda x: -x['score'])
    result = combined[:limit]
    logger.info(f"Hybrid combined: {len(combined)} candidates → returning top {len(result)}")
    return result


def hybrid_similar(product_id, query=None, limit=10):
    """
    Find similar products combining Graph (SIMILAR edges) and RAG (semantic).

    Args:
        product_id: base product
        query: optional text query for semantic boost
        limit: number of results
    """
    all_scores = {}

    def _init_entry(pid):
        if pid not in all_scores:
            all_scores[pid] = {'graph': 0.0, 'rag': 0.0}

    # Graph SIMILAR edges
    graph_results = neo4j_service.get_similar_products(product_id, limit=limit * 3)
    graph_normalized = _normalize_scores(graph_results)
    for pid, score in graph_normalized.items():
        _init_entry(pid)
        all_scores[pid]['graph'] = score

    # RAG semantic search (use product name as query if no explicit query)
    if query:
        rag_results = rag_service.search(query, top_k=limit * 3)
        rag_normalized = _normalize_scores([(m['id'], s) for m, s in rag_results])
        for pid, score in rag_normalized.items():
            if pid != product_id:
                _init_entry(pid)
                all_scores[pid]['rag'] = score

    combined = []
    for pid, sources in all_scores.items():
        if pid == product_id:
            continue
        final_score = 0.6 * sources['graph'] + 0.4 * sources['rag']
        combined.append({
            'product_id': pid,
            'score': round(final_score, 4),
            'sources': sources,
        })

    combined.sort(key=lambda x: -x['score'])
    return combined[:limit]
