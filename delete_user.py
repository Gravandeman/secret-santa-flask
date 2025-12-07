# delete_user.py
from app import app, db
from app import User, Message  # или from app import User, Message

def delete_user_by_id(user_id):
    """Удалить пользователя по ID"""
    with app.app_context():
        user = User.query.get(user_id)
        
        if not user:
            print(f"❌ Пользователь с ID {user_id} не найден")
            return False
        
        print(f"🗑️  Удаление пользователя: {user.username} (ID: {user.id})")
        print(f"   Email: {user.email}")
        print(f"   Админ: {user.is_admin}")
        print(f"   Зарегистрирован: {user.created_at}")
        
        # Подтверждение
        confirm = input(f"\nВы уверены, что хотите удалить '{user.username}'? (yes/no): ")
        if confirm.lower() != 'yes':
            print("❌ Отмена удаления")
            return False
        
        # Удаляем сообщения пользователя
        messages_deleted = Message.query.filter(
            (Message.sender_id == user.id) | 
            (Message.recipient_id == user.id)
        ).delete()
        print(f"   Удалено сообщений: {messages_deleted}")
        
        # Сбрасываем связи Санта-получатель
        if user.santa_for:
            user.santa_for.santa_of_id = None
            print(f"   Сброшена связь Санта для: {user.santa_for.username}")
        
        if user.santa_of:
            user.santa_of.santa_for_id = None
            print(f"   Сброшена связь получатель для: {user.santa_of.username}")
        
        # Удаляем пользователя
        db.session.delete(user)
        db.session.commit()
        
        print(f"✅ Пользователь {user.username} успешно удален!")
        return True

def delete_user_by_username(username):
    """Удалить пользователя по имени"""
    with app.app_context():
        user = User.query.filter_by(username=username).first()
        
        if not user:
            print(f"❌ Пользователь '{username}' не найден")
            return False
        
        return delete_user_by_id(user.id)

def list_all_users():
    """Показать всех пользователей"""
    with app.app_context():
        users = User.query.all()
        print("\n👥 Список всех пользователей:")
        print("-" * 60)
        print(f"{'ID':<5} {'Имя':<20} {'Email':<25} {'Админ':<6}")
        print("-" * 60)
        for user in users:
            admin_status = "Да" if user.is_admin else "Нет"
            print(f"{user.id:<5} {user.username:<20} {user.email:<25} {admin_status:<6}")
        print("-" * 60)
        print(f"Всего: {len(users)} пользователей")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        # Удаление по ID или имени из командной строки
        arg = sys.argv[1]
        if arg.isdigit():
            delete_user_by_id(int(arg))
        else:
            delete_user_by_username(arg)
    else:
        # Интерактивный режим
        list_all_users()
        print("\nКоманды:")
        print("  python delete_user.py <ID>    - удалить по ID")
        print("  python delete_user.py <имя>   - удалить по имени")
        print("  python delete_user.py list    - показать список")
        print("\nПример: python delete_user.py 123")
        print("Пример: python delete_user.py 'test_user'")