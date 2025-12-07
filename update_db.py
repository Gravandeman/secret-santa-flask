# update_db.py - правильная версия
from app import app, db
# Импортируем модели из app.py
from app import Message, User

with app.app_context():
    # Создаем все таблицы
    db.create_all()
    print("✅ База данных обновлена!")
    print("✅ Созданы таблицы:")
    print("   - User")
    print("   - Message")
    
    # Проверяем, что таблицы созданы
    table_names = db.engine.table_names()
    print(f"✅ Всего таблиц: {len(table_names)}")
    for table in table_names:
        print(f"   - {table}")