
from flask import Blueprint, render_template

culture_bp = Blueprint("culture", __name__)


@culture_bp.route("/culture")
def culture_home():
    return render_template("culture.html")
