"""Check that every What If award gives the player what its slide says.

Each test starts a game, makes the What If shot and forces one award to be
picked. If you add an award to whatif.yaml, add it to SLIDE_TEXT and write a
test for it, or test_every_award_is_covered will fail.
"""
import os
from unittest.mock import patch

from ruamel.yaml import YAML

from mpf.core.randomizer import Randomizer
from mpf.tests.MpfMachineTestCase import MpfMachineTestCase

# what the player is told they won
SLIDE_TEXT = {
    "whatif_1_dark_matter": "AWARD: 1 BALL OF DARK MATTER",
    "whatif_1_slurm_cap": "AWARD: 1 SLURM CAP",
    "whatif_3_slurm_caps": "AWARD: 3 SLURM CAPS",
    "whatif_5_slurm_caps": "AWARD: 5 SLURM CAPS",
    "whatif_PF_multiplier": "AWARD: +1 PLAYFIELD MULTIPLIER",
    "whatif_5_amy_xp": "AWARD: +5 AMY XP",
    "whatif_5_zoidberg_xp": "AWARD: +5 ZOIDBERG XP",
    "whatif_5_professor_xp": "AWARD: +5 PROFESSOR XP",
    "whatif_5_hermes_xp": "AWARD: +5 HERMES XP",
    "whatif_5_nibbler_xp": "AWARD: +5 NIBBLER XP",
    "whatif_5_fry_xp": "AWARD: +5 FRY XP",
    "whatif_5_bender_xp": "AWARD: +5 BENDER XP",
    "whatif_5_leela_xp": "AWARD: +5 LEELA XP",
    "whatif_full_tank": "AWARD: SHIP FUEL TANK FULL",
    "whatif_crew_multiplier": "AWARD: +1 CREW MULTIPLIER",
    "whatif_10k_points": "AWARD: 10,000 points",
    "whatif_suicide_booth": "AWARD: SUICIDE BOOTH LIT",
    "whatif_extra_ball": "AWARD: EXTRA BALL!",
    # what this one does is tested in test_whatif_monkey_fracas_jr.py
    "whatif_monkey_fracas_jr": "AWARD: MONKEY FRACAS JR.",
}

CREW = ("amy", "zoidberg", "professor", "hermes", "nibbler", "fry", "bender",
        "leela")

# events that take the tank from half full, where it starts, to each level
TANK_SETUP = {
    "start": ["use_half_tank"],
    "quarter": ["use_dark_matter"],
    "half": [],
    "3quarter": ["nibbler_poop"],
    "full": ["nibbler_poop", "nibbler_poop"],
}

WATCHED = (["score", "caps_collected", "slurm_caps_total", "PF_multiplier",
            "crew_multiplier", "extra_balls"] + [f"{name}_xp" for name in CREW])


