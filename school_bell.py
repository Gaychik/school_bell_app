import sys
import os
import json
import time
import platform
from datetime import datetime, timedelta
from pathlib import Path

import schedule
from dateutil import parser
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *



class SoundPlayer:
    """Класс для воспроизведения звуков"""
    def __init__(self):
        self.system = platform.system()
        
    def play(self, sound_file: str) -> bool:
            if not os.path.exists(sound_file):
                return False

            try:
                import winsound
                winsound.PlaySound(
                    sound_file,
                    winsound.SND_FILENAME | winsound.SND_ASYNC
                )
                return True
            except Exception as e:
                print("Ошибка звука:", e)
                return False
    
    def play_system_beep(self):
        """Воспроизведение системного звука"""
        try:
            if self.system == "Windows":
                import winsound
                winsound.Beep(1000, 1000)
                winsound.Beep(800, 800)
            else:
                print('\a')
        except:
            pass

class NotificationWindow(QDialog):
    """Всплывающее окно уведомления"""
    def __init__(self, title, message, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        
        # Стили для окна
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 #FFD700, stop: 1 #FFA500);
                border: 3px solid #FF8C00;
                border-radius: 15px;
                min-width: 400px;
                min-height: 150px;
            }
            QLabel {
                color: #333333;
                font-weight: bold;
                padding: 10px;
            }
            QPushButton {
                background-color: #FF8C00;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 16px;
                font-weight: bold;
                margin: 5px;
            }
            QPushButton:hover {
                background-color: #FF6B00;
            }
        """)
        
        layout = QVBoxLayout()
        
        # Иконка
        icon_label = QLabel()
        icon_pixmap = QPixmap(64, 64)
        icon_pixmap.fill(Qt.transparent)
        
        painter = QPainter(icon_pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QBrush(QColor(255, 140, 0)))
        painter.setPen(QPen(QColor(255, 69, 0), 2))
        painter.drawEllipse(0, 0, 64, 64)
        
        painter.setFont(QFont("Arial", 24, QFont.Bold))
        painter.setPen(QPen(QColor(255, 255, 255)))
        painter.drawText(icon_pixmap.rect(), Qt.AlignCenter, "🔔")
        painter.end()
        
        icon_label.setPixmap(icon_pixmap)
        icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(icon_label)
        
        # Сообщение
        self.label = QLabel(message)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setWordWrap(True)
        self.label.setStyleSheet("font-size: 16px;")
        layout.addWidget(self.label)
        
        # Кнопки
        button_layout = QHBoxLayout()
        
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.close)
        
        button_layout.addStretch()
        button_layout.addWidget(close_btn)
        button_layout.addStretch()
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
        
        # Автоматическое закрытие через 15 секунд
        QTimer.singleShot(15000, self.close)
        
        # Позиционируем в правом нижнем углу
        screen = QApplication.primaryScreen().geometry()
        self.move(screen.width() - self.width() - 20, 
                 screen.height() - self.height() - 50)
                # 1. Устанавливаем содержимое
        self.setLayout(layout)

        # 2. Принудительно рассчитываем размер окна
        self.adjustSize()  # теперь self.width() и self.height() верны

        # 3. Корректируем позицию
        screen_geom = QApplication.primaryScreen().availableGeometry()  # рабочая область, без панели задач
        self.move(screen_geom.width() - self.width() - 20,
                screen_geom.height() - self.height() - 50)

        # 4. Показ окна
        self.show()  # показываем перед анимацией
        # Анимация появления
        self.animation = QPropertyAnimation(self, b"windowOpacity")
        self.animation.setDuration(500)
        self.animation.setStartValue(0)
        self.animation.setEndValue(1)
        self.animation.start()
    
    def closeEvent(self, event):
        """Анимация закрытия"""
        self.animation = QPropertyAnimation(self, b"windowOpacity")
        self.animation.setDuration(300)
        self.animation.setStartValue(1)
        self.animation.setEndValue(0)
        self.animation.finished.connect(self.deleteLater)
        self.animation.start()
        event.ignore()

class ScheduleManager(QObject):
    """Менеджер расписания"""
    bell_triggered = pyqtSignal(str, str)  # сигнал для активации звонка
    warning_triggered = pyqtSignal(str, int)  # сигнал для предупреждения
    
    def __init__(self):
        super().__init__()
        self.config_file = "qt_bell_config.json"
        self.log_file = "qt_bell_log.txt"
        self.sound_player = SoundPlayer()
        self.load_config()
        self.current_schedule = []
        
        self.scheduler_timer = QTimer()
        self.scheduler_timer.timeout.connect(self._run_scheduler)
        self.scheduler_timer.start(1000)  # каждую секунду проверяем расписание
    
    def load_config(self):
        """Загрузка конфигурации"""
        default_config = {
            "school_type": "standard",
            "first_lesson_time": "08:30",
            "lesson_duration": 45,
            "break_duration": 10,
            "long_break_after": 3,
            "long_break_duration": 20,
            "num_lessons": 7,
            "warning_minutes": 5,
            "sound_file": "bell.wav",
            "auto_adjust": True,
            "weekend_days": ["Saturday", "Sunday"],
            "exclude_dates": [],
            "custom_schedule": [],
            "volume": 100,
            "enable_notifications": True,
            "enable_sound": True,
            "theme": "light"
        }
        
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)
                    self.config = {**default_config, **loaded}
            else:
                self.config = default_config
                self.save_config()
        except:
            self.config = default_config
    
    def save_config(self):
        """Сохранение конфигурации"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
            self.log("Конфигурация сохранена")
            return True
        except Exception as e:
            self.log(f"Ошибка сохранения: {e}")
            return False
    
    def log(self, message):
        """Логирование"""
        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                f.write(f"[{timestamp}] {message}\n")
        except:
            pass
    
    def generate_schedule(self):
        if self.config["custom_schedule"]:
            return self.config["custom_schedule"]

        lessons = []
        start = datetime.strptime(
            self.config["first_lesson_time"], "%H:%M"
        )

        for i in range(self.config["num_lessons"]):
            end = start + timedelta(minutes=self.config["lesson_duration"])

            lessons.append({
                "name": f"{i+1} урок",
                "start": start.strftime("%H:%M"),
                "end": end.strftime("%H:%M"),
                "active": True
            })

            start = end + timedelta(minutes=self.config["break_duration"])

        return lessons
    
    def auto_adjust_schedule(self):
        """Автоматическая подстройка расписания"""
        if not self.config.get("auto_adjust", True):
            return self.generate_schedule()
        
        today = datetime.now()
        day_name = today.strftime("%A")
        
        # Проверяем выходные
        if day_name in self.config.get("weekend_days", ["Saturday", "Sunday"]):
            self.log(f"Выходной день: {day_name}")
            return []
        
        # Проверяем исключенные даты
        exclude_dates = self.config.get("exclude_dates", [])
        today_str = today.strftime("%Y-%m-%d")
        if today_str in exclude_dates:
            self.log(f"Исключенная дата: {today_str}")
            return []
        
        # Автоподстройка параметров
        config_copy = self.config.copy()
        
        # Примеры авто-настроек
        if day_name == "Friday":  # Пятница
            config_copy["num_lessons"] = min(config_copy.get("num_lessons", 7), 6)
            config_copy["lesson_duration"] = 40
        
        # Сохраняем временную конфигурацию
        temp_manager = ScheduleManager()
        temp_manager.config = config_copy
        
        return temp_manager.generate_schedule()
    
    def setup_schedule(self):
        """Настройка расписания с предупреждениями и звонками"""
        self.current_schedule = self.generate_schedule()

        warning_minutes = self.config.get("warning_minutes", 5)

        for lesson in self.current_schedule:
            if not lesson.get("active", True):
                continue

            lesson_name = lesson["name"]

            # Время конца урока
            end_time_obj = datetime.strptime(lesson["end"], "%H:%M").replace(
                year=datetime.now().year,
                month=datetime.now().month,
                day=datetime.now().day
            )

            # Звонок в конце урока
            delta_to_end = (end_time_obj - datetime.now()).total_seconds()
            if delta_to_end > 0:
                QTimer.singleShot(int(delta_to_end*1000),
                                lambda l=lesson_name: self.bell_triggered.emit(l, "end"))

            # Предупреждение за warning_minutes
            if warning_minutes > 0:
                warning_time_obj = end_time_obj - timedelta(minutes=warning_minutes)
                delta_to_warning = (warning_time_obj - datetime.now()).total_seconds()
                if delta_to_warning > 0:
                    QTimer.singleShot(int(delta_to_warning*1000),
                                    lambda l=lesson_name, m=warning_minutes: self.warning_triggered.emit(l, m))
    
    def _run_scheduler(self):
        schedule.run_pending()
    
    def play_test_sound(self):
        """Тестовое воспроизведение звука"""
        sound_file = self.config.get("sound_file", "bell.wav")
        if self.sound_player.play(sound_file):
            self.log("Тестовый звонок воспроизведен")
            return True
        return False

