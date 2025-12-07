from flask import Flask, render_template, request, redirect, url_for, jsonify, session
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "clave_secreta_segura"
DB_PATH = "users.db"

# -------------------- CONEXIÓN BD --------------------
def get_conn():
    return sqlite3.connect(DB_PATH)


# -------------------- INICIALIZACIÓN BD --------------------
def init_db():
    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre_completo TEXT NOT NULL,
        correo TEXT UNIQUE,
        password TEXT,
        rol TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS resultados (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER NOT NULL,
        puntaje INTEGER,
        tiempo INTEGER,
        movimientos INTEGER,
        nivel TEXT DEFAULT 'facil',
        fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(usuario_id) REFERENCES users(id)
    )
    """)

    conn.commit()
    conn.close()


# -------------------- DECORADOR SOLO ADMIN --------------------
def solo_admin(f):
    def wrapper(*args, **kwargs):
        if 'usuario' not in session or session['usuario']['rol'] != 'admin':
            return redirect(url_for('login_admin'))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper


# -------------------- INDEX --------------------
@app.route('/')
def index():
    nivel = session.get('ultimo_nivel', 'facil')
    top_jugadores = obtener_top3(nivel)
    return render_template('index.html', top_jugadores=top_jugadores, nivel=nivel)


# -------------------- REGISTRO JUGADOR --------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nombre = request.form.get('nombre_completo', '').strip()

        if not nombre:
            return render_template('register.html', error="El nombre es obligatorio")

        conn = get_conn()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (nombre_completo, rol) VALUES (?, ?)", (nombre, "jugador"))
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()

        session['usuario'] = {
            'id': user_id,
            'nombre_completo': nombre,
            'rol': 'jugador'
        }
        session['ultimo_nivel'] = 'facil'

        return redirect(url_for('juego'))

    return render_template('register.html')


# -------------------- CREAR ADMIN --------------------
@app.route('/create_admin', methods=['GET', 'POST'])
def create_admin():
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users WHERE rol='admin'")
    existe_admin = cursor.fetchone()[0]
    conn.close()

    if existe_admin > 0:
        return redirect(url_for('login_admin'))

    if request.method == 'POST':
        nombre = request.form.get('nombre_completo', '').strip()
        correo = request.form.get('correo', '').strip()
        password = request.form.get('password', '').strip()

        if not nombre or not correo or not password:
            return render_template('create_admin.html', error="Todos los campos son obligatorios")

        hashed_pass = generate_password_hash(password)

        conn = get_conn()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO users (nombre_completo, correo, password, rol)
            VALUES (?, ?, ?, 'admin')
        """, (nombre, correo, hashed_pass))
        conn.commit()
        conn.close()

        return redirect(url_for('login_admin'))

    return render_template('create_admin.html')


# -------------------- LOGIN ADMIN --------------------
@app.route('/login_admin', methods=['GET', 'POST'])
def login_admin():
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users WHERE rol='admin'")
    existe_admin = cursor.fetchone()[0]

    if existe_admin == 0:
        return redirect(url_for('create_admin'))

    if request.method == 'POST':
        correo = request.form.get('correo', '').strip()
        password = request.form.get('password', '').strip()

        cursor.execute("SELECT id, nombre_completo, correo, password FROM users WHERE correo=? AND rol='admin'", (correo,))
        admin = cursor.fetchone()
        conn.close()

        if admin and check_password_hash(admin[3], password):
            session['usuario'] = {
                "id": admin[0],
                "nombre_completo": admin[1],
                "correo": admin[2],
                "rol": "admin"
            }
            return redirect(url_for('users'))

        return render_template('login_admin.html', error="Datos inválidos")

    return render_template('login_admin.html')


# -------------------- LOGOUT --------------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


# -------------------- JUEGO --------------------
@app.route('/juego')
def juego():
    if 'usuario' not in session:
        return redirect(url_for('register'))
    return render_template('juego.html', usuario=session['usuario'])


# -------------------- GUARDAR RESULTADO --------------------
@app.route('/guardar_resultado', methods=['POST'])
def guardar_resultado():
    if 'usuario' not in session:
        return jsonify({"error": "No autenticado"}), 401

    data = request.get_json()
    tiempo = int(data.get('tiempo', 0))
    movimientos = int(data.get('movimientos', 0))
    nivel = data.get('nivel', 'facil')
    puntaje = max(0, 1000 - (tiempo * 5 + movimientos * 2))

    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO resultados (usuario_id, puntaje, tiempo, movimientos, nivel)
        VALUES (?, ?, ?, ?, ?)
    """, (session['usuario']['id'], puntaje, tiempo, movimientos, nivel))
    conn.commit()
    conn.close()

    session['ultimo_nivel'] = nivel

    return jsonify({"mensaje": "ok"})


# -------------------- RANKING --------------------
@app.route('/resultado/<nivel>')
def resultado_por_nivel(nivel):
    session['ultimo_nivel'] = nivel
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT u.nombre_completo, r.puntaje, r.tiempo, r.movimientos
        FROM resultados r
        JOIN users u ON r.usuario_id = u.id
        WHERE r.nivel = ?
        ORDER BY r.puntaje DESC
        LIMIT 50
    """, (nivel,))
    resultados = cursor.fetchall()
    conn.close()
    return render_template('resultado.html', usuarios=resultados, nivel=nivel)


# -------------------- ADMIN: LISTAR USUARIOS --------------------
@app.route('/users')
@solo_admin
def users():
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT id, nombre_completo, correo, rol FROM users")
    usuarios = cursor.fetchall()
    conn.close()
    return render_template('users.html', usuarios=usuarios)


# -------------------- ADMIN: ELIMINAR USUARIO --------------------
@app.route('/eliminar_usuario/<int:id>', methods=['POST'])
@solo_admin
def eliminar_usuario(id):
    if session['usuario']['id'] == id:
        return redirect(url_for('users'))

    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('users'))


# -------------------- OBTENER TOP 3 POR NIVEL --------------------
def obtener_top3(nivel):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT u.nombre_completo, r.puntaje, r.tiempo, r.movimientos
        FROM resultados r
        JOIN users u ON r.usuario_id = u.id
        WHERE r.nivel = ?
        ORDER BY r.tiempo ASC, r.movimientos ASC, r.puntaje DESC
        LIMIT 3
    """, (nivel,))
    data = cursor.fetchall()
    conn.close()
    return data


# -------------------- INJECT PARA BASE.HTML --------------------
@app.context_processor
def inject_ranking():
    nivel = session.get('ultimo_nivel', 'facil')
    top3 = obtener_top3(nivel)
    return dict(top3=top3, nivel_ranking=nivel)

# -------------------- RANKING GENERAL POR NIVELES --------------------
@app.route('/ranking_general', defaults={'nivel': 'facil'})
@app.route('/ranking_general/<nivel>')
def ranking_general(nivel):
    niveles_validos = ['facil', 'medio', 'dificil']
    if nivel not in niveles_validos:
        nivel = 'facil'

    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT u.nombre_completo, r.puntaje, r.tiempo, r.movimientos
        FROM resultados r
        JOIN users u ON r.usuario_id = u.id
        WHERE r.nivel = ?
        ORDER BY r.puntaje DESC, r.tiempo ASC, r.movimientos ASC
        LIMIT 50
    """, (nivel,))
    resultados = cursor.fetchall()
    conn.close()

    return render_template('ranking_general.html', resultados=resultados, nivel=nivel)

@app.route('/privacidad')
def privacidad():
    return render_template('privacidad.html')

# -------------------- EJECUCIÓN --------------------
if __name__ == '__main__':
    init_db()
    app.run(debug=True)
