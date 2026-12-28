"""Connexion à Databricks : avec le jeton de .env s'il existe, sinon par le navigateur.

L'adresse de l'espace est lue dans .env. Sans jeton, à la première connexion, une page
s'ouvre dans le navigateur. Ensuite, la bibliothèque officielle garde l'accès
dans le dossier de l'utilisateur, hors du projet.

Usage : python src/connexion.py   (lance une petite requête de test)
"""
import os
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent


def client() -> WorkspaceClient:
    load_dotenv(RACINE / ".env")
    adresse = os.environ.get("DATABRICKS_HOST")
    if not adresse:
        raise SystemExit("DATABRICKS_HOST est vide dans .env")
    jeton = os.environ.pop("DATABRICKS_TOKEN", None)
    if jeton:  # Airflow n'a pas de navigateur : il utilise le jeton de .env
        os.environ["DATABRICKS_TOKEN"] = jeton
        return WorkspaceClient(host=adresse, token=jeton, auth_type="pat")
    return WorkspaceClient(host=adresse, auth_type="external-browser")


def sql(w: WorkspaceClient, requete: str) -> list[list]:
    """Lance une requête sur le SQL Warehouse et renvoie ses lignes."""
    entrepot = next(iter(w.warehouses.list()), None)
    if entrepot is None:
        raise SystemExit("Aucun SQL Warehouse dans cet espace.")
    r = w.statement_execution.execute_statement(warehouse_id=entrepot.id, statement=requete, wait_timeout="50s")
    while r.status.state in (StatementState.PENDING, StatementState.RUNNING):
        r = w.statement_execution.get_statement(r.statement_id)
    if r.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"{r.status.state} : {r.status.error.message if r.status.error else ''}")
    lignes, morceau = [], r.result
    while morceau:  # un long résultat arrive en plusieurs morceaux
        lignes += morceau.data_array or []
        if morceau.next_chunk_index is None:
            break
        morceau = w.statement_execution.get_statement_result_chunk_n(r.statement_id, morceau.next_chunk_index)
    return lignes


if __name__ == "__main__":
    w = client()
    print("Entrepôts :", [(e.name, e.cluster_size, str(e.state)) for e in w.warehouses.list()])
    print("Catalogues :", [c.name for c in w.catalogs.list()])
    print("Test SQL :", sql(w, "SELECT 1 + 1"))
