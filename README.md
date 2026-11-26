# 🎬 Suggestix

Suggestix is an interactive movie and TV show recommendation web application built with Python and Streamlit, powered by semantic vector embeddings and the TMDB (The Movie Database) API.

The application allows users to discover movies and TV shows via multi-criteria discovery filtering, custom title search, high-performance offline semantic recommendations, and Italian flatrate streaming provider availability.

---

## 🚀 Key Features

- **Hybrid Semantic Recommendation Engine:** Combines offline-computed dense vector embeddings (`all-MiniLM-L6-v2`) with real-time cosine similarity matrix operations ($\approx 3\text{ ms}$ response time). Delivers deep thematic suggestions based on plot synopses, while applying runtime UI filters (genre, minimum score, release decade, streaming service) with an automatic live fallback to the TMDB Recommendations API.
- **Unified Genre Taxonomy:** Aligns disparate TMDB film and television genre identifiers into a single intuitive multi-select taxonomy, including automatic K-Drama identification.
- **On-Demand Streaming Availability:** Displays flatrate streaming platforms active in the Italian territory (Netflix, Prime Video, Disney+, Apple TV+, Now TV, and others) via interactive horizontal icon scrollers.
- **Trailer Integration:** Direct embedded playback of official YouTube trailers with language fallback (Italian to English).
- **Multi-Parameter Discovery:** Filter by media type, custom release date ranges (1970–2026), minimum user score, and Italian streaming subscription. Automatically excludes short films (<60 minutes).
- **Targeted Recommendations:** Recommends up to 16 strictly matched titles derived from selected contents, retaining user filters and sorting rules.
- **Smart Random Picker:** Single-click randomized suggestion ("Cosa guardo stasera?") honoring active query filters.
- **Mobile & PWA Ready:** Streamlined 4x4 responsive layout, customized compact selectors, removal of development chrome, and custom home screen web app icons (`apple-touch-icon`).

---

## 🛠️ Project Structure

```text
Suggestix/
├── app.py                   # Main application entry point and Streamlit UI layout
├── recommender.py           # Vector similarity engine, caching, and runtime filtering
├── tmdb_api.py              # TMDB HTTP client, API pagination, and TTL caching logic
├── config.py                # Unified genre definitions and provider dictionary mappings
├── build_embeddings.py      # Offline catalog ingestion and vector embeddings generation
├── catalog_meta.parquet     # Serialized catalog metadata (titles, years, genres, IDs)
├── catalog_embeddings.npz   # Precomputed normalized float32 sentence embeddings matrix
├── icon.jpg                 # Web application icon and mobile home screen asset
├── requirements.txt         # Production runtime dependencies (pandas, pyarrow, numpy, streamlit)
├── .env                     # Local environment secrets (ignored by git)
└── .gitignore               # Git exclusion specifications
