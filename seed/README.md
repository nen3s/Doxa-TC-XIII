# Seed & Dataset (`BE-B` & `AI-A`)

Placez les fichiers bruts du dataset de test dans `seed/raw/` (**ignoré par Git** via `.gitignore` pour ne pas exposer de données candidats dans le dépôt).

Ce dossier versionné doit contenir uniquement :
- les scripts de mapping / import idempotent vers PostgreSQL (`BE-B`) ;
- les scripts d'ingestion / chunking vers `/api/v1/ai-tools/chunks/upsert` (`AI-A`) ;
- un fichier anonymisé d'exemple de comptes de démo (6 rôles) et disponibilités d'évaluateurs (sans mot de passe réel).
