"""Configurazioni e mapping costanti per Suggestix."""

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
    "MUBI": [11, 201],
}