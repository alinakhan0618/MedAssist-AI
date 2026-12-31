
from flask import Flask, render_template, request, redirect, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_db_connection
from dotenv import load_dotenv
from datetime import datetime, date
import os

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("APP_SECRET_KEY")


# HOME PAGE
@app.route('/')
def home():
    return render_template('index.html')


# REGISTER
@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not full_name or not email or not password:
            return "Please fill in all required fields."

        if len(password) < 8:
            return "Password must contain at least 8 characters."

        password_hash = generate_password_hash(password)

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            cursor.execute(
                "INSERT INTO users (full_name, email, password_hash) VALUES (%s, %s, %s)",
                (full_name, email, password_hash)
            )
            connection.commit()
            return redirect('/login')

        except Exception:
            connection.rollback()
            return "This email may already be registered. Please try another email."

        finally:
            cursor.close()
            connection.close()

    return render_template('register.html')


# LOGIN
@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            cursor.execute(
                "SELECT id, full_name, password_hash FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user and check_password_hash(user[2], password):
                session['user_id'] = user[0]
                session['user_name'] = user[1]
                return redirect('/dashboard')

            return "Invalid email or password. Please try again."

        finally:
            cursor.close()
            connection.close()

    return render_template('login.html')


# DASHBOARD
@app.route('/dashboard')
def dashboard():

    if 'user_id' not in session:
        return redirect('/login')

    return render_template(
        'dashboard.html',
        name=session['user_name']
    )


# AI HEALTH ASSISTANT
@app.route('/health-assistant')
def health_assistant():

    if 'user_id' not in session:
        return redirect('/login')

    return render_template('health_assistant.html')


# SYMPTOM CHECKER
@app.route('/symptom-checker')
def symptom_checker():

    if 'user_id' not in session:
        return redirect('/login')

    return render_template('symptom_checker.html')


# HEALTH INFORMATION
@app.route('/health-information')
def health_information():

    if 'user_id' not in session:
        return redirect('/login')

    return render_template('health_information.html')


# MY HEALTH RECORDS
@app.route('/health-records', methods=['GET', 'POST'])
def health_records():

    if 'user_id' not in session:
        return redirect('/login')

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        if request.method == 'POST':

            blood_group = request.form.get('blood_group', '').strip()
            allergies = request.form.get('allergies', '').strip()
            conditions = request.form.get('conditions', '').strip()
            medications = request.form.get('medications', '').strip()
            notes = request.form.get('notes', '').strip()

            cursor.execute("""
                INSERT INTO health_records
                (user_id, blood_group, allergies,
                 medical_conditions, medications, notes)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                blood_group = VALUES(blood_group),
                allergies = VALUES(allergies),
                medical_conditions = VALUES(medical_conditions),
                medications = VALUES(medications),
                notes = VALUES(notes)
            """, (
                session['user_id'],
                blood_group,
                allergies,
                conditions,
                medications,
                notes
            ))

            connection.commit()

        cursor.execute(
            """SELECT blood_group, allergies, medical_conditions,
               medications, notes
               FROM health_records WHERE user_id = %s""",
            (session['user_id'],)
        )

        record = cursor.fetchone()

        return render_template(
            'health_records.html',
            record=record,
            success=request.method == 'POST'
        )

    finally:
        cursor.close()
        connection.close()


# MY PROFILE
@app.route('/profile')
def profile():

    if 'user_id' not in session:
        return redirect('/login')

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT full_name, email FROM users WHERE id = %s",
            (session['user_id'],)
        )

        user = cursor.fetchone()

        if not user:
            session.clear()
            return redirect('/login')

        return render_template(
            'profile.html',
            name=user[0],
            email=user[1]
        )

    finally:
        cursor.close()
        connection.close()


# EDIT PROFILE
@app.route('/edit-profile', methods=['GET', 'POST'])
def edit_profile():

    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        if request.method == 'POST':

            name = request.form.get('full_name', '').strip()
            email = request.form.get('email', '').strip().lower()

            if not name or not email:
                return render_template(
                    'edit_profile.html',
                    name=name,
                    email=email,
                    error="Please fill in all required fields."
                )

            cursor.execute(
                "SELECT id FROM users WHERE email = %s AND id != %s",
                (email, user_id)
            )

            existing_user = cursor.fetchone()

            if existing_user:
                return render_template(
                    'edit_profile.html',
                    name=name,
                    email=email,
                    error="This email address is already registered."
                )

            cursor.execute(
                "UPDATE users SET full_name = %s, email = %s WHERE id = %s",
                (name, email, user_id)
            )

            connection.commit()
            session['user_name'] = name

            return redirect('/profile')

        cursor.execute(
            "SELECT full_name, email FROM users WHERE id = %s",
            (user_id,)
        )

        user = cursor.fetchone()

        return render_template(
            'edit_profile.html',
            name=user[0],
            email=user[1]
        )

    finally:
        cursor.close()
        connection.close()


# CHANGE PASSWORD
@app.route('/change-password', methods=['GET', 'POST'])
def change_password():

    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        if request.method == 'POST':

            current_password = request.form.get('current_password', '')
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')

            cursor.execute(
                "SELECT password_hash FROM users WHERE id = %s",
                (user_id,)
            )

            user = cursor.fetchone()

            if not user:
                session.clear()
                return redirect('/login')

            if not check_password_hash(user[0], current_password):
                error = "Your current password is incorrect."

            elif len(new_password) < 8:
                error = "New password must contain at least 8 characters."

            elif new_password != confirm_password:
                error = "New passwords do not match."

            else:
                new_hash = generate_password_hash(new_password)

                cursor.execute(
                    "UPDATE users SET password_hash = %s WHERE id = %s",
                    (new_hash, user_id)
                )

                connection.commit()
                return redirect('/profile')

            return render_template(
                'change_password.html',
                error=error
            )

        return render_template('change_password.html')

    finally:
        cursor.close()
        connection.close()


