# 🎬 Suggestix

Suggestix is an interactive movie and TV show recommendation web application built with Python and Streamlit, powered by the TMDB (The Movie Database) API.

The application allows users to discover movies and TV shows via multi-criteria discovery filtering, custom title search, similarity recommendations, and Italian flatrate streaming provider availability.

---

## 🚀 Key Features

* **Unified Genre Taxonomy:** Aligns disparate TMDB film and television genre identifiers into a single intuitive multi-select taxonomy, including automatic K-Drama identification.
* **On-Demand Streaming Availability:** Displays flatrate streaming platforms active in the Italian territory (Netflix, Prime Video, Disney+, Apple TV+, Now TV, and others) via interactive horizontal icon scrollers.
* **Trailer Integration:** Direct embedded playback of official YouTube trailers with language fallback (Italian to English).
* **Multi-Parameter Discovery:** Filter by media type, custom release date ranges (1970–2026), minimum user score, and Italian streaming subscription. Automatically excludes short films (<60 minutes).
* **Targeted Recommendations:** Recommends up to 16 strictly matched titles derived from selected contents, retaining user filters and sorting rules.
* **Smart Random Picker:** Single-click randomized suggestion ("Cosa guardo stasera?") honoring active query filters.
* **Mobile & PWA Ready:** Streamlined 4x4 responsive layout, customized compact selectors, and removal of development chrome for native-like full-screen usage.

---

## 🛠️ Project Structure

```text
Suggestix/
├── app.py              # Main application entry point and Streamlit UI layout
├── tmdb_api.py         # TMDB HTTP client, API pagination, and TTL caching logic
├── config.py           # Unified genre definitions and provider dictionary mappings
├── requirements.txt    # Production dependencies
├── .env                # Local environment secrets (ignored by git)
└── .gitignore          # Git exclusion specifications
