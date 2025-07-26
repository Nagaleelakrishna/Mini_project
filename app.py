from flask import Flask, render_template, request, redirect, url_for, session, flash
from datetime import datetime,date, time, timedelta
import mysql.connector
from flask import send_from_directory
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import os
from flask import send_file
from flask import make_response
from io import BytesIO

app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Required for session management


import mysql.connector
# Database connection
db = mysql.connector.connect(
    host="localhost",
    user="root",  # MySQL username
    password="Root@2004",  # MySQL password
    database="firstdb"
)
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        cursor = db.cursor(dictionary=True)
        # Check if the user is a student
        cursor.execute("SELECT * FROM students WHERE student_roll_number = %s AND password = %s", (username, password))
        student = cursor.fetchone()
        if student:
            session['student_roll_number'] = student['student_roll_number']
            session['student_name'] = student['student_name']
            session['student_room_number'] = student['room_number']
            cursor.close()
            return redirect(url_for('student_home'))
        # Check if the user is a warden
        cursor.execute("SELECT * FROM warden WHERE warden_id = %s AND password = %s", (username, password))
        warden = cursor.fetchone()
        if warden:
            session['warden_name'] = warden['warden_name']
            session['warden_id'] = warden['warden_id']
            cursor.close()
            return redirect(url_for('warden_home'))
        # Check if the user is a management staff
        cursor.execute("SELECT * FROM management WHERE username = %s AND password = %s", (username, password))
        management = cursor.fetchone()
        if management:
            session['management_username'] = management['username']
            cursor.close()
            return redirect(url_for('management_home'))
        cursor.close()
        return "Invalid credentials, please try again."
    return render_template('login.html')

#home pages
@app.route('/student_home')
def student_home():
    if 'student_roll_number' in session:
        student_name = session.get('student_name')
        student_roll_number = session.get('student_roll_number')
        student_room_number = session.get('student_room_number')
        return render_template('student_home.html', 
                               student_name=student_name, 
                               student_roll_number=student_roll_number, 
                               student_room_number=student_room_number)
    else:
        return redirect(url_for('login'))

@app.route('/warden_home')
def warden_home():
    if 'warden_name' in session:
        warden_name = session.get('warden_name')
        return render_template('warden_home.html', warden_name=warden_name)
    else:
        return redirect(url_for('login'))

@app.route('/management_home')
def management_home():
    return render_template('management_home.html')


