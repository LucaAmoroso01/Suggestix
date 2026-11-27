"""Modulo client e funzioni di caching per TMDB API."""

from __future__ import annotations
import os
import requests
import streamlit as st
from dotenv import load_dotenv
from config import GENRE_ID_TO_NAME, UNIFIED_GENRES

load_dotenv()

# Supporto compatibile sia per .env locale che per Streamlit Cloud Secrets
TMDB_TOKEN = os.getenv("TMDB_READ_TOKEN")
if not TMDB_TOKEN and hasattr(st, "secrets") and "TMDB_READ_TOKEN" in st.secrets:
    TMDB_TOKEN = st.secrets["TMDB_READ_TOKEN"]

BASE_URL = "https://api.themoviedb.org/3"
HEADERS = {
    "accept": "application/json",
    "Authorization": f"Bearer {TMDB_TOKEN}" if TMDB_TOKEN else ""
}


@st.cache_data(ttl=86400)
def get_overview_with_fallback(media_id: int, media_type: str, initial_overview: str | None) -> tuple[str, bool]:
    if initial_overview and initial_overview.strip():
        return initial_overview.strip(), False

    endpoint = f"{BASE_URL}/{media_type}/{media_id}"
    try:
        res = requests.get(endpoint, headers=HEADERS, params={"language": "en-US"}, timeout=4)
        if res.status_code == 200:
            en_overview = res.json().get("overview", "").strip()
            if en_overview:
                return en_overview, True
    except Exception:
        pass

    return "Nessuna trama disponibile né in italiano né in inglese.", False


@st.cache_data(ttl=86400)
def get_watch_providers(media_id: int, media_type: str) -> list[dict]:
    endpoint = f"{BASE_URL}/{media_type}/{media_id}/watch/providers"
    try:
        res = requests.get(endpoint, headers=HEADERS, timeout=4)
        if res.status_code == 200:
            results = res.json().get("results", {})
            it_providers = results.get("IT", {})
            return it_providers.get("flatrate", [])
    except Exception:
        pass
    return []


@st.cache_data(ttl=86400)
def get_trailer_url(media_id: int, media_type: str) -> str | None:
    for lang in ("it-IT", "en-US"):
        endpoint = f"{BASE_URL}/{media_type}/{media_id}/videos"
        try:
            res = requests.get(endpoint, headers=HEADERS, params={"language": lang}, timeout=4)
            if res.status_code == 200:
                videos = res.json().get("results", [])
                for v in videos:
                    if v.get("site") == "YouTube" and v.get("type") in ("Trailer", "Teaser"):
                        return f"https://www.youtube.com/watch?v={v['key']}"
        except Exception:
            pass
    return None


def search_media(query: str, media_type_filter: str) -> list[dict]:
    if media_type_filter == "all":
        endpoint = f"{BASE_URL}/search/multi"
        params = {"query": query, "language": "it-IT", "page": 1}
        res = requests.get(endpoint, headers=HEADERS, params=params, timeout=6)
        if res.status_code != 200:
            return []
        return [item for item in res.json().get("results", []) if item.get("media_type") in ("movie", "tv")]
    else:
        endpoint = f"{BASE_URL}/search/{media_type_filter}"
        params = {"query": query, "language": "it-IT", "page": 1}
        res = requests.get(endpoint, headers=HEADERS, params=params, timeout=6)
        if res.status_code != 200:
            return []
        results = res.json().get("results", [])
        for item in results:
            item["media_type"] = media_type_filter
        return results


