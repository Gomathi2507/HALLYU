
from flask import Blueprint, render_template, request, redirect, url_for, flash
from services.tmdb_service import search_titles, get_title_details
from database.db import get_db_connection
import requests


hall_of_fame_bp = Blueprint("hall_of_fame", __name__)


# --------------------------------------------------
# GENRE HELPERS
# --------------------------------------------------

def save_manual_genres(cursor, title_id, genre_ids):

    for genre_id in genre_ids:

        query = """
            INSERT IGNORE INTO title_genres
            (title_id, genre_id)
            VALUES (%s, %s)
        """

        cursor.execute(query, (title_id, genre_id))


def save_tmdb_genres(cursor, title_id, selected_genre_ids, media_type):

    for genre_id in selected_genre_ids:

        query = """
            SELECT genre_id
            FROM genres
            WHERE tmdb_genre_id = %s
            AND media_type = %s
        """

        cursor.execute(query, (genre_id, media_type))

        result = cursor.fetchone()

        if result:

            local_genre_id = result[0]

            insert_query = """
                INSERT IGNORE INTO title_genres
                (title_id, genre_id)
                VALUES (%s, %s)
            """

            cursor.execute(
                insert_query,
                (title_id, local_genre_id)
            )


# --------------------------------------------------
# EPISODE RATING HELPER
# --------------------------------------------------

def get_episode_ratings(total_episodes):

    episode_numbers = request.form.getlist("episode_number[]")
    episode_values = request.form.getlist("episode_rating[]")

    ratings = []
    used_episodes = set()

    for number, value in zip(episode_numbers, episode_values):

        # Ignore completely empty rows
        if not number.strip() and not value.strip():
            continue

        # Reject partially completed rows
        if not number.strip() or not value.strip():
            raise ValueError(
                "Please enter both an episode number and its rating."
            )

        episode_number = int(number)
        rating = float(value)

        if episode_number < 1:
            raise ValueError("Episode number must be at least 1.")

        if total_episodes and episode_number > total_episodes:
            raise ValueError(
                "Episode number cannot exceed the total episodes."
            )

        if rating < 0 or rating > 10:
            raise ValueError("Episode ratings must be between 0 and 10.")

        if episode_number in used_episodes:
            raise ValueError("You cannot rate the same episode twice.")

        used_episodes.add(episode_number)

        ratings.append((episode_number, rating))

    return ratings


def save_episode_ratings(cursor, entry_id, ratings):

    for episode_number, rating in ratings:

        query = """
            INSERT INTO episode_ratings
            (entry_id, episode_number, rating)
            VALUES (%s, %s, %s)
        """

        cursor.execute(
            query,
            (entry_id, episode_number, rating)
        )


# --------------------------------------------------
# HALL OF FAME COLLECTION
# --------------------------------------------------

