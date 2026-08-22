"""
Query Rewriting, Synonym Expansion, and HyDE (Hypothetical Document Embeddings).
"""

from typing import Any, Dict, List, Optional, Tuple
import re


class QueryRewriter:
    """
    Expands, normalizes, and generates hypothetical document representations (HyDE)
    to boost dense and sparse retrieval recall.
    """

    SYNONYM_MAP = {
        "solar": ["renewable energy", "bhadla park", "photovoltaic", "solar power"],
        "monsoon": ["southwest monsoon", "rainfall", "kharif crops", "rabi"],
        "crops": ["kharif", "rabi", "agricultural produce", "farming"],
        "upi": ["unified payments interface", "npci", "digital payments"],
        "chandrayaan": ["isro lunar mission", "moon exploration", "vikram lander", "pragyan rover"],
        "ayurveda": ["traditional medicine", "tridosha", "charaka samhita", "herbal health"],
        "constitution": ["samvidhan", "dr ambedkar", "drafting committee", "fundamental rights", "article 32"],
        "wrote": ["drafted", "dr ambedkar", "drafting committee", "architect"],
        "goa": ["panaji", "western ghats", "mormugao port", "operation vijay"],
        "quantum": ["qubits", "superposition", "entanglement", "national quantum mission", "shor algorithm", "grover algorithm"],
        "computing": ["quantum computing", "qubits", "supercomputer", "param", "airawat", "c-dac"],
        "qubit": ["quantum bit", "superposition", "entanglement", "bloch sphere"],
    }

    def rewrite_and_expand(self, query: str) -> Dict[str, Any]:
        """
        Produce normalized query, expanded keywords, and HyDE hypothetical passage.
        """
        q_clean = query.strip()
        q_lower = q_clean.lower()

        # 1. Extract and map synonyms
        expanded_terms = []
        for key, syns in self.SYNONYM_MAP.items():
            if key in q_lower:
                expanded_terms.extend(syns[:3])

        expanded_query = f"{q_clean} {' '.join(expanded_terms)}" if expanded_terms else q_clean

        # 2. Generate Fast HyDE (Hypothetical Passage Template)
        hyde_passage = self._generate_fast_hyde(q_clean)

        return {
            "original_query": q_clean,
            "expanded_query": expanded_query.strip(),
            "hyde_passage": hyde_passage,
            "injected_synonyms": expanded_terms,
        }

    def _generate_fast_hyde(self, query: str) -> str:
        """
        Synthesize a hypothetical answer snippet (HyDE) without relying on high-latency LLM calls.
        """
        q_lower = query.lower()
        if "solar" in q_lower or "renewable" in q_lower:
            return f"In India, solar power capacity and renewable energy initiatives like Bhadla Solar Park provide clean electricity in accordance with national solar missions."
        elif "monsoon" in q_lower or "crop" in q_lower:
            return f"The Southwest Monsoon delivers rainfall critical for Indian agriculture, determining the yield of Kharif crops such as rice and maize, and winter Rabi crops."
        elif "upi" in q_lower or "payment" in q_lower:
            return f"The Unified Payments Interface developed by NPCI enables instant mobile inter-bank transactions using Virtual Payment Addresses."
        elif "chandrayaan" in q_lower or "moon" in q_lower:
            return f"ISRO's Chandrayaan missions explore the Moon, successfully landing near the lunar south pole with the Vikram lander and Pragyan rover."
        elif "संविधान" in q_lower or "constitution" in q_lower:
            return f"भारतीय संविधान में भाग 3 के अंतर्गत मौलिक अधिकार और अनुच्छेद 32 का वर्णन है जिसे संविधान का हृदय और आत्मा कहा गया है।"
        elif "आयुर्वेद" in q_lower or "ayurveda" in q_lower:
            return f"आयुर्वेद त्रिदोष संतुलन और चरक एवं सुश्रुत संहिता के सिद्धांतों पर आधारित भारतीय पारंपरिक चिकित्सा प्रणाली है।"
        else:
            return f"According to verified documentation regarding {query}, the key facts and background details provide comprehensive context."
