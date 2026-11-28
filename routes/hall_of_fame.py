from flask import Blueprint, render_template, request, redirect, url_for, flash
from services.tmdb_service import search_titles, get_title_details
import requests
from database.db import get_db_connection

hall_of_fame_bp = Blueprint("hall_of_fame", __name__)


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
            m.watch_status,
            m.current_episode,
            m.personal_rating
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


@hall_of_fame_bp.route("/hall-of-fame/add", methods=["GET", "POST"])
def add_title():

    if request.method == "POST":

        # Get information submitted through the form
        title = request.form.get("title")
        media_type = request.form.get("media_type")
        overview = request.form.get("overview")
        release_date = request.form.get("release_date") or None
        total_episodes = request.form.get("total_episodes") or None

        watch_status = request.form.get("watch_status")
        personal_rating = request.form.get("personal_rating") or None

        # Movies do not need episode counts
        if media_type == "MOVIE":
            total_episodes = None

        # Convert numeric values
        if total_episodes:
            total_episodes = int(total_episodes)

        if personal_rating:
            personal_rating = float(personal_rating)

        # Connect to database
        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            # Insert title information
            title_query = """
                INSERT INTO titles
                (title, media_type, overview, release_date, total_episodes)
                VALUES (%s, %s, %s, %s, %s)
            """

            title_values = (
                title,
                media_type,
                overview,
                release_date,
                total_episodes
            )

            cursor.execute(title_query, title_values)

            # Get the ID of the newly inserted title
            new_title_id = cursor.lastrowid

            # Insert personal tracking information
            tracking_query = """
                INSERT INTO my_titles
                (title_id, watch_status, personal_rating)
                VALUES (%s, %s, %s)
            """

            tracking_values = (
                new_title_id,
                watch_status,
                personal_rating
            )

            cursor.execute(tracking_query, tracking_values)

            # Save both insertions
            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            cursor.close()
            connection.close()

        # Return to Hall of Fame after saving
        return redirect(url_for("hall_of_fame.hall_of_fame"))

    return render_template("add_title.html")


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


@hall_of_fame_bp.route("/hall-of-fame/add-from-tmdb/<int:tmdb_id>/<media_type>", methods=["GET", "POST"])
def add_from_tmdb(tmdb_id, media_type):

    try:
        # Fetch complete information from TMDB
        item = get_title_details(tmdb_id, media_type)

        if not item:
            return "Invalid media type", 400

    except requests.exceptions.RequestException:
        return "Unable to retrieve title details from TMDB.", 502

    if request.method == "POST":

        watch_status = request.form.get("watch_status")
        personal_rating = request.form.get("personal_rating") or None
        current_episode = request.form.get("current_episode") or 0

        # Validate the rating
        if personal_rating:
            personal_rating = float(personal_rating)

            if personal_rating < 0 or personal_rating > 10:
                return "Rating must be between 0 and 10.", 400

        current_episode = int(current_episode)

        if current_episode < 0:
            return "Episode progress cannot be negative.", 400

        if media_type == "MOVIE":
            current_episode = 0

        if media_type == "TV" and current_episode > (item["total_episodes"] or 0):
            return "Episode progress cannot exceed the total episodes.", 400

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            # Check whether this title already exists
            check_query = """
                SELECT title_id
                FROM titles
                WHERE tmdb_id = %s AND media_type = %s
            """

            cursor.execute(check_query, (tmdb_id, media_type))
            existing_title = cursor.fetchone()

            if existing_title:
                flash("This title is already in your collection!", "info")

            else:
                # Save title metadata
                insert_title = """
                    INSERT INTO titles
                    (title, media_type, overview, poster_path,
                     release_date, total_episodes, tmdb_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """

                title_values = (
                    item["title"],
                    item["media_type"],
                    item["overview"],
                    item["poster_path"],
                    item["release_date"] or None,
                    item["total_episodes"],
                    item["tmdb_id"]
                )

                cursor.execute(insert_title, title_values)

                new_title_id = cursor.lastrowid

                # Save your personal tracking details
                insert_tracking = """
                    INSERT INTO my_titles
                    (title_id, watch_status, personal_rating, current_episode)
                    VALUES (%s, %s, %s, %s)
                """

                tracking_values = (
                    new_title_id,
                    watch_status,
                    personal_rating,
                    current_episode
                )

                cursor.execute(insert_tracking, tracking_values)

                flash("Successfully added to Hall of Fame!", "success")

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

    