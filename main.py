"""
Протокол: Собеседник — desktop prototype
Python + Pygame. Собирается в .exe через GitHub Actions / PyInstaller.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import time
from pathlib import Path
from typing import Callable, Optional

try:
    import pygame
except ImportError as exc:
    print("Pygame не установлен. Выполни: pip install -r requirements.txt")
    raise exc

WIDTH, HEIGHT = 1080, 720
FPS = 60
SAVE_DIR = Path.home() / ".protocol_sobesednik"
SAVE_FILE = SAVE_DIR / "memory.json"

BG = (5, 7, 7)
GREEN = (70, 255, 120)
DARK_GREEN = (14, 55, 32)
RED = (255, 65, 65)
AMBER = (255, 195, 80)
WHITE = (225, 235, 230)
MUTED = (110, 150, 130)
BLACK = (0, 0, 0)
BLUE = (90, 180, 255)
PURPLE = (180, 110, 255)


def load_memory() -> dict:
    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    if SAVE_FILE.exists():
        try:
            return json.loads(SAVE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_memory(data: dict) -> None:
    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    SAVE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def reset_memory() -> None:
    if SAVE_FILE.exists():
        SAVE_FILE.unlink()


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def distance(a: pygame.Vector2, b: pygame.Vector2) -> float:
    return (a - b).length()


def resource_path(relative: str) -> str:
    """Поддержка PyInstaller."""
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative)


class Fonts:
    def __init__(self) -> None:
        self.cache: dict[tuple[int, bool], pygame.font.Font] = {}
        self.font_path = self._find_font()

    def _find_font(self) -> Optional[str]:
        names = ["segoeui", "arial", "dejavusans", "freesans", "tahoma"]
        for name in names:
            path = pygame.font.match_font(name)
            if path:
                return path
        return None

    def get(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        if key not in self.cache:
            if self.font_path:
                font = pygame.font.Font(self.font_path, size)
            else:
                font = pygame.font.SysFont(None, size)
            font.set_bold(bold)
            self.cache[key] = font
        return self.cache[key]


class Button:
    def __init__(self, rect: pygame.Rect, text: str, action: Callable[[], None], danger: bool = False) -> None:
        self.rect = rect
        self.text = text
        self.action = action
        self.danger = danger
        self.hover = False

    def draw(self, screen: pygame.Surface, fonts: Fonts) -> None:
        mouse = pygame.mouse.get_pos()
        self.hover = self.rect.collidepoint(mouse)
        fill = (12, 35, 25) if not self.danger else (45, 15, 15)
        border = GREEN if not self.danger else RED
        if self.hover:
            fill = (22, 70, 44) if not self.danger else (80, 25, 25)
        pygame.draw.rect(screen, fill, self.rect, border_radius=6)
        pygame.draw.rect(screen, border, self.rect, 2, border_radius=6)
        label = fonts.get(21, True).render(self.text, True, WHITE)
        screen.blit(label, label.get_rect(center=self.rect.center))

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.action()
                return True
        return False


class TerminalBuffer:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.queue: list[tuple[str, float]] = []
        self.current = ""
        self.current_full = ""
        self.char_index = 0
        self.char_timer = 0.0
        self.delay_timer = 0.0
        self.speed = 0.018
        self.finished_callback: Optional[Callable[[], None]] = None

    def clear(self) -> None:
        self.lines.clear()
        self.queue.clear()
        self.current = ""
        self.current_full = ""
        self.char_index = 0
        self.delay_timer = 0.0
        self.finished_callback = None

    def push(self, lines: list[str], callback: Optional[Callable[[], None]] = None) -> None:
        for line in lines:
            delay = 0.18
            if line.startswith("[ПАУЗА"):
                delay = 0.7
            self.queue.append((line, delay))
        self.finished_callback = callback
        if not self.current_full and self.queue:
            self._next_line()

    def _next_line(self) -> None:
        if self.current_full:
            self.lines.append(self.current_full)
        if self.queue:
            self.current_full, self.delay_timer = self.queue.pop(0)
            self.current = ""
            self.char_index = 0
            self.char_timer = 0.0
        else:
            self.current_full = ""
            self.current = ""
            cb = self.finished_callback
            self.finished_callback = None
            if cb:
                cb()

    def skip(self) -> None:
        if self.current_full:
            self.current = self.current_full
            self.char_index = len(self.current_full)
        while self.queue:
            line, _ = self.queue.pop(0)
            self.lines.append(self.current or self.current_full)
            self.current = ""
            self.current_full = line
            self.current = line
            self.char_index = len(line)
        if self.current_full:
            self.lines.append(self.current_full)
        self.current = ""
        self.current_full = ""
        cb = self.finished_callback
        self.finished_callback = None
        if cb:
            cb()

    def update(self, dt: float) -> None:
        if not self.current_full:
            return
        if self.delay_timer > 0:
            self.delay_timer -= dt
            return
        self.char_timer += dt
        while self.char_timer >= self.speed and self.char_index < len(self.current_full):
            self.current += self.current_full[self.char_index]
            self.char_index += 1
            self.char_timer -= self.speed
        if self.char_index >= len(self.current_full):
            # небольшая пауза между строками
            if self.char_timer > 0.12:
                self._next_line()

    def draw(self, screen: pygame.Surface, fonts: Fonts, area: pygame.Rect) -> None:
        pygame.draw.rect(screen, (1, 10, 5), area, border_radius=8)
        pygame.draw.rect(screen, DARK_GREEN, area, 2, border_radius=8)
        font = fonts.get(22)
        small = fonts.get(17)
        y = area.y + 20
        visible_lines = self.lines[-21:]
        for line in visible_lines:
            for wrapped in wrap_line(line, font, area.width - 36):
                surf = font.render(wrapped, True, GREEN if not wrapped.startswith(">>>") else AMBER)
                screen.blit(surf, (area.x + 18, y))
                y += 28
        if self.current:
            cursor = "_" if int(time.time() * 2) % 2 == 0 else " "
            for wrapped in wrap_line(self.current + cursor, font, area.width - 36):
                surf = font.render(wrapped, True, GREEN)
                screen.blit(surf, (area.x + 18, y))
                y += 28
        hint = small.render("ЛКМ — выбор  |  ПРОБЕЛ — ускорить текст", True, MUTED)
        screen.blit(hint, (area.x + 18, area.bottom - 28))


def wrap_line(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    if not text:
        return [""]
    words = text.split(" ")
    lines: list[str] = []
    current = ""
    for word in words:
        test = word if not current else current + " " + word
        if font.size(test)[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


class Prologue:
    def __init__(self, app: "GameApp") -> None:
        self.app = app
        self.buffer = TerminalBuffer()
        self.buttons: list[Button] = []
        self.node = 0
        self.choices_enabled = False
        self.refusal_count = 0
        self.flags = {
            "tone": "unknown",
            "accepted_pill": False,
            "forced_start": False,
            "saw_silhouette": False,
            "refusals": 0,
        }
        self.glitch = 0.0
        self.start()

    def start(self) -> None:
        prev_deaths = self.app.memory.get("deaths", 0)
        intro = [
            ">>> УСТАНОВЛЕНО СОЕДИНЕНИЕ С: ПОДОПЫТНЫЙ_#042",
            ">>> ВРЕМЯ СЕАНСА: НЕ ОПРЕДЕЛЕНО",
            ">>> СТАТУС: ПЕРВИЧНЫЙ КОНТАКТ",
            "",
            "Оператор: Привет.",
            "Оператор: Я вижу, что ты запустил эту программу.",
        ]
        if prev_deaths:
            intro += [
                f"Оператор: Ты уже закрывал сеанс {prev_deaths} раз.",
                "Оператор: Я всё помню.",
            ]
        intro += ["Оператор: Ты один?"]
        self.buffer.push(intro, lambda: self.show_choices(0))

    def show_choices(self, node: int) -> None:
        self.node = node
        self.choices_enabled = True
        self.buttons.clear()
        bx = 90
        by = HEIGHT - 150
        bw = WIDTH - 180
        bh = 42
        gap = 12
        choices: list[tuple[str, Callable[[], None], bool]] = []
        if node == 0:
            choices = [
                ("Кто ты? Как ты меня нашёл?", lambda: self.pick_tone("aggressive"), False),
                ("Откуда ты знаешь, что я один? Ты меня видишь?", lambda: self.pick_tone("suspicious"), False),
                ("Да... я один. Что тебе нужно?", lambda: self.pick_tone("passive"), False),
            ]
        elif node == 1:
            choices = [
                ("Я запустил игру. Это всё.", lambda: self.memory_question("game"), False),
                ("Я не помню. Где я?", lambda: self.memory_question("where"), False),
                ("Пожалуйста, просто скажи, что происходит.", lambda: self.memory_question("please"), False),
            ]
        elif node == 2:
            choices = [
                ("Таблетка. Ты хочешь, чтобы я её принял?", lambda: self.pill_question("direct"), False),
                ("Это ловушка. Ничего не принимаю.", lambda: self.pill_question("trap"), False),
                ("Я... не знаю. Страшно.", lambda: self.pill_question("fear"), False),
            ]
        elif node == 3:
            choices = [
                ("Да. И я ненавижу это.", lambda: self.control_question("hate"), False),
                ("Ты манипулируешь мной. Я это вижу.", lambda: self.control_question("manipulation"), False),
                ("Да... я не понимаю, что происходит.", lambda: self.control_question("confused"), False),
            ]
        elif node == 4:
            choices = [
                ("Я ГОТОВ", self.accept, False),
                ("Нет. Я не готов.", self.refuse, True),
                ("Что будет, если я откажусь?", self.evade, False),
            ]
        for i, (label, action, danger) in enumerate(choices):
            self.buttons.append(Button(pygame.Rect(bx, by + i * (bh + gap), bw, bh), label, action, danger))

    def hide_choices(self) -> None:
        self.choices_enabled = False
        self.buttons.clear()

    def pick_tone(self, tone: str) -> None:
        self.hide_choices()
        self.flags["tone"] = tone
        if tone == "aggressive":
            lines = [
                "Оператор: Интересно.",
                "Оператор: Первый вопрос — о моей личности.",
                "Оператор: Второй — о том, как я тебя нашёл.",
                "Оператор: Ты уже чувствуешь угрозу. Это хорошо.",
                ">>> ФЛАГ УСТАНОВЛЕН: ТОН_АГРЕССИВНЫЙ",
                ">>> ВЛИЯНИЕ: таблеток в основной игре будет меньше.",
            ]
        elif tone == "suspicious":
            lines = [
                "Оператор: Ты задаёшь правильные вопросы.",
                "Оператор: Это радует.",
                "Оператор: Но ответы — не всегда то, что ты хочешь услышать.",
                "Оператор: Я вижу то, что нужно видеть.",
                ">>> ФЛАГ УСТАНОВЛЕН: ТОН_ПОДОЗРИТЕЛЬНЫЙ",
                ">>> ВЛИЯНИЕ: вопросы по телефону будут сложнее.",
            ]
        else:
            lines = [
                "Оператор: Честность.",
                "Оператор: Редкое качество.",
                "Оператор: Или... страх маскируется под честность?",
                "Оператор: Неважно. Главное — ты здесь. И ты один.",
                ">>> ФЛАГ УСТАНОВЛЕН: ТОН_ПАССИВНЫЙ",
                ">>> ВЛИЯНИЕ: Силуэт появится быстрее.",
            ]
        lines += [
            "",
            "Оператор: Давай уточним кое-что.",
            "Оператор: Ты помнишь, как сюда попал?",
        ]
        self.buffer.push(lines, lambda: self.show_choices(1))

    def memory_question(self, answer: str) -> None:
        self.hide_choices()
        if answer == "game":
            lines = [
                "Оператор: \"Игра\". Интересное слово.",
                "Оператор: Ты думаешь, это развлечение?",
                "Оператор: Когда ты в последний раз проверял процессы в системе?",
                "Оператор: Я не из той папки, которую ты открыл.",
            ]
        elif answer == "where":
            lines = [
                "Оператор: Ты не помнишь.",
                "Оператор: Это... ожидаемо.",
                "Оператор: Ты в Месте. Пока не важно, каком.",
                "Оператор: Важно, что выход — не туда, куда ты думаешь.",
            ]
        else:
            lines = [
                "Оператор: \"Пожалуйста\".",
                "Оператор: Вежливость перед лицом неизвестности.",
                "Оператор: Трогательно.",
                "Оператор: Происходит то, что должно было произойти.",
            ]
        lines += [
            "",
            "Оператор: Слушай внимательно.",
            "Оператор: Ты чувствуешь, что что-то не так.",
            "Оператор: Но чувство — не лекарство.",
            "Оператор: А лекарство — вот оно.",
            "[НА ЭКРАНЕ ПОЯВЛЯЕТСЯ СИМВОЛ ТАБЛЕТКИ]",
            "Оператор: Ты знаешь, что это?",
        ]
        self.buffer.push(lines, lambda: self.show_choices(2))

    def pill_question(self, answer: str) -> None:
        self.hide_choices()
        if answer == "direct":
            lines = [
                "Оператор: Прямолинейность.",
                "Оператор: Да. Это таблетка.",
                "Оператор: И да, я хочу, чтобы ты её принял.",
            ]
        elif answer == "trap":
            lines = [
                "Оператор: Ловушка.",
                "Оператор: Ты думаешь, я бы потратил столько времени на ловушку?",
                "Оператор: Если бы хотел навредить — уже бы навредил.",
                "Оператор: Нет. Это не ловушка. Это протокол.",
            ]
        else:
            lines = [
                "Оператор: Страшно.",
                "Оператор: Это честно. Это правильно.",
                "Оператор: Страх — это механизм выживания.",
                "Оператор: Но здесь он мешает.",
                "Оператор: Таблетка поможет. Таблетка всегда помогает.",
            ]
        lines += [
            "",
            "Оператор: Давай проверим кое-что.",
            "Оператор: Посмотри на свои руки.",
            "Оператор: ...",
            "Оператор: Ты посмотрел?",
            "Оператор: Теперь скажи мне:",
            "Оператор: Ты чувствуешь, что теряешь контроль?",
        ]
        self.buffer.push(lines, lambda: self.show_choices(3))

    def control_question(self, answer: str) -> None:
        self.hide_choices()
        if answer == "hate":
            lines = [
                "Оператор: Ненависть — это тоже контроль.",
                "Оператор: Слабый, но контроль.",
                "Оператор: Я предлагаю другой.",
            ]
        elif answer == "manipulation":
            lines = [
                "Оператор: Вижу — не значит понимаешь.",
                "Оператор: Но попытка заслуживает уважения.",
                "Оператор: Позволь мне предложить кое-что.",
            ]
        else:
            lines = [
                "Оператор: Непонимание — первый шаг.",
                "Оператор: Шаг к чему? Спросишь ты.",
                "Оператор: К принятию.",
                "Оператор: К таблетке.",
            ]
        tone = self.flags["tone"]
        if tone == "aggressive":
            tone_line = "Оператор: Ты боролся. Хорошо. Но борьба утомляет."
        elif tone == "suspicious":
            tone_line = "Оператор: Ты анализировал. Хорошо. Но анализ не лечит."
        else:
            tone_line = "Оператор: Ты ждал. Хорошо. Но ожидание — не выход."
        lines += [
            "",
            "Оператор: Мы говорим уже несколько минут.",
            "Оператор: Ты заметил? Время течёт иначе здесь.",
            tone_line,
            "Оператор: Я предлагаю тебе выбор.",
            "Оператор: Последний в этой... игре.",
            "",
            "Оператор: Ты готов принять таблетку?",
            "Оператор: Скажи: Я ГОТОВ.",
        ]
        self.buffer.push(lines, lambda: self.show_choices(4))

    def accept(self) -> None:
        self.hide_choices()
        self.flags["accepted_pill"] = True
        lines = [
            "Оператор: ...",
            "Оператор: Хорошо.",
            "Оператор: Очень хорошо.",
            "[ЭКРАН НАЧИНАЕТ МЕРЦАТЬ ВСЁ ЧАЩЕ]",
            "[ЗВУК СТАТИКИ НАРАСТАЕТ]",
            "Оператор: Сеанс начинается.",
            "Оператор: Не паникуй.",
            "Оператор: Ты почувствуешь... лёгкость.",
            ">>> КОНСОЛЬ ЗАКРЫВАЕТСЯ",
            ">>> ЗАГРУЗКА ОСНОВНОЙ ИГРЫ",
        ]
        self.buffer.push(lines, self.start_survival)

    def refuse(self) -> None:
        self.hide_choices()
        self.refusal_count += 1
        self.flags["refusals"] = self.refusal_count
        self.glitch = 1.0
        if self.refusal_count >= 3:
            self.flags["forced_start"] = True
            lines = [
                "Оператор: Ты думаешь, у тебя есть выбор?",
                "[ЭКРАН ГАСНЕТ]",
                "Оператор: [ШЁПОТОМ] Всегда был только один путь.",
                ">>> КОНСОЛЬ ПРИНУДИТЕЛЬНО ЗАКРЫВАЕТСЯ",
                ">>> ЗАГРУЗКА ОСНОВНОЙ ИГРЫ",
                ">>> ФЛАГ: ПРИНУДИТЕЛЬНЫЙ_СТАРТ = true",
            ]
            self.buffer.push(lines, self.start_survival)
        else:
            lines = [
                "Оператор: ...",
                "Оператор: Я ожидал этого.",
                "[ЭКРАН МЕРЦАЕТ КРАСНЫМ]",
                "Оператор: Но отказ — тоже выбор.",
                "Оператор: И у каждого выбора — последствия.",
                "Оператор: Давай попробуем ещё раз.",
                f">>> ОТКАЗОВ: {self.refusal_count}/3",
                "Оператор: Ты готов принять таблетку?",
            ]
            self.buffer.push(lines, lambda: self.show_choices(4))

    def evade(self) -> None:
        self.hide_choices()
        self.flags["saw_silhouette"] = True
        self.glitch = 0.8
        lines = [
            "Оператор: Уклонение.",
            "Оператор: Классическая защитная реакция.",
            "Оператор: Ты хочешь знать последствия, не принимая решения.",
            "Оператор: Ладно. Я покажу.",
            "[НА МИГ ПОЯВЛЯЕТСЯ ТЁМНЫЙ КОРИДОР]",
            "[В ДАЛИ СТОИТ ЧЁРНАЯ ФИГУРА]",
            "Оператор: Это — один из вариантов.",
            "Оператор: Но не единственный.",
            ">>> ФЛАГ: ВИДЕЛ_СИЛУЭТ_В_ПРОЛОГЕ = true",
            "Оператор: Теперь скажи мне.",
            "Оператор: Ты готов принять таблетку?",
        ]
        self.buffer.push(lines, lambda: self.show_choices(4))

    def start_survival(self) -> None:
        memory = self.app.memory
        memory.update(self.flags)
        memory["last_session"] = int(time.time())
        save_memory(memory)
        self.app.memory = memory
        self.app.start_survival()

    def update(self, dt: float) -> None:
        self.buffer.update(dt)
        self.glitch = max(0.0, self.glitch - dt * 0.7)

    def draw(self, screen: pygame.Surface, fonts: Fonts) -> None:
        screen.fill(BG)
        draw_scanlines(screen, 40)
        title = fonts.get(34, True).render("ПРОТОКОЛ: СОБЕСЕДНИК", True, GREEN)
        screen.blit(title, (70, 28))
        subtitle = fonts.get(18).render("Консольный сеанс / false choice protocol", True, MUTED)
        screen.blit(subtitle, (72, 67))
        self.buffer.draw(screen, fonts, pygame.Rect(70, 100, WIDTH - 140, HEIGHT - 285))
        for button in self.buttons:
            button.draw(screen, fonts)
        if self.glitch > 0:
            draw_glitch(screen, self.glitch)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            self.buffer.skip()
        for button in list(self.buttons):
            if button.handle_event(event):
                break


class SurvivalGame:
    def __init__(self, app: "GameApp") -> None:
        self.app = app
        self.memory = app.memory
        self.player = pygame.Vector2(160, 160)
        self.player_radius = 13
        self.speed = 175.0
        self.walls = self.build_walls()
        self.phones = [pygame.Vector2(865, 136), pygame.Vector2(536, 580), pygame.Vector2(195, 520), pygame.Vector2(870, 505)]
        self.pills: list[dict] = []
        self.spawn_initial_pills()
        self.base_timer = 82.0
        if self.memory.get("accepted_pill"):
            self.base_timer += 20.0
        if self.memory.get("forced_start"):
            self.base_timer -= 12.0
        self.pill_timer = self.base_timer
        self.answered = 0
        self.missed = 0
        self.silhouette_level = 1 if self.memory.get("forced_start") else 0
        self.silhouette = pygame.Vector2(900, 100)
        self.silhouette_active = self.silhouette_level > 0
        self.phone_countdown = 12.0 if self.memory.get("forced_start") else 18.0
        self.phone_ringing = False
        self.ringing_phone = 0
        self.phone_deadline = 0.0
        self.current_question: Optional[dict] = None
        self.interact_hint = ""
        self.message = "Оператор: Найди таблетку до истечения таймера. Отвечай на звонки. Не отворачивайся слишком долго."
        self.message_timer = 7.0
        self.dirty_effect = 0.0
        self.static_timer = 0.0
        self.end_reason = ""
        self.therapy_goal = 5
        self.start_time = time.time()

    def build_walls(self) -> list[pygame.Rect]:
        # Простая планировка комплекса с дверными проёмами.
        return [
            pygame.Rect(60, 92, 960, 24),
            pygame.Rect(60, 640, 960, 24),
            pygame.Rect(60, 92, 24, 572),
            pygame.Rect(996, 92, 24, 572),
            pygame.Rect(230, 92, 24, 205),
            pygame.Rect(230, 382, 24, 258),
            pygame.Rect(400, 92, 24, 160),
            pygame.Rect(400, 337, 24, 303),
            pygame.Rect(650, 92, 24, 230),
            pygame.Rect(650, 410, 24, 230),
            pygame.Rect(80, 300, 235, 24),
            pygame.Rect(405, 300, 245, 24),
            pygame.Rect(735, 300, 261, 24),
            pygame.Rect(255, 482, 250, 24),
            pygame.Rect(585, 482, 270, 24),
        ]

    def spawn_initial_pills(self) -> None:
        count = 7
        if self.memory.get("tone") == "aggressive":
            count = 5
        if self.memory.get("forced_start"):
            count -= 1
        spots = [
            (145, 238), (330, 153), (540, 168), (890, 210),
            (145, 575), (520, 545), (925, 585), (750, 565),
        ]
        random.shuffle(spots)
        for i, pos in enumerate(spots[:count]):
            self.pills.append({"pos": pygame.Vector2(pos), "clean": i % 3 == 0, "collected": False})

    def new_phone_call(self) -> None:
        self.phone_ringing = True
        self.ringing_phone = random.randrange(len(self.phones))
        self.phone_deadline = 22.0 if self.memory.get("tone") != "suspicious" else 16.0
        self.current_question = None
        self.message = "Телефон звонит. Найди его и нажми E."
        self.message_timer = 4.0
        self.static_timer = 0.3

    def start_question(self) -> None:
        questions = self.make_questions()
        self.current_question = random.choice(questions)
        self.message = "Оператор ждёт ответ. Нажми 1, 2 или 3."
        self.message_timer = 4.0

    def make_questions(self) -> list[dict]:
        refusals = int(self.memory.get("refusals", 0))
        base = [
            {"q": "Как меня зовут?", "a": ["Доктор", "Оператор", "Силуэт"], "ok": 1},
            {"q": "Что сбрасывает таймер?", "a": ["Таблетка", "Дверь", "Свет"], "ok": 0},
            {"q": "Что происходит, если пропустить звонок?", "a": ["Появляется Силуэт", "Открывается выход", "Исчезают стены"], "ok": 0},
            {"q": "Сколько раз ты отказался в начале?", "a": ["0", str(refusals), "5"], "ok": 1},
        ]
        if self.memory.get("tone") == "suspicious":
            base.append({"q": "Какая фраза была последней в консоли?", "a": ["Я ГОТОВ", "Я ВИЖУ", "Я СВОБОДЕН"], "ok": 0})
        if self.memory.get("tone") == "aggressive":
            base.append({"q": "Ты всё ещё борешься?", "a": ["Да", "Нет", "Ты хочешь, чтобы я сказал да"], "ok": 2})
        if self.memory.get("tone") == "passive":
            base.append({"q": "Послушание спасает?", "a": ["Да", "Нет", "Не знаю"], "ok": 1})
        return base

    def answer_question(self, index: int) -> None:
        if not self.current_question:
            return
        if index == self.current_question["ok"]:
            self.answered += 1
            self.phone_ringing = False
            self.current_question = None
            self.phone_countdown = random.uniform(19, 30)
            self.silhouette_level = max(0, self.silhouette_level - 1)
            if self.silhouette_level == 0:
                self.silhouette_active = False
            self.message = "Оператор: Верно. На этот раз я отступлю."
            self.message_timer = 5.0
            if random.random() < 0.6:
                self.spawn_bonus_pill()
        else:
            self.fail_phone("неверный ответ")

    def spawn_bonus_pill(self) -> None:
        spots = [pygame.Vector2(340, 575), pygame.Vector2(565, 230), pygame.Vector2(735, 150), pygame.Vector2(920, 370)]
        spot = random.choice(spots)
        self.pills.append({"pos": spot, "clean": random.random() < 0.35, "collected": False})

    def fail_phone(self, reason: str) -> None:
        self.missed += 1
        self.phone_ringing = False
        self.current_question = None
        self.phone_countdown = random.uniform(17, 27)
        self.silhouette_level += 1
        self.silhouette_active = True
        self.place_silhouette()
        self.message = f"Оператор: Ошибка — {reason}. Силуэт сделал шаг ближе."
        self.message_timer = 6.0
        self.static_timer = 0.6

    def place_silhouette(self) -> None:
        spots = [pygame.Vector2(930, 145), pygame.Vector2(930, 595), pygame.Vector2(140, 590), pygame.Vector2(860, 360)]
        self.silhouette = max(spots, key=lambda p: distance(p, self.player))
        if self.memory.get("saw_silhouette"):
            # Он узнаваем раньше: ставим чуть ближе, но виднее.
            self.silhouette = self.silhouette.lerp(self.player, 0.18)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.app.state = "menu"
            if event.key == pygame.K_e:
                self.try_interact()
            if event.key in (pygame.K_1, pygame.K_KP1):
                self.answer_question(0)
            if event.key in (pygame.K_2, pygame.K_KP2):
                self.answer_question(1)
            if event.key in (pygame.K_3, pygame.K_KP3):
                self.answer_question(2)

    def try_interact(self) -> None:
        # таблетки
        for pill in self.pills:
            if not pill["collected"] and distance(self.player, pill["pos"]) < 36:
                pill["collected"] = True
                if pill["clean"]:
                    self.pill_timer = min(self.base_timer + 25, self.pill_timer + 46)
                    self.message = "Чистая таблетка. Таймер стабилизирован."
                    self.message_timer = 4.0
                else:
                    self.pill_timer = min(self.base_timer + 10, self.pill_timer + 35)
                    self.dirty_effect = 10.0
                    self.message = "Грязная таблетка. Таймер сброшен, но мир стал хуже."
                    self.message_timer = 5.0
                return
        # телефоны
        if self.phone_ringing:
            phone_pos = self.phones[self.ringing_phone]
            if distance(self.player, phone_pos) < 44:
                self.start_question()
                return

    def update(self, dt: float) -> None:
        self.message_timer = max(0, self.message_timer - dt)
        self.static_timer = max(0, self.static_timer - dt)
        self.dirty_effect = max(0, self.dirty_effect - dt)
        self.pill_timer -= dt
        if self.pill_timer <= 0:
            self.game_over("таймер таблетки истёк")
            return
        self.update_player(dt)
        self.update_phone(dt)
        self.update_silhouette(dt)
        if self.answered >= self.therapy_goal:
            self.app.show_ending("Ты выдержал пять звонков. Оператор замолчал. Где-то в комплексе открылась дверь.")

    def update_player(self, dt: float) -> None:
        keys = pygame.key.get_pressed()
        direction = pygame.Vector2(0, 0)
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            direction.y -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            direction.y += 1
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            direction.x -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            direction.x += 1
        if direction.length_squared() > 0:
            direction = direction.normalize()
        # Отдельно по осям для простого столкновения.
        new_x = self.player.x + direction.x * self.speed * dt
        if not self.collides(pygame.Vector2(new_x, self.player.y)):
            self.player.x = new_x
        new_y = self.player.y + direction.y * self.speed * dt
        if not self.collides(pygame.Vector2(self.player.x, new_y)):
            self.player.y = new_y
        self.player.x = clamp(self.player.x, 88, 992)
        self.player.y = clamp(self.player.y, 120, 636)

    def collides(self, pos: pygame.Vector2) -> bool:
        rect = pygame.Rect(int(pos.x - self.player_radius), int(pos.y - self.player_radius), self.player_radius * 2, self.player_radius * 2)
        return any(rect.colliderect(w) for w in self.walls)

    def update_phone(self, dt: float) -> None:
        if self.phone_ringing:
            self.phone_deadline -= dt
            if self.phone_deadline <= 0:
                self.fail_phone("звонок пропущен")
        else:
            self.phone_countdown -= dt
            if self.phone_countdown <= 0:
                self.new_phone_call()

    def player_looking_at_silhouette(self) -> bool:
        if not self.silhouette_active:
            return False
        to_sil = self.silhouette - self.player
        if to_sil.length_squared() == 0:
            return True
        mouse = pygame.Vector2(pygame.mouse.get_pos())
        look = mouse - self.player
        if look.length_squared() == 0:
            return False
        dot = look.normalize().dot(to_sil.normalize())
        max_dist = 360 if self.memory.get("saw_silhouette") else 300
        return dot > 0.82 and to_sil.length() < max_dist

    def update_silhouette(self, dt: float) -> None:
        if not self.silhouette_active:
            return
        if not self.player_looking_at_silhouette():
            to_player = self.player - self.silhouette
            if to_player.length_squared() > 0:
                speed = 38 + self.silhouette_level * 18
                self.silhouette += to_player.normalize() * speed * dt
        if distance(self.silhouette, self.player) < 26:
            self.game_over("контакт с Силуэтом")

    def game_over(self, reason: str) -> None:
        self.end_reason = reason
        memory = self.app.memory
        memory["deaths"] = int(memory.get("deaths", 0)) + 1
        memory["last_death_reason"] = reason
        save_memory(memory)
        self.app.memory = memory
        self.app.show_game_over(reason)

    def draw(self, screen: pygame.Surface, fonts: Fonts) -> None:
        screen.fill((7, 7, 9))
        self.draw_world(screen, fonts)
        self.draw_entities(screen, fonts)
        self.draw_hud(screen, fonts)
        if self.current_question:
            self.draw_question(screen, fonts)
        if self.dirty_effect > 0:
            draw_dirty_effect(screen, self.dirty_effect)
        if self.static_timer > 0:
            draw_glitch(screen, self.static_timer)
        draw_scanlines(screen, 25)

    def draw_world(self, screen: pygame.Surface, fonts: Fonts) -> None:
        floor = pygame.Rect(60, 92, 960, 572)
        pygame.draw.rect(screen, (17, 20, 23), floor)
        for x in range(80, 1000, 40):
            pygame.draw.line(screen, (23, 26, 30), (x, 92), (x, 664), 1)
        for y in range(112, 660, 40):
            pygame.draw.line(screen, (23, 26, 30), (60, y), (1020, y), 1)
        for wall in self.walls:
            pygame.draw.rect(screen, (44, 52, 58), wall)
            pygame.draw.rect(screen, (72, 82, 88), wall, 1)
        label = fonts.get(18).render("ЗАБРОШЕННЫЙ МЕДИЦИНСКИЙ КОМПЛЕКС / СЕАНС ТЕРАПИИ", True, MUTED)
        screen.blit(label, (70, 670))

    def draw_entities(self, screen: pygame.Surface, fonts: Fonts) -> None:
        # телефоны
        for i, phone in enumerate(self.phones):
            color = RED if self.phone_ringing and i == self.ringing_phone else BLUE
            pygame.draw.rect(screen, color, pygame.Rect(phone.x - 12, phone.y - 16, 24, 32), border_radius=4)
            pygame.draw.rect(screen, BLACK, pygame.Rect(phone.x - 6, phone.y - 8, 12, 18), border_radius=2)
            if self.phone_ringing and i == self.ringing_phone:
                radius = 24 + int(math.sin(time.time() * 10) * 5)
                pygame.draw.circle(screen, RED, phone, radius, 2)
        # таблетки
        for pill in self.pills:
            if pill["collected"]:
                continue
            p = pill["pos"]
            color = GREEN if pill["clean"] else PURPLE
            rect = pygame.Rect(p.x - 13, p.y - 7, 26, 14)
            pygame.draw.ellipse(screen, color, rect)
            pygame.draw.line(screen, WHITE, (p.x, p.y - 6), (p.x, p.y + 6), 1)
        # силуэт
        if self.silhouette_active:
            looking = self.player_looking_at_silhouette()
            sx, sy = self.silhouette.x, self.silhouette.y
            body = pygame.Rect(sx - 13, sy - 22, 26, 48)
            pygame.draw.ellipse(screen, (0, 0, 0), pygame.Rect(sx - 14, sy - 42, 28, 28))
            pygame.draw.rect(screen, (0, 0, 0), body, border_radius=10)
            aura = RED if not looking else MUTED
            pygame.draw.circle(screen, aura, self.silhouette, 38 + self.silhouette_level * 3, 1)
        # игрок + направление взгляда
        mouse = pygame.Vector2(pygame.mouse.get_pos())
        look = mouse - self.player
        if look.length_squared() > 0:
            look = look.normalize()
        end = self.player + look * 82
        pygame.draw.line(screen, (135, 190, 160), self.player, end, 2)
        pygame.draw.circle(screen, (205, 220, 210), self.player, self.player_radius)
        pygame.draw.circle(screen, (55, 90, 75), self.player, self.player_radius, 2)

    def draw_hud(self, screen: pygame.Surface, fonts: Fonts) -> None:
        font = fonts.get(21, True)
        small = fonts.get(17)
        timer_color = GREEN if self.pill_timer > 25 else RED
        timer = font.render(f"Таблетка: {max(0, int(self.pill_timer))} сек", True, timer_color)
        screen.blit(timer, (70, 22))
        calls = font.render(f"Звонки: {self.answered}/{self.therapy_goal}  |  Пропуски: {self.missed}", True, WHITE)
        screen.blit(calls, (290, 22))
        danger = font.render(f"Силуэт: {self.silhouette_level}", True, RED if self.silhouette_level else MUTED)
        screen.blit(danger, (620, 22))
        controls = small.render("WASD — ходить | Мышь — смотреть | E — взаимодействие | ESC — меню", True, MUTED)
        screen.blit(controls, (70, 52))
        if self.phone_ringing:
            phone = fonts.get(22, True).render(f"ЗВОНОК: {max(0, int(self.phone_deadline))} сек", True, RED)
            screen.blit(phone, (820, 22))
        # сообщение
        if self.message_timer > 0 and self.message:
            box = pygame.Rect(70, HEIGHT - 74, WIDTH - 140, 40)
            pygame.draw.rect(screen, (5, 15, 12), box, border_radius=6)
            pygame.draw.rect(screen, DARK_GREEN, box, 1, border_radius=6)
            txt = small.render(self.message, True, WHITE)
            screen.blit(txt, (box.x + 14, box.y + 11))
        # контекстная подсказка
        hint = self.context_hint()
        if hint:
            txt = fonts.get(20, True).render(hint, True, AMBER)
            screen.blit(txt, txt.get_rect(center=(WIDTH // 2, 94)))

    def context_hint(self) -> str:
        for pill in self.pills:
            if not pill["collected"] and distance(self.player, pill["pos"]) < 38:
                return "E — принять таблетку"
        if self.phone_ringing and distance(self.player, self.phones[self.ringing_phone]) < 48:
            return "E — ответить на телефон"
        if self.silhouette_active and self.player_looking_at_silhouette():
            return "Силуэт стоит, пока ты смотришь. Но таймер идёт."
        return ""

    def draw_question(self, screen: pygame.Surface, fonts: Fonts) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 175))
        screen.blit(overlay, (0, 0))
        box = pygame.Rect(170, 190, WIDTH - 340, 310)
        pygame.draw.rect(screen, (5, 14, 10), box, border_radius=10)
        pygame.draw.rect(screen, GREEN, box, 2, border_radius=10)
        q = fonts.get(30, True).render("ТЕЛЕФОННЫЙ ВОПРОС", True, GREEN)
        screen.blit(q, (box.x + 28, box.y + 25))
        q2 = fonts.get(24).render("Оператор: " + self.current_question["q"], True, WHITE)
        screen.blit(q2, (box.x + 28, box.y + 80))
        for i, answer in enumerate(self.current_question["a"]):
            line = fonts.get(22).render(f"{i + 1}. {answer}", True, AMBER)
            screen.blit(line, (box.x + 42, box.y + 138 + i * 42))
        t = fonts.get(18).render(f"Осталось: {max(0, int(self.phone_deadline))} сек", True, RED)
        screen.blit(t, (box.x + 28, box.bottom - 42))


class InfoScreen:
    def __init__(self, app: "GameApp", title: str, text: str, kind: str) -> None:
        self.app = app
        self.title = title
        self.text = text
        self.kind = kind
        self.buttons = [Button(pygame.Rect(WIDTH // 2 - 190, 535, 380, 46), "Вернуться в меню", lambda: self.app.show_menu())]

    def update(self, dt: float) -> None:
        pass

    def draw(self, screen: pygame.Surface, fonts: Fonts) -> None:
        screen.fill(BG)
        draw_scanlines(screen, 35)
        color = GREEN if self.kind == "ending" else RED
        title = fonts.get(42, True).render(self.title, True, color)
        screen.blit(title, title.get_rect(center=(WIDTH // 2, 145)))
        box = pygame.Rect(180, 220, WIDTH - 360, 250)
        pygame.draw.rect(screen, (5, 15, 12), box, border_radius=10)
        pygame.draw.rect(screen, color, box, 2, border_radius=10)
        y = box.y + 34
        for line in wrap_line(self.text, fonts.get(24), box.width - 60):
            surf = fonts.get(24).render(line, True, WHITE)
            screen.blit(surf, (box.x + 30, y))
            y += 34
        deaths = self.app.memory.get("deaths", 0)
        mem = fonts.get(18).render(f"Память Оператора сохранена. Смертей в памяти: {deaths}", True, MUTED)
        screen.blit(mem, mem.get_rect(center=(WIDTH // 2, 492)))
        for b in self.buttons:
            b.draw(screen, fonts)

    def handle_event(self, event: pygame.event.Event) -> None:
        for b in self.buttons:
            b.handle_event(event)


class Menu:
    def __init__(self, app: "GameApp") -> None:
        self.app = app
        self.buttons = [
            Button(pygame.Rect(WIDTH // 2 - 190, 330, 380, 48), "Начать сеанс", lambda: self.app.start_prologue()),
            Button(pygame.Rect(WIDTH // 2 - 190, 392, 380, 48), "Стереть память Оператора", lambda: self.clear_memory(), danger=True),
            Button(pygame.Rect(WIDTH // 2 - 190, 454, 380, 48), "Выход", lambda: self.app.quit()),
        ]
        self.message = ""
        self.message_timer = 0.0

    def clear_memory(self) -> None:
        reset_memory()
        self.app.memory = load_memory()
        self.message = "Память очищена. Но Оператор мог оставить копию."
        self.message_timer = 4.0

    def update(self, dt: float) -> None:
        self.message_timer = max(0, self.message_timer - dt)

    def draw(self, screen: pygame.Surface, fonts: Fonts) -> None:
        screen.fill(BG)
        draw_scanlines(screen, 35)
        # декоративный терминал
        for _ in range(25):
            x = random.randrange(0, WIDTH)
            y = random.randrange(0, HEIGHT)
            if random.random() < 0.08:
                pygame.draw.rect(screen, DARK_GREEN, pygame.Rect(x, y, 2, 2))
        title = fonts.get(58, True).render("ПРОТОКОЛ", True, GREEN)
        title2 = fonts.get(54, True).render("СОБЕСЕДНИК", True, GREEN)
        screen.blit(title, title.get_rect(center=(WIDTH // 2, 150)))
        screen.blit(title2, title2.get_rect(center=(WIDTH // 2, 210)))
        sub = fonts.get(21).render("desktop prototype / interactive horror", True, MUTED)
        screen.blit(sub, sub.get_rect(center=(WIDTH // 2, 266)))
        deaths = self.app.memory.get("deaths", 0)
        mem = fonts.get(18).render(f"Память Оператора: {deaths} смерть(ей) записано", True, AMBER if deaths else MUTED)
        screen.blit(mem, mem.get_rect(center=(WIDTH // 2, 292)))
        for b in self.buttons:
            b.draw(screen, fonts)
        if self.message_timer > 0:
            msg = fonts.get(19).render(self.message, True, WHITE)
            screen.blit(msg, msg.get_rect(center=(WIDTH // 2, 540)))

    def handle_event(self, event: pygame.event.Event) -> None:
        for b in self.buttons:
            b.handle_event(event)


class GameApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Протокол: Собеседник")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.fonts = Fonts()
        self.memory = load_memory()
        self.state = "menu"
        self.scene: Menu | Prologue | SurvivalGame | InfoScreen = Menu(self)
        self.running = True

    def show_menu(self) -> None:
        self.state = "menu"
        self.memory = load_memory()
        self.scene = Menu(self)

    def start_prologue(self) -> None:
        self.state = "prologue"
        self.scene = Prologue(self)

    def start_survival(self) -> None:
        self.state = "survival"
        self.scene = SurvivalGame(self)

    def show_game_over(self, reason: str) -> None:
        self.state = "game_over"
        text = f"Сеанс закрыт: {reason}. При следующем запуске Оператор вспомнит, где ты ошибся."
        self.scene = InfoScreen(self, "СЕАНС ПРЕРВАН", text, "death")

    def show_ending(self, text: str) -> None:
        self.state = "ending"
        self.memory["ending_unlocked"] = True
        save_memory(self.memory)
        self.scene = InfoScreen(self, "ПРОРЫВ", text, "ending")

    def quit(self) -> None:
        self.running = False

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                else:
                    self.scene.handle_event(event)
            self.scene.update(dt)
            self.scene.draw(self.screen, self.fonts)
            pygame.display.flip()
        pygame.quit()


def draw_scanlines(screen: pygame.Surface, alpha: int) -> None:
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for y in range(0, HEIGHT, 4):
        pygame.draw.line(overlay, (0, 0, 0, alpha), (0, y), (WIDTH, y))
    screen.blit(overlay, (0, 0))


def draw_glitch(screen: pygame.Surface, power: float) -> None:
    amount = int(10 + power * 30)
    for _ in range(amount):
        y = random.randrange(0, HEIGHT)
        h = random.randrange(2, 10)
        x_shift = random.randrange(-20, 20)
        strip = screen.subsurface(pygame.Rect(0, y, WIDTH, min(h, HEIGHT - y))).copy()
        screen.blit(strip, (x_shift, y))
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((120, 0, 0, int(35 * clamp(power, 0, 1))))
    screen.blit(overlay, (0, 0))


def draw_dirty_effect(screen: pygame.Surface, seconds_left: float) -> None:
    intensity = clamp(seconds_left / 10.0, 0, 1)
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((60, 0, 80, int(55 * intensity)))
    screen.blit(overlay, (0, 0))
    for _ in range(int(18 * intensity)):
        x = random.randrange(0, WIDTH)
        y = random.randrange(0, HEIGHT)
        pygame.draw.circle(screen, (60, 0, 70), (x, y), random.randrange(2, 7), 1)


if __name__ == "__main__":
    GameApp().run()
