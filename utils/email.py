import email
from flask_mail import Message, Mail
from flask import current_app,url_for,render_template
from itsdangerous import URLSafeTimedSerializer
from flask import current_app
from utils.extensions import mail,serializer


def generate_token(email):
    return serializer.dumps(email, salt='email-confirm-salt')

def send_verification_email(user):
    token = generate_token(user.email)
    link = url_for('auth.verify_email', token=token, _external=True)
    
    # msg = Message(
    #     subject = "Email Verification",
    #     recipients = [user.email],
    #     html = f"""
    #     <h1>Email Verification</h1>
    #     <p>Please click the link to verify your email: <a href='{link}'>Verify Email</a></p>
    # """)
    
    subject = "Email Verification"
    msg = Message(subject =subject, recipients=[user.email])
    msg.html = render_template('email/verify-email.html', user=user, link=link, subject=subject)
    mail.send(msg)
    
def reset_password_email(user):
    token = generate_token(user.email)
    link_1 = url_for('auth.reset_password', token=token, _external=True)
    
    subject_1 = "Password Reset Request"
    msg = Message(subject=subject_1, recipients=[user.email])
    # Log link for local testing/debugging
    try:
        current_app.logger.info('Password reset link for %s: %s', user.email, link_1)
    except Exception:
        # fall back to print if logger not available
        print('Password reset link for', user.email, link_1)

    msg.html = render_template('email/reset_email.html', user=user, link_1=link_1, subject_1=subject_1)
    mail.send(msg)


def send_admin_status_email(target_user, promoted, actor=None):
    """Notify a user that their admin status was changed.

    :param target_user: User instance
    :param promoted: bool True if promoted, False if revoked
    :param actor: User instance who performed the action (optional)
    """
    try:
        subject = 'Admin privileges updated'
        action = 'granted' if promoted else 'revoked'
        actor_name = actor.email if actor else 'System'
        msg = Message(subject=subject, recipients=[target_user.email])
        msg.html = render_template('email/admin_status.html', user=target_user, action=action, actor_name=actor_name)
        mail.send(msg)
    except Exception:
        try:
            current_app.logger.exception('Failed to send admin status email')
        except Exception:
            pass