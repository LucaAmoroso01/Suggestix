import os
import requests
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()
TMDB_TOKEN = os.getenv("TMDB_READ_TOKEN")
HEADERS = {"accept": "application/json", "Authorization": f"Bearer {TMDB_TOKEN}"}

# Carica il modello su CPU
model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")


def fetch_top_titles(media_type="movie", max_pages=500, min_votes=20):
    items_it = {}

    # 1. Scaricamento primario in italiano
    for page in tqdm(range(1, max_pages + 1), desc=f"Download {media_type} (it)"):
        url = f"https://api.themoviedb.org/3/discover/{media_type}"
        params = {
            "language": "it-IT",
            "sort_by": "vote_count.desc",
            "vote_count.gte": min_votes,
            "page": page
        }
        r = requests.get(url, headers=HEADERS, params=params)
        if r.status_code != 200:
            break
        data = r.json()
        results = data.get("results", [])
        if not results:
            break
        for x in results:
            x["media_type"] = media_type
            items_it[x["id"]] = x

    # 2. Per i titoli con trama vuota in italiano, recupero della trama in inglese
    ids_senza_trama = [item_id for item_id, item in items_it.items() if not item.get("overview", "").strip()]

    # Per non saturare le API, facciamo una chiamata rapida discover in inglese solo per coprire i buchi
    if ids_senza_trama:
        for page in range(1, min(max_pages, 100) + 1):
            url = f"https://api.themoviedb.org/3/discover/{media_type}"
            params = {
                "language": "en-US",
                "sort_by": "vote_count.desc",
                "vote_count.gte": min_votes,
                "page": page
            }
            r = requests.get(url, headers=HEADERS, params=params)
            if r.status_code != 200:
                break
            results = r.json().get("results", [])
            for x in results:
                x_id = x["id"]
                if x_id in items_it and not items_it[x_id].get("overview", "").strip():
                    if x.get("overview", "").strip():
                        items_it[x_id]["overview"] = x["overview"]

    return list(items_it.values())


print("Scaricamento catalogo da TMDB...")
# 500 pagine per film (soglia 30 voti), 500 pagine per serie TV (soglia 15 voti)
movies = fetch_top_titles("movie", max_pages=500, min_votes=30)
tv_shows = fetch_top_titles("tv", max_pages=500, min_votes=15)
all_items = movies + tv_shows

records = []
for item in all_items:
    ov = item.get("overview", "").strip()
    if not ov:
        continue

    title = item.get("title") if item["media_type"] == "movie" else item.get("name")
    date_val = item.get("release_date") if item["media_type"] == "movie" else item.get("first_air_date")
    year = int(date_val[:4]) if date_val and len(date_val) >= 4 and date_val[:4].isdigit() else None

    # Testo semanticamente ricco per l'embedding
    content_text = f"Titolo: {title}. Trama: {ov}"

    records.append({
        "id": item["id"],
        "media_type": item["media_type"],
        "title": title,
        "year": year,
        "vote_average": item.get("vote_average", 0.0),
        "vote_count": item.get("vote_count", 0),
        "genre_ids": item.get("genre_ids", []),
        "poster_path": item.get("poster_path", ""),
        "overview": ov,
        "content_text": content_text
    })

df = pd.DataFrame(records).drop_duplicates(subset=["id", "media_type"]).reset_index(drop=True)
print(f"Totale titoli unici validi con trama: {len(df)}")

print("Calcolo embeddings vettoriali con all-MiniLM-L6-v2...")
embeddings = model.encode(
    df["content_text"].tolist(),
    batch_size=64,
    show_progress_bar=True,
    normalize_embeddings=True
)

# Salva metadata leggeri
df_meta = df.drop(columns=["content_text"])
df_meta.to_parquet("catalog_meta.parquet", compression="snappy")

# Salva la matrice compressa
np.savez_compressed("catalog_embeddings.npz", embeddings=embeddings.astype(np.float32))

print("Salvataggio completato!")
print(f"- catalog_meta.parquet: {os.path.getsize('catalog_meta.parquet') / (1024 * 1024):.2f} MB")
print(f"- catalog_embeddings.npz: {os.path.getsize('catalog_embeddings.npz') / (1024 * 1024):.2f} MB")