from __future__ import annotations
import os
import random
import requests
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

load_dotenv()
TMDB_TOKEN = os.getenv("TMDB_READ_TOKEN")

if not TMDB_TOKEN:
    st.error("Chiave TMDB_READ_TOKEN non trovata nel file .env! Verificala prima di proseguire.")
    st.stop()

BASE_URL = "https://api.themoviedb.org/3"
HEADERS = {
    "accept": "application/json",
    "Authorization": f"Bearer {TMDB_TOKEN}"
}

# --- MAPPA GENERI UNIFICATA ---
UNIFIED_GENRES = {
    "Azione & Avventura": {"movie": [28, 12], "tv": [10759]},
    "Animazione": {"movie": [16], "tv": [16]},
    "Commedia": {"movie": [35], "tv": [35]},
    "Crime": {"movie": [80], "tv": [80]},
    "Documentario": {"movie": [99], "tv": [99]},
    "Dramma": {"movie": [18], "tv": [18]},
    "Famiglia": {"movie": [10751], "tv": [10751]},
    "Fantascienza & Fantasy": {"movie": [878, 14], "tv": [10765]},
    "Guerra": {"movie": [10752], "tv": [10768]},
    "Horror": {"movie": [27], "tv": [27]},
    "K-Drama": {"movie": [18], "tv": [18], "original_language": "ko"},
    "Mistero": {"movie": [9648], "tv": [9648]},
    "Musica": {"movie": [10402], "tv": [10402]},
    "Romance": {"movie": [10749], "tv": [10749]},
    "Storia": {"movie": [36], "tv": [36]},
    "Thriller": {"movie": [53], "tv": [53]},
    "Western": {"movie": [37], "tv": [37]},
}

GENRE_ID_TO_NAME = {}
for nome, mapping in UNIFIED_GENRES.items():
    if nome == "K-Drama":
        continue
    for mid in mapping.get("movie", []):
        GENRE_ID_TO_NAME[mid] = nome
    for tid in mapping.get("tv", []):
        GENRE_ID_TO_NAME[tid] = nome

POPULAR_PROVIDERS = {
    "Netflix": [8],
    "Amazon Prime Video": [119],
    "Disney+": [337],
    "Now TV": [39],
    "TIMVISION": [109],
    "Apple TV+": [350, 1853],
    "Paramount+": [531, 582],
    "Max / HBO Max": [1899, 1825],
    "Sky Go": [29],
    "RaiPlay": [222],
    "Mediaset Infinity": [538, 583],
    "Discovery+": [524, 581],
    "Crunchyroll": [283],
    "MUBI": [11, 201]
}

# --- FUNZIONI API CON CACHING ---
@st.cache_data(ttl=86400)
def get_overview_with_fallback(media_id: int, media_type: str, initial_overview: str | None) -> tuple[str, bool]:
    """Restituisce la trama; se assente in italiano, recupera quella in inglese."""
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
    """Recupera le piattaforme di streaming in abbonamento disponibili in Italia."""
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
    """Recupera il trailer ufficiale YouTube cercando prima in italiano, poi originale."""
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