class TestWhatIfAwards(MpfMachineTestCase):

    def _start_game(self):
        for switch in ("s_start", "s_shooter_lane", "s_cap1"):
            self.hit_and_release_switch(switch)
            self.advance_time_and_run(1)
        self.advance_time_and_run(6)    # let the skillshots time out
        self.assertModeRunning("base")
        self.assertModeNotRunning("cryolab_delivery")

    def _snapshot(self):
        return {name: self.machine.game.player[name] for name in WATCHED}

    def _win(self, award):
        """Make the What If shot, win this award, and wait for it to arrive.

        Returns how much each of the WATCHED player variables changed.
        """
        self.post_event("light_whatif")
        self.advance_time_and_run(1)
        self.assertModeRunning("whatif")

        real_pick = Randomizer.pick_weighted_random
        before = {}

        def pick(items):
            names = [str(item[0]) for item in items]
            if not any(name in SLIDE_TEXT for name in names):
                return real_pick(items)     # something else that is random
            self.assertIn(award, names)
            before.update(self._snapshot())
            return award

        self.mock_event(award)
        with patch.object(Randomizer, "pick_weighted_random",
                          staticmethod(pick)):
            self.hit_switch_and_run("s_VUK", 1)
        self.assertEventCalled(award, 1)

        # the ball is held while the clip plays, then it is let go
        vuk = self.machine.ball_devices["bd_VUK"]
        self.assertModeRunning("whatif")
        self.assertEqual(1, vuk.balls)
        # some awards wait until after the clip
        self.advance_time_and_run(20)
        self.assertModeNotRunning("whatif")
        self.assertEqual(0, vuk.balls)
        self.assertModeRunning("game")

        after = self._snapshot()
        return {name: after[name] - before[name] for name in WATCHED}

    def _randomizer(self):
        """Return the player's What If award picker. Needs one award first."""
        for value in self.machine.game.player.vars.values():
            if (isinstance(value, Randomizer)
                    and any(i[0].name in SLIDE_TEXT for i in value.items)):
                return value
        self.fail("What If has not picked an award yet")

    def _can_be_picked(self, award):
        # pylint: disable-msg=protected-access
        return award in [i[0] for i in self._randomizer()._get_items({})]

    def _tank(self):
        return self.machine.game.player.state_machine_fuel_gauge_state

    def _set_tank(self, level):
        for event in TANK_SETUP[level]:
            self.post_event(event)
            self.advance_time_and_run(.1)
        self.assertEqual(level, self._tank())

    # ---- the list of awards ----

    def test_every_award_is_covered(self):
        self._start_game()
        self._win("whatif_10k_points")
        self.assertEqual(sorted(SLIDE_TEXT),
                         sorted(i[0].name for i in self._randomizer().items))

    def test_slides_say_what_is_awarded(self):
        path = os.path.join(self.get_absolute_machine_path(),
                            "modes", "whatif", "config", "whatif.yaml")
        with open(path, encoding="utf-8") as file:
            slides = YAML(typ="safe").load(file)["slides"]
        for award, text in SLIDE_TEXT.items():
            with self.subTest(award=award):
                self.assertIn(text, [widget.get("text") for widget
                                     in slides[f"{award}_slide"]["widgets"]])

    # ---- the awards ----

    def test_slurm_caps(self):
        self._start_game()
        for award, caps in (("whatif_1_slurm_cap", 1),
                            ("whatif_3_slurm_caps", 3),
                            ("whatif_5_slurm_caps", 5)):
            with self.subTest(award=award):
                change = self._win(award)
                # one counts toward the golden cap, the other toward the bonus
                self.assertEqual(caps, change["caps_collected"])
                self.assertEqual(caps, change["slurm_caps_total"])

    def test_crew_xp(self):
        self._start_game()
        for name in CREW:
            with self.subTest(name=name):
                change = self._win(f"whatif_5_{name}_xp")
                # and nobody else gets any
                self.assertEqual(
                    {f"{n}_xp": 5 if n == name else 0 for n in CREW},
                    {f"{n}_xp": change[f"{n}_xp"] for n in CREW})

    def test_10k_points(self):
        self._start_game()
        self.assertEqual(10000, self._win("whatif_10k_points")["score"])

    def test_crew_multiplier(self):
        self._start_game()
        self.assertEqual(
            1, self._win("whatif_crew_multiplier")["crew_multiplier"])

    def test_pf_multiplier(self):
        self._start_game()
        self.assertPlayerVarEqual(1, "PF_multiplier")
        self._win("whatif_PF_multiplier")
        self.assertPlayerVarEqual(2, "PF_multiplier")

    def test_pf_multiplier_adds_time_at_5x(self):
        self._start_game()
        for level in (2, 3, 5):
            self.post_event("advance_PF_multiplier")
            self.advance_time_and_run(.1)
            self.assertPlayerVarEqual(level, "PF_multiplier")
        timer = self.machine.timers["PF_multiplier_timer"]
        self.assertEqual(30, timer.ticks)

        # _win takes 22 seconds, and the award adds 30
        self._win("whatif_PF_multiplier")
        self.assertPlayerVarEqual(5, "PF_multiplier")
        self.assertAlmostEqual(38, timer.ticks, delta=1)

        # it stays at 5x for the extra time, then drops to 3x as usual
        self.advance_time_and_run(35)
        self.assertPlayerVarEqual(5, "PF_multiplier")
        self.advance_time_and_run(5)
        self.assertPlayerVarEqual(3, "PF_multiplier")

    def test_suicide_booth(self):
        self._start_game()
        self.assertModeNotRunning("suicide_booth")
        self._win("whatif_suicide_booth")
        self.assertModeRunning("suicide_booth")

    def test_extra_ball_once_per_game(self):
        self._start_game()
        self.assertEqual(1, self._win("whatif_extra_ball")["extra_balls"])
        self.assertFalse(self._can_be_picked("whatif_extra_ball"))
        self.assertTrue(self._can_be_picked("whatif_10k_points"))

        # drain, and the same player shoots again on the same ball
        self.assertPlayerVarEqual(1, "ball")
        self.mock_event("ball_started")
        self.hit_switch_and_run("s_trough1", 30)
        self.assertEventCalled("ball_started", 1)
        self.assertTrue(
            self._last_event_kwargs["ball_started"]["is_extra_ball"])
        self.assertPlayerVarEqual(1, "ball")
        self.assertPlayerVarEqual(0, "extra_balls")
        self.assertFalse(self._can_be_picked("whatif_extra_ball"))

    def test_dark_matter(self):
        self._start_game()
        self._set_tank("half")
        self._win("whatif_1_dark_matter")
        self.assertEqual("3quarter", self._tank())

    def _check_full_tank_from(self, level):
        self._start_game()
        self._set_tank(level)
        self._win("whatif_full_tank")
        self.assertEqual("full", self._tank())
        # and the first delivery is ready to start
        self.assertEqual(
            "moon_delivery_enable",
            self.machine.game.player.state_machine_moon_delivery_handler)
        self.assertFalse(self._can_be_picked("whatif_full_tank"))

    def test_full_tank_from_empty(self):
        self._check_full_tank_from("start")

    def test_full_tank_from_quarter(self):
        self._check_full_tank_from("quarter")

    def test_full_tank_from_half(self):
        self._check_full_tank_from("half")

    def test_full_tank_from_3quarter(self):
        self._check_full_tank_from("3quarter")

    def test_full_tank_not_picked_when_already_full(self):
        self._start_game()
        self._set_tank("full")
        self._win("whatif_10k_points")
        self.assertFalse(self._can_be_picked("whatif_full_tank"))
