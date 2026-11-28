
import requests
from config import Config

TMDB_BASE_URL = "https://api.themoviedb.org/3"


def get_headers():

    headers = {
        "Authorization": "Bearer " + Config.TMDB_ACCESS_TOKEN,
        "accept": "application/json"
    }

    return headers


def search_titles(query, media_type):

    if media_type == "TV":
        endpoint = "/search/tv"

    elif media_type == "MOVIE":
        endpoint = "/search/movie"

    else:
        return []

    url = TMDB_BASE_URL + endpoint

    params = {
        "query": query,
        "language": "en-US",
        "include_adult": False
    }

    response = requests.get(
        url,
        headers=get_headers(),
        params=params,
        timeout=15
    )

    response.raise_for_status()

    data = response.json()

    results = []

    for item in data.get("results", []):

        if media_type == "TV":

            if "KR" not in item.get("origin_country", []):
                continue

            title = item.get("name")
            release_date = item.get("first_air_date")

        else:

            if item.get("original_language") != "ko":
                continue

            title = item.get("title")
            release_date = item.get("release_date")

        results.append({

            "tmdb_id": item.get("id"),
            "title": title,
            "overview": item.get("overview"),
            "poster_path": item.get("poster_path"),
            "release_date": release_date,
            "media_type": media_type,
            "rating": item.get("vote_average")

        })

    return results


def get_title_details(tmdb_id, media_type):

    if media_type == "TV":
        endpoint = "/tv/" + str(tmdb_id)

    elif media_type == "MOVIE":
        endpoint = "/movie/" + str(tmdb_id)

    else:
        return None

    url = TMDB_BASE_URL + endpoint

    params = {
        "language": "en-US"
    }

    response = requests.get(
        url,
        headers=get_headers(),
        params=params,
        timeout=15
    )

    response.raise_for_status()

    item = response.json()

    if media_type == "TV":

        title = item.get("name")
        release_date = item.get("first_air_date")
        total_episodes = item.get("number_of_episodes")

    else:

        title = item.get("title")
        release_date = item.get("release_date")
        total_episodes = None

    # Extract genre IDs and names
    genres = []

    for genre in item.get("genres", []):

        genres.append({
            "id": genre.get("id"),
            "name": genre.get("name")
        })

    return {

        "tmdb_id": item.get("id"),
        "title": title,
        "media_type": media_type,
        "overview": item.get("overview"),
        "poster_path": item.get("poster_path"),
        "release_date": release_date,
        "total_episodes": total_episodes,
        "genres": genres

    }