def render_providers_icons_only(providers: list[dict]):
    """Mostra i provider su una riga orizzontale scorrevole fluida."""
    if not providers:
        return

    items_html = ""
    for p in providers[:8]:
        logo_path = p.get("logo_path")
        if logo_path:
            logo = f"https://image.tmdb.org/t/p/w92{logo_path}"
            nome = p.get("provider_name", "").replace('"', '&quot;')
            items_html += f'''
            <div class="prov-btn" tabindex="0" 
                 onmouseenter="setLabel('{nome}')" 
                 onmouseleave="setLabel('')" 
                 onclick="setLabel('{nome}')">
                <img src="{logo}" alt="{nome}">
            </div>
            '''

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      * {{ box-sizing: border-box; }}
      body {{
        margin: 0; padding: 0; background: transparent;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        overflow: hidden;
      }}
      .prov-scroll {{
        display: flex; gap: 6px; align-items: center;
        overflow-x: auto; white-space: nowrap; padding: 2px;
        scrollbar-width: thin; scrollbar-color: rgba(255,255,255,0.2) transparent;
        -webkit-overflow-scrolling: touch;
      }}
      .prov-scroll::-webkit-scrollbar {{ height: 3px; }}
      .prov-scroll::-webkit-scrollbar-thumb {{
        background: rgba(255, 255, 255, 0.2); border-radius: 3px;
      }}
      .prov-btn {{ flex: 0 0 auto; cursor: pointer; outline: none; }}
      .prov-btn img {{
        width: 28px; height: 28px; border-radius: 6px; object-fit: cover;
        box-shadow: 0 2px 4px rgba(0,0,0,0.3);
        transition: filter 0.15s ease; display: block;
      }}
      .prov-btn:hover img, .prov-btn:focus img {{
        filter: brightness(1.2); outline: 2px solid #3b82f6;
      }}
      #prov-label {{
        font-size: 10px; color: #94a3b8; font-weight: 500;
        height: 14px; line-height: 14px; margin-top: 3px;
        white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
      }}
    </style>
    <script>
      function setLabel(text) {{ document.getElementById('prov-label').innerText = text; }}
    </script>
    </head>
    <body>
      <div class="prov-scroll">{items_html}</div>
      <div id="prov-label"></div>
    </body>
    </html>
    """
    components.html(html_content, height=52)

def search_media(query: str, media_type_filter: str) -> list[dict]:
    """Cerca titoli rispettando il filtro sul tipo di media."""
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
    """Recupera fino a 3 pagine di raccomandazioni e le filtra per parametri utente."""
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
    page: int
) -> tuple[list[dict], bool, int]:
    """Scarica 1 pagina escludendo cortometraggi (< 60 min)."""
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
                if "original_language" in cfg:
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

def render_cards_grid(items: list[dict]):
    """Griglia 4x4 istantanea con lazy-loading dei dettagli."""
    if not items:
        return

    for row_start in range(0, len(items), 4):
        cols = st.columns(4)
        for col_idx in range(4):
            item_idx = row_start + col_idx
            if item_idx < len(items):
                r = items[item_idx]
                m_type = r.get("media_type", "movie")
                titolo = r.get("title") if m_type == "movie" else r.get("name")
                data = r.get("release_date") if m_type == "movie" else r.get("first_air_date")
                anno = data[:4] if data else "N/D"
                voto = round(r.get("vote_average", 0), 1)
                poster = r.get("poster_path")
                tipo_label = "Film" if m_type == "movie" else "Serie TV"

                with cols[col_idx]:
                    if poster:
                        st.markdown(
                            f'<div class="movie-poster-wrap"><img src="https://image.tmdb.org/t/p/w342{poster}" class="movie-poster-img"></div>',
                            unsafe_allow_html=True
                        )
                    else:
                        st.markdown(
                            '<div class="movie-poster-wrap no-img"><span>Nessuna locandina</span></div>',
                            unsafe_allow_html=True
                        )

                    st.markdown(
                        f"<div class='movie-title-box'><b>{titolo}</b> ({anno})<br><small style='color:#94a3b8;'>{tipo_label} • ⭐ {voto}/10</small></div>", 
                        unsafe_allow_html=True
                    )
                    
                    with st.expander("Dettagli"):
                        # Esegue le chiamate solo quando l'utente espande la card
                        trama_testo, is_en = get_overview_with_fallback(r["id"], m_type, r.get("overview"))
                        if is_en:
                            st.caption("⚠️ *Trama in inglese:*")
                        st.write(trama_testo)

                        generi_item = list(dict.fromkeys([
                            GENRE_ID_TO_NAME.get(gid) 
                            for gid in r.get("genre_ids", []) 
                            if gid in GENRE_ID_TO_NAME
                        ]))
                        if r.get("original_language") == "ko" and 18 in r.get("genre_ids", []):
                            generi_item.append("K-Drama")

                        if generi_item:
                            st.caption(f"**Generi:** {', '.join(generi_item)}")

                        trailer_url = get_trailer_url(r["id"], m_type)
                        if trailer_url:
                            st.video(trailer_url)

                        provs = get_watch_providers(r["id"], m_type)
                        if provs:
                            st.markdown("**Streaming:**")
                            render_providers_icons_only(provs)

# --- CONFIGURAZIONE E STILI ---
st.set_page_config(page_title="Suggestix", page_icon="🎬", layout="wide")

if "current_page" not in st.session_state:
    st.session_state.current_page = 1
if "last_query" not in st.session_state:
    st.session_state.last_query = ""
if "random_pick" not in st.session_state:
    st.session_state.random_pick = None

# CSS globale: rimozione header sviluppatore Streamlit + layout compatto
st.markdown("""
<style>
  header[data-testid="stHeader"] {
    display: none !important;
  }
  footer {
    display: none !important;
  }
  .block-container {
    padding-top: 2rem !important;
  }

  .movie-poster-wrap {
    width: 100%;
    height: 240px;
    border-radius: 8px;
    overflow: hidden;
    background-color: rgba(255, 255, 255, 0.03);
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 6px;
  }
  .movie-poster-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    border-radius: 8px;
  }
  .movie-poster-wrap.no-img {
    border: 1px dashed rgba(255, 255, 255, 0.2);
    color: #64748b;
    font-size: 0.8rem;
  }
  .movie-title-box {
    min-height: 48px;
    font-size: 0.9rem;
    line-height: 1.3;
    margin-bottom: 6px;
  }

  div[data-baseweb="popover"], div[data-baseweb="popover"] > div {
    max-height: none !important;
    overflow: visible !important;
  }
  div[data-baseweb="menu"] {
    max-height: 200px !important;
    overflow-y: auto !important;
    overscroll-behavior: contain !important;
  }
  ul[data-baseweb="menu"] {
    max-height: none !important;
    overflow: visible !important;
  }
  ul[data-baseweb="menu"] li, ul[data-baseweb="menu"] li[aria-selected="true"], ul[data-baseweb="menu"] li div {
    background-color: transparent !important;
  }
  ul[data-baseweb="menu"] li:hover, ul[data-baseweb="menu"] li:hover div {
    background-color: rgba(255, 255, 255, 0.1) !important;
  }
