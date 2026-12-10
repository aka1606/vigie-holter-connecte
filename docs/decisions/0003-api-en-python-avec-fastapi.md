# 0003. API en Python avec FastAPI

Statut : acceptée, décembre 2026

## Contexte

Le service de la Pi est en Python et l'équipe le maîtrise. L'API doit valider strictement les entrées, être testée et rester simple à déployer.

## Décision

FastAPI avec SQLAlchemy 2, PostgreSQL en production et SQLite pour le développement et les tests. Le site du médecin est une application React en TypeScript, servie par l'API ou par un reverse proxy.

## Conséquences

- Validation des entrées par Pydantic, messages d'erreur reformulés en français pour le médecin.
- Les tests tournent sur SQLite en quelques secondes ; les triggers du journal sont écrits pour les deux bases.
- Le code est synchrone : les tâches périodiques sont exécutées hors de la boucle asyncio pour ne pas bloquer les requêtes.
