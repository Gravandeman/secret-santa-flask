from flask import Flask, render_template, redirect, url_for, request, flash, jsonify  # Добавьте jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import random
from datetime import datetime
import os

app = Flask(__name__)
app.config.from_object('config.Config')

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Модели базы данных
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200))
    wishlist = db.Column(db.Text, default='')
    is_admin = db.Column(db.Boolean, default=False)
    santa_for_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    santa_of_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Связи
    santa_for = db.relationship('User', remote_side=[id], foreign_keys=[santa_for_id])
    santa_of = db.relationship('User', remote_side=[id], foreign_keys=[santa_of_id])

# Добавьте эту модель после модели User
class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, default=False)
    
    # Связи
    sender = db.relationship('User', foreign_keys=[sender_id], backref='sent_messages')
    recipient = db.relationship('User', foreign_keys=[recipient_id], backref='received_messages')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        
        if User.query.filter_by(username=username).first():
            flash('Имя пользователя уже занято')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            flash('Email уже зарегистрирован')
            return redirect(url_for('register'))
        
        hashed_password = generate_password_hash(password)
        user = User(username=username, email=email, password_hash=hashed_password)
        
        db.session.add(user)
        db.session.commit()
        
        login_user(user)
        flash('Регистрация успешна!')
        return redirect(url_for('dashboard'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Неверное имя пользователя или пароль')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    user_count = User.query.count()
    has_santa = current_user.santa_for is not None
    return render_template('dashboard.html', 
                         user_count=user_count,
                         has_santa=has_santa)

@app.route('/wishlist', methods=['GET', 'POST'])
@login_required
def wishlist():
    if request.method == 'POST':
        current_user.wishlist = request.form['wishlist']
        db.session.commit()
        flash('Список пожеланий обновлен!')
        return redirect(url_for('wishlist'))
    
    return render_template('wishlist.html', wishlist=current_user.wishlist)

@app.route('/wishlist/<int:user_id>')
@login_required
def view_wishlist(user_id):
    user = User.query.get_or_404(user_id)
    
    # Проверяем, является ли текущий пользователь Сантой для этого пользователя
    if current_user.santa_for_id != user_id and not current_user.is_admin:
        flash('У вас нет доступа к этому списку желаний')
        return redirect(url_for('dashboard'))
    
    return render_template('view_wishlist.html', user=user)

@app.route('/participants')
@login_required
def participants():
    users = User.query.all()
    # Не передаем списки желаний для всех пользователей
    return render_template('participants.html', users=users)

@app.route('/draw', methods=['GET', 'POST'])
@login_required
def draw():
    if not current_user.is_admin:
        flash('Только администратор может проводить жеребьевку')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        # Проверяем, что жеребьевка еще не проводилась
        if User.query.filter(User.santa_for_id.isnot(None)).first():
            flash('Жеребьевка уже проводилась')
            return redirect(url_for('dashboard'))
        
        users = list(User.query.all())
        if len(users) < 3:
            flash('Для жеребьевки нужно минимум 3 участника')
            return redirect(url_for('draw'))
        
        # Случайное распределение
        shuffled = users.copy()
        random.shuffle(shuffled)
        
        # Создаем цепочку Сант
        for i in range(len(shuffled)):
            giver = shuffled[i]
            receiver = shuffled[(i + 1) % len(shuffled)]
            giver.santa_for_id = receiver.id
            receiver.santa_of_id = giver.id
        
        db.session.commit()
        flash('Жеребьевка проведена успешно!')
        return redirect(url_for('dashboard'))
    
    user_count = User.query.count()
    has_drawn = User.query.filter(User.santa_for_id.isnot(None)).first() is not None
    return render_template('draw.html', user_count=user_count, has_drawn=has_drawn)

@app.route('/my_santa')
@login_required
def my_santa():
    if not current_user.santa_for:
        flash('Жеребьевка еще не проводилась')
        return redirect(url_for('dashboard'))
    
    # Администратор может видеть все, обычные пользователи - только своего получателя
    is_admin_view = current_user.is_admin and 'user_id' in request.args
    if is_admin_view:
        recipient = User.query.get(request.args['user_id'])
        santa = recipient.santa_of if recipient else None
    else:
        recipient = current_user.santa_for
        santa = current_user.santa_of
    
    if not recipient:
        flash('Получатель не найден')
        return redirect(url_for('dashboard'))
    
    return render_template('my_santa.html', 
                         recipient=recipient,
                         santa=santa,
                         is_admin_view=is_admin_view)

# Маршрут для страницы сообщений
@app.route('/messages')
@login_required
def messages():
    # Получаем все диалоги текущего пользователя
    sent_to = db.session.query(Message.recipient_id).filter_by(sender_id=current_user.id).distinct()
    received_from = db.session.query(Message.sender_id).filter_by(recipient_id=current_user.id).distinct()
    
    user_ids = set([id for (id,) in sent_to] + [id for (id,) in received_from])
    conversations = []
    
    for user_id in user_ids:
        user = User.query.get(user_id)
        if user:
            last_message = Message.query.filter(
                ((Message.sender_id == current_user.id) & (Message.recipient_id == user_id)) |
                ((Message.sender_id == user_id) & (Message.recipient_id == current_user.id))
            ).order_by(Message.timestamp.desc()).first()
            
            unread_count = Message.query.filter_by(
                sender_id=user_id, 
                recipient_id=current_user.id,
                is_read=False
            ).count()
            
            conversations.append({
                'user': user,
                'last_message': last_message,
                'unread_count': unread_count
            })
    
    # Сортируем по времени последнего сообщения
    conversations.sort(key=lambda x: x['last_message'].timestamp if x['last_message'] else datetime.min, reverse=True)
    
    # Получаем всех пользователей для списка контактов
    all_users = User.query.filter(User.id != current_user.id).all()
    
    return render_template('messages.html', 
                         conversations=conversations,
                         all_users=all_users)

# Маршрут для просмотра диалога
@app.route('/messages/<int:user_id>', methods=['GET', 'POST'])
@login_required
def conversation(user_id):
    other_user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        content = request.form['content']
        if content.strip():
            message = Message(
                sender_id=current_user.id,
                recipient_id=user_id,
                content=content.strip()
            )
            db.session.add(message)
            db.session.commit()
            flash('Сообщение отправлено!')
            return redirect(url_for('conversation', user_id=user_id))
    
    # Получаем все сообщения между пользователями
    messages = Message.query.filter(
        ((Message.sender_id == current_user.id) & (Message.recipient_id == user_id)) |
        ((Message.sender_id == user_id) & (Message.recipient_id == current_user.id))
    ).order_by(Message.timestamp.asc()).all()
    
    # Помечаем входящие сообщения как прочитанные
    unread_messages = Message.query.filter_by(
        sender_id=user_id,
        recipient_id=current_user.id,
        is_read=False
    ).all()
    
    for msg in unread_messages:
        msg.is_read = True
    db.session.commit()
    
    return render_template('conversation.html', 
                         other_user=other_user, 
                         messages=messages)

# Маршрут для админ-панели
@app.route('/admin')
@login_required
def admin_panel():
    if not current_user.is_admin:
        flash('Доступ только для администраторов')
        return redirect(url_for('dashboard'))
    
    users = User.query.all()
    return render_template('admin_panel.html', users=users)

# Маршрут для удаления пользователя
@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if not current_user.is_admin:
        flash('Доступ только для администраторов')
        return redirect(url_for('dashboard'))
    
    # Не позволяем удалить самого себя
    if user_id == current_user.id:
        flash('Вы не можете удалить свой собственный аккаунт')
        return redirect(url_for('admin_panel'))
    
    user_to_delete = User.query.get_or_404(user_id)
    
    # Проверяем связи перед удалением
    # 1. Если пользователь кому-то Санта, сбрасываем эту связь
    if user_to_delete.santa_for:
        user_to_delete.santa_for.santa_of_id = None
    
    # 2. Если кому-то Санта пользователь, сбрасываем эту связь
    if user_to_delete.santa_of:
        user_to_delete.santa_of.santa_for_id = None
    
    # 3. Удаляем все сообщения пользователя
    Message.query.filter(
        (Message.sender_id == user_id) | (Message.recipient_id == user_id)
    ).delete()
    
    # 4. Удаляем самого пользователя
    db.session.delete(user_to_delete)
    db.session.commit()
    
    flash(f'Пользователь {user_to_delete.username} успешно удален')
    return redirect(url_for('admin_panel'))

# Маршрут для сброса жеребьевки
@app.route('/admin/reset_draw', methods=['POST'])
@login_required
def reset_draw():
    if not current_user.is_admin:
        flash('Доступ только для администраторов')
        return redirect(url_for('dashboard'))
    
    # Сбрасываем все связи Санта-получатель
    users = User.query.all()
    for user in users:
        user.santa_for_id = None
        user.santa_of_id = None
    
    db.session.commit()
    flash('Жеребьевка сброшена. Теперь можно провести новую')
    return redirect(url_for('admin_panel'))

# Маршрут для просмотра статистики
@app.route('/admin/stats')
@login_required
def admin_stats():
    if not current_user.is_admin:
        flash('Доступ только для администраторов')
        return redirect(url_for('dashboard'))
    
    total_users = User.query.count()
    users_with_wishlist = User.query.filter(User.wishlist != '').count()
    admin_count = User.query.filter_by(is_admin=True).count()
    messages_count = Message.query.count()
    
    # Статистика по жеребьевке
    users_with_santa = User.query.filter(User.santa_for_id.isnot(None)).count()
    
    # Вычисляем проценты для передачи в шаблон
    wishlist_percent = 0
    santa_percent = 0
    
    if total_users > 0:
        wishlist_percent = round((users_with_wishlist / total_users) * 100, 1)
        santa_percent = round((users_with_santa / total_users) * 100, 1)
    
    return render_template('admin_stats.html',
                         total_users=total_users,
                         users_with_wishlist=users_with_wishlist,
                         admin_count=admin_count,
                         messages_count=messages_count,
                         users_with_santa=users_with_santa,
                         wishlist_percent=wishlist_percent,  # Добавляем
                         santa_percent=santa_percent)        # Добавляем

# Добавьте проверку, чтобы нельзя было снять админку с себя
@app.route('/make_admin/<int:user_id>')
@login_required
def make_admin(user_id):
    if not current_user.is_admin:
        flash('Только администратор может назначать других администраторов')
        return redirect(url_for('dashboard'))
    
    # Не позволяем снять админку с себя
    if user_id == current_user.id:
        flash('Нельзя изменять свои права администратора')
        return redirect(url_for('participants'))
    
    user = User.query.get(user_id)
    if user:
        user.is_admin = True
        db.session.commit()
        flash(f'{user.username} теперь администратор')
    
    return redirect(url_for('participants'))

# Маршрут для отправки сообщения (AJAX)
@app.route('/send_message', methods=['POST'])
@login_required
def send_message():
    data = request.get_json()
    recipient_id = data.get('recipient_id')
    content = data.get('content')
    
    if not recipient_id or not content:
        return jsonify({'success': False, 'error': 'Неверные данные'})
    
    message = Message(
        sender_id=current_user.id,
        recipient_id=recipient_id,
        content=content.strip()
    )
    
    db.session.add(message)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message_id': message.id,
        'timestamp': message.timestamp.strftime('%H:%M')
    })

