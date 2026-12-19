from mpf.tests.MpfMachineTestCase import MpfMachineTestCase


class TestCoilsOffInAttract(MpfMachineTestCase):

    """Nothing the player can fire may be live when no game is running."""

    def _player_coils(self):
        return (list(self.machine.flippers.values())
                + list(self.machine.autofire_coils.values()))

    def _start_game(self):
        for switch in ("s_start", "s_shooter_lane", "s_cap1"):
            self.hit_and_release_switch(switch)
            self.advance_time_and_run(1)
        self.assertModeRunning("game")
        for device in self._player_coils():
            self.assertTrue(device._enabled, device.name)

    def _assert_all_off_in_attract(self):
        self.assertModeRunning("attract")
        self.assertModeNotRunning("game")
        for device in self._player_coils():
            self.assertFalse(device._enabled, device.name)
        # no switch is wired to fire a coil by itself
        self.assertEqual({}, self.machine.default_platform.rules)

    def _end_last_ball(self):
        self.machine.game.player.ball = self.machine.game.balls_per_game
        self.machine.game.end_ball()
        self.advance_time_and_run(60)

    def test_power_up(self):
        self._assert_all_off_in_attract()

    def test_after_normal_game(self):
        self._start_game()
        self._end_last_ball()
        self._assert_all_off_in_attract()

    def test_after_game_ends_during_video_mode(self):
        self._start_game()
        self.post_event("start_video_mode")
        self.advance_time_and_run(7)
        self._end_last_ball()
        self._assert_all_off_in_attract()

    def test_after_game_is_ended_early(self):
        # end_game is what holding start, or the inactivity timer, posts
        self._start_game()
        self.post_event("end_game")
        self.advance_time_and_run(60)
        self._assert_all_off_in_attract()

    def test_after_game_is_ended_early_during_video_mode(self):
        self._start_game()
        self.post_event("start_video_mode")
        self.advance_time_and_run(7)
        self.post_event("end_game")
        self.advance_time_and_run(60)
        self._assert_all_off_in_attract()

    def test_coils_work_again_in_the_next_game(self):
        self._start_game()
        self._end_last_ball()
        self._assert_all_off_in_attract()
        # the ball rolls back into the trough
        for switch in ("s_trough1", "s_trough2", "s_trough3"):
            self.hit_switch_and_run(switch, 1)
        self._start_game()
