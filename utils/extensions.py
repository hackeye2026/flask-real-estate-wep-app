from itsdangerous import URLSafeTimedSerializer
from flask_mail import Mail
from flask import current_app

mail = Mail()

def get_serializer():
    """Get a serializer instance using the current Flask app's secret key"""
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'])

# For backward compatibility, create a lazy property
class SerializerProxy:
    def __getattr__(self, name):
        return getattr(get_serializer(), name)

serializer = SerializerProxy()