from db_config import get_db_connection

def crear_tablas():
    conn = get_db_connection()
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        correo TEXT NOT NULL UNIQUE,
        role TEXT NOT NULL DEFAULT 'user'   -- 👈 AÑADIDO
    );

    CREATE TABLE IF NOT EXISTS partidas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER,
        tiempo INTEGER,
        movimientos INTEGER,
        fecha TEXT,
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
    );
    ''')
    conn.commit()
    conn.close()

def agregar_usuario(nombre, correo, role='user'):
    conn = get_db_connection()
    conn.execute('INSERT INTO usuarios (nombre, correo, role) VALUES (?, ?, ?)',
                 (nombre, correo, role))  # 👈 ahora se guarda rol
    conn.commit()
    conn.close()

def obtener_usuarios():
    conn = get_db_connection()
    usuarios = conn.execute('SELECT id, nombre, correo, role FROM usuarios').fetchall()
    conn.close()
    return usuarios

def guardar_partida(usuario_id, tiempo, movimientos, fecha):
    conn = get_db_connection()
    conn.execute('INSERT INTO partidas (usuario_id, tiempo, movimientos, fecha) VALUES (?, ?, ?, ?)',
                 (usuario_id, tiempo, movimientos, fecha))
    conn.commit()
    conn.close()

def eliminar_usuario(usuario_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))
    conn.execute("DELETE FROM partidas WHERE usuario_id = ?", (usuario_id,))
    conn.commit()
    conn.close()
