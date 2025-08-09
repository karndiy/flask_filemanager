from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, session, send_file
from werkzeug.utils import secure_filename
import os
import sqlite3
from datetime import datetime
from functools import wraps
from io import BytesIO
from zipfile import ZipFile
import bcrypt

app = Flask(__name__)
app.secret_key = 'your_secret_key_change_me'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200MB

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

DB_PATH = 'database.db'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if os.path.exists(DB_PATH):
        return
    conn = get_db_connection()
    with open('schema.sql', 'r', encoding='utf-8') as f:
        conn.executescript(f.read())
    # create default admin user
    password = 'admin123'
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    conn.execute('INSERT INTO users (username, password) VALUES (?, ?)', ('admin', hashed))
    conn.commit()
    conn.close()

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('กรุณาเข้าสู่ระบบก่อน', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/', methods=['GET', 'POST'])
@login_required
def index():
    conn = get_db_connection()
    q = request.args.get('q', '').strip()
    if request.method == 'POST':
        remark = request.form.get('remark', '')
        files = request.files.getlist('files')
        for file in files:
            if file and file.filename:
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                stored = f"{timestamp}_{filename}"
                path = os.path.join(app.config['UPLOAD_FOLDER'], stored)
                file.save(path)
                conn.execute('INSERT INTO files (filename, remark, uploaded_at) VALUES (?, ?, ?)',
                             (stored, remark, datetime.now().isoformat()))
        conn.commit()
        flash('อัปโหลดสำเร็จ', 'success')
        return redirect(url_for('index'))
    if q:
        rows = conn.execute("SELECT * FROM files WHERE filename LIKE ? OR remark LIKE ? ORDER BY id DESC",
                            (f"%{q}%", f"%{q}%")).fetchall()
    else:
        rows = conn.execute("SELECT * FROM files ORDER BY id DESC").fetchall()
    conn.close()
    return render_template('index.html', files=rows, query=q)

@app.route('/download/<int:file_id>')
@login_required
def download_file(file_id):
    conn = get_db_connection()
    file = conn.execute('SELECT * FROM files WHERE id = ?', (file_id,)).fetchone()
    conn.close()
    if file:
        return send_from_directory(app.config['UPLOAD_FOLDER'], file['filename'], as_attachment=True)
    flash('ไม่พบไฟล์', 'danger')
    return redirect(url_for('index'))

@app.route('/download_raw/<filename>')
@login_required
def download_raw(filename):
    # download by filename
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

@app.route('/download_all')
@login_required
def download_all():
    mem = BytesIO()
    with ZipFile(mem, 'w') as zipf:
        for root, dirs, files in os.walk(app.config['UPLOAD_FOLDER']):
            for fname in files:
                if fname == 'all_files.zip':
                    continue
                zipf.write(os.path.join(root, fname), arcname=fname)
    mem.seek(0)
    return send_file(mem, mimetype='application/zip', as_attachment=True, download_name='all_files.zip')

@app.route('/delete/<int:file_id>', methods=['POST'])
@login_required
def delete_file(file_id):
    conn = get_db_connection()
    file = conn.execute('SELECT * FROM files WHERE id = ?', (file_id,)).fetchone()
    if file:
        path = os.path.join(app.config['UPLOAD_FOLDER'], file['filename'])
        if os.path.exists(path):
            os.remove(path)
        conn.execute('DELETE FROM files WHERE id = ?', (file_id,))
        conn.commit()
        flash('ลบไฟล์เรียบร้อย', 'success')
    else:
        flash('ไม่พบไฟล์', 'danger')
    conn.close()
    return redirect(url_for('index'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        if user and bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
            session['user_id'] = user['id']
            session['username'] = user['username']
            flash('เข้าสู่ระบบสำเร็จ', 'success')
            return redirect(url_for('index'))
        flash('ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('ออกจากระบบแล้ว', 'info')
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        if not username or not password:
            flash('กรุณากรอกข้อมูลให้ครบ', 'warning')
            return redirect(url_for('register'))
        conn = get_db_connection()
        exists = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        if exists:
            flash('ชื่อผู้ใช้นี้มีแล้ว', 'danger')
            conn.close()
            return redirect(url_for('register'))
        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        conn.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, hashed))
        conn.commit()
        conn.close()
        flash('สมัครเรียบร้อย กรุณาเข้าสู่ระบบ', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        old = request.form.get('old_password','')
        new = request.form.get('new_password','')
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        if user and bcrypt.checkpw(old.encode('utf-8'), user['password'].encode('utf-8')):
            new_h = bcrypt.hashpw(new.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            conn.execute('UPDATE users SET password = ? WHERE id = ?', (new_h, user['id']))
            conn.commit()
            flash('เปลี่ยนรหัสผ่านเรียบร้อย', 'success')
        else:
            flash('รหัสผ่านเดิมไม่ถูกต้อง', 'danger')
        conn.close()
        return redirect(url_for('index'))
    return render_template('change_password.html')

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)