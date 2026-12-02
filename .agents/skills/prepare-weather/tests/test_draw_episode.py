import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from draw_episode import draw_episode


TABLE = [
    {
        "name": "Ridge",
        "weight": 3,
        "variants": [{"plan": "The ridge holds through day seven.", "weight": 1}],
    },
    {
        "name": "Front",
        "weight": 1,
        "variants": [
            {"plan": "A weak front passes on day two.", "weight": 2},
            {"plan": "A moderate front arrives on day six and lasts two days.", "weight": 1},
        ],
    },
]


class DrawEpisodeTest(unittest.TestCase):
    def test_rejects_invalid_unselected_variant_before_getting_randomness(self):
        table = copy.deepcopy(TABLE)
        table[-1]["variants"][-1]["weight"] = True
        with patch("draw_episode.secrets.randbits") as entropy:
            with self.assertRaisesRegex(ValueError, "Variants for Front, row 2"):
                draw_episode(table)
        entropy.assert_not_called()

    def test_setup_weight_is_independent_of_number_of_variants(self):
        with patch("draw_episode.random.Random") as random_factory:
            rng = random_factory.return_value
            rng.randrange.side_effect = [3, 2]
            result = draw_episode(TABLE, seed=17)
        self.assertEqual(rng.randrange.call_args_list, [call(4), call(3)])
        self.assertEqual(result, {"setup": "Front", "plan": TABLE[1]["variants"][1]["plan"], "seed": 17})

    def test_fresh_draw_takes_entropy_and_can_be_replayed(self):
        with patch("draw_episode.secrets.randbits", return_value=17) as entropy:
            result = draw_episode(TABLE)
            replay = draw_episode(TABLE, seed=result["seed"])
        entropy.assert_called_once_with(52)
        self.assertEqual(result, replay)

    def test_same_named_setup_cannot_inflate_its_weight(self):
        with self.assertRaisesRegex(ValueError, "duplicates a name"):
            draw_episode([TABLE[0], {**TABLE[0], "name": "  RIDGE  "}], seed=17)


if __name__ == "__main__":
    unittest.main()