@hall_of_fame_bp.route("/hall-of-fame")
def hall_of_fame():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT
            t.title_id,
            t.title,
            t.media_type,
            t.overview,
            t.poster_path,
            t.release_date,
            t.total_episodes,
            m.entry_id,
            m.watch_status,
            m.current_episode,
            m.personal_rating,
            m.rating_mode
        FROM titles t
        LEFT JOIN my_titles m
            ON t.title_id = m.title_id
        ORDER BY m.added_at DESC
    """

    cursor.execute(query)
    titles = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "hall_of_fame.html",
        titles=titles
    )


# --------------------------------------------------
# MANUAL TITLE ADDITION
# --------------------------------------------------

@hall_of_fame_bp.route("/hall-of-fame/add", methods=["GET", "POST"])
def add_title():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        media_type = request.form.get("media_type")
        overview = request.form.get("overview")
        release_date = request.form.get("release_date") or None

        total_episodes = request.form.get("total_episodes") or None
        current_episode = request.form.get("current_episode") or 0

        watch_status = request.form.get("watch_status")
        rating_mode = request.form.get("rating_mode", "OVERALL")

        personal_rating = request.form.get("personal_rating") or None
        genre_ids = request.form.getlist("genre_ids")

        # Basic validation
        if not title:
            return "Title name is required.", 400

        if media_type not in ["TV", "MOVIE"]:
            return "Invalid media type.", 400

        if media_type == "MOVIE":

            total_episodes = None
            current_episode = 0
            rating_mode = "OVERALL"

        else:

            total_episodes = int(total_episodes) if total_episodes else None
            current_episode = int(current_episode)

        if rating_mode not in ["OVERALL", "EPISODE"]:
            return "Invalid rating mode.", 400

        # Validate episode progress
        if current_episode < 0:
            return "Episode progress cannot be negative.", 400

        if total_episodes and current_episode > total_episodes:
            return "Current episode cannot exceed total episodes.", 400

        # Validate overall rating
        if rating_mode == "EPISODE":
            personal_rating = None

        elif personal_rating is not None:

            personal_rating = float(personal_rating)

            if personal_rating < 0 or personal_rating > 10:
                return "Rating must be between 0 and 10.", 400

        # Collect episode ratings
        try:

            if rating_mode == "EPISODE":
                episode_ratings = get_episode_ratings(total_episodes)
            else:
                episode_ratings = []

        except ValueError as error:
            return str(error), 400

        connection = get_db_connection()
        cursor = connection.cursor()

        try:

            # Insert title information
            title_query = """
                INSERT INTO titles
                (title, media_type, overview, release_date, total_episodes)
                VALUES (%s, %s, %s, %s, %s)
            """

            cursor.execute(
                title_query,
                (
                    title,
                    media_type,
                    overview,
                    release_date,
                    total_episodes
                )
            )

            new_title_id = cursor.lastrowid

            # Insert personal tracking information
            tracking_query = """
                INSERT INTO my_titles
                (title_id, watch_status, personal_rating,
                 current_episode, rating_mode)
                VALUES (%s, %s, %s, %s, %s)
            """

            cursor.execute(
                tracking_query,
                (
                    new_title_id,
                    watch_status,
                    personal_rating,
                    current_episode,
                    rating_mode
                )
            )

            new_entry_id = cursor.lastrowid

            # Save selected genres
            save_manual_genres(
                cursor,
                new_title_id,
                genre_ids
            )

            # Save episode ratings
            save_episode_ratings(
                cursor,
                new_entry_id,
                episode_ratings
            )

            connection.commit()

        except Exception:

            connection.rollback()
            raise

        finally:

            cursor.close()
            connection.close()

        flash("Successfully added to Hall of Fame!", "success")

        return redirect(url_for("hall_of_fame.hall_of_fame"))

    # GET: Retrieve genres for the form
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT genre_id, genre_name, media_type FROM genres ORDER BY genre_name"
    )

    genres = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "add_title.html",
        genres=genres
    )


# --------------------------------------------------
# TMDB SEARCH
# --------------------------------------------------

@hall_of_fame_bp.route("/hall-of-fame/search")
def search_hall_of_fame():

    query = request.args.get("query", "").strip()
    media_type = request.args.get("media_type", "TV")

    results = []
    error = None

    if query:

        try:
            results = search_titles(query, media_type)

        except requests.exceptions.RequestException:
            error = "Unable to connect to TMDB. Please try again."

    return render_template(
        "search_titles.html",
        results=results,
        query=query,
        media_type=media_type,
        error=error
    )


# --------------------------------------------------
# ADD TITLE FROM TMDB
# --------------------------------------------------

@hall_of_fame_bp.route(
    "/hall-of-fame/add-from-tmdb/<int:tmdb_id>/<media_type>",
    methods=["GET", "POST"]
)
def add_from_tmdb(tmdb_id, media_type):

    try:

        item = get_title_details(tmdb_id, media_type)

        if not item:
            return "Invalid media type.", 400

    except requests.exceptions.RequestException:

        return "Unable to retrieve title details from TMDB.", 502

    if request.method == "POST":

        watch_status = request.form.get("watch_status")
        rating_mode = request.form.get("rating_mode", "OVERALL")

        personal_rating = request.form.get("personal_rating") or None
        current_episode = request.form.get("current_episode") or 0

        selected_genre_ids = request.form.getlist("genre_ids")

        # Movies cannot have episode ratings
        if media_type == "MOVIE":

            rating_mode = "OVERALL"
            current_episode = 0

        if rating_mode not in ["OVERALL", "EPISODE"]:
            return "Invalid rating mode.", 400

        current_episode = int(current_episode)

        if current_episode < 0:
            return "Episode progress cannot be negative.", 400

        if media_type == "TV" and current_episode > (item["total_episodes"] or 0):
            return "Episode progress cannot exceed total episodes.", 400

        # Validate overall rating
        if rating_mode == "EPISODE":
            personal_rating = None

        elif personal_rating is not None:

            personal_rating = float(personal_rating)

            if personal_rating < 0 or personal_rating > 10:
                return "Rating must be between 0 and 10.", 400

        # Collect episode ratings
        try:

            if rating_mode == "EPISODE":
                episode_ratings = get_episode_ratings(
                    item["total_episodes"]
                )
            else:
                episode_ratings = []

        except ValueError as error:
            return str(error), 400

        connection = get_db_connection()
        cursor = connection.cursor()

        try:

            # Check for duplicate TMDB title
            check_query = """
                SELECT title_id
                FROM titles
                WHERE tmdb_id = %s
                AND media_type = %s
            """

            cursor.execute(check_query, (tmdb_id, media_type))
            existing_title = cursor.fetchone()

            if existing_title:

                flash(
                    "This title is already in your collection!",
                    "info"
                )

            else:

                # Insert title information
                insert_title = """
                    INSERT INTO titles
                    (title, media_type, overview, poster_path,
                     release_date, total_episodes, tmdb_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """

                cursor.execute(
                    insert_title,
                    (
                        item["title"],
                        item["media_type"],
                        item["overview"],
                        item["poster_path"],
                        item["release_date"] or None,
                        item["total_episodes"],
                        item["tmdb_id"]
                    )
                )

                new_title_id = cursor.lastrowid

                # Insert personal tracking information
                insert_tracking = """
                    INSERT INTO my_titles
                    (title_id, watch_status, personal_rating,
                     current_episode, rating_mode)
                    VALUES (%s, %s, %s, %s, %s)
                """

                cursor.execute(
                    insert_tracking,
                    (
                        new_title_id,
                        watch_status,
                        personal_rating,
                        current_episode,
                        rating_mode
                    )
                )

                new_entry_id = cursor.lastrowid

                # Save selected TMDB genres
                save_tmdb_genres(
                    cursor,
                    new_title_id,
                    selected_genre_ids,
                    media_type
                )

                # Save episode ratings
                save_episode_ratings(
                    cursor,
                    new_entry_id,
                    episode_ratings
                )

                flash(
                    "Successfully added to Hall of Fame!",
                    "success"
                )

            connection.commit()

        except Exception:

            connection.rollback()
            raise

        finally:

            cursor.close()
            connection.close()

        return redirect(url_for("hall_of_fame.hall_of_fame"))

    return render_template(
        "add_tmdb_title.html",
        item=item
    )



# --------------------------------------------------
# EDIT TITLE RATINGS
# --------------------------------------------------

@hall_of_fame_bp.route(
    "/hall-of-fame/edit-rating/<int:entry_id>",
    methods=["GET", "POST"]
)
def edit_rating(entry_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # Retrieve title and rating information
    query = """
        SELECT
            m.entry_id,
            m.personal_rating,
            m.rating_mode,
            t.title,
            t.media_type,
            t.total_episodes
        FROM my_titles m
        JOIN titles t
            ON m.title_id = t.title_id
        WHERE m.entry_id = %s
    """

    cursor.execute(query, (entry_id,))
    item = cursor.fetchone()

    if not item:
        cursor.close()
        connection.close()
        return "Title not found.", 404

    if request.method == "POST":

        rating_mode = item["rating_mode"]

        try:

            if rating_mode == "OVERALL":

                personal_rating = request.form.get("personal_rating") or None

                if personal_rating is not None:

                    personal_rating = float(personal_rating)

                    if personal_rating < 0 or personal_rating > 10:
                        raise ValueError(
                            "Rating must be between 0 and 10."
                        )

                update_query = """
                    UPDATE my_titles
                    SET personal_rating = %s
                    WHERE entry_id = %s
                """

                cursor.execute(
                    update_query,
                    (personal_rating, entry_id)
                )

            elif rating_mode == "EPISODE":

                episode_ratings = get_episode_ratings(
                    item["total_episodes"]
                )

                # Remove previous episode ratings
                delete_query = """
                    DELETE FROM episode_ratings
                    WHERE entry_id = %s
                """

                cursor.execute(delete_query, (entry_id,))

                # Save the updated episode ratings
                save_episode_ratings(
                    cursor,
                    entry_id,
                    episode_ratings
                )

            connection.commit()

            flash("Ratings updated successfully!", "success")

            cursor.close()
            connection.close()

            return redirect(url_for("hall_of_fame.hall_of_fame"))

        except ValueError as error:

            connection.rollback()

            cursor.execute(
                """
                SELECT episode_number, rating
                FROM episode_ratings
                WHERE entry_id = %s
                ORDER BY episode_number
                """,
                (entry_id,)
            )

            existing_ratings = cursor.fetchall()

            cursor.close()
            connection.close()

            return render_template(
                "edit_rating.html",
                item=item,
                episode_ratings=existing_ratings,
                error=str(error)
            )

        except Exception:

            connection.rollback()
            cursor.close()
            connection.close()
            raise

    # GET: Retrieve existing episode ratings
    cursor.execute(
        """
        SELECT episode_number, rating
        FROM episode_ratings
        WHERE entry_id = %s
        ORDER BY episode_number
        """,
        (entry_id,)
    )

    existing_ratings = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "edit_rating.html",
        item=item,
        episode_ratings=existing_ratings
    )


# --------------------------------------------------
# DELETE TITLE FROM HALL OF FAME
# --------------------------------------------------

@hall_of_fame_bp.route(
    "/hall-of-fame/delete/<int:entry_id>",
    methods=["POST"]
)
def delete_title(entry_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    try:

        # Find the title associated with this collection entry
        cursor.execute(
            """
            SELECT title_id
            FROM my_titles
            WHERE entry_id = %s
            """,
            (entry_id,)
        )

        result = cursor.fetchone()

        if not result:
            flash("Title not found in your collection.", "error")
            return redirect(url_for("hall_of_fame.hall_of_fame"))

        title_id = result[0]

        # Delete the personal collection entry
        cursor.execute(
            """
            DELETE FROM my_titles
            WHERE entry_id = %s
            """,
            (entry_id,)
        )

        # Delete title metadata if no collection entry references it
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM my_titles
            WHERE title_id = %s
            """,
            (title_id,)
        )

        remaining_entries = cursor.fetchone()[0]

        if remaining_entries == 0:

            cursor.execute(
                """
                DELETE FROM titles
                WHERE title_id = %s
                """,
                (title_id,)
            )

        connection.commit()

        flash("Title removed from your Hall of Fame.", "success")

    except Exception:

        connection.rollback()
        raise

    finally:

        cursor.close()
        connection.close()

    return redirect(url_for("hall_of_fame.hall_of_fame"))