# Mess schedule for both student and warden
@app.route('/mess')
def mess_schedule():
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM mess_schedule")
    mess_data = cursor.fetchall()
    cursor.close()
    organized_data = {day: {'Breakfast': '', 'Lunch': '', 'Dinner': ''} for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
    for row in mess_data:
        organized_data[row['day_of_week']][row['meal_type']] = row['menu']
    return render_template('mess.html', organized_data=organized_data)

@app.route('/warden_mess')
def warden_mess():
    if 'warden_name' not in session:
        return redirect(url_for('login'))
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM mess_schedule")
    mess_data = cursor.fetchall()
    cursor.close()
    organized_data = {day: {'Breakfast': '', 'Lunch': '', 'Dinner': ''} for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
    for row in mess_data:
        organized_data[row['day_of_week']][row['meal_type']] = row['menu']
    return render_template('warden_mess.html', organized_data=organized_data)

@app.route('/update_mess', methods=['GET', 'POST'])
def update_mess():
    if 'warden_name' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        day_of_week = request.form['day_of_week']
        meal_type = request.form['meal_type']
        new_menu = request.form['new_menu']
        try:
            cursor = db.cursor()
            cursor.execute("""
                UPDATE mess_schedule 
                SET menu = %s 
                WHERE day_of_week = %s AND meal_type = %s
            """, (new_menu, day_of_week, meal_type))
            if cursor.rowcount == 0:
                cursor.execute("""
                    INSERT INTO mess_schedule (day_of_week, meal_type, menu)
                    VALUES (%s, %s, %s)
                """, (day_of_week, meal_type, new_menu))
            db.commit()
            flash("Menu updated successfully!", "success")
        except Exception as e:
            db.rollback()
            flash(f"Error updating menu: {str(e)}", "error")
        finally:
            cursor.close()
        return redirect(url_for('warden_mess'))
    return render_template('update_mess.html')

# Perference page
@app.route('/preference_form')
def preference_form():
    if 'student_roll_number' not in session:
        return redirect(url_for('login'))
    student_roll_number = session.get('student_roll_number')
    student_room_number = session.get('student_room_number')
    return render_template('preference_form.html', 
                           student_roll_number=student_roll_number, 
                           student_room_number=student_room_number)


@app.route('/submit_preference', methods=['POST'])
def submit_preference():
    roll_number = session.get('student_roll_number')
    if not roll_number:
        return redirect(url_for('login'))
    preference = request.form['preference']
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT room_number FROM students WHERE student_roll_number = %s", (roll_number,))
    student = cursor.fetchone()
    if student:
        room_number = student['room_number']
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO mess_preferences (roll_number, room_number, preference)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE preference = %s
        """, (roll_number, room_number, preference, preference))
        db.commit()
        cursor.close()
    else:
        return "Student not found!"
    return redirect(url_for('student_home'))

@app.route('/warden_preferences')
def warden_preferences():
    if 'warden_name' not in session:
        return redirect(url_for('login'))   
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT roll_number, room_number, preference FROM mess_preferences ORDER BY room_number")
    preferences = cursor.fetchall()
    cursor.close()
    preference_count = {
        'Veg': 0,
        'Non-Veg': 0
    }
    for preference in preferences:
        if preference['preference'] == 'Veg':
            preference_count['Veg'] += 1
        elif preference['preference'] == 'Non-Veg':
            preference_count['Non-Veg'] += 1
    return render_template('warden_preferences.html', 
                           preferences=preferences, 
                           preference_count=preference_count)

@app.route('/clear_preferences', methods=['POST'])
def clear_preferences():
    if 'warden_name' not in session:
        return redirect(url_for('login'))
    cursor = db.cursor()
    cursor.execute("TRUNCATE TABLE mess_preferences")
    db.commit()
    cursor.close()
    return redirect(url_for('warden_preferences'))

# Date & Time 
def format_date_indian(date_obj):
    if not isinstance(date_obj, date):
        return date_obj
    return date_obj.strftime('%d-%m-%Y') # e.g., 21-07-2025

def format_time_indian(time_obj):
    if isinstance(time_obj, time):
        return time_obj.strftime('%I:%M %p') # e.g., 06:00 PM
    if isinstance(time_obj, timedelta):
        return (datetime.min + time_obj).strftime('%I:%M %p')
    return time_obj
app.jinja_env.filters['date_indian'] = format_date_indian
app.jinja_env.filters['time_indian'] = format_time_indian

#Change Password page
@app.route('/<role>/change_password', methods=['GET', 'POST'])
def change_password(role):
    user_id = None
    home_url = None
    table = None
    user_id_column = None
    if role == 'student' and 'student_roll_number' in session:
        table = 'students'
        user_id_column = 'student_roll_number'
        user_id = session['student_roll_number']
        home_url = url_for('student_home')
    elif role == 'warden' and 'warden_id' in session:
        table = 'warden'
        user_id_column = 'warden_id'
        user_id = session['warden_id']
        home_url = url_for('warden_home')
    elif role == 'management' and 'management_username' in session:
        table = 'management'
        user_id_column = 'username'
        user_id = session['management_username']
        home_url = url_for('management_home')
    if not user_id:
        flash("You must be logged in to change your password.", "warning")
        return redirect(url_for('login'))
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        if not all([current_password, new_password, confirm_password]):
            flash("All fields are required.", "error")
            return redirect(url_for('change_password', role=role))
        if new_password != confirm_password:
            flash("New passwords do not match. Please try again.", "error")
            return redirect(url_for('change_password', role=role))
        try:
            cursor = db.cursor(dictionary=True)
            query = f"SELECT password FROM {table} WHERE {user_id_column} = %s"
            cursor.execute(query, (user_id,))
            result = cursor.fetchone()
            if result and result['password'] == current_password:
                update_query = f"UPDATE {table} SET password = %s WHERE {user_id_column} = %s"
                cursor.execute(update_query, (new_password, user_id))
                db.commit()
                flash("Password changed successfully!", "success")
                return redirect(url_for('change_password', role=role))
            else:
                flash("The current password you entered is incorrect.", "error")
        except mysql.connector.Error as err:
            flash(f"A database error occurred: {err}", "error")
        finally:
            if 'cursor' in locals() and cursor:
                cursor.close()       
        return redirect(url_for('change_password', role=role))
    return render_template('change_password.html', home_url=home_url, role=role)

# Feedback form
@app.route('/feedback_form', methods=['GET'])
def feedback_form():
    return render_template('feedback_form.html')

@app.route('/submit_feedback', methods=['POST'])
def submit_feedback():
    feedback_text = request.form['feedback_text']
    category = request.form['category']
    roll_number = request.form.get('roll_number', '').strip()
    student_roll_number = roll_number if roll_number else 'Anonymous'
    if roll_number:
        session['student_roll_number'] = student_roll_number

    try:
        cursor = db.cursor()
        query = "INSERT INTO feedback (feedback_text, student_roll_number, category, status) VALUES (%s, %s, %s, %s)"
        cursor.execute(query, (feedback_text, student_roll_number, category, 'Pending'))
        db.commit()
        cursor.close()
        flash('Feedback submitted successfully!', 'success')
    except mysql.connector.Error as err:
        flash(f"Error: {err}", "danger")
    return redirect(url_for('feedback_form'))

@app.route('/student_feedback')
def student_feedback():
    student_roll_number = session.get('student_roll_number')
    feedbacks = [] 
    if student_roll_number:
        try:
            cursor = db.cursor(dictionary=True)
            query = """
                SELECT id, feedback_text, category, response, status, student_roll_number
                FROM feedback
                WHERE student_roll_number = %s
            """
            cursor.execute(query, (student_roll_number,))
            feedbacks = cursor.fetchall()
            cursor.close()
        except mysql.connector.Error as err:
            flash(f"Error fetching feedback: {err}", "danger")
    return render_template('student_feedback.html', feedbacks=feedbacks)

@app.route('/view_feedback', methods=['GET'])
def view_feedback():
    cursor = db.cursor(dictionary=True)
    query = """
        SELECT id, feedback_text, category, response, status, student_roll_number
        FROM feedback
    """
    cursor.execute(query)
    feedbacks = cursor.fetchall()
    cursor.close()
    return render_template('view_feedback.html', feedbacks=feedbacks) 

@app.route('/resolved_feedback', methods=['GET'])
def resolved_feedback():
    cursor = db.cursor(dictionary=True)
    query = """SELECT id, feedback_text, category, response, status, student_roll_number 
               FROM feedback 
               WHERE status = 'Resolved'"""
    cursor.execute(query)
    feedbacks = cursor.fetchall()
    cursor.close()
    return render_template('resolved_feedback.html', feedbacks=feedbacks)

@app.route('/pending_feedback', methods=['GET'])
def pending_feedback():
    cursor = db.cursor(dictionary=True)
    query = """SELECT id, feedback_text, category, response, status, student_roll_number 
               FROM feedback 
               WHERE status = 'Pending'"""
    cursor.execute(query)
    feedbacks = cursor.fetchall()
    cursor.close()
    return render_template('pending_feedback.html', feedbacks=feedbacks)


@app.route('/respond_pending_feedback', methods=['POST'])
def respond_pending_feedback():
    feedback_id = request.form.get('feedback_id')
    response = request.form.get('response')
    action = request.form.get('action')
    if action == 'resolve':
        status = 'Resolved'
    else:
        status = 'Pending' 
    cursor = db.cursor()
    query = "UPDATE feedback SET response = %s, status = %s WHERE id = %s"
    cursor.execute(query, (response, status, feedback_id))
    db.commit()
    cursor.close()
    flash('Response has been recorded.', 'success')
    return redirect(url_for('view_feedback'))

#Study Hours...
@app.route('/add_study_hour', methods=['GET', 'POST'])
def add_study_hour():
    if request.method == 'POST':
        branch = request.form['branch']
        year = request.form['year']
        subject = request.form['subject']
        faculty = request.form['faculty']
        classroom = request.form['classroom']
        time = request.form['time']
        date = request.form['date']
        cursor = db.cursor()
        query = """
        INSERT INTO study_hours_new (branch, year, subject, faculty, classroom, time, date)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (branch, year, subject, faculty, classroom, time, date))
        db.commit()
        cursor.close()
        flash("Schedule added successfully!", "success")
        return redirect(url_for('add_study_hour'))
    return render_template("add_study_hour.html")

@app.route('/student_study_hours')
def student_study_hours():
    if 'student_roll_number' not in session:
        flash("You need to be logged in to see study hours.", "error")
        return redirect(url_for('login'))
    student_roll_number = session.get('student_roll_number')
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT branch_name FROM students WHERE student_roll_number = %s", (student_roll_number,))
    student = cursor.fetchone()
    if not student:
        flash("Could not retrieve your student details.", "error")
        cursor.close()
        return redirect(url_for('student_home'))
    student_branch = student['branch_name']
    query = """
        SELECT subject, faculty, classroom, time, date 
        FROM study_hours_new 
        WHERE branch = %s AND date >= CURDATE() 
        ORDER BY date ASC
    """
    cursor.execute(query, (student_branch,))
    study_hours = cursor.fetchall()
    cursor.close()
    return render_template(
        "student_study_hours.html", 
        study_hours=study_hours, 
        branch_name=student_branch
    )

#Gate Pass...
# Gate Pass Module
@app.route('/gate_pass', methods=['GET', 'POST'])
def gate_pass():
    if request.method == 'POST':
        student_roll_number = request.form['student_roll_number']
        student_name = request.form['student_name']  
        outing_type = request.form['outing_type']
        purpose = request.form['purpose']
        outing_time = request.form['outing_time']
        expected_return = request.form['expected_return']
        conn = mysql.connector.connect( ... )  
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO gate_pass1 (
                student_roll_number, student_name, outing_type, purpose, outing_time, expected_return, status
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            student_roll_number, student_name, outing_type, purpose, outing_time, expected_return, 'Pending'
        ))
        conn.commit()
        cursor.close()
        conn.close()
        return redirect('/some_confirmation_page')  
    return render_template('gate_pass.html')

