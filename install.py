import subprocess
import sys
import os

def install_requirements():
    """Установка всех необходимых пакетов"""
    requirements = [
        'PyQt5==5.15.9',
        'schedule==1.2.0',
        'plyer==2.1.0',
        'python-dateutil==2.8.2'
    ]
    
    print("="*50)
    print("Установка зависимостей для Школьного звонка")
    print("="*50)
    
    for req in requirements:
        package_name = req.split('==')[0]
        print(f"\n📦 Установка {package_name}...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", req])
            print(f"✅ {package_name} успешно установлен")
        except subprocess.CalledProcessError as e:
            print(f"❌ Ошибка установки {package_name}: {e}")
            print("Попробуйте установить вручную:")
            print(f"pip install {req}")
        except Exception as e:
            print(f"❌ Неожиданная ошибка: {e}")
    
    print("\n" + "="*50)
    print("✅ Все зависимости установлены!")
    print("\nЗапустите программу:")
    print("python smart_school_bell_qt.py")
    print("="*50)
    
    # Создаем звуковой файл placeholder если его нет
    if not os.path.exists("bell.wav"):
        print("\n⚠️  Файл bell.wav не найден")
        print("Создайте звуковой файл или укажите свой в настройках")
    
    input("\nНажмите Enter для выхода...")

if __name__ == "__main__":
    install_requirements()