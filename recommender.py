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
        languages: tuple[str, ...] = (),
        genre_names: tuple[str, ...] = (),
        year_range: tuple[int, int] = (1970, 2026),
        provider_ids: tuple[int, ...] = None,
        media_type_filter: str = "all",
):
    df_meta, embeddings = load_semantic_catalog()

    if df_meta is None or embeddings is None:
        return None

    target_id = int(target_id)
    df_ids = df_meta["id"].astype(int)

    match = df_meta.index[
        (df_ids == target_id) & (df_meta["media_type"] == target_media_type)
        ]
    if len(match) == 0:
        return None

    target_idx = int(match[0])
    target_vec = embeddings[target_idx]
    target_row = df_meta.iloc[target_idx]

    # Parsing robusto dei generi target (conversione esplicita a int nativo)
    raw_target_genres = target_row.get("genre_ids", [])
    target_genres = {
        int(x) for x in raw_target_genres
        if str(x).isdigit() or isinstance(x, (int, np.integer))
    }
    len_target_g = len(target_genres)
    target_coll = target_row.get("collection_id")
    is_target_anim = 16 in target_genres

    # 1. Calcolo affinità semantica (dot product su vettori normalizzati L2)
    similarities = np.dot(embeddings, target_vec)

    # 2. Maschera di filtraggio su catalogo
    mask = df_meta.index != target_idx
    mask &= df_meta["vote_average"] >= min_rating

    # Filtro sulla lingua originale (se selezionata nella UI)
    if languages and len(languages) > 0 and "original_language" in df_meta.columns:
        mask &= df_meta["original_language"].isin(languages)

    years = (
        pd.to_numeric(df_meta["year"], errors="coerce").fillna(0).astype(int)
    )
    mask &= (years >= year_range[0]) & (years <= year_range[1])

    if media_type_filter != "all":
        mask &= df_meta["media_type"] == media_type_filter

    valid_indices = np.where(mask)[0]
    if len(valid_indices) == 0:
        return []

    # 3. Calcolo score ibrido universale
    final_scores = []
    for idx in valid_indices:
        sem_score = float(similarities[idx])
        c_row = df_meta.iloc[idx]

        # Generi candidato normalizzati
        raw_c_genres = c_row.get("genre_ids", [])
        c_genres = {
            int(x) for x in raw_c_genres
            if str(x).isdigit() or isinstance(x, (int, np.integer))
        }

        # Copertura asimmetrica concava
        overlap = target_genres.intersection(c_genres)
        raw_cov = (len(overlap) / len_target_g) if len_target_g > 0 else 0.0
        genre_coverage = np.sqrt(raw_cov)

        # Franchise boost oggettivo da TMDB collection
        c_coll = c_row.get("collection_id")
        saga_boost = (
            0.18
            if (
                    target_coll is not None
                    and c_coll is not None
                    and not pd.isna(target_coll)
                    and not pd.isna(c_coll)
                    and target_coll == c_coll
            )
            else 0.0
        )

        # Soft prior di popolarità/affidabilità (scala logaritmica sui voti, max +0.04)
        v_count = float(c_row.get("vote_count", 0))
        pop_boost = 0.04 * min(1.0, np.log10(max(v_count, 1.0)) / 4.0)

        # Coerenza di formato (Live-Action vs Animazione)
        is_cand_anim = 16 in c_genres
        if is_target_anim != is_cand_anim:
            anim_penalty = 0.25
        else:
            anim_penalty = 0.0

        score = (
                (0.72 * sem_score)
                + (0.24 * genre_coverage)
                + saga_boost
                + pop_boost
                - anim_penalty
        )
        final_scores.append(score)

    final_scores = np.array(final_scores)
    sorted_order = np.argsort(-final_scores)
    top_indices = valid_indices[sorted_order]

    # 4. Formattazione e filtri a runtime (provider streaming / generi specifici)
    results = []
    for idx in top_indices:
        row = df_meta.iloc[idx].to_dict()

        if genre_names and len(genre_names) > 0:
            raw_genres = row.get("genre_ids")
            if raw_genres is not None:
                g_list = list(raw_genres)
                nomi_g = [
                    GENRE_ID_TO_NAME.get(int(gid))
                    for gid in g_list
                    if int(gid) in GENRE_ID_TO_NAME
                ]
                if not any(g in genre_names for g in nomi_g):
                    continue
            else:
                continue

        if provider_ids and len(provider_ids) > 0:
            provs = get_watch_providers(int(row["id"]), str(row["media_type"]))
            p_ids = [
                p["provider_id"]
                for p in provs
                if isinstance(p, dict) and "provider_id" in p
            ]
            if not any(pid in provider_ids for pid in p_ids):
                continue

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