@app.route('/request_gate_pass', methods=['GET', 'POST'])
def request_gate_pass():
    if 'student_roll_number' not in session:
        flash("You must be logged in to request a pass.", "error")
        return redirect(url_for('login'))
    student_roll_number = session.get('student_roll_number')
    if request.method == 'POST':
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT student_name FROM students WHERE student_roll_number = %s", (student_roll_number,))
        student = cursor.fetchone()
        if not student:
            flash("Could not find your student details. Please contact an administrator.", "error")
            return redirect(url_for('student_home'))        
        student_name = student['student_name']
        outing_type = request.form['outing_type']
        purpose = request.form['purpose']
        outing_time = request.form['outing_time']
        expected_return = request.form['expected_return']        
        query = """INSERT INTO gate_pass1 (student_roll_number, student_name, outing_type, purpose, outing_time, expected_return, status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)"""        
        cursor.execute(query, (student_roll_number, student_name, outing_type, purpose, outing_time, expected_return, 'Pending'))
        db.commit()
        cursor.close()
        flash('Gate pass requested successfully!', 'success')       
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT student_name, room_number FROM students WHERE student_roll_number = %s", (student_roll_number,))
    student_details = cursor.fetchone()
    cursor.close()
    return render_template('request_gate_pass.html', student=student_details)