class SystemTrayIcon(QSystemTrayIcon):
    """Иконка в системном трее"""
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # Создаем иконку
        self.create_icon()
        
        # Создаем меню
        self.menu = QMenu()
        
        self.show_schedule_action = QAction("📋 Показать расписание", self)
        self.show_schedule_action.triggered.connect(parent.show_schedule)
        self.menu.addAction(self.show_schedule_action)
        
        self.edit_schedule_action = QAction("⚙️ Настроить расписание", self)
        self.edit_schedule_action.triggered.connect(parent.show_editor)
        self.menu.addAction(self.edit_schedule_action)
        
        self.test_bell_action = QAction("🔔 Тестовый звонок", self)
        self.test_bell_action.triggered.connect(parent.test_bell)
        self.menu.addAction(self.test_bell_action)
        
        self.menu.addSeparator()
        
        self.exit_action = QAction("🚪 Выход", self)
        self.exit_action.triggered.connect(parent.quit_app)
        self.menu.addAction(self.exit_action)
        
        self.setContextMenu(self.menu)
        
        # Настраиваем иконку
        self.setToolTip("Умный школьный звонок")
        self.activated.connect(self.on_tray_activated)
    
    def create_icon(self):
        """Создание иконки для трея"""
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Рисуем колокольчик
        painter.setBrush(QBrush(QColor(255, 215, 0)))  # Золотой
        painter.setPen(QPen(QColor(218, 165, 32), 2))
        
        # Корпус колокольчика
        bell_body = QPainterPath()
        bell_body.moveTo(32, 10)
        bell_body.cubicTo(40, 10, 54, 20, 54, 40)
        bell_body.cubicTo(54, 50, 48, 58, 32, 58)
        bell_body.cubicTo(16, 58, 10, 50, 10, 40)
        bell_body.cubicTo(10, 20, 24, 10, 32, 10)
        
        painter.drawPath(bell_body)
        
        # Язычок
        painter.setBrush(QBrush(QColor(139, 69, 19)))  # Коричневый
        painter.drawEllipse(30, 45, 4, 10)
        
        painter.end()
        
        self.setIcon(QIcon(pixmap))
    
    def on_tray_activated(self, reason):
        """Обработка кликов по иконке"""
        if reason == QSystemTrayIcon.DoubleClick:
            self.parent().show_schedule()

