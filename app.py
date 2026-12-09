from flask import Flask, render_template, request, redirect, url_for, session, Response, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, csv, io
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = 'kunci_rahsia_bikestore_pro'
DB_NAME = 'inventori_kedai_baru.db'

def get_db():
    return sqlite3.connect(DB_NAME)

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'Staf')''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS inventori (id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT NOT NULL, kategori TEXT NOT NULL, kuantiti INTEGER NOT NULL, kos REAL NOT NULL, harga REAL NOT NULL, pembekal TEXT DEFAULT '-')''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS jualan (id INTEGER PRIMARY KEY AUTOINCREMENT, no_resit TEXT NOT NULL, nama_barang TEXT NOT NULL, kuantiti_jual INTEGER NOT NULL, harga_seunit REAL NOT NULL, jumlah_harga REAL NOT NULL, untung REAL NOT NULL, tarikh TEXT NOT NULL)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS pembekal (id INTEGER PRIMARY KEY AUTOINCREMENT, nama_syarikat TEXT NOT NULL, telefon TEXT NOT NULL, bekalan TEXT NOT NULL)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS servis (id INTEGER PRIMARY KEY AUTOINCREMENT, pelanggan TEXT NOT NULL, telefon TEXT NOT NULL, model_basikal TEXT NOT NULL, masalah TEXT NOT NULL, caj REAL NOT NULL, status TEXT NOT NULL DEFAULT 'Sedang Dibaiki', tarikh TEXT NOT NULL)''')
    conn.commit()
    conn.close()

init_db()

def sahkan_kata_laluan(stored_pw, input_pw):
    if not stored_pw:
        return False
    if stored_pw.startswith(('scrypt:', 'pbkdf2:')):
        return check_password_hash(stored_pw, input_pw)
    return stored_pw == input_pw

@app.route('/login', methods=['GET', 'POST'])
def login():
    ralat = None
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, password, role FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        if user and sahkan_kata_laluan(user[2], password):
            if not user[2].startswith(('scrypt:', 'pbkdf2:')):
                cursor.execute("UPDATE users SET password = ? WHERE id = ?", (generate_password_hash(password), user[0]))
                conn.commit()
            session['user'] = user[1]
            session['role'] = user[3]
            conn.close()
            flash(f"Selamat datang kembali, {user[1]}!", "success")
            return redirect(url_for('index'))
        conn.close()
        ralat = "Kata laluan salah atau nama pengguna tidak ditemui."
    return render_template('login.html', ralat=ralat)

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    ralat = None
    jaya = None
    if request.method == 'POST':
        username = request.form['username'].strip()
        password_baru = request.form['password_baru']
        sahkan_password = request.form['sahkan_password']
        if len(password_baru) < 4:
            ralat = "Kata laluan baharu sekurang-kurangnya 4 aksara."
        elif password_baru != sahkan_password:
            ralat = "Pengesahan kata laluan baharu tidak sepadan."
        else:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
            user = cursor.fetchone()
            if not user:
                ralat = "Nama pengguna tidak wujud dalam sistem BikeStore."
            else:
                cursor.execute("UPDATE users SET password = ? WHERE id = ?", (generate_password_hash(password_baru), user[0]))
                conn.commit()
                jaya = "Kata laluan berjaya dikemas kini. Sila log masuk guna kata laluan baharu."
            conn.close()
    return render_template('forgot_password.html', ralat=ralat, jaya=jaya)

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    ralat = None
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM users")
        count = cursor.fetchone()[0]
        role = 'Admin' if count == 0 else 'Staf'
        hashed_pw = generate_password_hash(password)
        try:
            cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", (username, hashed_pw, role))
            conn.commit()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            ralat = "Nama pengguna sudah wujud! Sila guna nama lain."
        finally:
            conn.close()
    return render_template('signup.html', ralat=ralat)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/tukar_peranan/<int:user_id>', methods=['POST'])
def tukar_peranan(user_id):
    if 'user' not in session or session.get('role') != 'Admin':
        return redirect(url_for('index'))
    peranan_baru = request.form.get('role', 'Staf')
    if peranan_baru not in ('Admin', 'Staf'):
        peranan_baru = 'Staf'
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT username FROM users WHERE id = ?", (user_id,))
    sasaran = cursor.fetchone()
    if sasaran:
        cursor.execute("UPDATE users SET role = ? WHERE id = ?", (peranan_baru, user_id))
        conn.commit()
        if session.get('user') == sasaran[0]:
            session['role'] = peranan_baru
        flash(f"Peranan '{sasaran[0]}' ditukar kepada {peranan_baru}.", "success")
    conn.close()
    return redirect(url_for('index'))

@app.route('/', methods=['GET', 'POST'])
def index():
    if 'user' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    if request.method == 'POST':
        nama = request.form['nama'].strip()
        kategori = request.form['kategori']
        kuantiti = int(request.form['kuantiti'])
        kos = float(request.form['kos'])
        harga = float(request.form['harga'])
        pembekal = request.form.get('pembekal', '-')
        cursor.execute("INSERT INTO inventori (nama, kategori, kuantiti, kos, harga, pembekal) VALUES (?, ?, ?, ?, ?, ?)", (nama, kategori, kuantiti, kos, harga, pembekal))
        conn.commit()
        conn.close()
        flash(f"Stok '{nama}' berjaya ditambah.", "success")
        return redirect(url_for('index'))

    carian = request.args.get('carian', '').strip()
    tapis_kategori = request.args.get('kategori', '').strip()
    query = "SELECT id, nama, kategori, kuantiti, kos, harga, pembekal FROM inventori WHERE 1=1"
    params = []
    if carian:
        id_calon = None
        if carian.isdigit():
            id_calon = int(carian)
        elif '-' in carian:
            bahagian = carian.split('-')
            if len(bahagian) >= 2 and bahagian[1].isdigit():
                id_calon = int(bahagian[1])
        if id_calon is not None:
            query += " AND (nama LIKE ? OR id = ?)"
            params.extend([f"%{carian}%", id_calon])
        else:
            query += " AND nama LIKE ?"
            params.append(f"%{carian}%")
    if tapis_kategori:
        query += " AND kategori = ?"
        params.append(tapis_kategori)
    cursor.execute(query, params)
    items = cursor.fetchall()

    cursor.execute("SELECT COUNT(*), SUM(kuantiti * harga) FROM inventori")
    summary = cursor.fetchone()
    total_jenis = summary[0] if summary[0] else 0
    total_nilai = summary[1] if summary[1] else 0.0

    cursor.execute("SELECT COUNT(*) FROM inventori WHERE kuantiti <= 3")
    stok_rendah_count = cursor.fetchone()[0]

    cursor.execute("SELECT SUM(jumlah_harga), SUM(untung) FROM jualan")
    jual_summary = cursor.fetchone()
    total_jualan = jual_summary[0] if jual_summary[0] else 0.0
    total_untung = jual_summary[1] if jual_summary[1] else 0.0

    cursor.execute("SELECT kategori, SUM(kuantiti) FROM inventori GROUP BY kategori")
    carta_data = cursor.fetchall()
    carta_labels = [row[0] for row in carta_data]
    carta_values = [row[1] for row in carta_data]

    cursor.execute("SELECT no_resit, nama_barang, kuantiti_jual, harga_seunit, jumlah_harga, untung, tarikh FROM jualan ORDER BY id DESC LIMIT 10")
    rekod_jualan = cursor.fetchall()

    cursor.execute("SELECT id, nama_syarikat, telefon, bekalan FROM pembekal ORDER BY id DESC")
    senarai_pembekal = cursor.fetchall()

    cursor.execute("SELECT id, pelanggan, telefon, model_basikal, masalah, caj, status, tarikh FROM servis ORDER BY id DESC")
    senarai_servis = cursor.fetchall()

    senarai_pengguna = []
    if session.get('role') == 'Admin':
        cursor.execute("SELECT id, username, role FROM users ORDER BY id ASC")
        senarai_pengguna = cursor.fetchall()

    conn.close()
    return render_template('index.html', items=items, total_jenis=total_jenis, total_nilai=total_nilai, stok_rendah_count=stok_rendah_count, total_jualan=total_jualan, total_untung=total_untung, carta_labels=carta_labels, carta_values=carta_values, carian=carian, tapis_kategori=tapis_kategori, rekod_jualan=rekod_jualan, senarai_pembekal=senarai_pembekal, senarai_servis=senarai_servis, senarai_pengguna=senarai_pengguna)

@app.route('/edit/<int:id>', methods=['POST'])
def edit_item(id):
    if 'user' not in session:
        return redirect(url_for('login'))
    nama = request.form['nama'].strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE inventori SET nama=?, kategori=?, kuantiti=?, kos=?, harga=?, pembekal=? WHERE id=?", (nama, request.form['kategori'], int(request.form['kuantiti']), float(request.form['kos']), float(request.form['harga']), request.form.get('pembekal', '-'), id))
    conn.commit()
    conn.close()
    flash(f"Maklumat stok '{nama}' dikemas kini.", "success")
    return redirect(url_for('index'))

@app.route('/padam/<int:id>')
def padam_item(id):
    if 'user' not in session or session.get('role') != 'Admin':
        return redirect(url_for('index'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM inventori WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Item stok telah dipadam.", "warning")
    return redirect(url_for('index'))

@app.route('/jual/<int:id>', methods=['POST'])
def jual_item(id):
    if 'user' not in session:
        return redirect(url_for('login'))
    kuantiti_jual = int(request.form['kuantiti_jual'])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT nama, kuantiti, kos, harga FROM inventori WHERE id = ?", (id,))
    barang = cursor.fetchone()
    if barang and barang[1] >= kuantiti_jual and kuantiti_jual > 0:
        nama_barang, stok_semasa, kos_seunit, harga_seunit = barang
        baki_stok = stok_semasa - kuantiti_jual
        jumlah_harga = kuantiti_jual * harga_seunit
        untung = (harga_seunit - kos_seunit) * kuantiti_jual
        no_resit = "INV-" + datetime.now().strftime("%Y%m%d%H%M%S")
        tarikh = datetime.now().strftime("%d/%m/%Y %I:%M %p")
        cursor.execute("UPDATE inventori SET kuantiti = ? WHERE id = ?", (baki_stok, id))
        cursor.execute("INSERT INTO jualan (no_resit, nama_barang, kuantiti_jual, harga_seunit, jumlah_harga, untung, tarikh) VALUES (?, ?, ?, ?, ?, ?, ?)", (no_resit, nama_barang, kuantiti_jual, harga_seunit, jumlah_harga, untung, tarikh))
        conn.commit()
        conn.close()
        return redirect(url_for('resit', no_resit=no_resit))
    conn.close()
    flash("Kuantiti jualan tidak sah atau stok tidak mencukupi.", "danger")
    return redirect(url_for('index'))

@app.route('/resit/<no_resit>')
def resit(no_resit):
    if 'user' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT no_resit, nama_barang, kuantiti_jual, harga_seunit, jumlah_harga, tarikh FROM jualan WHERE no_resit = ?", (no_resit,))
    data_resit = cursor.fetchone()
    conn.close()
    return render_template('resit.html', resit=data_resit) if data_resit else redirect(url_for('index'))

@app.route('/tambah_pembekal', methods=['POST'])
def tambah_pembekal():
    if 'user' not in session:
        return redirect(url_for('login'))
    syarikat = request.form['nama_syarikat'].strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO pembekal (nama_syarikat, telefon, bekalan) VALUES (?, ?, ?)", (syarikat, request.form['telefon'].strip(), request.form['bekalan'].strip()))
    conn.commit()
    conn.close()
    flash(f"Pembekal '{syarikat}' berjaya ditambah.", "success")
    return redirect(url_for('index'))

@app.route('/edit_pembekal/<int:id>', methods=['POST'])
def edit_pembekal(id):
    if 'user' not in session or session.get('role') != 'Admin':
        return redirect(url_for('index'))
    syarikat = request.form['nama_syarikat'].strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE pembekal SET nama_syarikat=?, telefon=?, bekalan=? WHERE id=?", (syarikat, request.form['telefon'].strip(), request.form['bekalan'].strip(), id))
    conn.commit()
    conn.close()
    flash(f"Maklumat pembekal '{syarikat}' dikemas kini.", "success")
    return redirect(url_for('index'))

@app.route('/padam_pembekal/<int:id>')
def padam_pembekal(id):
    if 'user' not in session or session.get('role') != 'Admin':
        return redirect(url_for('index'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM pembekal WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Rekod pembekal telah dipadam.", "warning")
    return redirect(url_for('index'))

@app.route('/tambah_servis', methods=['POST'])
def tambah_servis():
    if 'user' not in session:
        return redirect(url_for('login'))
    tarikh = datetime.now().strftime("%d/%m/%Y")
    pelanggan = request.form['pelanggan'].strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO servis (pelanggan, telefon, model_basikal, masalah, caj, status, tarikh) VALUES (?, ?, ?, ?, ?, 'Sedang Dibaiki', ?)", (pelanggan, request.form['telefon'].strip(), request.form['model_basikal'].strip(), request.form['masalah'].strip(), float(request.form['caj']), tarikh))
    conn.commit()
    conn.close()
    flash(f"Rekod servis untuk '{pelanggan}' berjaya didaftarkan.", "success")
    return redirect(url_for('index'))

@app.route('/edit_servis/<int:id>', methods=['POST'])
def edit_servis(id):
    if 'user' not in session:
        return redirect(url_for('login'))
    status = request.form.get('status', 'Sedang Dibaiki')
    if status not in ('Sedang Dibaiki', 'Siap'):
        status = 'Sedang Dibaiki'
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE servis SET pelanggan=?, telefon=?, model_basikal=?, masalah=?, caj=?, status=? WHERE id=?", (request.form['pelanggan'].strip(), request.form['telefon'].strip(), request.form['model_basikal'].strip(), request.form['masalah'].strip(), float(request.form['caj']), status, id))
    conn.commit()
    conn.close()
    flash(f"Rekod servis #{id} dikemas kini.", "success")
    return redirect(url_for('index'))

@app.route('/status_servis/<int:id>/<status>')
def status_servis(id, status):
    if 'user' not in session:
        return redirect(url_for('login'))
    if status not in ('Sedang Dibaiki', 'Siap'):
        return redirect(url_for('index'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE servis SET status = ? WHERE id = ?", (status, id))
    conn.commit()
    conn.close()
    flash(f"Status servis #{id} ditukar kepada '{status}'.", "info")
    return redirect(url_for('index'))

@app.route('/padam_servis/<int:id>')
def padam_servis(id):
    if 'user' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM servis WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash(f"Rekod servis #{id} telah dipadam.", "warning")
    return redirect(url_for('index'))

def buat_csv(headers, rows, filename):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    output.seek(0)
    return Response(output, mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"})

@app.route('/eksport')
def eksport():
    if 'user' not in session or session.get('role') != 'Admin':
        return redirect(url_for('index'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, nama, kategori, kuantiti, kos, harga, pembekal FROM inventori")
    rows = cursor.fetchall()
    conn.close()
    return buat_csv(['ID', 'Nama Barang', 'Kategori', 'Kuantiti', 'Harga Kos (RM)', 'Harga Jual (RM)', 'Pembekal'], rows, 'bikestore_inventori.csv')

@app.route('/eksport/jualan')
def eksport_jualan():
    if 'user' not in session or session.get('role') != 'Admin':
        return redirect(url_for('index'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, no_resit, nama_barang, kuantiti_jual, harga_seunit, jumlah_harga, untung, tarikh FROM jualan ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return buat_csv(['ID', 'No Resit', 'Nama Barang', 'Kuantiti Jual', 'Harga Seunit (RM)', 'Jumlah Harga (RM)', 'Untung (RM)', 'Tarikh'], rows, 'bikestore_jualan.csv')

@app.route('/eksport/servis')
def eksport_servis():
    if 'user' not in session or session.get('role') != 'Admin':
        return redirect(url_for('index'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, pelanggan, telefon, model_basikal, masalah, caj, status, tarikh FROM servis ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return buat_csv(['ID', 'Pelanggan', 'Telefon', 'Model Basikal', 'Masalah', 'Caj (RM)', 'Status', 'Tarikh'], rows, 'bikestore_servis.csv')

@app.route('/api/reset-data', methods=['POST'])
def api_reset_data():
    if 'user' not in session or session.get('role') != 'Admin':
        return jsonify({'error': 'Admin sahaja'}), 403
    data = request.get_json(silent=True) or {}
    reset_stok = bool(data.get('reset_stok', False))
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM jualan")
    if reset_stok:
        cur.execute("DELETE FROM inventori")
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)