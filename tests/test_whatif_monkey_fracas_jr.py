from unittest.mock import patch

from mpf.core.randomizer import Randomizer
from mpf.tests.MpfMachineTestCase import MpfMachineTestCase


class TestWhatIfMonkeyFracasJr(MpfMachineTestCase):

    def test_award_holds_ball_until_video_mode_ends(self):
        for switch in ("s_start", "s_shooter_lane", "s_cap1"):
            self.hit_and_release_switch(switch)
            self.advance_time_and_run(1)
        self.post_event("stop_cryolab_delivery_mode")
        self.advance_time_and_run(5)
        self.mock_event("whatif_monkey_fracas_jr")
        self.post_event("light_whatif")
        self.advance_time_and_run(1)
        self.assertModeRunning("whatif")

        # make the what if shot, and have it pick monkey fracas jr
        real_pick = Randomizer.pick_weighted_random

        def pick(items):
            return real_pick(
                [i for i in items if "whatif_monkey_fracas_jr" in str(i)])

        with patch.object(Randomizer, "pick_weighted_random",
                          staticmethod(pick)):
            self.hit_switch_and_run("s_VUK", 3)
        self.assertEventCalled("whatif_monkey_fracas_jr", 1)
        # the award banner shows for 5 seconds first
        self.assertModeNotRunning("monkey_fracas_jr")
        self.advance_time_and_run(3)
        self.assertModeRunning("monkey_fracas_jr")
        vuk = self.machine.ball_devices["bd_VUK"]

        # the ball stays put while playing, and on the game over screen
        self.advance_time_and_run(10)   # the first planet hits the ship
        self.assertModeRunning("monkey_fracas_jr")
        self.assertModeRunning("whatif")
        self.assertEqual(1, vuk.balls)
        self.machine.game.player.mfj_score = 3000
        score = self.machine.game.player.score
        self.advance_time_and_run(10)
        self.assertModeNotRunning("monkey_fracas_jr")
        self.assertModeNotRunning("whatif")
        self.assertEqual(0, vuk.balls)
        self.assertPlayerVarEqual(score + 3000, "score")
        self.assertTrue(self.machine.flippers["left_flipper"]._enabled)
        self.assertModeRunning("game")