@app.route('/view_gate_passes')
def view_gate_passes():
    cursor = db.cursor()
    student_roll_number = session.get('student_roll_number')
    query = "SELECT student_roll_number,outing_type,purpose,outing_time,expected_return,status FROM gate_pass1 where student_roll_number=%s OR student_roll_number IS NULL"
    cursor.execute(query, (student_roll_number,))
    passes = cursor.fetchall()
    cursor.close()
    return render_template('view_gate_passes.html', passes=passes)

#Warden Actions on the requests
@app.route('/warden_view_requests')
def warden_view_requests():
    cursor = db.cursor()
    cursor.execute("SELECT * FROM gate_pass1 WHERE status = 'Pending'")
    requests = cursor.fetchall()
    cursor.close()
    return render_template('warden_view_requests.html', requests=requests)

@app.route('/warden_accept_request/<int:id>', methods=['POST'])
def warden_accept_request(id):
    accepted_by = request.form['accepted_by']    
    cursor = db.cursor()    
    try:
        cursor.execute("UPDATE gate_pass1 SET status = 'Accepted', accepted_by = %s WHERE id = %s", (accepted_by, id))
        db.commit()
    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "error")
        return redirect(url_for('warden_view_requests'))
    finally:
        cursor.close()
    return render_template("approval_confirmation.html", request_id=id)

@app.route('/warden_reject_request/<int:id>', methods=['POST'])
def warden_reject_request(id):
    rejected_by = request.form['rejected_by']
    cursor = db.cursor()
    cursor.execute("UPDATE gate_pass1 SET status = 'Rejected', rejected_by = %s WHERE id = %s", (rejected_by, id))
    db.commit()
    cursor.close()
    return redirect(url_for('warden_view_requests'))

def format_datetime_indian(dt_obj):
    if not isinstance(dt_obj, datetime):
        return dt_obj
    return dt_obj.strftime('%d-%m-%Y, %I:%M %p')
