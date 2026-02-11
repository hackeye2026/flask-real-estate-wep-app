from flask import Flask, render_template, request, redirect, url_for, flash, session, Blueprint, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Profile, Property, Feature, AuditLog
from utils.decorator import login_required
from werkzeug.utils import secure_filename
from flask import current_app
import os
from datetime import datetime
from utils.email import send_verification_email, reset_password_email, send_admin_status_email
from sqlalchemy import or_
from itsdangerous import BadSignature, SignatureExpired
from utils.extensions import serializer
from form import RegistrationForm

auth_bp = Blueprint('auth',__name__,url_prefix='/auth')


@auth_bp.context_processor
def inject_errors():
    # ensure templates have an `errors` variable to avoid Jinja undefined errors
    return dict(errors={})

@auth_bp.route('/')
def home():
    # Show home page with recent properties
    new_properties = Property.query.order_by(Property.created_at.desc()).limit(9).all()
    return render_template('index.html', properties=new_properties)


@auth_bp.route('/property_details/<int:property_id>')
def properties_details(property_id):
    user = User.query.get(session['user_id']) if 'user_id' in session else None
    property = Property.query.get_or_404(property_id)
    agent = User.query.get(property.user_id) if property.user_id else None
    profile = Profile.query.filter_by(user_id=agent.id).first() if agent else None
    return render_template('property_details.html', p=property, agent=agent, profile=profile)


@auth_bp.route('/about')
def about():
    return render_template('about.html')

@auth_bp.route('/sign_up', methods = ['GET', 'POST'])
def sign_up():
    form = RegistrationForm()
    if 'user_id' in session:
        return redirect(url_for('auth.dashboard'))
    errors = {}
    # if request.method == 'POST':
    #     surname = request.form.get('surname')
    #     othernames = request.form.get('other_names')
    #     email = request.form.get('email')
    #     password = request.form.get('password')
    #     hashed_password = generate_password_hash(password)
        
    #     if not surname :
    #         errors['surname'] = 'Surname is required.'
            
    #     if not othernames :
    #         errors['other_names'] = 'Other names are required.'
            
    #     if not email :
    #         errors['email'] = 'Email is required.'
            
    #     if not password:
    #         errors['password'] = 'Password is required.'
            
    #     if errors:
    #         flash('Please correct the errors in the form.', 'danger')
    #         return render_template('register.html', errors=errors, form=form)
    
    if form.validate_on_submit():
        surname = form.surname.data
        othernames = form.othernames.data
        email = form.email.data
        password = form.password.data
        hashed_password = generate_password_hash(password)
        
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email address already exists.', 'danger')
            return render_template('register.html', errors=errors, form=form)

        new_user = User(surname = surname, othernames = othernames, email = email, password = hashed_password)
        
        # send_verification_email(new_user)
        
        db.session.add(new_user)
        db.session.commit()
        
        profile = Profile(user_id=new_user.id)
        db.session.add(profile)
        db.session.commit()
        
        flash('Registration successful! Please check your email to verify your account.', 'info')
        return redirect(url_for('auth.sign_in'))
 
       
    return render_template('register.html', form=form, errors = errors)

@auth_bp.route('/verify_email/<token>')
def verify_email(token):
    token = token
    
    try:
        email = serializer.loads(token, salt='email-confirm-salt', max_age=3600)
    except (SignatureExpired, BadSignature):
        flash('The verification link is invalid or has expired.', 'danger')
        return redirect(url_for('auth.sign_in'))
    
    user = User.query.filter_by(email=email).first()
    user.is_verified = True
    db.session.commit()
    
    flash('Email verified successfully! You can now log in.', 'success')
    return redirect(url_for('auth.sign_in'))

