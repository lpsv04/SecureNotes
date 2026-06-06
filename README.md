# 🔐 SecureNotes — Личная кибер-лаборатория

**SecureNotes** — учебный проект по кибербезопасности.  
Веб-приложение для заметок с намеренными уязвимостями для демонстрации атак и их устранения.

> ⚠️ **ВНИМАНИЕ:** Код содержит намеренные уязвимости. Использовать ТОЛЬКО в учебной среде. Не деплоить в интернет!

---

## 📁 Структура проекта

```
securenotes/
├── app.py                  ← Уязвимая версия (ветка: vulnerable)
├── app_fixed.py            ← Исправленная версия (ветка: fixed)
├── requirements.txt        ← Зависимости Python
├── Dockerfile              ← Запуск через Docker (опционально)
├── README.md               ← Этот файл
├── PENTEST_REPORT.md       ← Полный отчёт пентестера
├── SETUP.md                ← Подробная инструкция по установке
├── templates/              ← HTML-шаблоны
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── view_note.html
│   ├── new_note.html
│   ├── search.html
│   ├── upload.html
│   └── profile.html
└── exploits/
    └── exploit_all.py      ← Скрипты эксплуатации всех уязвимостей
```

---

## 🚀 Быстрый старт

### 1. Установить зависимости
```bash
pip install -r requirements.txt
```

### 2. Запустить уязвимую версию
```bash
python app.py
```
Открыть в браузере: **http://127.0.0.1:5000**

### 3. Запустить эксплойты (в отдельном терминале)
```bash
python exploits/exploit_all.py
```

### 4. Запустить исправленную версию
```bash
python app_fixed.py
```
Открыть в браузере: **http://127.0.0.1:5001**

---

## 👤 Тестовые пользователи

| Логин | Пароль   | Роль  |
|-------|----------|-------|
| admin | admin123 | admin |
| alice | password | user  |
| bob   | 123456   | user  |

---

## 🐛 Найденные уязвимости

| # | Уязвимость | Класс | Критичность |
|---|-----------|-------|-------------|
| 1 | SQL Injection в /login и /search | CWE-89 | 🔴 Critical |
| 2 | IDOR — чтение чужих заметок | CWE-639 | 🟠 High |
| 3 | Stored XSS в содержимом заметок | CWE-79 | 🟠 High |
| 4 | Слабый хеш MD5 без соли | CWE-916 | 🟠 High |
| 5 | Отсутствие Rate Limiting (брутфорс) | CWE-307 | 🟡 Medium |
| 6 | Path Traversal при загрузке файла | CWE-22 | 🔴 Critical |

Подробности — в файле **PENTEST_REPORT.md**

---

## 🌿 Ветки Git

```bash
git checkout vulnerable   # дырявая версия (app.py)
git checkout fixed        # исправленная версия (app_fixed.py)
```

---

## 🐳 Запуск через Docker (опционально)

```bash
docker build -t securenotes .
docker run -p 5000:5000 securenotes
```

---

## ⚠️ Этика

- Атакуем **только своё** приложение
- Все эксплойты — **только локально**
- Код только для **образовательных целей**
