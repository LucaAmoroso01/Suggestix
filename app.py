from __future__ import annotations
import random
import streamlit as st
import streamlit.components.v1 as components
from recommender import get_semantic_recommendations
from config import UNIFIED_GENRES, GENRE_ID_TO_NAME, POPULAR_PROVIDERS
from tmdb_api import (
    TMDB_TOKEN,
    get_overview_with_fallback,
    get_watch_providers,
    get_trailer_url,
    search_media,
    discover_single_page,
)

if not TMDB_TOKEN:
    st.error("Chiave TMDB_READ_TOKEN non configurata né in .env né nei Secrets di Streamlit!")
    st.stop()

# Mappa lingue: etichetta UI -> codice ISO TMDB
LANGUAGES_MAP = {
    "Inglese": "en",
    "Italiano": "it",
    "Francese": "fr",
    "Spagnolo": "es",
    "Tedesco": "de",
    "Giapponese": "ja",
    "Coreano": "ko",
}


def render_providers_icons_only(providers: list[dict]):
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


def render_cards_grid(items: list[dict]):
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


ICON_URL = "https://raw.githubusercontent.com/LucaAmoroso01/Suggestix/main/icon.jpg"

components.html(
    f"""
    <script>
      const parentDoc = window.parent.document;

      // Favicon standard
      let linkFav = parentDoc.querySelector("link[rel*='icon']") || parentDoc.createElement('link');
      linkFav.type = 'image/jpeg';
      linkFav.rel = 'shortcut icon';
      linkFav.href = '{ICON_URL}';
      parentDoc.getElementsByTagName('head')[0].appendChild(linkFav);

      // Icona Apple / PWA per schermata Home
      let linkTouch = parentDoc.querySelector("link[rel='apple-touch-icon']") || parentDoc.createElement('link');
      linkTouch.rel = 'apple-touch-icon';
      linkTouch.href = '{ICON_URL}';
      parentDoc.getElementsByTagName('head')[0].appendChild(linkTouch);
    </script>
    """,
    height=0,
    width=0
)

st.set_page_config(
    page_title="Suggestix",
    page_icon=ICON_URL,
    layout="wide"
)

if "current_page" not in st.session_state:
    st.session_state.current_page = 1
if "last_query" not in st.session_state:
    st.session_state.last_query = ""
if "random_pick" not in st.session_state:
    st.session_state.random_pick = None

st.markdown(f"""
<head>
  <link rel="apple-touch-icon" href="{ICON_URL}">
  <link rel="icon" type="image/jpeg" href="{ICON_URL}">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-title" content="Suggestix">
</head>
<style>
  header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"], #MainMenu {{
    display: none !important;
    visibility: hidden !important;
    height: 0 !important;
  }}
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

# Riga Filtri 1
col_tipo, col_gen, col_rat, col_sort = st.columns([1.2, 2, 1, 1.2])

with col_tipo:
    opzioni_tipo = {"Tutti": "all", "Solo Film": "movie", "Solo Serie TV": "tv"}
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

# Riga Filtri 2
col_yr, col_lang, col_prov = st.columns([1.2, 1.3, 1.5])

with col_yr:
    year_range = st.slider("Periodo di uscita:", 1970, 2026, (1995, 2026))

with col_lang:
    selected_lang_names = st.multiselect(
        "Lingua originale:",
        options=list(LANGUAGES_MAP.keys()),
        placeholder="Tutte le lingue"
    )
    selected_lang_codes = tuple(LANGUAGES_MAP[name] for name in selected_lang_names)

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

# Rendering pagina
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
            data_sel = selected_item.get("release_date") if media_type == "movie" else selected_item.get(
                "first_air_date")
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

            trama_principale, is_en_sel = get_overview_with_fallback(media_id, media_type,
                                                                     selected_item.get("overview"))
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

        st.subheader("💡 Titoli simili consigliati")
        MAX_CONSIGLIATI = 16

        raccomandati_filtrati = get_semantic_recommendations(
            target_id=media_id,
            target_media_type=media_type,
            top_k=MAX_CONSIGLIATI,
            min_rating=min_rating,
            languages=selected_lang_codes,
            genre_names=tuple(filtro_generi),
            year_range=year_range,
            provider_ids=tuple(selected_provider_ids) if selected_provider_ids else None,
            media_type_filter=media_type_filter
        )

        if not raccomandati_filtrati:
            st.info("Nessun titolo simile soddisfa tutti i filtri impostati.")
        else:
            try:
                render_cards_grid(raccomandati_filtrati)
            except Exception as e:
                st.error(f"Errore nel rendering delle card: {e}")
                st.write(raccomandati_filtrati[:2])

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
            st.markdown(
                f"<div style='text-align: center; color: #94a3b8; padding-top: 8px;'>Pagina {st.session_state.current_page}</div>",
                unsafe_allow_html=True)
        with b3:
            if st.button("Successiva ➡️", disabled=not has_next):
                st.session_state.current_page += 1
                st.rerun()