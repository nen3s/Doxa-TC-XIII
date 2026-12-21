# Seed & Dataset (`BE-B` & `AI-A`)

Placez les fichiers bruts PDF ou DOCX du dataset de test dans `seed/raw/` (**ignoré par Git** via `.gitignore` pour ne pas exposer de données candidats dans le dépôt).

L'ingestion en mode dry-run ne fait aucun appel réseau. Les pages sont conservées pour les PDF ; elles sont inconnues (`null`) pour les DOCX, car le format ne fournit pas de pagination fiable :

```powershell
python seed\ingest_chunks.py --input-dir seed\raw
```

L'upload réel exige un mapping complet (`cv_file`, `application_id`, `offer_id`) et un JWT
utilisateur dans `INGEST_JWT`. Ne l'exécutez qu'après validation du contrat Backend :

```powershell
python seed\ingest_chunks.py --send --input-dir seed\raw --mapping seed\mapping.csv
```

Ce dossier versionné doit contenir uniquement :
- les scripts de mapping / import idempotent vers PostgreSQL (`BE-B`) ;
- les scripts d'ingestion / chunking vers `/api/v1/ai-tools/chunks/upsert` (`AI-A`) ;
- un fichier anonymisé d'exemple de comptes de démo (6 rôles) et disponibilités d'évaluateurs (sans mot de passe réel).