class ScheduleViewer(QDialog):
    """Окно просмотра расписания"""
    def __init__(self, schedule_manager, parent=None):
        super().__init__(parent)
        self.schedule_manager = schedule_manager
        self.init_ui()
        self.update_schedule()
    
    def init_ui(self):
        self.setWindowTitle("Текущее расписание")
        self.setFixedSize(500, 400)
        
        layout = QVBoxLayout()
        
        # Заголовок
        title_label = QLabel("📅 Расписание на сегодня")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 18px; font-weight: bold; margin: 10px;")
        layout.addWidget(title_label)
        
        # Дата
        date_label = QLabel(datetime.now().strftime("%d.%m.%Y %A"))
        date_label.setAlignment(Qt.AlignCenter)
        date_label.setStyleSheet("font-size: 14px; color: #666; margin-bottom: 15px;")
        layout.addWidget(date_label)
        
        # Таблица расписания
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["№", "Урок", "Начало", "Конец"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        
        layout.addWidget(self.table)
        
        # Кнопки
        button_layout = QHBoxLayout()
        
        refresh_btn = QPushButton("🔄 Обновить")
        refresh_btn.clicked.connect(self.update_schedule)
        
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.close)
        
        button_layout.addWidget(refresh_btn)
        button_layout.addStretch()
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
        
        # Обновляем каждые 5 минут
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_schedule)
        self.timer.start(300000)  # 5 минут
    
    def update_schedule(self):
        """Обновление отображения расписания"""
        self.schedule_manager.setup_schedule()
        schedule_data = self.schedule_manager.current_schedule
        
        self.table.setRowCount(len(schedule_data))
        
        for i, lesson in enumerate(schedule_data):
            # Номер
            self.table.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            
            # Название
            name_item = QTableWidgetItem(lesson["name"])
            if not lesson.get("active", True):
                name_item.setForeground(QBrush(QColor(150, 150, 150)))
            self.table.setItem(i, 1, name_item)
            
            # Время начала
            self.table.setItem(i, 2, QTableWidgetItem(lesson["start"]))
            
            # Время окончания
            self.table.setItem(i, 3, QTableWidgetItem(lesson["end"]))
        
        # Автоматическое изменение размера столбцов
        self.table.resizeColumnsToContents()

