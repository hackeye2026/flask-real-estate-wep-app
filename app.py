from flask import Flask, render_template, request, redirect, url_for, flash, session
from models import db, User, Property
from auth.routes import auth_bp
import os
from flask_migrate import Migrate
from utils.config import Config
from utils.extensions import mail
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect

load_dotenv()

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URI')   
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')

app.config['UPLOAD_FOLDER'] = os.getenv('UPLOAD_FOLDER', 'static/uploads/')

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db.init_app(app)
app.register_blueprint(auth_bp)

app.config.from_object(Config)
mail.init_app(app)

# Initialize CSRF protection
csrf = CSRFProtect(app)

migrate = Migrate(app, db)

@app.route('/')
def home():
    properties = Property.query.order_by(Property.created_at.desc()).limit(3).all()
    return render_template('index.html', properties = properties)

@app.route('/properties')
def properties_list():
    # public listing page
    user = User.query.get(session['user_id']) if 'user_id' in session else None
    properties = Property.query.order_by(Property.created_at.desc()).all()
    return render_template('all_properties.html', user=user, properties=properties)


if __name__ == '__main__':
    app.run(debug=True)