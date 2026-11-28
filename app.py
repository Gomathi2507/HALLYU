from flask import Flask, render_template
from database.db import get_db_connection
from routes.hall_of_fame import hall_of_fame_bp
from routes.culture import culture_bp
from config import Config

app = Flask(__name__)
app.config["SECRET_KEY"] = Config.SECRET_KEY

# Register HALL OF FAME routes
app.register_blueprint(hall_of_fame_bp)
app.register_blueprint(culture_bp)


@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/test-db")
def test_db():

    connection = get_db_connection()

    if connection.is_connected():
        connection.close()
        return "HALLYU database connected successfully!"

    return "Database connection failed!"


if __name__ == "__main__":
    app.run(debug=True)