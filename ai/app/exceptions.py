class LLMError(Exception):
    """Erreur lors d'un appel au fournisseur LLM."""


class EmbeddingDimensionError(LLMError):
    """Dimension de vecteur reçue ne correspond pas à la valeur attendue."""