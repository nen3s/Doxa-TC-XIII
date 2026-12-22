class LLMError(Exception):
    """Erreur lors d'un appel au fournisseur LLM."""


class LLMConfigError(LLMError):
    """Clé ou modèle LLM absent de la configuration."""


class EmbeddingDimensionError(LLMError):
    """Dimension de vecteur reçue ne correspond pas à la valeur attendue."""