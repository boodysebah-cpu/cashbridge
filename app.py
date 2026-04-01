import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY'] = 'KashBridge_Super_Pro_2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///cashbridge_final.db'
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static/uploads')

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

db = SQLAlchemy(app)

# --- الجداول ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    balance = db.Column(db.Float, default=0.0)
    is_admin = db.Column(db.Boolean, default=False)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    amount = db.Column(db.Float, nullable=False)
    type = db.Column(db.String(20)) 
    screenshot = db.Column(db.String(200))
    sender_number = db.Column(db.String(20)) 
    details = db.Column(db.String(100))
    status = db.Column(db.String(20), default='Pending')
    timestamp = db.Column(db.DateTime, default=datetime.now)

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        db.session.add(User(username='admin', password=generate_password_hash('123'), is_admin=True))
        db.session.commit()

# --- المسارات ---

@app.route('/')
def index():
    if 'user_id' not in session: return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    return render_template('index.html', user=user)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password, request.form['password']):
            session['user_id'] = user.id
            session['is_admin'] = user.is_admin
            return redirect(url_for('index'))
        flash('بيانات الدخول غير صحيحة', 'danger')
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        if User.query.filter_by(username=request.form['username']).first():
            flash('الاسم مأخوذ بالفعل', 'warning')
            return redirect(url_for('signup'))
        user = User(username=request.form['username'], password=generate_password_hash(request.form['password']))
        db.session.add(user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/admin')
def admin():
    if not session.get('is_admin'): return redirect(url_for('login'))
    reqs = db.session.query(Transaction, User).join(User).filter(Transaction.status == 'Pending').all()
    all_users = User.query.filter_by(is_admin=False).all() # جلب جميع العملاء العاديين
    return render_template('admin.html', reqs=reqs, users=all_users)

@app.route('/admin/edit_user', methods=['POST'])
def edit_user():
    if not session.get('is_admin'): return redirect(url_for('login'))
    user_id = request.form.get('user_id')
    new_balance = request.form.get('balance')
    new_password = request.form.get('password')
    
    user = User.query.get(user_id)
    if user:
        if new_balance: user.balance = float(new_balance)
        if new_password: user.password = generate_password_hash(new_password)
        db.session.commit()
        flash(f'تم تحديث بيانات {user.username} بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/deposit', methods=['GET', 'POST'])
def deposit():
    if 'user_id' not in session: return redirect(url_for('login'))
    if request.method == 'POST':
        file = request.files.get('screenshot')
        filename = secure_filename(file.filename) if file else None
        if file: file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        new_tx = Transaction(user_id=session['user_id'], amount=float(request.form['amount']), 
                             sender_number=request.form['sender_number'], screenshot=filename, type='Deposit')
        db.session.add(new_tx)
        db.session.commit()
        flash('طلب الإيداع قيد المراجعة', 'success')
        return redirect(url_for('index'))
    return render_template('deposit.html')

@app.route('/withdraw', methods=['GET', 'POST'])
def withdraw():
    if 'user_id' not in session: return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if request.method == 'POST':
        amount = float(request.form['amount'])
        if user.balance >= amount:
            user.balance -= amount
            new_tx = Transaction(user_id=user.id, amount=amount, type='Withdraw', details=request.form['address'])
            db.session.add(new_tx)
            db.session.commit()
            flash('طلب السحب قيد المراجعة', 'info')
            return redirect(url_for('index'))
        flash('رصيد غير كافٍ', 'danger')
    return render_template('withdraw.html', user=user)

@app.route('/history')
def history():
    if 'user_id' not in session: return redirect(url_for('login'))
    txs = Transaction.query.filter_by(user_id=session['user_id']).order_by(Transaction.timestamp.desc()).all()
    return render_template('history.html', txs=txs)

@app.route('/view_image/<filename>')
def view_image(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/approve/<int:id>')
def approve(id):
    if not session.get('is_admin'): return redirect(url_for('login'))
    tx = Transaction.query.get(id)
    if tx.type == 'Deposit':
        user = User.query.get(tx.user_id)
        user.balance += tx.amount
    tx.status = 'Approved'
    db.session.commit()
    return redirect(url_for('admin'))

@app.route('/reject/<int:id>')
def reject(id):
    if not session.get('is_admin'): return redirect(url_for('login'))
    tx = Transaction.query.get(id)
    if tx.type == 'Withdraw':
        user = User.query.get(tx.user_id)
        user.balance += tx.amount
    tx.status = 'Rejected'
    db.session.commit()
    return redirect(url_for('admin'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)