@auth_bp.route('/sign_in', methods = ['GET', 'POST'])
def sign_in():
    if 'user_id' in session:
        return redirect(url_for('auth.dashboard'))
    errors = {}
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not email:
            errors['email'] = 'Email is required.'
        if not password:
            errors['password'] = 'Password is required.'
            
        if errors:
            flash('Please correct the errors in the form.', 'danger')
            return render_template('login.html', errors=errors)
        user = User.query.filter_by(email=email).first()
        if not user:
            flash('No account found with that email.', 'danger')
            return redirect(url_for('auth.sign_in'))

        if not check_password_hash(user.password, password):
            flash('Invalid email or password.', 'danger')
            return redirect(url_for('auth.sign_in'))

        session['user_id'] = user.id
        session['user_email'] = user.email
        session['user_surname'] = user.surname
        session['user_other_names'] = user.othernames
        flash('Logged in successfully!', 'success')
        return redirect(url_for('auth.dashboard_home'))
    
    return render_template('login.html', errors = errors)
    
    
@auth_bp.route('/dashboard', methods = ['GET', 'POST'])
@login_required
def dashboard():
    return redirect(url_for('auth.dashboard_home'))

@auth_bp.route('/dashboard_home', methods = ['GET', 'POST'])
@login_required
def dashboard_home():
    user = User.query.get(session['user_id'])
    # compute stats for listing types
    if user.is_admin:
        # support search and pagination for admin users list
        q = request.args.get('q', '').strip()
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)

        base_query = User.query
        if q:
            base_query = base_query.filter(or_(User.email.ilike(f"%{q}%"), User.surname.ilike(f"%{q}%"), User.othernames.ilike(f"%{q}%")))

        pagination = base_query.order_by(User.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
        users = pagination.items
        users_count = pagination.total
        properties_count = Property.query.count()
        rent_count = Property.query.filter_by(listing_type='rent').count()
        sale_count = Property.query.filter_by(listing_type='sale').count()
        lease_count = Property.query.filter_by(listing_type='lease').count()
        # assemble users + their properties for admin view (only for current page)
        users_data = []
        for u in users:
            props = Property.query.filter_by(user_id=u.id).order_by(Property.created_at.desc()).all()
            users_data.append({'user': u, 'properties': props, 'count': len(props)})
        return render_template('includes/dashboard_home.html', user=user, properties_count=properties_count, users=users, users_count=users_count, rent_count=rent_count, sale_count=sale_count, lease_count=lease_count, users_data=users_data, pagination=pagination, q=q)
    else:
        # per-user stats
        properties_count = Property.query.filter_by(user_id=user.id).count()
        rent_count = Property.query.filter_by(user_id=user.id, listing_type='rent').count()
        sale_count = Property.query.filter_by(user_id=user.id, listing_type='sale').count()
        lease_count = Property.query.filter_by(user_id=user.id, listing_type='lease').count()
        return render_template('includes/dashboard_home.html', user=user, properties_count=properties_count, rent_count=rent_count, sale_count=sale_count, lease_count=lease_count)

@auth_bp.route('/dashboard/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = User.query.get(session['user_id'])
    profile = Profile.query.filter_by(user_id=session['user_id']).first()
    if request.method == 'POST':
        user.surname = request.form.get('surname')
        user.othernames = request.form.get('othernames')
        user.is_admin = True if request.form.get('is_admin') == 'on' else False
        # return  request.form.get('surname')
        profile.phone = request.form.get('phone')
        profile.country = request.form.get('country')
        profile.city = request.form.get('city')
        profile.gender = request.form.get('gender')
        profile.dob = datetime.strptime(request.form.get('dob'), '%Y-%m-%d') if request.form.get('dob') else None
        profile.bio = request.form.get('bio')
       
        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('auth.profile'))
    
    return render_template('includes/dashboard-profile-section.html', user=user, profile=profile)


@auth_bp.route('/admin/toggle_admin/<int:target_user_id>', methods=['POST'])
@login_required
def toggle_admin(target_user_id):
    # only allow current admins to change other users' admin status
    current = User.query.get(session.get('user_id'))
    if not current or not current.is_admin:
        flash('Unauthorized action.', 'danger')
        return redirect(url_for('auth.dashboard_home'))

    # prevent changing own admin flag via this route
    if current.id == target_user_id:
        flash('You cannot change your own admin status here.', 'warning')
        return redirect(url_for('auth.dashboard_home'))

    target = User.query.get_or_404(target_user_id)
    # toggle admin status
    promoted = not bool(target.is_admin)
    target.is_admin = promoted
    # record audit log
    try:
        log = AuditLog(actor_id=current.id, target_id=target.id, action='grant_admin' if promoted else 'revoke_admin', details=f'Changed by {current.email}')
        db.session.add(log)
        db.session.commit()
    except Exception:
        db.session.rollback()
    # send notification email (best-effort)
    try:
        send_admin_status_email(target, promoted, actor=current)
    except Exception:
        try:
            current_app.logger.exception('Failed to send admin status email')
        except Exception:
            pass

    flash(f"Updated admin status for {target.email}.", 'success')
    return redirect(url_for('auth.dashboard_home'))

@auth_bp.route('/dashboard_properties')
@login_required
def dashboard_properties():
    user = User.query.get(session['user_id'])
    properties = Property.query.filter_by(user_id=user.id).order_by(Property.created_at.desc()).all()
    return render_template('includes/dashboard_properties.html', user=user, properties=properties)


@auth_bp.route('/property-post', methods=['GET', 'POST'])
@login_required
def property_post():
    user = User.query.get(session['user_id'])
    
    if request.method == 'POST':
        request.form.get('title')
        request.form.get('bus_stop')
    
    return render_template('property_post.html', user=user)


@auth_bp.route('/properties/add', methods=['POST'])
@login_required
def add_property():
    try:
        title = (request.form.get('title') or '').strip()
        description = request.form.get('description')
        price_raw = (request.form.get('price') or '').strip()
        address = request.form.get('address')
        property_type = request.form.get('property_type')
        property_subtype = request.form.get('property_subtype')
        bedrooms_raw = (request.form.get('bedrooms') or '').strip()
        bathrooms_raw = (request.form.get('bathrooms') or '').strip()
        state = (request.form.get('state') or '').strip()
        lga = (request.form.get('lga') or '').strip()
        area = request.form.get('area')
        listing_type = request.form.get('listing_type')

        errors = []
        if not title:
            errors.append('Title is required.')

        # validate numeric fields safely
        price = None
        if price_raw:
            try:
                price = float(price_raw.replace(',', '').replace(' ', ''))
            except ValueError:
                errors.append('Price must be a number.')

        bedrooms = None
        if bedrooms_raw and bedrooms_raw.isdigit():
            bedrooms = int(bedrooms_raw)
        elif bedrooms_raw:
            # user selected a placeholder like "--select--" or provided invalid input
            bedrooms = None

        bathrooms = None
        if bathrooms_raw and bathrooms_raw.isdigit():
            bathrooms = int(bathrooms_raw)
        elif bathrooms_raw:
            bathrooms = None

        if errors:
            for e in errors:
                flash(e, 'danger')
            # return to the form so user can correct inputs (preserve other fields if needed)
            return redirect(url_for('auth.property_post'))

        # handle uploaded images
        uploaded_files = request.files.getlist('images')
        saved_files = []
        upload_folder = current_app.config.get('UPLOAD_FOLDER', 'static/uploads')
        os.makedirs(upload_folder, exist_ok=True)
        for f in uploaded_files:
            if f and f.filename:
                filename = secure_filename(f.filename)
                import time
                filename = f"{int(time.time())}_{filename}"
                f.save(os.path.join(upload_folder, filename))
                saved_files.append(filename)

        images_str = ','.join(saved_files) if saved_files else None

        # normalize listing_type to canonical values
        def _normalize_listing_type(val):
            if not val:
                return val
            v = val.strip().lower()
            if v in ('shortlet', 'short-let', 'short'):
                return 'lease'
            if v in ('rent', 'rental'):
                return 'rent'
            if v in ('sale', 'sell'):
                return 'sale'
            return v

        listing_type = _normalize_listing_type(listing_type)

        new_property = Property(
            user_id=session['user_id'],
            title=title,
            description=description,
            price=price,
            address=address,
            property_type=property_type,
            property_subtype=property_subtype,
            bedrooms=bedrooms,
            bathrooms=bathrooms,
            state=state,
            lga=lga,
            area=area,
            listing_type=listing_type,
            images = images_str
        )
        db.session.add(new_property)

        # associate selected features (many-to-many)
        selected_features = request.form.getlist('features')
        if selected_features:
            for fname in selected_features:
                fname = (fname or '').strip()
                if not fname:
                    continue
                feature = Feature.query.filter_by(name=fname).first()
                if not feature:
                    feature = Feature(name=fname)
                    db.session.add(feature)
                new_property.features.append(feature)

        db.session.commit()
        flash('Property uploaded successfully!', 'success')
        return redirect(url_for('auth.dashboard_properties'))
    except Exception as e:
        flash(str(e), 'danger')
        return redirect(url_for('auth.property_post'))

@auth_bp.route('/upload', methods =['GET', 'POST'])
@login_required
def upload():
    try:
        file = request.files.get('file')
        
        if not file or not file.filename:
            return jsonify({'error': 'No file provided'}), 400
        
        # Validate file type
        allowed_extensions = {'jpg', 'jpeg', 'png', 'webp'}
        if '.' not in file.filename or file.filename.rsplit('.', 1)[1].lower() not in allowed_extensions:
            return jsonify({'error': 'Invalid file type'}), 400
        
        filename = secure_filename(file.filename)
        # Add timestamp to filename to avoid duplicates
        import time
        filename = f"{int(time.time())}_{filename}"
        
        upload_folder = current_app.config.get('UPLOAD_FOLDER', 'static/uploads')
        os.makedirs(upload_folder, exist_ok=True)
        file.save(os.path.join(upload_folder, filename))
        
        user_id = session.get('user_id')
        profile = Profile.query.filter_by(user_id=user_id).first()
        
        if not profile:
            return jsonify({'error': 'Profile not found'}), 404
        
        profile.profile_picture = filename
        db.session.commit()
        
        session['user_profile_picture'] = filename
        
        
        return jsonify({'filename': filename, 'success': True}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@auth_bp.route('/see_properties')
def see_properties():
    user = User.query.get(session['user_id']) if 'user_id' in session else None
    # show all properties to the public, organized by listing type
    rent_properties = Property.query.filter_by(listing_type='rent').order_by(Property.created_at.desc()).all()
    sale_properties = Property.query.filter_by(listing_type='sale').order_by(Property.created_at.desc()).all()
    lease_properties = Property.query.filter_by(listing_type='lease').order_by(Property.created_at.desc()).all()
    all_properties = Property.query.order_by(Property.created_at.desc()).all()
    return render_template('all_properties.html', user=user, rent_properties=rent_properties, sale_properties=sale_properties, lease_properties=lease_properties, all_properties=all_properties)


@auth_bp.route('/agent/<int:user_id>')
def agent_profile(user_id):
    # show a public agent profile and the agent's properties
    agent = User.query.get_or_404(user_id)
    profile = Profile.query.filter_by(user_id=agent.id).first()
    properties = Property.query.filter_by(user_id=agent.id).order_by(Property.created_at.desc()).all()
    return render_template('agent_profile.html', agent=agent, profile=profile, properties=properties)


@auth_bp.route('/agent/<int:user_id>/properties')
def agent_properties(user_id):
    # show all properties by an agent with filtering by listing_type
    agent = User.query.get_or_404(user_id)
    profile = Profile.query.filter_by(user_id=agent.id).first()
    listing_type = request.args.get('listing_type', '').strip().lower()
    
    # get all properties by agent
    query = Property.query.filter_by(user_id=agent.id)
    
    # filter by listing_type if provided
    if listing_type:
        query = query.filter(Property.listing_type == listing_type)
    
    properties = query.order_by(Property.created_at.desc()).all()
    
    return render_template('agent_properties.html', agent=agent, profile=profile, properties=properties, listing_type=listing_type)


@auth_bp.route('/api/properties')
def api_properties():
    # returns an HTML fragment for properties matching filters (used by AJAX)
    state = request.args.get('state', '').strip()
    lga = request.args.get('lga', '').strip()
    area = request.args.get('area', '').strip()
    listing_type = request.args.get('listing_type', '').strip()

    query = Property.query
    if listing_type:
        query = query.filter(Property.listing_type == listing_type)

    # match state/lga/area against address and title
    from sqlalchemy import or_
    terms = []
    if area:
        terms.append(Property.area.ilike(f"%{area}%"))
        terms.append(Property.address.ilike(f"%{area}%"))
        terms.append(Property.title.ilike(f"%{area}%"))
    if lga:
        terms.append(Property.lga.ilike(f"%{lga}%"))
        terms.append(Property.address.ilike(f"%{lga}%"))
        terms.append(Property.title.ilike(f"%{lga}%"))
    if state:
        terms.append(Property.state.ilike(f"%{state}%"))
        terms.append(Property.address.ilike(f"%{state}%"))
        terms.append(Property.title.ilike(f"%{state}%"))

    if terms:
        query = query.filter(or_(*terms))

    properties = query.order_by(Property.created_at.desc()).limit(50).all()
    return render_template('includes/property_cards.html', properties=properties)


@auth_bp.route('/properties/<int:property_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_property(property_id):
    prop = Property.query.get_or_404(property_id)
    # ensure ownership
    if prop.user_id != session.get('user_id'):
        flash('You do not have permission to edit this property.', 'danger')
        return redirect(url_for('auth.dashboard_properties'))

    if request.method == 'POST':
        try:
            title = (request.form.get('title') or '').strip()
            description = request.form.get('description')
            price_raw = (request.form.get('price') or '').strip()
            address = request.form.get('address')
            property_type = request.form.get('property_type')
            bedrooms_raw = (request.form.get('bedrooms') or '').strip()
            bathrooms_raw = (request.form.get('bathrooms') or '').strip()
            state = (request.form.get('state') or '').strip()
            lga = (request.form.get('lga') or '').strip()
            area = request.form.get('area')
            listing_type = request.form.get('listing_type')

            errors = []
            if not title:
                errors.append('Title is required.')

            price = None
            if price_raw:
                try:
                    price = float(price_raw.replace(',', '').replace(' ', ''))
                except ValueError:
                    errors.append('Price must be a number.')

            bedrooms = None
            if bedrooms_raw and bedrooms_raw.isdigit():
                bedrooms = int(bedrooms_raw)
            elif bedrooms_raw:
                bedrooms = None

            bathrooms = None
            if bathrooms_raw and bathrooms_raw.isdigit():
                bathrooms = int(bathrooms_raw)
            elif bathrooms_raw:
                bathrooms = None

            if errors:
                for e in errors:
                    flash(e, 'danger')
                return redirect(url_for('auth.edit_property', property_id=property_id))

            # handle uploaded images (append to existing)
            uploaded_files = request.files.getlist('images')
            saved_files = []
            upload_folder = current_app.config.get('UPLOAD_FOLDER', 'static/uploads')
            os.makedirs(upload_folder, exist_ok=True)
            for f in uploaded_files:
                if f and f.filename:
                    filename = secure_filename(f.filename)
                    import time
                    filename = f"{int(time.time())}_{filename}"
                    f.save(os.path.join(upload_folder, filename))
                    saved_files.append(filename)

            if saved_files:
                existing = prop.images.split(',') if prop.images else []
                prop.images = ','.join(existing + saved_files)

            # update fields
            prop.title = title
            prop.description = description
            prop.price = price
            prop.address = address
            prop.property_type = property_type
            prop.bedrooms = bedrooms
            prop.bathrooms = bathrooms
            prop.state = state
            prop.lga = lga
            prop.area = area

            # normalize listing_type
            def _normalize_listing_type(val):
                if not val:
                    return val
                v = val.strip().lower()
                if v in ('shortlet', 'short-let', 'short'):
                    return 'lease'
                if v in ('rent', 'rental'):
                    return 'rent'
                if v in ('sale', 'sell'):
                    return 'sale'
                return v

            prop.listing_type = _normalize_listing_type(listing_type)

            # update features associations (replace with selected)
            selected_features = request.form.getlist('features')
            if selected_features is not None:
                # clear current associations
                prop.features = []
                for fname in selected_features:
                    fname = (fname or '').strip()
                    if not fname:
                        continue
                    feature = Feature.query.filter_by(name=fname).first()
                    if not feature:
                        feature = Feature(name=fname)
                        db.session.add(feature)
                    prop.features.append(feature)

            db.session.commit()
            flash('Property updated successfully!', 'success')
            return redirect(url_for('auth.dashboard_properties'))
        except Exception as e:
            flash(str(e), 'danger')
            return redirect(url_for('auth.edit_property', property_id=property_id))

    # GET
    return render_template('property_edit.html', property=prop)


@auth_bp.route('/properties/<int:property_id>/delete', methods=['POST'])
@login_required
def delete_property(property_id):
    prop = Property.query.get_or_404(property_id)
    # ensure ownership
    if prop.user_id != session.get('user_id'):
        flash('You do not have permission to delete this property.', 'danger')
        return redirect(url_for('auth.dashboard_properties'))

    try:
        # remove image files from disk
        upload_folder = current_app.config.get('UPLOAD_FOLDER', 'static/uploads')
        if prop.images:
            for fname in prop.images.split(','):
                path = os.path.join(upload_folder, fname)
                try:
                    if os.path.exists(path):
                        os.remove(path)
                except Exception:
                    pass
        db.session.delete(prop)
        db.session.commit()
        flash('Property deleted successfully.', 'success')
        return redirect(url_for('auth.dashboard_properties'))
    except Exception as e:
        flash(str(e), 'danger')
        return redirect(url_for('auth.dashboard_properties'))

@auth_bp.route('/sign_out')
@login_required
def sign_out():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('auth.sign_in'))

@auth_bp.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    errors = {}
    if request.method == 'POST':
        email = request.form.get('email')
        user = User.query.filter_by(email=email).first()
        if user:
            # send password reset email (link -> auth.reset_password route)
            reset_password_email(user)
            flash('Password reset instructions have been sent to your email.', 'info')
            return redirect(url_for('auth.sign_in'))
        else:
            flash('No account found with that email.', 'danger')
    return render_template('login.html', errors=errors)

@auth_bp.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    errors = {}
    try:
        email = serializer.loads(token, salt='email-confirm-salt', max_age=3600)
    except (SignatureExpired, BadSignature):
        flash('The password reset link is invalid or has expired.', 'danger')
        return redirect(url_for('auth.sign_in'))

    user = User.query.filter_by(email=email).first()
    if request.method == 'POST':
        new_password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        if not new_password:
            errors['password'] = 'Password is required.'
        if not confirm_password:
            errors['confirm_password'] = 'Please confirm your password.'
        if new_password and confirm_password and new_password != confirm_password:
            errors['confirm_password'] = 'Passwords do not match.'

        if errors:
            # render template with validation errors so they are visible
            return render_template('reset_password.html', token=token, errors=errors)

        user.password = generate_password_hash(new_password)
        db.session.commit()

        flash('Your password has been reset successfully! You can now log in.', 'success')
        return redirect(url_for('auth.sign_in'))

    # GET -> render page with empty errors dict
    return render_template('reset_password.html', token=token, errors=errors)