# Маршрут для проверки новых сообщений (AJAX)
@app.route('/check_messages')
@login_required
def check_messages():
    unread_count = Message.query.filter_by(
        recipient_id=current_user.id,
        is_read=False
    ).count()
    
    return jsonify({'unread_count': unread_count})

# Обновите маршрут edit_profile в app.py
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    # Позволяем администраторам редактировать других пользователей
    user_id = request.args.get('user_id')
    if user_id and current_user.is_admin:
        user_to_edit = User.query.get(user_id)
        if not user_to_edit:
            flash('Пользователь не найден')
            return redirect(url_for('admin_panel'))
    else:
        user_to_edit = current_user
    
    if request.method == 'POST':
        new_username = request.form['username']
        new_email = request.form['email']
        
        # Проверяем, не занято ли имя другим пользователем
        existing_user = User.query.filter(
            User.username == new_username,
            User.id != user_to_edit.id
        ).first()
        
        if existing_user:
            flash('Это имя пользователя уже занято')
            return redirect(url_for('edit_profile', user_id=user_id if user_id else None))
        
        # Проверяем email
        existing_email = User.query.filter(
            User.email == new_email,
            User.id != user_to_edit.id
        ).first()
        
        if existing_email:
            flash('Этот email уже используется')
            return redirect(url_for('edit_profile', user_id=user_id if user_id else None))
        
        # Обновляем данные
        user_to_edit.username = new_username
        user_to_edit.email = new_email
        
        # Если указан новый пароль
        new_password = request.form.get('new_password')
        if new_password:
            user_to_edit.password_hash = generate_password_hash(new_password)
        
        db.session.commit()
        
        if user_to_edit.id == current_user.id:
            flash('Профиль успешно обновлен!')
            return redirect(url_for('dashboard'))
        else:
            flash(f'Профиль пользователя {user_to_edit.username} обновлен!')
            return redirect(url_for('admin_panel'))
    
    return render_template('edit_profile.html', user_to_edit=user_to_edit)



if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Создаем первого администратора если его нет
        if not User.query.filter_by(is_admin=True).first():
            admin = User(
                username='admin',
                email='admin@example.com',
                password_hash=generate_password_hash('admin123'),
                is_admin=True
            )
            db.session.add(admin)
            db.session.commit()
    
    app.run(debug=True, port=5000)

    