</style>
""", unsafe_allow_html=True)

st.title("🎬 Suggestix")

query = st.text_input(
    "Cerca un titolo (lascia vuoto per esplorare direttamente con i filtri):", 
    placeholder="Es. Inception, Dark, Breaking Bad..."
)

if query != st.session_state.last_query:
    st.session_state.current_page = 1
    st.session_state.last_query = query
    st.session_state.random_pick = None

# Filtri: Riga 1
col_tipo, col_gen, col_rat, col_sort = st.columns([1.2, 2, 1, 1.2])

with col_tipo:
    opzioni_tipo = {
        "Tutti": "all",
        "Solo Film": "movie",
        "Solo Serie TV": "tv"
    }
    scelta_tipo_label = st.selectbox("Tipo:", list(opzioni_tipo.keys()))
    media_type_filter = opzioni_tipo[scelta_tipo_label]

with col_gen:
    filtro_generi = st.multiselect(
        "Generi:", 
        options=sorted(list(UNIFIED_GENRES.keys())), 
        placeholder="Tutti i generi"
    )

with col_rat:
    min_rating = st.slider("Voto minimo:", 0.0, 10.0, 6.0, 0.5)

with col_sort:
    ordinamento = st.selectbox("Ordina per:", ["Popolarità", "Voto medio più alto"])
    sort_key = "vote_average.desc" if ordinamento == "Voto medio più alto" else "popularity.desc"

# Filtri: Riga 2 (Periodo di uscita e Piattaforme streaming)
col_yr, col_prov = st.columns([1.5, 2.5])

with col_yr:
    year_range = st.slider("Periodo di uscita:", 1970, 2026, (1995, 2026))

with col_prov:
    selected_providers_names = st.multiselect(
        "I tuoi abbonamenti streaming:",
        options=list(POPULAR_PROVIDERS.keys()),
        placeholder="Tutte le piattaforme"
    )

selected_provider_ids = []
for nome in selected_providers_names:
    selected_provider_ids.extend(POPULAR_PROVIDERS[nome])

st.divider()

# --- LOGICA APPLICATIVA ---
if query.strip():
    risultati = search_media(query.strip(), media_type_filter)
    
    if not risultati:
        st.warning("Nessun titolo trovato con questi parametri.")
    else:
        opzioni = {}
        for r in risultati:
            tipo = r.get("media_type")
            titolo = r.get("title") if tipo == "movie" else r.get("name")
            data = r.get("release_date") if tipo == "movie" else r.get("first_air_date")
            anno = data[:4] if data else "N/D"
            etichetta = f"{titolo} ({anno}) - [{'Film' if tipo == 'movie' else 'Serie TV'}]"
            opzioni[etichetta] = r

        scelta_label = st.selectbox("Seleziona il titolo corrispondente:", list(opzioni.keys()))
        selected_item = opzioni[scelta_label]
        media_type = selected_item["media_type"]
        media_id = selected_item["id"]

        c_img, c_info = st.columns([1, 4])
        with c_img:
            if selected_item.get("poster_path"):
                st.image(f"https://image.tmdb.org/t/p/w300{selected_item['poster_path']}")
            else:
                st.info("Nessuna locandina")
        with c_info:
            nome_sel = selected_item.get("title") if media_type == "movie" else selected_item.get("name")
            data_sel = selected_item.get("release_date") if media_type == "movie" else selected_item.get("first_air_date")
            voto_sel = round(selected_item.get("vote_average", 0), 1)
            
            generi_sel = list(dict.fromkeys([
                GENRE_ID_TO_NAME.get(gid) 
                for gid in selected_item.get("genre_ids", []) 
                if gid in GENRE_ID_TO_NAME
            ]))
            if selected_item.get("original_language") == "ko" and 18 in selected_item.get("genre_ids", []):
                generi_sel.append("K-Drama")

            st.subheader(f"{nome_sel} ({data_sel[:4] if data_sel else 'N/D'})")
            st.write(f"⭐ **Voto:** {voto_sel}/10 | 🏷️ **Generi:** {', '.join(generi_sel) if generi_sel else 'N/D'}")
            
            trama_principale, is_en_sel = get_overview_with_fallback(media_id, media_type, selected_item.get("overview"))
            if is_en_sel:
                st.caption("⚠️ *Trama in inglese:*")
            st.write(trama_principale)

            trailer_sel = get_trailer_url(media_id, media_type)
            if trailer_sel:
                st.video(trailer_sel)

            provs_sel = get_watch_providers(media_id, media_type)
            if provs_sel:
                st.markdown("**Disponibile in streaming su:**")
                render_providers_icons_only(provs_sel)

        st.subheader("Titoli simili consigliati")
        MAX_CONSIGLIATI = 16

        raccomandati_filtrati = get_filtered_recommendations(
            media_id=media_id,
            media_type=media_type,
            min_rating=min_rating,
            sort_by=sort_key,
            genre_names=tuple(filtro_generi),
            provider_ids=tuple(selected_provider_ids) if selected_provider_ids else None,
            year_range=year_range,
            max_total_results=MAX_CONSIGLIATI
        )

        if not raccomandati_filtrati:
            st.info("Nessun titolo simile soddisfa tutti i filtri impostati (voto, periodo, generi o abbonamenti streaming).")
        else:
            render_cards_grid(raccomandati_filtrati)

else:
    col_head, col_rnd = st.columns([3, 1])
    with col_head:
        st.subheader(f"Esplora: {scelta_tipo_label}")
    with col_rnd:
        trigger_random = st.button("🎲 Cosa guardo stasera?")

    risultati, has_next, total_pages = discover_single_page(
        media_type_filter=media_type_filter,
        genre_names=tuple(filtro_generi),
        min_rating=min_rating,
        sort_by=sort_key,
        provider_ids=tuple(selected_provider_ids) if selected_provider_ids else None,
        year_range=year_range,
        page=st.session_state.current_page
    )

    if trigger_random:
        random_page = random.randint(1, min(total_pages, 10))
        rnd_pool, _, _ = discover_single_page(
            media_type_filter=media_type_filter,
            genre_names=tuple(filtro_generi),
            min_rating=min_rating,
            sort_by="popularity.desc",
            provider_ids=tuple(selected_provider_ids) if selected_provider_ids else None,
            year_range=year_range,
            page=random_page
        )
        if rnd_pool:
            st.session_state.random_pick = random.choice(rnd_pool)
        else:
            st.session_state.random_pick = None

    if st.session_state.random_pick:
        rp = st.session_state.random_pick
        rp_type = rp.get("media_type", "movie")
        rp_title = rp.get("title") if rp_type == "movie" else rp.get("name")
        rp_date = rp.get("release_date") if rp_type == "movie" else rp.get("first_air_date")
        rp_year = rp_date[:4] if rp_date else "N/D"
        
        with st.container():
            st.info(f"🎯 **Pescata per te:** {rp_title} ({rp_year}) — ⭐ {round(rp.get('vote_average', 0), 1)}/10")
            c_rp1, c_rp2 = st.columns([1, 4])
            with c_rp1:
                if rp.get("poster_path"):
                    st.image(f"https://image.tmdb.org/t/p/w300{rp['poster_path']}")
            with c_rp2:
                rp_ov, _ = get_overview_with_fallback(rp["id"], rp_type, rp.get("overview"))
                st.write(rp_ov)
                rp_trailer = get_trailer_url(rp["id"], rp_type)
                if rp_trailer:
                    st.video(rp_trailer)
                rp_provs = get_watch_providers(rp["id"], rp_type)
                if rp_provs:
                    st.markdown("**Disponibile su:**")
                    render_providers_icons_only(rp_provs)
            st.divider()

    if not risultati:
        st.info("Nessun contenuto trovato con questi parametri.")
    else:
        render_cards_grid(risultati)

        st.write("")
        b1, b2, b3 = st.columns([1, 2, 1])
        with b1:
            if st.button("⬅️ Precedente", disabled=(st.session_state.current_page <= 1)):
                st.session_state.current_page -= 1
                st.rerun()
        with b2:
            st.markdown(f"<div style='text-align: center; color: #94a3b8; padding-top: 8px;'>Pagina {st.session_state.current_page}</div>", unsafe_allow_html=True)
        with b3:
            if st.button("Successiva ➡️", disabled=not has_next):
                st.session_state.current_page += 1
                st.rerun()