# FORGOT PASSWORD
@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():

    message = None

    if request.method == 'POST':

        email = request.form.get('email', '').strip().lower()

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            cursor.execute(
                "SELECT id FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user:
                message = "Your account was found. Email verification is required to reset your password."
            else:
                message = "If an account exists with this email, password recovery instructions will be provided."

        finally:
            cursor.close()
            connection.close()

    return render_template(
        'forgot_password.html',
        message=message
    )


# APPOINTMENTS
@app.route('/appointments', methods=['GET', 'POST'])
def appointments():

    if 'user_id' not in session:
        return redirect('/login')

    connection = get_db_connection()
    cursor = connection.cursor()

    success = False

    try:
        if request.method == 'POST':

            doctor_name = request.form.get('doctor_name', '').strip()
            appointment_date = request.form.get('appointment_date', '')
            appointment_time = request.form.get('appointment_time', '')
            reason = request.form.get('reason', '').strip()

            if not doctor_name or not appointment_date or not appointment_time:
                return "Please fill in all required appointment fields."

            try:
                selected_date = datetime.strptime(
                    appointment_date, '%Y-%m-%d'
                ).date()

                datetime.strptime(appointment_time, '%H:%M')

            except ValueError:
                return "Please enter a valid appointment date and time."

            if selected_date < date.today():
                return "Please select today or a future appointment date."

            cursor.execute("""
                INSERT INTO appointments
                (user_id, doctor_name, appointment_date,
                 appointment_time, reason)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                session['user_id'],
                doctor_name,
                appointment_date,
                appointment_time,
                reason
            ))

            connection.commit()
            success = True

        return render_template(
            'appointments.html',
            success=success
        )

    finally:
        cursor.close()
        connection.close()


# CONTACT US
@app.route('/contact', methods=['GET', 'POST'])
def contact():

    success = False

    if request.method == 'POST':

        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        subject = request.form.get('subject', '').strip()
        message = request.form.get('message', '').strip()

        if not name or not email or not subject or not message:
            return "Please fill in all required fields."

        user_id = session.get('user_id')

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                INSERT INTO contact_messages
                (user_id, name, email, subject, message)
                VALUES (%s, %s, %s, %s, %s)
            """, (user_id, name, email, subject, message))

            connection.commit()
            success = True

        finally:
            cursor.close()
            connection.close()

    return render_template(
        'contact.html',
        success=success
    )


# AI HEALTH ASSISTANT - DEMO RESPONSES
@app.route('/ask', methods=['POST'])
def ask_assistant():

    if 'user_id' not in session:
        return jsonify({"answer": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}
    question = data.get('question', '').strip().lower()

    if not question:
        return jsonify({"answer": "Please enter a question."}), 400

    if len(question) > 2000:
        return jsonify({"answer": "Please keep your question under 2000 characters."}), 400

    if any(word in question for word in [
        'chest pain', 'cannot breathe',
        'difficulty breathing', 'unconscious'
    ]):
        answer = (
            "These symptoms may require urgent medical attention. "
            "Please contact your local emergency service or seek immediate medical care."
        )

    elif any(word in question for word in ['sleep', 'insomnia']):
        answer = (
            "Healthy sleep habits include maintaining a regular sleep schedule, "
            "avoiding caffeine late in the day, limiting screen time before bed, "
            "and keeping your bedroom comfortable and quiet."
        )

    elif any(word in question for word in [
        'food', 'diet', 'nutrition', 'eat', 'eating'
    ]):
        answer = (
            "A balanced diet includes fruits, vegetables, whole grains, "
            "protein sources and healthy fats. Drink enough water and try "
            "to maintain regular meals."
        )

    elif any(word in question for word in [
        'exercise', 'fitness', 'workout'
    ]):
        answer = (
            "Regular physical activity supports overall health. Walking, "
            "cycling, stretching and strength exercises can be helpful. "
            "Choose activities suitable for your fitness level."
        )

    elif any(word in question for word in [
        'stress', 'anxiety', 'relax'
    ]):
        answer = (
            "You can manage everyday stress through slow breathing, "
            "regular physical activity, sufficient sleep and taking "
            "short breaks. Seek professional support if stress becomes difficult to manage."
        )

    elif any(word in question for word in [
        'water', 'hydration', 'drink'
    ]):
        answer = (
            "Staying hydrated supports normal body functions. Drink water "
            "regularly throughout the day, adjusting your intake for "
            "activity level, weather and individual needs."
        )

    elif any(word in question for word in [
        'headache', 'fever', 'pain', 'symptom'
    ]):
        answer = (
            "Symptoms can have different causes. Monitor how you feel "
            "and consult a qualified healthcare professional for an "
            "appropriate assessment, especially if symptoms are severe or persistent."
        )

    else:
        answer = (
            "Thank you for your question! I am currently a demo health assistant. "
            "I can provide general information about sleep, nutrition, exercise, "
            "hydration and stress management. Please consult a healthcare "
            "professional for personal medical advice."
        )

    return jsonify({"answer": answer})


# LOGOUT
@app.route('/logout')
def logout():

    session.clear()
    return redirect('/login')


# RUN APPLICATION
if __name__ == '__main__':
    app.run(debug=False)
