from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, EmailField
from wtforms.validators import DataRequired, Email, EqualTo,Regexp, Length

class RegistrationForm(FlaskForm):
    surname = StringField('Surname', validators=[DataRequired(), Length(min=2, max=100)])
    othernames = StringField('Other Names', validators=[DataRequired(), Length(min=2, max=100)])
    email = EmailField('Email', validators=[DataRequired(), Email()])
    # password = PasswordField('Password', validators=[DataRequired(), EqualTo('confirm_password', message='Passwords must match')])
    password = PasswordField('Password', validators=[
        DataRequired(),
        Length(min=12, message="Password must be at least 12 characters long."),
        Regexp(r"^(?=.*[a-z])", message="Password must include a lowercase letter."),
        Regexp(r"^(?=.*[A-Z])", message="Password must include an uppercase letter."),
        Regexp(r"^(?=.*\d)", message="Password must include a number."),
        Regexp(r"(?=.*[@$!%*#?&])", message="Password must include a special character.")
    ])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password', message='Passwords must match')])
    submit = SubmitField('Register')