@st.cache_data(ttl=1800)
def get_filtered_recommendations(
    media_id: int,
    media_type: str,
    min_rating: float,
    sort_by: str,
    genre_names: tuple[str, ...],
    provider_ids: tuple[int, ...] | None,
    year_range: tuple[int, int],
    max_total_results: int = 16
) -> list[dict]:
    raw_pool = []
    for p in range(1, 4):
        endpoint = f"{BASE_URL}/{media_type}/{media_id}/recommendations"
        res = requests.get(endpoint, headers=HEADERS, params={"language": "it-IT", "page": p}, timeout=6)
        if res.status_code != 200:
            break
        data = res.json()
        results = data.get("results", [])
        if not results:
            break
        raw_pool.extend(results)
        if p >= data.get("total_pages", 1):
            break

    min_y, max_y = year_range
    filtrati = []

    for r in raw_pool:
        if r.get("vote_average", 0) < min_rating:
            continue

        date_str = r.get("release_date") if media_type == "movie" else r.get("first_air_date")
        if date_str and len(date_str) >= 4 and date_str[:4].isdigit():
            anno = int(date_str[:4])
            if anno < min_y or anno > max_y:
                continue
        elif min_y > 1970:
            continue

        if genre_names:
            nomi_g = [GENRE_ID_TO_NAME.get(gid) for gid in r.get("genre_ids", []) if gid in GENRE_ID_TO_NAME]
            if r.get("original_language") == "ko" and 18 in r.get("genre_ids", []):
                nomi_g.append("K-Drama")
            if not any(g in genre_names for g in nomi_g):
                continue

        if provider_ids:
            item_provs = get_watch_providers(r["id"], media_type)
            item_prov_ids = [p["provider_id"] for p in item_provs if "provider_id" in p]
            if not any(pid in provider_ids for pid in item_prov_ids):
                continue

        r["media_type"] = media_type
        filtrati.append(r)

    if sort_by.startswith("vote_average"):
        filtrati.sort(key=lambda x: x.get("vote_average", 0), reverse=True)
    else:
        filtrati.sort(key=lambda x: x.get("popularity", 0), reverse=True)

    return filtrati[:max_total_results]


@st.cache_data(ttl=1800)
def discover_single_page(
    media_type_filter: str, 
    genre_names: tuple[str, ...], 
    min_rating: float, 
    sort_by: str, 
    provider_ids: tuple[int, ...] | None,
    year_range: tuple[int, int],
    page: int,
    with_original_language: str | None = None
) -> tuple[list[dict], bool, int]:
    target_types = ["movie", "tv"] if media_type_filter == "all" else [media_type_filter]
    collected = []
    has_next = False
    total_pages_detected = 1

    for m_type in target_types:
        params = {
            "language": "it-IT",
            "page": page,
            "sort_by": sort_by,
            "vote_average.gte": min_rating,
            "vote_count.gte": 25,
            "watch_region": "IT"
        }

        # Applica il filtro della lingua originale scelto nella UI
        if with_original_language:
            params["with_original_language"] = with_original_language

        min_y, max_y = year_range
        if m_type == "movie":
            params["primary_release_date.gte"] = f"{min_y}-01-01"
            params["primary_release_date.lte"] = f"{max_y}-12-31"
            params["with_runtime.gte"] = 60
        else:
            params["first_air_date.gte"] = f"{min_y}-01-01"
            params["first_air_date.lte"] = f"{max_y}-12-31"

        if genre_names:
            ids_for_type = []
            for g_name in genre_names:
                cfg = UNIFIED_GENRES.get(g_name, {})
                ids_for_type.extend(cfg.get(m_type, []))
                # Se l'utente non ha specificato una lingua manuale e seleziona K-Drama, usa 'ko'
                if not with_original_language and "original_language" in cfg:
                    params["with_original_language"] = cfg["original_language"]

            if ids_for_type:
                params["with_genres"] = "|".join(map(str, ids_for_type))

        if provider_ids:
            params["with_watch_providers"] = "|".join(map(str, provider_ids))
            params["with_watch_monetization_types"] = "flatrate"
        
        res = requests.get(f"{BASE_URL}/discover/{m_type}", headers=HEADERS, params=params, timeout=6)
        if res.status_code == 200:
            data = res.json()
            raw = data.get("results", [])
            for item in raw:
                item["media_type"] = m_type
            collected.extend(raw)
            total_pages_detected = max(total_pages_detected, data.get("total_pages", 1))
            if page < data.get("total_pages", 1):
                has_next = True

    if sort_by.startswith("vote_average"):
        collected.sort(key=lambda x: x.get("vote_average", 0), reverse=True)
    else:
        collected.sort(key=lambda x: x.get("popularity", 0), reverse=True)

    return collected[:16], has_next, total_pages_detected