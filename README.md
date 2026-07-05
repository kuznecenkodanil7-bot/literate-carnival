# Протокол: Собеседник — Desktop Prototype

Это не браузерная версия, а отдельный desktop-прототип игры на **Python + Pygame**.
GitHub Actions собирает проект в Windows `.exe` через PyInstaller.

## Что уже есть в прототипе

- Главное меню.
- Консольный пролог с Оператором.
- Ложные выборы и сохранение памяти Оператора.
- Основная игровая фаза в медицинском комплексе.
- Управление персонажем: `WASD`.
- Взгляд мышью: Силуэт стоит, пока игрок смотрит на него.
- Таблетки: чистые и грязные.
- Телефоны: звонки, вопросы, штраф за пропуск или ошибку.
- Тёмный Силуэт: приближается после ошибок.
- Сохранение памяти в `%USERPROFILE%\.protocol_sobesednik\memory.json`.

## Управление

- `WASD` / стрелки — движение.
- Мышь — направление взгляда.
- `E` — взаимодействие с телефоном или таблеткой.
- `1`, `2`, `3` — ответы на телефонный вопрос.
- `ESC` — вернуться в меню из основной игры.
- `Пробел` — ускорить текст в консольном прологе.

## Локальный запуск

Установи Python 3.11+.

```bash
pip install -r requirements.txt
python main.py
```

На Windows можно запустить:

```text
run_dev.bat
```

## Локальная сборка EXE

```bash
pip install -r requirements.txt
pyinstaller --noconsole --onefile --name ProtocolSobesednik main.py
```

После сборки файл будет здесь:

```text
dist/ProtocolSobesednik.exe
```

Также можно запустить:

```text
build_local.bat
```

## Сборка через GitHub

1. Создай новый репозиторий на GitHub.
2. Загрузи все файлы проекта в репозиторий.
3. Убедись, что workflow лежит здесь:

```text
.github/workflows/main.yml
```

4. Сделай commit в ветку `main`.
5. Открой вкладку **Actions**.
6. Запусти workflow **Build Desktop Game** или дождись автоматического запуска.
7. После завершения открой run и скачай artifact:

```text
ProtocolSobesednik-Windows
```

Внутри будет архив `ProtocolSobesednik-Windows.zip`, а в нём — `ProtocolSobesednik.exe`.

## Структура проекта

```text
protocol_sobesednik_desktop/
├─ main.py
├─ requirements.txt
├─ README.md
├─ run_dev.bat
├─ build_local.bat
├─ .gitignore
└─ .github/
   └─ workflows/
      └─ main.yml
```

## Дальше можно улучшить

- Добавить реальные 3D/2D ассеты.
- Сделать отдельные уровни комплекса.
- Добавить звуки телефона, статики, шагов.
- Добавить полноценные концовки.
- Перенести проект на Godot или Unity, если нужна полноценная коммерческая игра.
