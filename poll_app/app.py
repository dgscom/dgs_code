from flask import Flask, render_template, request, redirect, url_for, jsonify
import sqlite3
import os

app = Flask(__name__)
DATABASE = 'polls.db'

def get_db():
    """Получение соединения с базой данных"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Инициализация базы данных"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Таблица опросов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS polls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Таблица вариантов ответов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS options (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            poll_id INTEGER NOT NULL,
            option_text TEXT NOT NULL,
            votes INTEGER DEFAULT 0,
            FOREIGN KEY (poll_id) REFERENCES polls (id) ON DELETE CASCADE
        )
    ''')
    
    conn.commit()
    conn.close()

@app.route('/')
def index():
    """Главная страница - список всех опросов"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM polls ORDER BY created_at DESC')
    polls = cursor.fetchall()
    conn.close()
    return render_template('index.html', polls=polls)

@app.route('/create', methods=['GET', 'POST'])
def create_poll():
    """Создание нового опроса"""
    if request.method == 'POST':
        question = request.form.get('question')
        options = request.form.getlist('options[]')
        
        if question and len(options) >= 2:
            conn = get_db()
            cursor = conn.cursor()
            
            # Создаем опрос
            cursor.execute('INSERT INTO polls (question) VALUES (?)', (question,))
            poll_id = cursor.lastrowid
            
            # Добавляем варианты ответов
            for option in options:
                if option.strip():
                    cursor.execute(
                        'INSERT INTO options (poll_id, option_text) VALUES (?, ?)',
                        (poll_id, option.strip())
                    )
            
            conn.commit()
            conn.close()
            
            return redirect(url_for('view_poll', poll_id=poll_id))
    
    return render_template('create.html')

@app.route('/poll/<int:poll_id>')
def view_poll(poll_id):
    """Просмотр опроса и голосование"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Получаем опрос
    cursor.execute('SELECT * FROM polls WHERE id = ?', (poll_id,))
    poll = cursor.fetchone()
    
    if not poll:
        conn.close()
        return "Опрос не найден", 404
    
    # Получаем варианты ответов
    cursor.execute('SELECT * FROM options WHERE poll_id = ?', (poll_id,))
    options = cursor.fetchall()
    
    # Подсчитываем общее количество голосов
    total_votes = sum(option['votes'] for option in options)
    
    conn.close()
    return render_template('poll.html', poll=poll, options=options, total_votes=total_votes)

@app.route('/vote/<int:poll_id>', methods=['POST'])
def vote(poll_id):
    """Голосование в опросе"""
    option_id = request.form.get('option_id')
    
    if option_id:
        conn = get_db()
        cursor = conn.cursor()
        
        # Проверяем, что вариант ответа принадлежит этому опросу
        cursor.execute(
            'SELECT * FROM options WHERE id = ? AND poll_id = ?',
            (option_id, poll_id)
        )
        option = cursor.fetchone()
        
        if option:
            cursor.execute(
                'UPDATE options SET votes = votes + 1 WHERE id = ?',
                (option_id,)
            )
            conn.commit()
        
        conn.close()
    
    return redirect(url_for('view_poll', poll_id=poll_id))

@app.route('/poll/<int:poll_id>/results')
def results(poll_id):
    """Результаты опроса в формате JSON"""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM polls WHERE id = ?', (poll_id,))
    poll = cursor.fetchone()
    
    if not poll:
        conn.close()
        return jsonify({'error': 'Опрос не найден'}), 404
    
    cursor.execute('SELECT * FROM options WHERE poll_id = ?', (poll_id,))
    options = cursor.fetchall()
    
    total_votes = sum(option['votes'] for option in options)
    
    results = []
    for option in options:
        percentage = 0
        if total_votes > 0:
            percentage = round((option['votes'] / total_votes) * 100, 2)
        
        results.append({
            'id': option['id'],
            'text': option['option_text'],
            'votes': option['votes'],
            'percentage': percentage
        })
    
    conn.close()
    
    return jsonify({
        'poll_id': poll_id,
        'question': poll['question'],
        'total_votes': total_votes,
        'options': results
    })

@app.route('/poll/<int:poll_id>/delete', methods=['POST'])
def delete_poll(poll_id):
    """Удаление опроса"""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('DELETE FROM options WHERE poll_id = ?', (poll_id,))
    cursor.execute('DELETE FROM polls WHERE id = ?', (poll_id,))
    
    conn.commit()
    conn.close()
    
    return redirect(url_for('index'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
