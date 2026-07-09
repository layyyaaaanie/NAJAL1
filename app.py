import os

from dotenv import load_dotenv

load_dotenv()

from flask import Flask

from config import Config
from auth import current_user


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    from blueprints.index import bp as index_bp
    from blueprints.citizen import bp as citizen_bp
    from blueprints.farmer import bp as farmer_bp
    from blueprints.municipality import bp as municipality_bp

    app.register_blueprint(index_bp)
    app.register_blueprint(citizen_bp)
    app.register_blueprint(farmer_bp)
    app.register_blueprint(municipality_bp)

    @app.context_processor
    def inject_user():
        return {"user": current_user()}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
