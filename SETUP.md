# 📖 SETUP.md — Подробная инструкция по установке

## Требования

- **Python 3.8 или новее** (проверить: `python --version` или `python3 --version`)
- **pip** (обычно идёт вместе с Python)
- **Git** (для работы с ветками)
- Операционная система: Windows / macOS / Linux

---

## Шаг 1 — Скачать проект

**Вариант А — Разархивировать ZIP:**
1. Скачайте файл `securenotes.zip`
2. Разархивируйте в удобное место (например Рабочий стол)
3. Откройте папку `securenotes` в VS Code:  
   `File → Open Folder → выбрать папку securenotes`

**Вариант Б — Git clone (если проект на GitHub):**
```bash
git clone https://github.com/ВАШ_ЛОГИН/securenotes.git
cd securenotes
```

---

## Шаг 2 — Открыть терминал в VS Code

- Windows: `Ctrl + ~` (тильда)  
- macOS: `Ctrl + ~` или `Cmd + J`
- Или через меню: `Terminal → New Terminal`

Убедитесь что терминал открылся **внутри папки проекта**.  
Должно быть что-то вроде: `C:\Users\Вася\Desktop\securenotes>`

---

## Шаг 3 — Установить зависимости

```bash
pip install -r requirements.txt
```

Если команда `pip` не найдена — попробуйте:
```bash
pip3 install -r requirements.txt
```

Или:
```bash
python -m pip install -r requirements.txt
```

Дождитесь сообщения `Successfully installed flask ...`

---

## Шаг 4 — Запустить уязвимую версию

```bash
python app.py
```

Если `python` не найден — попробуйте `python3 app.py`

Вы увидите в терминале:
```
* Running on http://127.0.0.1:5000
* Debug mode: on
```

Откройте браузер и перейдите на: **http://127.0.0.1:5000**

---

## Шаг 5 — Проверить что работает

1. Нажмите **Регистрация** — зарегистрируйте пользователя
2. Или войдите как `alice` / `password`
3. Создайте заметку — нажмите **+ Новая заметка**
4. Попробуйте поиск

Всё работает? Отлично! Идём дальше.

---

## Шаг 6 — Запустить эксплойты

**Откройте второй терминал** (нажмите `+` рядом с терминалом в VS Code).

В новом терминале:
```bash
python exploits/exploit_all.py
```

Скрипт пройдётся по всем 6 уязвимостям и покажет результат каждой атаки.  
Первый терминал с `app.py` должен оставаться запущенным!

---

## Шаг 7 — Запустить исправленную версию

Остановите уязвимую версию: нажмите `Ctrl+C` в первом терминале.

Запустите исправленную:
```bash
python app_fixed.py
```

Приложение теперь на: **http://127.0.0.1:5001**

Попробуйте те же атаки — они больше не работают.

---

## Шаг 8 — Настроить Git (для сдачи)

```bash
# Инициализировать репозиторий
git init

# Добавить все файлы
git add .

# Первый коммит (уязвимая версия)
git commit -m "feat: initial vulnerable version of SecureNotes"

# Переименовать ветку в vulnerable
git branch -M vulnerable

# Создать ветку fixed
git checkout -b fixed

# Зафиксировать исправления
git add app_fixed.py
git commit -m "fix: all 6 vulnerabilities patched in app_fixed.py"
```

**Посмотреть историю коммитов:**
```bash
git log --oneline
```

---

## Возможные проблемы и решения

### ❌ "pip не является внутренней командой" (Windows)
```bash
python -m pip install -r requirements.txt
```

### ❌ "No module named flask"
```bash
pip install flask requests
```

### ❌ Порт 5000 занят
Откройте `app.py` и измените последнюю строку:
```python
app.run(debug=True, host="0.0.0.0", port=5050)  # другой порт
```

### ❌ "python не найден" на macOS/Linux
```bash
python3 app.py
pip3 install -r requirements.txt
```

### ❌ База данных не создаётся
Убедитесь что запускаете из папки проекта, а не из другого места.

---

## Структура базы данных

Файл `securenotes.db` создаётся автоматически при первом запуске.  
Чтобы сбросить базу к начальному состоянию:
```bash
# Windows
del securenotes.db

# macOS / Linux
rm securenotes.db
```
Потом снова запустите `python app.py` — база пересоздастся.

---

## Проверка установки

Если всё сделано правильно, вы должны видеть:

✅ Сайт открывается на http://127.0.0.1:5000  
✅ Можно войти как alice / password  
✅ Скрипт `exploit_all.py` показывает успешные атаки  
✅ Исправленная версия на :5001 отвергает те же атаки  
