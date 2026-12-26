import os
import random
import time
import uuid
from abc import ABC, abstractmethod

from flask import Flask, jsonify, render_template, request, session


SYMBOLS = [
    "🍓", "🌈", "🐳", "🍀", "⭐", "🍉", "🦋", "🎈", "🍕",
    "🌻", "🐸", "🍩", "🚀", "🧸", "🎨", "🦄", "🍒", "⚽",
]
EASY_SYMBOLS = SYMBOLS[:8]
MEDIUM_SYMBOLS = SYMBOLS[:10]
DIFFICULTIES = {"Easy", "Medium", "Hard"}


class Card:
    def __init__(self, symbol, index):
        self._symbol = symbol
        self._index = index
        self._is_revealed = False
        self._is_matched = False

    @property
    def symbol(self):
        return self._symbol

    @property
    def index(self):
        return self._index

    @property
    def is_revealed(self):
        return self._is_revealed

    @property
    def is_matched(self):
        return self._is_matched

    def reveal(self):
        self._is_revealed = True

    def hide(self):
        if not self._is_matched:
            self._is_revealed = False

    def mark_matched(self):
        self._is_matched = True
        self._is_revealed = True


class Player:
    def __init__(self, name):
        self._name = name
        self._moves = 0
        self._matched_pairs = 0
        self._started_at = time.monotonic()
        self._finished_at = None

    @property
    def name(self):
        return self._name

    @property
    def moves(self):
        return self._moves

    @property
    def matched_pairs(self):
        return self._matched_pairs

    @property
    def score(self):
        misses = self._moves - self._matched_pairs
        return max(0, self._matched_pairs * 100 - misses * 10)

    @property
    def elapsed_seconds(self):
        end = self._finished_at or time.monotonic()
        return max(0, int(end - self._started_at))

    def record_move(self):
        self._moves += 1

    def record_match(self):
        self._matched_pairs += 1

    def finish(self):
        if self._finished_at is None:
            self._finished_at = time.monotonic()


class MemoryGame(ABC):
    rows = 0
    columns = 0

    def __init__(self, player):
        self._player = player
        symbols = list(self.get_symbol_pool())
        if len(symbols) != self.rows * self.columns // 2:
            raise ValueError("The symbol pool must match the board's pair count.")
        deck = symbols + symbols
        random.shuffle(deck)
        self._cards = [Card(symbol, index) for index, symbol in enumerate(deck)]
        self._selected = []
        self._pending_mismatch = False
        self._is_won = False

    @abstractmethod
    def get_symbol_pool(self):
        """Return the unique symbols for this difficulty's pairs."""

    @property
    def player(self):
        return self._player

    @property
    def rows_and_columns(self):
        return {"rows": self.rows, "columns": self.columns}

    def flip_card(self, index):
        if not isinstance(index, int) or isinstance(index, bool):
            raise ValueError("Choose a valid card.")
        if index < 0 or index >= len(self._cards):
            raise ValueError("That card is not on the board.")
        if self._is_won:
            raise ValueError("This game is already complete.")
        if self._pending_mismatch:
            raise ValueError("Wait for the unmatched cards to flip back.")
        card = self._cards[index]
        if card.is_matched:
            raise ValueError("That pair has already been matched.")
        if card.is_revealed:
            raise ValueError("That card is already face up.")

        card.reveal()
        self._selected.append(card)
        if len(self._selected) == 1:
            return "first"

        self._player.record_move()
        first, second = self._selected
        if first.symbol == second.symbol:
            first.mark_matched()
            second.mark_matched()
            self._player.record_match()
            self._selected = []
            if self._player.matched_pairs == len(self._cards) // 2:
                self._is_won = True
                self._player.finish()
                return "won"
            return "matched"

        self._pending_mismatch = True
        return "mismatch"

    def resolve_mismatch(self):
        if not self._pending_mismatch:
            raise ValueError("There are no unmatched cards to flip back.")
        for card in self._selected:
            card.hide()
        self._selected = []
        self._pending_mismatch = False

    def to_public_state(self):
        cards = []
        for card in self._cards:
            visible = card.is_revealed or card.is_matched or self._is_won
            cards.append({
                "index": card.index,
                "symbol": card.symbol if visible else None,
                "revealed": card.is_revealed,
                "matched": card.is_matched,
            })
        return {
            "player": self._player.name,
            "difficulty": self.difficulty,
            "board": self.rows_and_columns,
            "cards": cards,
            "moves": self._player.moves,
            "score": self._player.score,
            "matched_pairs": self._player.matched_pairs,
            "total_pairs": len(self._cards) // 2,
            "elapsed_seconds": self._player.elapsed_seconds,
            "pending_mismatch": self._pending_mismatch,
            "won": self._is_won,
        }


class EasyGame(MemoryGame):
    rows, columns = 4, 4
    difficulty = "Easy"

    def get_symbol_pool(self):
        return EASY_SYMBOLS


class MediumGame(MemoryGame):
    rows, columns = 4, 5
    difficulty = "Medium"

    def get_symbol_pool(self):
        return MEDIUM_SYMBOLS


class HardGame(MemoryGame):
    rows, columns = 6, 6
    difficulty = "Hard"

    def get_symbol_pool(self):
        return SYMBOLS


GAME_TYPES = {"Easy": EasyGame, "Medium": MediumGame, "Hard": HardGame}
games = {}

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "memory-game-local-development-key")


def current_game():
    game_id = session.get("game_id")
    game = games.get(game_id)
    if game is None:
        return None
    return game


def json_error(message, status=400):
    return jsonify({"error": message}), status


def request_object():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/start")
def start_game():
    data = request_object()
    name = data.get("name")
    difficulty = data.get("difficulty")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 20:
        return json_error("Enter a name between 1 and 20 characters.")
    if not isinstance(difficulty, str) or difficulty not in DIFFICULTIES:
        return json_error("Choose Easy, Medium, or Hard.")

    game = GAME_TYPES[difficulty](Player(name.strip()))
    game_id = uuid.uuid4().hex
    previous_game_id = session.get("game_id")
    if previous_game_id:
        games.pop(previous_game_id, None)
    games[game_id] = game
    session["game_id"] = game_id
    return jsonify(game.to_public_state())


@app.get("/api/state")
def game_state():
    game = current_game()
    if game is None:
        return json_error("Start a game first.", 404)
    return jsonify(game.to_public_state())


@app.post("/api/flip")
def flip_card():
    game = current_game()
    if game is None:
        return json_error("Start a game first.", 404)
    data = request_object()
    try:
        result = game.flip_card(data.get("index"))
    except ValueError as error:
        return json_error(str(error))
    state = game.to_public_state()
    state["result"] = result
    return jsonify(state)


@app.post("/api/resolve-mismatch")
def resolve_mismatch():
    game = current_game()
    if game is None:
        return json_error("Start a game first.", 404)
    try:
        game.resolve_mismatch()
    except ValueError as error:
        return json_error(str(error))
    return jsonify(game.to_public_state())


@app.post("/api/restart")
def restart_game():
    game = current_game()
    if game is None:
        return json_error("Start a game first.", 404)
    replacement = GAME_TYPES[game.difficulty](Player(game.player.name))
    games[session["game_id"]] = replacement
    return jsonify(replacement.to_public_state())


if __name__ == "__main__":
    app.run(debug=True)
