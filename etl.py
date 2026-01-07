import pandas as pd
import pymysql
import requests
import time
import re
from datetime import datetime

# =========================
# DATABASE CONFIG
# =========================
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root",   # make sure this is correct
    "database": "moviedb",
    "port": 3306
}

# =========================
# OMDB CONFIG
# =========================
OMDB_API_KEY = "aa5933d"
OMDB_URL = "http://www.omdbapi.com/"

# =========================
# CONNECT TO MYSQL
# =========================
conn = pymysql.connect(**DB_CONFIG)
cursor = conn.cursor()
print("✅ Connected to MySQL")

# =========================
# READ CSV FILES
# =========================
movies_df = pd.read_csv("data/movies.csv")
ratings_df = pd.read_csv("data/ratings.csv")

# =========================
# FUNCTION: OMDB API CALL
# =========================
def fetch_omdb_data(title):
    try:
        params = {
            "apikey": OMDB_API_KEY,
            "t": title
        }
        response = requests.get(OMDB_URL, params=params, timeout=10)
        data = response.json()
        if data.get("Response") == "True":
            return data
    except Exception as e:
        print("API error:", e)
    return None

# =========================
# LOAD MOVIES + GENRES
# =========================
genre_cache = {}

for _, row in movies_df.iterrows():

    movie_id = int(row["movieId"])
    title = row["title"]
    genres = row["genres"]

    # Extract release year safely
    match = re.search(r"\((\d{4})\)", title)
    release_year = int(match.group(1)) if match else None

    # Clean title for OMDB
    clean_title = title.rsplit(" (", 1)[0]

    # OMDB enrichment (rate-limited)
    omdb = fetch_omdb_data(clean_title)
    time.sleep(0.2)

    director = omdb.get("Director") if omdb else None
    plot = omdb.get("Plot") if omdb else None
    box_office = omdb.get("BoxOffice") if omdb else None

    # Insert movie
    cursor.execute("""
        INSERT IGNORE INTO movies
        (movie_id, title, release_year, director, plot, box_office)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (movie_id, title, release_year, director, plot, box_office))

    # Handle genres
    for genre in genres.split("|"):
        genre = genre.strip()

        if genre not in genre_cache:
            cursor.execute(
                "INSERT IGNORE INTO genres (genre_name) VALUES (%s)",
                (genre,)
            )
            cursor.execute(
                "SELECT genre_id FROM genres WHERE genre_name=%s",
                (genre,)
            )
            genre_cache[genre] = cursor.fetchone()[0]

        cursor.execute("""
            INSERT IGNORE INTO movie_genres (movie_id, genre_id)
            VALUES (%s, %s)
        """, (movie_id, genre_cache[genre]))

# =========================
# LOAD RATINGS (FOREIGN KEY SAFE)
# =========================
for _, row in ratings_df.iterrows():

    movie_id = int(row["movieId"])

    # 🔑 FIX: ensure movie exists
    cursor.execute(
        "SELECT 1 FROM movies WHERE movie_id=%s",
        (movie_id,)
    )
    if cursor.fetchone() is None:
        continue

    rating_timestamp = datetime.fromtimestamp(row["timestamp"])

    cursor.execute("""
        INSERT IGNORE INTO ratings
        (movie_id, user_id, rating, rating_timestamp)
        VALUES (%s, %s, %s, %s)
    """, (
        movie_id,
        int(row["userId"]),
        float(row["rating"]),
        rating_timestamp
    ))

# =========================
# COMMIT & CLOSE
# =========================
conn.commit()
cursor.close()
conn.close()

print("🎉 ETL Pipeline Completed Successfully")