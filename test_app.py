import unittest

from app import EasyGame, HardGame, MediumGame, Player, app, games


class MemoryGameTests(unittest.TestCase):
    def test_difficulty_classes_create_the_requested_board_sizes(self):
        expected = [
            (EasyGame, 16, 8, 4),
            (MediumGame, 20, 10, 5),
            (HardGame, 36, 18, 6),
        ]
        for game_type, card_count, pair_count, columns in expected:
            game = game_type(Player("Sam"))
            state = game.to_public_state()
            self.assertEqual(len(state["cards"]), card_count)
            self.assertEqual(state["total_pairs"], pair_count)
            self.assertEqual(state["board"]["columns"], columns)
            self.assertTrue(all(card["symbol"] is None for card in state["cards"]))

    def test_match_mismatch_and_selection_rules(self):
        game = EasyGame(Player("Sam"))
        state = game.to_public_state()
        matching = {}
        for card in state["cards"]:
            matching.setdefault(game._cards[card["index"]].symbol, []).append(card["index"])
        first_pair, second_pair, third_pair = list(matching.values())[:3]

        self.assertEqual(game.flip_card(first_pair[0]), "first")
        with self.assertRaisesRegex(ValueError, "already face up"):
            game.flip_card(first_pair[0])
        self.assertEqual(game.flip_card(first_pair[1]), "matched")
        self.assertEqual(game.player.moves, 1)
        with self.assertRaisesRegex(ValueError, "already been matched"):
            game.flip_card(first_pair[0])

        self.assertEqual(game.flip_card(second_pair[0]), "first")
        self.assertEqual(game.flip_card(third_pair[0]), "mismatch")
        with self.assertRaisesRegex(ValueError, "Wait for"):
            game.flip_card(second_pair[1])
        game.resolve_mismatch()
        self.assertFalse(game.to_public_state()["cards"][second_pair[0]]["revealed"])
        with self.assertRaisesRegex(ValueError, "There are no unmatched"):
            game.resolve_mismatch()

    def test_completed_game_wins_and_freezes_timer(self):
        game = EasyGame(Player("Sam"))
        pairs = {}
        for card in game._cards:
            pairs.setdefault(card.symbol, []).append(card.index)
        for indexes in pairs.values():
            game.flip_card(indexes[0])
            result = game.flip_card(indexes[1])
        self.assertEqual(result, "won")
        self.assertTrue(game.to_public_state()["won"])
        self.assertEqual(game.player.matched_pairs, 8)
        self.assertEqual(game.player.moves, 8)
        with self.assertRaisesRegex(ValueError, "already complete"):
            game.flip_card(0)


class FlaskGameFlowTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()
        games.clear()

    def test_home_page_and_stylesheet_are_served(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Find your", page.data)
        stylesheet = self.client.get("/static/style.css")
        self.assertEqual(stylesheet.status_code, 200)
        stylesheet.close()

    def test_start_flip_mismatch_resolution_restart_and_hidden_values(self):
        response = self.client.post("/api/start", json={"name": "Riley", "difficulty": "Easy"})
        self.assertEqual(response.status_code, 200)
        state = response.get_json()
        self.assertEqual(state["player"], "Riley")
        self.assertEqual(state["board"], {"rows": 4, "columns": 4})
        self.assertTrue(all(card["symbol"] is None for card in state["cards"]))

        game = next(iter(games.values()))
        matching = {}
        for card in game._cards:
            matching.setdefault(card.symbol, []).append(card.index)
        symbol_pairs = list(matching.values())
        response = self.client.post("/api/flip", json={"index": symbol_pairs[0][0]})
        self.assertEqual(response.get_json()["cards"][symbol_pairs[0][0]]["symbol"], game._cards[symbol_pairs[0][0]].symbol)
        self.assertIsNone(response.get_json()["cards"][symbol_pairs[0][1]]["symbol"])

        response = self.client.post("/api/flip", json={"index": symbol_pairs[1][0]})
        self.assertEqual(response.get_json()["result"], "mismatch")
        self.assertEqual(response.get_json()["moves"], 1)
        response = self.client.post("/api/flip", json={"index": symbol_pairs[2][0]})
        self.assertEqual(response.status_code, 400)
        response = self.client.post("/api/resolve-mismatch", json={})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()["pending_mismatch"])
        self.assertTrue(all(
            card["symbol"] is None
            for card in response.get_json()["cards"]
            if not card["matched"] and not card["revealed"]
        ))

        response = self.client.post("/api/restart", json={})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["moves"], 0)
        self.assertEqual(response.get_json()["player"], "Riley")

    def test_invalid_start_and_invalid_card_are_rejected(self):
        self.assertEqual(
            self.client.post("/api/start", json={"name": " ", "difficulty": "Easy"}).status_code,
            400,
        )
        self.assertEqual(self.client.post("/api/start", json=[]).status_code, 400)
        self.assertEqual(
            self.client.post("/api/start", json={"name": "Sam", "difficulty": []}).status_code,
            400,
        )
        self.client.post("/api/start", json={"name": "Sam", "difficulty": "Medium"})
        self.assertEqual(self.client.post("/api/flip", json={"index": True}).status_code, 400)
        self.assertEqual(self.client.post("/api/flip", json={"index": 999}).status_code, 400)

    def test_win_response_reveals_completed_board(self):
        self.client.post("/api/start", json={"name": "Sam", "difficulty": "Easy"})
        game = next(iter(games.values()))
        pairs = {}
        for card in game._cards:
            pairs.setdefault(card.symbol, []).append(card.index)
        for indexes in pairs.values():
            self.client.post("/api/flip", json={"index": indexes[0]})
            response = self.client.post("/api/flip", json={"index": indexes[1]})
        state = response.get_json()
        self.assertTrue(state["won"])
        self.assertEqual(state["matched_pairs"], 8)
        self.assertTrue(all(card["symbol"] for card in state["cards"]))


if __name__ == "__main__":
    unittest.main()
