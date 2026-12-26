# Match & Bloom — Memory Card Game

A beginner-friendly memory matching game built with Python, Flask, HTML, CSS, and JavaScript.

## Run it in VS Code

1. Open this project folder in VS Code.
2. Open **Terminal → New Terminal**.
3. (Optional) Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
4. Install Flask:
   ```powershell
   python -m pip install -r requirements.txt
   ```
5. Start the app:
   ```powershell
   python app.py
   ```
6. Open the local address printed in the terminal, usually `http://127.0.0.1:5000`.
7. To stop the server, click the terminal and press **Ctrl+C**.

To run the tests, use `python -m unittest -v`.

## Project files

- `app.py` contains the game classes, rules, and Flask routes.
- `templates/index.html` is the welcome, game, and win-screen markup.
- `static/style.css` styles the responsive layout, cards, and flip animation.
- `static/game.js` handles button clicks, rendering, the timer, and API requests.
- `test_app.py` checks the game rules and complete Flask game flow.
- `requirements.txt` lists Flask, the app's Python dependency.

## Object-oriented programming

- **Encapsulation:** `Card`, `Player`, and `MemoryGame` keep their data in underscore-prefixed attributes and expose game actions and read-only properties.
- **Abstraction:** `MemoryGame` is an abstract base class. Its `get_symbol_pool` method must be implemented by each concrete difficulty.
- **Inheritance:** `EasyGame`, `MediumGame`, and `HardGame` inherit the common rules from `MemoryGame`.
- **Polymorphism:** the game creates any difficulty through the same `get_symbol_pool` method call; each difficulty supplies its own symbol pool.
- **Objects:** a new `Player` and difficulty-specific game object are created when a player starts or restarts.

## How a round works

The browser sends a selected card index to Flask. The Python game checks the move, reveals the card, and returns only symbols the player is allowed to see. On a match, the pair stays open; on a mismatch, the two cards stay visible briefly and the browser asks the server to hide them. When every pair is matched, the game stops the timer and shows the score and time.
