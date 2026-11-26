import os
import numpy as np
import pandas as pd
import streamlit as st
from config import GENRE_ID_TO_NAME
from tmdb_api import get_watch_providers


@st.cache_resource
def load_semantic_catalog():
    """Carica la matrice embeddings e il dataframe metadata una sola volta in RAM."""
    meta_path = "catalog_meta.parquet"
    emb_path = "catalog_embeddings.npz"

    if not os.path.exists(meta_path) or not os.path.exists(emb_path):
        return None, None

    df_meta = pd.read_parquet(meta_path)
    npz = np.load(emb_path)
    embeddings = npz["embeddings"]  # Shape: (N, 384)
    return df_meta, embeddings


def get_semantic_recommendations(
    target_id: int,
    target_media_type: str,
    top_k: int = 16,
    min_rating: float = 6.0,
    genre_names: tuple[str, ...] = (),
    year_range: tuple[int, int] = (1970, 2026),
    provider_ids: tuple[int, ...] = None,
    media_type_filter: str = "all"
):
    df_meta, embeddings = load_semantic_catalog()

    if df_meta is None or embeddings is None:
        return None

    # 1. Trova l'indice del film selezionato
    match = df_meta.index[(df_meta["id"] == target_id) & (df_meta["media_type"] == target_media_type)]
    if len(match) == 0:
        return None

    target_idx = int(match[0])
    target_vec = embeddings[target_idx]
    target_genres = set(df_meta.iloc[target_idx].get("genre_ids", []))

    # Cosine Similarity
    similarities = np.dot(embeddings, target_vec)

    # Maschera base
    mask = (df_meta.index != target_idx)
    mask &= (df_meta["vote_average"] >= min_rating)
    years = df_meta["year"].fillna(0).astype(int)
    mask &= (years >= year_range[0]) & (years <= year_range[1])

    if media_type_filter != "all":
        mask &= (df_meta["media_type"] == media_type_filter)

    valid_indices = np.where(mask)[0]
    if len(valid_indices) == 0:
        return []

    # APPLICA GENRE OVERLAP BOOST:
    # Se il film ha generi in comune col film cercato, diamo un piccolo bonus allo score (+0.08 per genere)
    # in modo da privilegiare l'universo/ambientazione (es. Fantasy/Avventura)
    final_scores = similarities[valid_indices].copy()

    if target_genres:
        candidate_genres = df_meta.iloc[valid_indices]["genre_ids"].tolist()
        boosts = np.array([
            len(set(g_list).intersection(target_genres)) * 0.05
            for g_list in candidate_genres
        ])
        final_scores += boosts

    sorted_order = np.argsort(-final_scores)
    top_indices = valid_indices[sorted_order]

    # 4. Filtraggio per generi e provider sui candidati ordinati
    results = []
    for idx in top_indices:
        row = df_meta.iloc[idx].to_dict()

        # Filtro Generi
        if genre_names:
            g_ids = row.get("genre_ids", [])
            nomi_g = [GENRE_ID_TO_NAME.get(gid) for gid in g_ids if gid in GENRE_ID_TO_NAME]
            if not any(g in genre_names for g in nomi_g):
                continue

        # Filtro Provider Streaming
        if provider_ids:
            provs = get_watch_providers(int(row["id"]), str(row["media_type"]))
            p_ids = [p["provider_id"] for p in provs if isinstance(p, dict) and "provider_id" in p]
            if not any(pid in provider_ids for pid in p_ids):
                continue

        # Assicura compatibilità con le chiavi attese da render_cards_grid
        m_type = row["media_type"]
        if m_type == "tv" and "name" not in row:
            row["name"] = row.get("title")
        if "release_date" not in row and row.get("year"):
            row["release_date"] = f"{row['year']}-01-01"
            row["first_air_date"] = f"{row['year']}-01-01"

        row["similarity_score"] = float(similarities[idx])
        results.append(row)

        if len(results) >= top_k:
            break

    return results