class ScheduleEditor(QMainWindow):
    """Главное окно редактора расписания"""
    def __init__(self, schedule_manager, parent=None):
        super().__init__(parent)
        self.schedule_manager = schedule_manager
        self.init_ui()
        self.load_config_to_ui()
    
    def init_ui(self):
        self.setWindowTitle("Настройка школьного звонка")
        self.setMinimumSize(900, 700)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        # Вкладки
        self.tabs = QTabWidget()
        
        # Вкладка 1: Основные настройки
        self.basic_tab = QWidget()
        self.setup_basic_tab()
        self.tabs.addTab(self.basic_tab, "⚙️ Основные")
        
        # Вкладка 2: Расписание уроков
        self.schedule_tab = QWidget()
        self.setup_schedule_tab()
        self.tabs.addTab(self.schedule_tab, "📅 Расписание")
        
        # Вкладка 3: Автоподстройка
        self.auto_tab = QWidget()
        self.setup_auto_tab()
        self.tabs.addTab(self.auto_tab, "🔧 Автоподстройка")
        
        # Вкладка 4: Звук и уведомления
        self.sound_tab = QWidget()
        self.setup_sound_tab()
        self.tabs.addTab(self.sound_tab, "🔔 Звук")
        
        main_layout.addWidget(self.tabs)
        
        # Кнопки сохранения/отмены
        button_layout = QHBoxLayout()
        
        self.save_btn = QPushButton("💾 Сохранить")
        self.save_btn.clicked.connect(self.save_config)
        self.save_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                padding: 8px 16px;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        
        self.cancel_btn = QPushButton("Отмена")
        self.cancel_btn.clicked.connect(self.close)
        
        button_layout.addStretch()
        button_layout.addWidget(self.save_btn)
        button_layout.addWidget(self.cancel_btn)
        
        main_layout.addLayout(button_layout)
        
        # Применяем тему
        self.apply_theme()
    
    def setup_basic_tab(self):
        layout = QVBoxLayout()
        
        # Шаблоны
        group = QGroupBox("Шаблоны расписания")
        grid = QGridLayout()
        
        templates = {
            "standard": "🏫 Стандартная школа",
            "shift1": "🌅 Первая смена",
            "shift2": "🌇 Вторая смена", 
            "short": "⏱️ Сокращенный день",
            "university": "🎓 ВУЗ (пары)",
            "custom": "✏️ Пользовательское"
        }
        
        self.template_combo = QComboBox()
        for key, value in templates.items():
            self.template_combo.addItem(value, key)
        
        grid.addWidget(QLabel("Шаблон:"), 0, 0)
        grid.addWidget(self.template_combo, 0, 1)
        
        apply_template_btn = QPushButton("Применить шаблон")
        apply_template_btn.clicked.connect(self.apply_template)
        grid.addWidget(apply_template_btn, 0, 2)
        
        group.setLayout(grid)
        layout.addWidget(group)
        
        # Основные параметры
        group = QGroupBox("Основные параметры")
        grid = QGridLayout()
        
        self.first_lesson_edit = QTimeEdit()
        self.first_lesson_edit.setDisplayFormat("HH:mm")
        
        self.lesson_duration_spin = QSpinBox()
        self.lesson_duration_spin.setRange(20, 120)
        self.lesson_duration_spin.setSuffix(" мин")
        
        self.break_duration_spin = QSpinBox()
        self.break_duration_spin.setRange(1, 30)
        self.break_duration_spin.setSuffix(" мин")
        
        self.long_break_after_spin = QSpinBox()
        self.long_break_after_spin.setRange(1, 6)
        self.long_break_after_spin.setSuffix(" урок")
        
        self.long_break_duration_spin = QSpinBox()
        self.long_break_duration_spin.setRange(5, 45)
        self.long_break_duration_spin.setSuffix(" мин")
        
        self.num_lessons_spin = QSpinBox()
        self.num_lessons_spin.setRange(1, 10)
        
        grid.addWidget(QLabel("Первый урок:"), 0, 0)
        grid.addWidget(self.first_lesson_edit, 0, 1)
        
        grid.addWidget(QLabel("Длительность урока:"), 1, 0)
        grid.addWidget(self.lesson_duration_spin, 1, 1)
        
        grid.addWidget(QLabel("Обычная перемена:"), 2, 0)
        grid.addWidget(self.break_duration_spin, 2, 1)
        
        grid.addWidget(QLabel("Длинная перемена после:"), 3, 0)
        grid.addWidget(self.long_break_after_spin, 3, 1)
        
        grid.addWidget(QLabel("Длительность длинной:"), 4, 0)
        grid.addWidget(self.long_break_duration_spin, 4, 1)
        
        grid.addWidget(QLabel("Количество уроков:"), 5, 0)
        grid.addWidget(self.num_lessons_spin, 5, 1)
        
        group.setLayout(grid)
        layout.addWidget(group)
        
        layout.addStretch()
        self.basic_tab.setLayout(layout)
    
    def setup_schedule_tab(self):
        layout = QVBoxLayout()
        
        # Кнопки управления
        button_layout = QHBoxLayout()
        
        add_btn = QPushButton("➕ Добавить урок")
        add_btn.clicked.connect(self.add_custom_lesson)
        
        remove_btn = QPushButton("➖ Удалить урок")
        remove_btn.clicked.connect(self.remove_custom_lesson)
        
        clear_btn = QPushButton("🗑️ Очистить все")
        clear_btn.clicked.connect(self.clear_custom_schedule)
        
        button_layout.addWidget(add_btn)
        button_layout.addWidget(remove_btn)
        button_layout.addWidget(clear_btn)
        button_layout.addStretch()
        
        layout.addLayout(button_layout)
        
        # Таблица пользовательского расписания
        self.custom_table = QTableWidget()
        self.custom_table.setColumnCount(4)
        self.custom_table.setHorizontalHeaderLabels(["Активно", "Название", "Начало", "Конец"])
        self.custom_table.horizontalHeader().setStretchLastSection(True)
        
        layout.addWidget(self.custom_table)
        
        self.schedule_tab.setLayout(layout)
    
    def setup_auto_tab(self):
        layout = QVBoxLayout()
        
        # Автоподстройка
        group = QGroupBox("Автоматическая подстройка")
        vbox = QVBoxLayout()
        
        self.auto_adjust_check = QCheckBox("Включить автоподстройку расписания")
        vbox.addWidget(self.auto_adjust_check)
        
        vbox.addWidget(QLabel("Автоподстройка учитывает выходные дни, исключенные даты\nи автоматически корректирует расписание под текущий день."))
        vbox.addSpacing(20)
        
        # Выходные дни
        vbox.addWidget(QLabel("Выходные дни:"))
        
        days_layout = QHBoxLayout()
        self.day_checks = {}
        days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
        
        for day in days:
            check = QCheckBox(day[:3])
            check.setProperty("full_day", day)
            self.day_checks[day] = check
            days_layout.addWidget(check)
        
        vbox.addLayout(days_layout)
        
        # Исключенные даты
        vbox.addSpacing(10)
        vbox.addWidget(QLabel("Исключенные даты:"))
        
        dates_layout = QHBoxLayout()
        self.exclude_date_edit = QDateEdit()
        self.exclude_date_edit.setDisplayFormat("dd.MM.yyyy")
        self.exclude_date_edit.setDate(QDate.currentDate())
        
        add_exclude_btn = QPushButton("Добавить")
        add_exclude_btn.clicked.connect(self.add_exclude_date)
        
        self.exclude_list = QListWidget()
        
        dates_layout.addWidget(QLabel("Дата:"))
        dates_layout.addWidget(self.exclude_date_edit)
        dates_layout.addWidget(add_exclude_btn)
        
        vbox.addLayout(dates_layout)
        vbox.addWidget(self.exclude_list)
        
        remove_exclude_btn = QPushButton("Удалить выбранное")
        remove_exclude_btn.clicked.connect(self.remove_exclude_date)
        vbox.addWidget(remove_exclude_btn)
        
        group.setLayout(vbox)
        layout.addWidget(group)
        
        # Правила автонастройки
        group = QGroupBox("Правила автонастройки")
        vbox = QVBoxLayout()
        
        self.friday_short_check = QCheckBox("Сокращенный день в пятницу (6 уроков по 40 мин)")
        self.end_month_check = QCheckBox("Сокращенные дни в конце четверти/года")
        self.holiday_check = QCheckBox("Короткие дни перед праздниками")
        
        vbox.addWidget(self.friday_short_check)
        vbox.addWidget(self.end_month_check)
        vbox.addWidget(self.holiday_check)
        
        group.setLayout(vbox)
        layout.addWidget(group)
        
        layout.addStretch()
        self.auto_tab.setLayout(layout)
    
    def setup_sound_tab(self):
        layout = QVBoxLayout()
        
        # Настройки звука
        group = QGroupBox("Настройки звука")
        grid = QGridLayout()
        
        self.sound_file_edit = QLineEdit()
        browse_btn = QPushButton("Обзор...")
        browse_btn.clicked.connect(self.browse_sound_file)
        
        test_sound_btn = QPushButton("🔊 Тест")
        test_sound_btn.clicked.connect(self.test_sound)
        
        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(100)
        
        self.enable_sound_check = QCheckBox("Включить звук звонка")
        self.enable_sound_check.setChecked(True)
        
        grid.addWidget(QLabel("Файл звонка:"), 0, 0)
        grid.addWidget(self.sound_file_edit, 0, 1)
        grid.addWidget(browse_btn, 0, 2)
        grid.addWidget(test_sound_btn, 0, 3)
        
        grid.addWidget(QLabel("Громкость:"), 1, 0)
        grid.addWidget(self.volume_slider, 1, 1, 1, 3)
        
        grid.addWidget(self.enable_sound_check, 2, 0, 1, 4)
        
        group.setLayout(grid)
        layout.addWidget(group)
        
        # Настройки уведомлений
        group = QGroupBox("Уведомления")
        vbox = QVBoxLayout()
        
        self.enable_notifications_check = QCheckBox("Включить всплывающие уведомления")
        self.enable_notifications_check.setChecked(True)
        
        self.warning_spin = QSpinBox()
        self.warning_spin.setRange(1, 15)
        self.warning_spin.setSuffix(" минут до конца")
        
        vbox.addWidget(self.enable_notifications_check)
        vbox.addWidget(QLabel("Предупреждение за:"))
        vbox.addWidget(self.warning_spin)
        
        test_notification_btn = QPushButton("📢 Тест уведомления")
        test_notification_btn.clicked.connect(self.test_notification)
        vbox.addWidget(test_notification_btn)
        
        group.setLayout(vbox)
        layout.addWidget(group)
        
        # Тема оформления
        group = QGroupBox("Внешний вид")
        hbox = QHBoxLayout()
        
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Светлая", "Темная", "Системная"])
        
        apply_theme_btn = QPushButton("Применить тему")
        apply_theme_btn.clicked.connect(self.apply_selected_theme)
        
        hbox.addWidget(QLabel("Тема:"))
        hbox.addWidget(self.theme_combo)
        hbox.addWidget(apply_theme_btn)
        hbox.addStretch()
        
        group.setLayout(hbox)
        layout.addWidget(group)
        
        layout.addStretch()
        self.sound_tab.setLayout(layout)
    
    def load_config_to_ui(self):
        """Загрузка конфигурации в UI"""
        config = self.schedule_manager.config
        
        # Основные параметры
        self.first_lesson_edit.setTime(QTime.fromString(config["first_lesson_time"], "HH:mm"))
        self.lesson_duration_spin.setValue(config["lesson_duration"])
        self.break_duration_spin.setValue(config["break_duration"])
        self.long_break_after_spin.setValue(config["long_break_after"])
        self.long_break_duration_spin.setValue(config["long_break_duration"])
        self.num_lessons_spin.setValue(config["num_lessons"])
        
        # Шаблон
        index = self.template_combo.findData(config["school_type"])
        if index >= 0:
            self.template_combo.setCurrentIndex(index)
        
        # Автоподстройка
        self.auto_adjust_check.setChecked(config.get("auto_adjust", True))
        
        # Выходные дни
        weekend_days = config.get("weekend_days", ["Saturday", "Sunday"])
        day_mapping = {
            "Monday": "Понедельник",
            "Tuesday": "Вторник", 
            "Wednesday": "Среда",
            "Thursday": "Четверг",
            "Friday": "Пятница",
            "Saturday": "Суббота",
            "Sunday": "Воскресенье"
        }
        
        for eng_day, rus_day in day_mapping.items():
            check = self.day_checks.get(rus_day)
            if check:
                check.setChecked(eng_day in weekend_days)
        
        # Исключенные даты
        self.exclude_list.clear()
        for date_str in config.get("exclude_dates", []):
            self.exclude_list.addItem(date_str)
        
        # Звук
        self.sound_file_edit.setText(config.get("sound_file", "bell.wav"))
        self.volume_slider.setValue(config.get("volume", 100))
        self.enable_sound_check.setChecked(config.get("enable_sound", True))
        
        # Уведомления
        self.enable_notifications_check.setChecked(config.get("enable_notifications", True))
        self.warning_spin.setValue(config.get("warning_minutes", 5))
        
        # Тема
        theme = config.get("theme", "light")
        theme_index = {"light": 0, "dark": 1, "system": 2}.get(theme, 0)
        self.theme_combo.setCurrentIndex(theme_index)
        
        ## Пользовательское расписание
        self.load_custom_schedule()
    
    def load_custom_schedule(self):
        """Загрузка пользовательского расписания в таблицу"""
        custom_schedule = self.schedule_manager.config.get("custom_schedule", [])
        self.custom_table.setRowCount(len(custom_schedule))
        
        for i, lesson in enumerate(custom_schedule):
            # Чекбокс активности
            check_widget = QWidget()
            check_layout = QHBoxLayout(check_widget)
            check_layout.setAlignment(Qt.AlignCenter)
            check_layout.setContentsMargins(0, 0, 0, 0)
            
            checkbox = QCheckBox()
            checkbox.setChecked(lesson.get("active", True))
            check_layout.addWidget(checkbox)
            check_widget.setLayout(check_layout)
            
            self.custom_table.setCellWidget(i, 0, check_widget)
            
            # Название
            self.custom_table.setItem(i, 1, QTableWidgetItem(lesson["name"]))
            
            # Время начала
            time_start = QTimeEdit()
            time_start.setDisplayFormat("HH:mm")
            time_start.setTime(QTime.fromString(lesson["start"], "HH:mm"))
            self.custom_table.setCellWidget(i, 2, time_start)
            
            # Время окончания
            time_end = QTimeEdit()
            time_end.setDisplayFormat("HH:mm")
            time_end.setTime(QTime.fromString(lesson["end"], "HH:mm"))
            self.custom_table.setCellWidget(i, 3, time_end)
    
    def save_config(self):
        """Сохранение конфигурации из UI"""
        config = self.schedule_manager.config
        
        # Основные параметры
        config["first_lesson_time"] = self.first_lesson_edit.time().toString("HH:mm")
        config["lesson_duration"] = self.lesson_duration_spin.value()
        config["break_duration"] = self.break_duration_spin.value()
        config["long_break_after"] = self.long_break_after_spin.value()
        config["long_break_duration"] = self.long_break_duration_spin.value()
        config["num_lessons"] = self.num_lessons_spin.value()
        
        # Шаблон
        config["school_type"] = self.template_combo.currentData()
        
        # Автоподстройка
        config["auto_adjust"] = self.auto_adjust_check.isChecked()
        
        # Выходные дни
        weekend_days = []
        day_mapping = {
            "Понедельник": "Monday",
            "Вторник": "Tuesday",
            "Среда": "Wednesday",
            "Четверг": "Thursday", 
            "Пятница": "Friday",
            "Суббота": "Saturday",
            "Воскресенье": "Sunday"
        }
        
        for rus_day, eng_day in day_mapping.items():
            check = self.day_checks.get(rus_day)
            if check and check.isChecked():
                weekend_days.append(eng_day)
        
        config["weekend_days"] = weekend_days
        
        # Исключенные даты
        exclude_dates = []
        for i in range(self.exclude_list.count()):
            exclude_dates.append(self.exclude_list.item(i).text())
        config["exclude_dates"] = exclude_dates
        
        # Звук
        config["sound_file"] = self.sound_file_edit.text()
        config["volume"] = self.volume_slider.value()
        config["enable_sound"] = self.enable_sound_check.isChecked()
        
        # Уведомления
        config["enable_notifications"] = self.enable_notifications_check.isChecked()
        config["warning_minutes"] = self.warning_spin.value()
        
        # Тема
        theme_index = self.theme_combo.currentIndex()
        theme = ["light", "dark", "system"][theme_index]
        config["theme"] = theme
        
        # Пользовательское расписание
        custom_schedule = []
        for i in range(self.custom_table.rowCount()):
            check_widget = self.custom_table.cellWidget(i, 0)
            checkbox = check_widget.findChild(QCheckBox)
            
            name_item = self.custom_table.item(i, 1)
            time_start_widget = self.custom_table.cellWidget(i, 2)
            time_end_widget = self.custom_table.cellWidget(i, 3)
            
            if all([checkbox, name_item, time_start_widget, time_end_widget]):
                custom_schedule.append({
                    "name": name_item.text(),
                    "start": time_start_widget.time().toString("HH:mm"),
                    "end": time_end_widget.time().toString("HH:mm"),
                    "active": checkbox.isChecked()
                })
        
        config["custom_schedule"] = custom_schedule
        
        # Сохраняем
        if self.schedule_manager.save_config():
            QMessageBox.information(self, "Успех", "Настройки сохранены!")
            self.schedule_manager.setup_schedule()  # Перезагружаем расписание
            self.close()
        else:
            QMessageBox.warning(self, "Ошибка", "Не удалось сохранить настройки")
    
    def apply_template(self):
        """Применение шаблона"""
        template_key = self.template_combo.currentData()
        
        templates = {
            "standard": {
                "first_lesson_time": "08:30",
                "lesson_duration": 45,
                "break_duration": 10,
                "long_break_after": 3,
                "long_break_duration": 20,
                "num_lessons": 7
            },
            "shift1": {
                "first_lesson_time": "08:00",
                "lesson_duration": 45,
                "break_duration": 10,
                "long_break_after": 3,
                "long_break_duration": 15,
                "num_lessons": 6
            },
            "shift2": {
                "first_lesson_time": "14:00",
                "lesson_duration": 45,
                "break_duration": 10,
                "long_break_after": 2,
                "long_break_duration": 15,
                "num_lessons": 6
            },
            "short": {
                "first_lesson_time": "08:30",
                "lesson_duration": 40,
                "break_duration": 5,
                "long_break_after": 2,
                "long_break_duration": 10,
                "num_lessons": 5
            },
            "university": {
                "first_lesson_time": "08:30",
                "lesson_duration": 90,
                "break_duration": 10,
                "long_break_after": 2,
                "long_break_duration": 20,
                "num_lessons": 4
            }
        }
        
        if template_key in templates:
            template = templates[template_key]
            
            self.first_lesson_edit.setTime(QTime.fromString(template["first_lesson_time"], "HH:mm"))
            self.lesson_duration_spin.setValue(template["lesson_duration"])
            self.break_duration_spin.setValue(template["break_duration"])
            self.long_break_after_spin.setValue(template["long_break_after"])
            self.long_break_duration_spin.setValue(template["long_break_duration"])
            self.num_lessons_spin.setValue(template["num_lessons"])
            
            # Очищаем пользовательское расписание если не custom
            if template_key != "custom":
                self.clear_custom_schedule()
            
            QMessageBox.information(self, "Шаблон применен", 
                                  f"Шаблон '{self.template_combo.currentText()}' применен успешно!")
    
    def add_custom_lesson(self):
        """Добавление пользовательского урока"""
        row = self.custom_table.rowCount()
        self.custom_table.insertRow(row)
        
        # Чекбокс активности
        check_widget = QWidget()
        check_layout = QHBoxLayout(check_widget)
        check_layout.setAlignment(Qt.AlignCenter)
        check_layout.setContentsMargins(0, 0, 0, 0)
        
        checkbox = QCheckBox()
        checkbox.setChecked(True)
        check_layout.addWidget(checkbox)
        check_widget.setLayout(check_layout)
        
        self.custom_table.setCellWidget(row, 0, check_widget)
        
        # Название
        self.custom_table.setItem(row, 1, QTableWidgetItem(f"Урок {row + 1}"))
        
        # Время начала (по умолчанию)
        time_start = QTimeEdit()
        time_start.setDisplayFormat("HH:mm")
        time_start.setTime(QTime(8, 30))
        self.custom_table.setCellWidget(row, 2, time_start)
        
        # Время окончания
        time_end = QTimeEdit()
        time_end.setDisplayFormat("HH:mm")
        time_end.setTime(QTime(9, 15))
        self.custom_table.setCellWidget(row, 3, time_end)
        
        # Меняем тип на custom
        index = self.template_combo.findData("custom")
        if index >= 0:
            self.template_combo.setCurrentIndex(index)
    
    def remove_custom_lesson(self):
        """Удаление пользовательского урока"""
        current_row = self.custom_table.currentRow()
        if current_row >= 0:
            self.custom_table.removeRow(current_row)
    
    def clear_custom_schedule(self):
        """Очистка пользовательского расписания"""
        self.custom_table.setRowCount(0)
    
    def add_exclude_date(self):
        """Добавление исключенной даты"""
        date = self.exclude_date_edit.date().toString("yyyy-MM-dd")
        
        # Проверяем, нет ли уже такой даты
        items = [self.exclude_list.item(i).text() for i in range(self.exclude_list.count())]
        if date not in items:
            self.exclude_list.addItem(date)
    
    def remove_exclude_date(self):
        """Удаление исключенной даты"""
        current_item = self.exclude_list.currentItem()
        if current_item:
            row = self.exclude_list.row(current_item)
            self.exclude_list.takeItem(row)
    
    def browse_sound_file(self):
        """Выбор звукового файла"""
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Выберите звуковой файл", "",
            "Audio Files (*.wav *.mp3 *.ogg);;All Files (*.*)"
        )
        
        if file_name:
            self.sound_file_edit.setText(file_name)
    
    def test_sound(self):
        """Тестирование звука"""
        sound_file = self.sound_file_edit.text()
        if self.schedule_manager.sound_player.play(sound_file):
            QMessageBox.information(self, "Тест", "Звук воспроизводится")
        else:
            QMessageBox.warning(self, "Ошибка", "Не удалось воспроизвести звук")
    
    def test_notification(self):
        """Тестирование уведомления"""
        self.notification = NotificationWindow("Тест", "Это тестовое уведомление!", self)
        self.notification.show()
    
    def apply_theme(self):
        """Применение текущей темы"""
        theme = self.schedule_manager.config.get("theme", "light")
        
        if theme == "dark":
            dark_style = """
                QMainWindow, QDialog, QWidget {
                    background-color: #2b2b2b;
                    color: #ffffff;
                }
                QGroupBox {
                    border: 1px solid #555;
                    border-radius: 5px;
                    margin-top: 10px;
                    padding-top: 10px;
                    background-color: #333;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    left: 10px;
                    padding: 0 5px;
                }
                QPushButton {
                    background-color: #555;
                    color: white;
                    border: 1px solid #666;
                    padding: 5px 10px;
                    border-radius: 3px;
                }
                QPushButton:hover {
                    background-color: #666;
                }
                QLineEdit, QComboBox, QSpinBox, QTimeEdit, QListWidget, QTableWidget {
                    background-color: #333;
                    color: white;
                    border: 1px solid #555;
                    padding: 3px;
                }
            """
            self.setStyleSheet(dark_style)
        elif theme == "light":
            self.setStyleSheet("")  # Сброс на стандартную светлую тему
    
    def apply_selected_theme(self):
        """Применение выбранной темы"""
        self.apply_theme()

