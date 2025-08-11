from flask import Flask, render_template, request, redirect, url_for, session, flash, json, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import Column, Integer, String
from datetime import datetime, time
from werkzeug.security import generate_password_hash, check_password_hash
import os
import json
import time
import random

# comment check

app = Flask(__name__)


app.secret_key = os.urandom(24)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///quiz.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    dob = db.Column(db.String(10), nullable=False)  
    qualification = db.Column(db.String(100), nullable=False)

    scores = db.relationship('Score', backref='user', lazy=True, cascade="all, delete")

class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)

    chapters = db.relationship('Chapter', backref='subject', lazy=True, cascade="all, delete")
    quizzes = db.relationship('Quiz', backref='subject', lazy=True, cascade="all, delete")

class Chapter(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)

    quizzes = db.relationship('Quiz', backref='chapter', lazy=True, cascade="all, delete")

class Quiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    chapter_id = db.Column(db.Integer, db.ForeignKey('chapter.id'), nullable=True)
    date_of_quiz = db.Column(db.Date, nullable=False)
    time_duration = db.Column(db.Integer, nullable=False)

    questions = db.relationship('Question', backref='quiz', lazy=True, cascade="all, delete")
    scores = db.relationship('Score', backref='quiz', lazy=True, cascade="all, delete")

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False, index=True)  
    question_title = db.Column(db.String(255), nullable=False)
    question_statement = db.Column(db.Text, nullable=False)
    options = db.Column(db.Text, nullable=False)  
    correct_option = db.Column(db.Integer, nullable=False)

    
    def is_valid_correct_option(self):
        """Validate if the correct_option is within the range of available options."""
        decoded_options = self.get_options()
        return 1 <= self.correct_option <= len(decoded_options)

   
    def get_options(self):
        """Return options as a list decoded from the JSON string."""
        return json.loads(self.options)

    
    def get_correct_answer(self):
        """Fetch the correct answer text based on the correct_option index."""
        decoded_options = self.get_options()
        if self.is_valid_correct_option():
            return decoded_options[self.correct_option - 1]  # Adjusting for zero-based indexing
        return None


class Score(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    total_score = db.Column(db.Integer, nullable=False)  # Stores final quiz score

class Attempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('attempts', lazy=True))
    quiz = db.relationship('Quiz', backref=db.backref('attempts', lazy=True))


@app.route("/")
def home():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])
        dob = request.form["dob"]
        qualification = request.form["qualification"]

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("Email already registered!", "danger")
            return redirect(url_for("register"))

        user = User(name=name, email=email, password=password, dob=dob, qualification=qualification)
        db.session.add(user)
        db.session.commit()

        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")  
        password = request.form.get("password")
        print(f"Attempting login with email: {email}")  

        user = User.query.filter_by(email=email).first()
        if user:
            print(f"User found: {user.email}")
        else:
            print("User not found!")

        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            session["user_role"] = "admin" if user.email == "admin@gmail.com" else "user"
            print(f"Session created: {session['user_id']} - {session['user_role']}")  
            
            flash("Login successful!", "success")

            # Correctly redirect based on user role
            return redirect(url_for("admin_dashboard") if session["user_role"] == "admin" else url_for("user_dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")

@app.route("/admin_dashboard")
def admin_dashboard():
    if "user_id" not in session or session.get("user_role") != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("login"))

    user = User.query.get(session["user_id"])
    subjects = Subject.query.all()

    return render_template("admin_dashboard.html", user=user, subjects=subjects)

@app.route('/user_dashboard')
def user_dashboard():
    
    if "user_id" not in session:
        flash("Please log in to access the dashboard.", "warning")
        return redirect(url_for("login"))

    
    quizzes = db.session.query(
        Quiz.id,
        Subject.name.label("subject_name"),
        Chapter.name.label("chapter_name"),
        Quiz.date_of_quiz,
        Quiz.time_duration,
        db.func.count(Question.id).label("question_count")  
    ).join(Subject, Quiz.subject_id == Subject.id) \
     .outerjoin(Chapter, Quiz.chapter_id == Chapter.id) \
     .outerjoin(Question, Quiz.id == Question.quiz_id) \
     .group_by(Quiz.id, Subject.name, Chapter.name, Quiz.date_of_quiz, Quiz.time_duration) \
     .all()

    print("Fetched Quizzes:", quizzes)  

    return render_template('user_dashboard.html', quizzes=quizzes)

