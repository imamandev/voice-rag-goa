"""
Query-Adaptive Parameterization and Intent Routing.
Dynamically tunes hybrid alpha, top-k, and retrieval strategy based on query characteristics.
"""

from typing import Any, Dict, Optional, Tuple
import re


class QueryAdaptiveRouter:
    """
    Classifies query intent and dynamically configures retrieval hyperparameters:
    - alpha (Dense vs BM25 balance)
    - top_k candidates
    - target chunking strategy preference
    - tool invocation flags
    """

    FACTUAL_KEYWORDS = ["what is", "when was", "where is", "who is", "who developed", "name the", "how many", "capacity of"]
    CONCEPTUAL_KEYWORDS = ["how does", "why does", "explain", "describe", "difference between", "principles of", "impact of"]
    MATH_SYMBOLS = ["+", "-", "*", "/", "%", "calculate", "sum", "average", "percent"]

    def analyze_query(self, query: str) -> Dict[str, Any]:
        """
        Analyze query text and return adapted retrieval configuration.
        """
        q_lower = query.lower().strip()
        is_indic = bool(re.search(r"[\u0900-\u097F]", query))
        is_code_mixed = bool(re.search(r"\b(kaunsa|kya|kab|kaise|hai|hain|bhi|aur|me|mein|ke|ki|ko)\b", q_lower))
        is_math = any(s in q_lower for s in self.MATH_SYMBOLS)

        # Classify intent
        if is_math:
            intent = "computational"
            alpha = 0.30
            top_k = 2
            strategy = "sliding_window"
            trigger_tool = "calculator"
        elif any(k in q_lower for k in self.FACTUAL_KEYWORDS) or is_code_mixed:
            intent = "factual_entity"
            alpha = 0.50  # Equal weight for BM25 exact match and dense semantics
            top_k = 3
            strategy = "hierarchical"
            trigger_tool = "indic_glossary" if (is_indic or is_code_mixed) else None
        elif any(k in q_lower for k in self.CONCEPTUAL_KEYWORDS):
            intent = "conceptual_exploratory"
            alpha = 0.80  # Heavily dense semantic
            top_k = 4
            strategy = "semantic"
            trigger_tool = None
        else:
            intent = "general_qa"
            alpha = 0.65
            top_k = 3
            strategy = "hierarchical"
            trigger_tool = None

        return {
            "intent": intent,
            "recommended_alpha": alpha,
            "alpha": alpha,
            "recommended_top_k": top_k,
            "top_k": top_k,
            "recommended_strategy": strategy,
            "strategy": strategy,
            "is_indic": is_indic,
            "is_code_mixed": is_code_mixed,
            "trigger_tool": trigger_tool,
        }

    # Alias for compatibility
    route_query = analyze_query