app.jinja_env.filters['datetime_indian'] = format_datetime_indian

@app.route('/generate_slip/<int:request_id>/<slip_type>')
def generate_and_download_slip(request_id, slip_type):
    if slip_type not in ['entry', 'exit']:
        return "Invalid slip type.", 400
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM gate_pass1 WHERE id = %s", (request_id,))
        gate_pass = cursor.fetchone()
        if not gate_pass:
            return "Gate Pass not found.", 404
        buffer = BytesIO()
        c = canvas.Canvas(buffer, pagesize=letter)
        width, height = letter
        student_name = gate_pass['student_name']
        student_roll_number = gate_pass['student_roll_number']
        date_time = gate_pass['outing_time'] if slip_type == 'exit' else gate_pass['expected_return']
        formatted_datetime = format_datetime_indian(date_time)
        verified_by_role = gate_pass.get('accepted_by', 'Warden') 
        
        c.setFont("Helvetica-Bold", 12)
        c.drawString(180, height - 50, "SRI VASAVI ENGINEERING COLLEGE (AUTONOMOUS)")
        c.drawString(200, height - 70, "Pedatadepalli, TADEPALLIGUDEM - 534 101")

        c.setFont("Helvetica-Bold", 14)
        c.drawString(220, height - 100, f"{slip_type.upper()} SLIP - HOSTEL STUDENT")

        c.setFont("Helvetica", 11)
        c.drawString(50, height - 140, f"NAME OF THE STUDENT: {student_name}")
        c.drawString(50, height - 160, f"REGD NUMBER: {student_roll_number}")
        c.drawString(50, height - 180, f"DATE & TIME OF {slip_type.upper()}: {formatted_datetime}")

        c.setFont("Helvetica", 11)
        c.drawString(50, height - 220, "Verified by")
        c.drawString(50, height - 240, f"{verified_by_role.upper()}")

        c.save()
        buffer.seek(0)
        pdf_filename = f"{slip_type}_slip_{student_roll_number}.pdf"
        response = make_response(buffer.getvalue())
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'attachment; filename={pdf_filename}'
        return response
    except Exception as e:
        print(f"Error generating PDF: {e}")
        return "An error occurred while generating the PDF.", 500
    finally:
        cursor.close()

#Add this route to handle PDF file downloads:...
@app.route('/download/<filename>')
def download_file(filename):
    directory = os.path.join('static', 'slips')
    return send_from_directory(directory, filename, as_attachment=True)

# Management
@app.route('/manage_students', methods=['GET', 'POST'])
def manage_students():
    cursor = db.cursor(dictionary=True)
    if request.method == 'POST':
        if 'add_student' in request.form:
            roll_number = request.form['student_roll_number'].strip()
            name = request.form['student_name'].strip()
            password = request.form['password'].strip()  
            room_number = request.form['room_number'].strip()
            branch_name = request.form['branch_name'].strip()
            year = request.form['year'].strip()
            cursor.execute(
                "INSERT INTO students (student_roll_number, student_name, password, room_number, branch_name, year) VALUES (%s, %s, %s, %s, %s, %s)",
                (roll_number, name, password, room_number, branch_name, year)
            )
            db.commit()
            flash("Student added successfully!", "success")
        elif 'delete_student' in request.form:
            roll_number = request.form['student_roll_number'].strip()
            cursor.execute("DELETE FROM students WHERE student_roll_number = %s", (roll_number,))
            db.commit()
            flash("Student deleted successfully!", "success")
    cursor.execute("SELECT * FROM students")
    students = cursor.fetchall()
    cursor.close()
    return render_template('manage_students.html', students=students)

@app.route('/accepted_requests', methods=['GET'])
def accepted_requests():
    cursor = db.cursor(dictionary=True)
    query = "SELECT id, student_roll_number, outing_type, purpose, outing_time, expected_return, accepted_by FROM gate_pass1 WHERE status = 'Accepted'"
    cursor.execute(query)
    requests = cursor.fetchall()
    cursor.close()
    return render_template('warden_accepted_requests.html', requests=requests)

@app.route('/rejected_requests', methods=['GET'])
def rejected_requests():
    cursor = db.cursor(dictionary=True)
    query = "SELECT id, student_roll_number, outing_type, purpose, outing_time, expected_return, rejected_by FROM gate_pass1 WHERE status = 'Rejected'"
    cursor.execute(query)
    requests = cursor.fetchall()
    cursor.close()
    return render_template('warden_rejected_requests.html', requests=requests)

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)