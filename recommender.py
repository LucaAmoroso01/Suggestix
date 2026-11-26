import os
import numpy as np
import pandas as pd
import streamlit as st
from config import GENRE_ID_TO_NAME
from tmdb_api import get_watch_providers


@st.cache_resource
def load_semantic_catalog():
    meta_path = "catalog_meta.parquet"
    emb_path = "catalog_embeddings.npz"

    if not os.path.exists(meta_path) or not os.path.exists(emb_path):
        return None, None

    df_meta = pd.read_parquet(meta_path)
    npz = np.load(emb_path)
    embeddings = npz["embeddings"]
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

    # Cast esplicito dell'id per sicurezza
    target_id = int(target_id)
    df_ids = df_meta["id"].astype(int)

    match = df_meta.index[(df_ids == target_id) & (df_meta["media_type"] == target_media_type)]
    if len(match) == 0:
        return None

    target_idx = int(match[0])
    target_vec = embeddings[target_idx]

    # Generi del titolo cercato (es. [12, 14, 28] per Il Signore degli Anelli)
    target_genres = set(df_meta.iloc[target_idx].get("genre_ids", []))

    # 1. Somiglianza semantica pura tra trame (valori tra ~0.3 e 0.9)
    semantic_scores = np.dot(embeddings, target_vec)

    # Maschera base
    mask = (df_meta.index != target_idx)
    mask &= (df_meta["vote_average"] >= min_rating)
    years = pd.to_numeric(df_meta["year"], errors="coerce").fillna(0).astype(int)
    mask &= (years >= year_range[0]) & (years <= year_range[1])

    if media_type_filter != "all":
        mask &= (df_meta["media_type"] == media_type_filter)

    valid_indices = np.where(mask)[0]
    if len(valid_indices) == 0:
        return []

    # 2. CALCOLO PUNTEGGIO IBRIDO
    # Se il titolo cercato ha generi, calcoliamo l'indice di Jaccard sui generi:
    # Jaccard = |Generi_in_comune| / |Totale_generi_unici|
    candidate_scores = semantic_scores[valid_indices].copy()

    if target_genres:
        candidate_genres_list = df_meta.iloc[valid_indices]["genre_ids"].tolist()

        genre_similarity = []
        for g_arr in candidate_genres_list:
            g_set = set(g_arr) if g_arr is not None else set()
            if not g_set:
                genre_similarity.append(0.0)
            else:
                inter = len(target_genres.intersection(g_set))
                union = len(target_genres.union(g_set))
                genre_similarity.append(inter / union if union > 0 else 0.0)

        genre_similarity = np.array(genre_similarity)

        # Formula combinata: 60% semantica + 40% affinità di genere
        # In questo modo una commedia con trama simile prenderà 0 sui generi e scivolerà in fondo,
        # mentre saghe fantasy/avventura schizzeranno in cima.
        final_scores = (0.60 * candidate_scores) + (0.40 * genre_similarity)
    else:
        final_scores = candidate_scores

    sorted_order = np.argsort(-final_scores)
    top_indices = valid_indices[sorted_order]

    # Seleziona i risultati applicando eventuali filtri secondari
    results = []
    for idx in top_indices:
        row = df_meta.iloc[idx].to_dict()

        # Filtro generi (solo se l'utente ha selezionato generi espliciti nella UI)
        if genre_names and len(genre_names) > 0:
            raw_genres = row.get("genre_ids")
            if raw_genres is not None:
                g_list = list(raw_genres)
                nomi_g = [GENRE_ID_TO_NAME.get(int(gid)) for gid in g_list if int(gid) in GENRE_ID_TO_NAME]
                if not any(g in genre_names for g in nomi_g):
                    continue
            else:
                continue

        # Filtro provider (solo se specificato)
        if provider_ids and len(provider_ids) > 0:
            provs = get_watch_providers(int(row["id"]), str(row["media_type"]))
            p_ids = [p["provider_id"] for p in provs if isinstance(p, dict) and "provider_id" in p]
            if not any(pid in provider_ids for pid in p_ids):
                continue

        # Normalizzazione chiavi per render_cards_grid
        m_type = str(row["media_type"])
        if m_type == "tv" and not row.get("name"):
            row["name"] = row.get("title")
        if not row.get("release_date") and row.get("year"):
            row["release_date"] = f"{int(row['year'])}-01-01"
            row["first_air_date"] = f"{int(row['year'])}-01-01"

        row["similarity_score"] = float(similarities[idx])
        results.append(row)

        if len(results) >= top_k:
            break

    return results