@app.route("/quiz_management")
def quiz_management():
    if session.get("user_role") != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("login"))

    quizzes = Quiz.query.all()

    
    quizzes_data = []
    for quiz in quizzes:
        quizzes_data.append({
        "id": quiz.id,
        "subject_name": quiz.subject.name if quiz.subject else "Unknown Subject",
        "chapter_name": quiz.chapter.name if quiz.chapter else "Not Assigned",
        "date_of_quiz": quiz.date_of_quiz,
        "time_duration": quiz.time_duration,
        "questions": quiz.questions
    })


    return render_template("quiz_management.html", quizzes=quizzes_data)

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("login"))

@app.route("/add_subject", methods=["GET", "POST"])
def new_subject():
    if "user_role" not in session or session["user_role"] != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        subject_name = request.form.get("name")
        subject_description = request.form.get("description")

        if not subject_name:
            flash("Error: Subject name cannot be empty", "danger")
            return redirect(url_for("new_subject"))

        existing_subject = Subject.query.filter_by(name=subject_name).first()
        if existing_subject:
            flash("Subject already exists!", "warning")
            return redirect(url_for("new_subject"))

        new_subject = Subject(name=subject_name, description=subject_description)
        db.session.add(new_subject)
        db.session.commit()

        flash("Subject added successfully!", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("add_subject.html")

@app.route("/add_chapter", methods=["GET", "POST"])
def add_chapter():
    if session.get("user_role") != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        subject_id = request.form.get("subject_id")
        chapter_name = request.form.get("chapter_name")
        chapter_description = request.form.get("description")

        if not subject_id or not chapter_name:
            flash("Subject and Chapter name are required!", "danger")
            return redirect(url_for("add_chapter"))

        if Chapter.query.filter_by(name=chapter_name, subject_id=subject_id).first():
            flash("Chapter already exists for this subject!", "warning")
            return redirect(url_for("add_chapter"))

        db.session.add(Chapter(subject_id=subject_id, name=chapter_name, description=chapter_description))
        db.session.commit()

        flash("Chapter added successfully!", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("add_chapter.html", subjects=Subject.query.all())

@app.route('/add_quiz', methods=["GET", "POST"])
def add_quiz():
    if request.method == "GET":
        chapters = Chapter.query.all()
        return render_template('add_quiz.html', chapters=chapters)

    elif request.method == "POST":
        chapter_id = request.form.get('chapter_id')
        date_of_quiz_str = request.form.get('date_of_quiz')
        time_duration = request.form.get('time_duration')

        if not chapter_id or not date_of_quiz_str or not time_duration:
            flash("All fields are required", "danger")
            return redirect(url_for("add_quiz"))

        try:
            date_of_quiz = datetime.strptime(date_of_quiz_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid date format. Use YYYY-MM-DD.", "danger")
            return redirect(url_for("add_quiz"))

        chapter = Chapter.query.get(chapter_id)
        if not chapter:
            flash("Invalid chapter selected.", "danger")
            return redirect(url_for("add_quiz"))

        subject_id = chapter.subject_id  # Get subject_id from the Chapter object

        new_quiz = Quiz(
            subject_id=subject_id,
            chapter_id=chapter_id,
            date_of_quiz=date_of_quiz,
            time_duration=int(time_duration)
        )

        db.session.add(new_quiz)
        db.session.commit()

        flash("Quiz added successfully!", "success")
        return redirect(url_for("admin_dashboard"))

@app.route("/add_question/<int:quiz_id>", methods=["GET", "POST"])
def add_question(quiz_id):
    if session.get("user_role") != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("dashboard"))

    quiz = Quiz.query.get_or_404(quiz_id)

    if request.method == "POST":
        question_title = request.form.get("question_title")
        question_statement = request.form.get("question_statement")

        
        options = [
            request.form.get("option_1"),
            request.form.get("option_2"),
            request.form.get("option_3"),
            request.form.get("option_4"),
        ]

        
        correct_option = int(request.form.get("correct_option"))
        if correct_option not in range(1, 5):
            flash("Invalid correct option selected!", "danger")
            return redirect(request.url)

        new_question = Question(
            quiz_id=quiz_id,
            question_title=question_title,
            question_statement=question_statement,
            options=json.dumps(options), 
            correct_option=correct_option
        )

        db.session.add(new_question)
        db.session.commit()

        flash("Question added successfully!", "success")
        return redirect(url_for("quiz_management"))

    return render_template("add_question.html", quiz=quiz)

@app.route("/admin_summary")
def admin_summary():
    if "user_id" not in session:
        flash("Please log in to view the summary.", "danger")
        return redirect(url_for("login"))

    
    attempts = Attempt.query.all()

    
    subject_scores = {}  
    subject_attempts = {}  
    user_attempts = {}  
    user_scores = {}  

    for attempt in attempts:
        
        subject = attempt.quiz.subject.name if attempt.quiz.subject else "Unknown Subject"
        user_id = attempt.user_id
        score = int(attempt.score)

        
        if subject not in subject_scores or score > subject_scores[subject]:
            subject_scores[subject] = score

        
        subject_attempts[subject] = subject_attempts.get(subject, 0) + 1

       
        user_attempts[user_id] = user_attempts.get(user_id, 0) + 1
        user_scores.setdefault(user_id, []).append(score)

   
    user_avg_scores = {
        user_id: round(sum(scores) / len(scores), 2)
        for user_id, scores in user_scores.items()
    }

   
    total_attempts = len(attempts)
    best_score = max((int(a.score) for a in attempts), default=0)
    avg_score = round(sum(int(a.score) for a in attempts) / total_attempts, 2) if total_attempts > 0 else 0

    
    return render_template(
        "admin_summary.html",
        subject_scores=json.dumps(subject_scores),
        subject_attempts=json.dumps(subject_attempts),
        user_attempts=json.dumps(user_attempts),
        user_avg_scores=user_avg_scores,  
        total_attempts=total_attempts,
        best_score=best_score,
        avg_score=avg_score
    )


@app.route('/summary', methods=['GET'])
def summary_page():
    
    user_id = session.get('user_id')
    if not user_id:
        flash("Please log in to view your summary.", "danger")
        return redirect(url_for("login"))

    current_user = User.query.get(user_id)

    
    subjects = Subject.query.all()
    subject_stats = []

    for subject in subjects:
        quizzes = Quiz.query.filter_by(subject_id=subject.id).all()
        total_quizzes = len(quizzes)

        total_scores = 0
        total_attempts = 0

        for quiz in quizzes:
            scores = Score.query.filter_by(quiz_id=quiz.id, user_id=user_id).all()  
            total_scores += sum(score.total_score for score in scores)
            total_attempts += len(scores)

        subject_stats.append({
            'name': subject.name,
            'total_quizzes': total_quizzes,
            'total_scores': total_scores,
            'total_attempts': total_attempts,
        })

   
    user_scores = Score.query.filter_by(user_id=user_id).all()
    user_total_attempts = len(user_scores)
    user_total_scores = sum(score.total_score for score in user_scores)

    user_stats = {
        'user_name': current_user.name,
        'total_scores': user_total_scores,
        'total_attempts': user_total_attempts,
    }

    return render_template('summary.html', subject_stats=subject_stats, user_stats=[user_stats])

@app.route("/subject/<int:subject_id>")
def view_subject(subject_id):
    subject = Subject.query.get_or_404(subject_id)
    chapters = Chapter.query.filter_by(subject_id=subject_id).all()
    return render_template("subject_detail.html", subject=subject, chapters=chapters)

@app.route('/start_quiz/<int:quiz_id>', methods=['GET', 'POST'])
def start_quiz(quiz_id):
   
    if 'user_id' in session:
        user_id = session['user_id']
    else:
        flash("Please log in to start the quiz.", "danger")
        return redirect(url_for("login"))

    
    completed_quiz = Score.query.filter_by(user_id=user_id, quiz_id=quiz_id).first()
    if completed_quiz:
        flash("You have already completed this quiz. Redirecting to results.", "info")
        return redirect(url_for('quiz_results', quiz_id=quiz_id))

    
    quiz = Quiz.query.get(quiz_id)
    if not quiz:
        return "Quiz not found", 404

    
    questions = Question.query.filter_by(quiz_id=quiz_id).all()
    if not questions:
        return "No questions available for this quiz.", 400

    
    session.setdefault('current_question', 0)
    session.setdefault('answers', {})
    session.setdefault('start_time', int(time.time()))
    session['duration'] = quiz.time_duration * 60  

   
    elapsed_time = int(time.time()) - session['start_time']
    remaining_time = max(session['duration'] - elapsed_time, 0)
    if remaining_time <= 0:
        return redirect(url_for('quiz_results', quiz_id=quiz_id))

   
    current_index = session['current_question']
    if current_index >= len(questions):
        return redirect(url_for('quiz_results', quiz_id=quiz_id))

    question = questions[current_index]

   
    if request.method == 'POST':
        selected_option = request.form.get('selected_option')
        if selected_option and selected_option.isdigit():
            session['answers'][str(question.id)] = int(selected_option)

            if request.form.get('action') == 'save_and_next':
                session['current_question'] += 1
                return redirect(url_for('start_quiz', quiz_id=quiz_id))
            elif request.form.get('action') == 'submit_quiz':
                return redirect(url_for('quiz_results', quiz_id=quiz_id))

    
    is_last_question = current_index == len(questions) - 1

    
    question_options = {str(idx + 1): option for idx, option in enumerate(json.loads(question.options))}

  
    return render_template(
        'start_quiz.html',
        question=question,
        question_options=question_options,
        current_question=current_index + 1,
        total_questions=len(questions),
        duration=remaining_time,
        quiz_id=quiz_id,
        is_last_question=is_last_question
    )

@app.route("/quiz_results/<int:quiz_id>")
def quiz_results(quiz_id):
  
    user_id = session.get('user_id')
    if not user_id:
        flash("Please log in to view quiz results.", "danger")
        return redirect(url_for("login"))

    
    answers = session.get('answers', {})
    questions = Question.query.filter_by(quiz_id=quiz_id).all()
    total_questions = len(questions)

    if total_questions == 0:
        flash("No questions available for this quiz.", "warning")
        return redirect(url_for("start_quiz", quiz_id=quiz_id))

   
    correct_count = sum(1 for q in questions if answers.get(str(q.id)) == q.correct_option)

   
    existing_score = Score.query.filter_by(quiz_id=quiz_id, user_id=user_id).first()
    if existing_score:
        existing_score.total_score = correct_count
        existing_score.timestamp = datetime.utcnow()
    else:
        score = Score(quiz_id=quiz_id, user_id=user_id, total_score=correct_count, timestamp=datetime.utcnow())
        db.session.add(score)

    
    new_attempt = Attempt(user_id=user_id, quiz_id=quiz_id, score=correct_count, timestamp=datetime.utcnow())
    db.session.add(new_attempt)

    
    db.session.commit()

    return render_template(
        'quiz_results.html',
        total_score=correct_count,
        total_questions=total_questions,
        quiz_id=quiz_id
    )

@app.route("/quiz/<int:quiz_id>")
def view_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    questions = Question.query.filter_by(quiz_id=quiz.id).all()
    
   
    for question in questions:
        question.options = json.loads(question.options)

    return render_template("quiz.html", quiz=quiz, questions=questions)



if __name__ == "__main__":
    with app.app_context():
        db.create_all()

        # Ensure the admin user exists
        if not User.query.filter_by(email="admin@gmail.com").first():
            admin = User(
                name="Admin",
                email="admin@gmail.com",
                password=generate_password_hash("admin@123"),
                dob="2000-01-01",
                qualification="Admin"
            )
            db.session.add(admin)
            db.session.commit()

    app.run(debug=True)