class MainApplication(QApplication):
    """Главное приложение"""
    def __init__(self, argv):
        self.timer = QTimer()
        self.timer.timeout.connect(schedule.run_pending)
        self.timer.start(1000)
        
        super().__init__(argv)
        self.setQuitOnLastWindowClosed(False)
        
        # Инициализация менеджера расписания
        self.schedule_manager = ScheduleManager()
        
        # Создаем иконку в трее
        self.tray_icon = SystemTrayIcon(self)
        self.tray_icon.show()
        
        # Подключаем сигналы
        self.schedule_manager.bell_triggered.connect(self.on_bell_triggered)
        self.schedule_manager.warning_triggered.connect(self.on_warning_triggered)
        
        # Устанавливаем начальное расписание
        self.schedule_manager.setup_schedule()
        
        # Окна
        self.schedule_viewer = None
        self.editor_window = None
        
        # Показываем уведомление о запуске
        self.show_startup_notification()
    
    def show_startup_notification(self):
        """Показ уведомления о запуске"""
        schedule_count = len(self.schedule_manager.current_schedule)
        if schedule_count > 0:
            self.tray_icon.showMessage(
                "Школьный звонок запущен",
                f"Расписание на сегодня: {schedule_count} уроков",
                QSystemTrayIcon.Information,
                3000
            )
    
    def on_bell_triggered(self, lesson_name, bell_type):
        """Обработка звонка"""
        if bell_type == "end":
            message = f"Урок '{lesson_name}' закончился!"
            sound_file = self.schedule_manager.config.get("sound_file", "bell.wav")
            
            if self.schedule_manager.config.get("enable_sound", True):
                self.schedule_manager.sound_player.play(sound_file)
            
            if self.schedule_manager.config.get("enable_notifications", True):
                self.notification = NotificationWindow("🔔 Звонок!", message)
                self.notification.show()
        
        self.schedule_manager.log(f"Звонок: {lesson_name} ({bell_type})")
    
    def on_warning_triggered(self, lesson_name, minutes_left):
        """Обработка предупреждения"""
        message = f"Урок '{lesson_name}' закончится через {minutes_left} минут!"
        
        if self.schedule_manager.config.get("enable_notifications", True):
            self.notification = NotificationWindow("⏰ Скоро звонок", message)
            self.notification.show()
        
        self.schedule_manager.log(f"Предупреждение: {lesson_name} за {minutes_left} мин")
    
    def show_schedule(self):
        """Показать окно расписания"""
        if not self.schedule_viewer:
            self.schedule_viewer = ScheduleViewer(self.schedule_manager)
        
        self.schedule_viewer.update_schedule()
        self.schedule_viewer.show()
        self.schedule_viewer.raise_()
        self.schedule_viewer.activateWindow()
    
    def show_editor(self):
        """Показать окно редактора"""
        if not self.editor_window:
            self.editor_window = ScheduleEditor(self.schedule_manager)
        
        self.editor_window.show()
        self.editor_window.raise_()
        self.editor_window.activateWindow()
    
    def test_bell(self):
        """Тестовый звонок"""
        if self.schedule_manager.play_test_sound():
            self.notification = NotificationWindow("Тест", "Тестовый звонок!")
            self.notification.show()
    
    def quit_app(self):
        """Выход из приложения"""
        self.schedule_manager.log("Приложение завершено")
        self.quit()

def main():
    """Точка входа"""
    app = MainApplication(sys.argv)
    
    # Проверяем наличие звукового файла
    if not os.path.exists("bell.wav"):
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle("Информация")
        msg.setText("Файл bell.wav не найден!\n\nДля использования своего звонка:\n1. Найдите звук школьного звонка\n2. Сохраните как bell.wav в папке с программой\n3. Или укажите свой файл в настройках")
        msg.setStandardButtons(QMessageBox.Ok)
        msg.exec_()
    
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()