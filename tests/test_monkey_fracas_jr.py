from unittest.mock import patch

from mpf.tests.MpfMachineTestCase import MpfMachineTestCase

ROW_ORDER = "abcdefg"
TITLE_SECS = 6.5    # from starting the mode until the wave is running


class TestMonkeyFracasJr(MpfMachineTestCase):

    """Tests the game logic only, without graphics, so that it runs quickly.

    These don't notice if something is drawn wrong or not at all. Play the mode
    to check how it looks.
    """

    def _start_video_mode(self, stop_wave=True):
        """Start a game and the video mode, and wait for the title to end."""
        for switch in ("s_start", "s_shooter_lane", "s_cap1"):
            self.hit_and_release_switch(switch)
            self.advance_time_and_run(1)
        for event in ("mfj_no_charge", "mfj_ship_crashed", "mfj_laser_fired"):
            self.mock_event(event)
        self.post_event("start_video_mode")
        self.advance_time_and_run(TITLE_SECS)
        self.assertModeRunning("monkey_fracas_jr")
        self.mode = self.machine.modes["monkey_fracas_jr"]
        if stop_wave:   # most tests launch their own planets
            self._stop_wave()

    def _stop_wave(self):
        # the mode's own event for stopping the wave; it leaves play running
        self.post_event("mfj_game_over")
        self.advance_time_and_run(.1)

    def _move_to(self, row, settle=1.2):
        steps = ROW_ORDER.index(row) - ROW_ORDER.index(self.mode._row)
        for _ in range(abs(steps)):
            self.hit_and_release_switch(
                "s_left_flipper" if steps < 0 else "s_mag_button")
            self.advance_time_and_run(.05)
        self.assertEqual(row, self.mode._row)
        self.advance_time_and_run(settle)

    def _fire(self):
        self.hit_and_release_switch("s_right_flipper")
        self.advance_time_and_run(.05)

    def _assert_in_flight(self, planets, lasers):
        self.assertEqual(planets, len(self.mode._planets))
        self.assertEqual(lasers, len(self.mode._lasers))

    def test_shoot_planet_in_every_row(self):
        self._start_video_mode()
        for hits, row in enumerate(ROW_ORDER, 1):
            self._move_to(row)
            self.post_event(f"planet_obstacle_{row}_appears")
            self.advance_time_and_run(.5)
            self._assert_in_flight(planets=1, lasers=0)
            self._fire()
            self._assert_in_flight(planets=1, lasers=1)
            self.advance_time_and_run(1.5)
            self.assertPlayerVarEqual(hits, "total_laser_hits")
            self._assert_in_flight(planets=0, lasers=0)
        # 1000 + 2000 + ... + 7000
        self.assertPlayerVarEqual(28000, "mfj_score")
        self.assertModeRunning("monkey_fracas_jr")

    def test_laser_in_another_row_misses(self):
        self._start_video_mode()
        self._move_to("b")
        self.post_event("planet_obstacle_a_appears")
        self.advance_time_and_run(.5)
        self._fire()
        self.advance_time_and_run(4)
        self.assertPlayerVarEqual(0, "total_laser_hits")
        self._assert_in_flight(planets=0, lasers=0)
        # the ship was one row away, which is a near miss and not a crash
        self.assertEventNotCalled("mfj_ship_crashed")

    def test_four_lasers_then_no_charge_then_reload(self):
        self._start_video_mode()
        self.mock_event("laser_charge0")
        self.mock_event("laser_charge4")
        for _ in range(5):
            self._fire()
        self.assertEventCalled("mfj_laser_fired", 4)
        self.assertEventCalled("mfj_no_charge", 1)
        self.assertEventCalled("laser_charge0", 1)
        self.assertEventNotCalled("laser_charge4")
        self.advance_time_and_run(3)
        self._assert_in_flight(planets=0, lasers=0)
        self.assertEventCalled("laser_charge4", 1)
        self._fire()
        self.assertEventCalled("mfj_laser_fired", 5)

    def test_crash_in_every_row_ends_mode(self):
        self._start_video_mode()
        for row in ROW_ORDER:
            self.mock_event("start_bad_game_over")
            self._move_to(row)
            self.post_event(f"planet_obstacle_{row}_appears")
            self.advance_time_and_run(1.5)
            self.assertEventNotCalled("mfj_ship_crashed")
            self.advance_time_and_run(2.5)
            self.assertEventCalled("mfj_ship_crashed", 1)
            self.assertEventCalled("start_bad_game_over", 1)
            # controls do nothing once the game is over
            self._fire()
            self.assertEventNotCalled("mfj_laser_fired")
            self.advance_time_and_run(8)
            self.assertModeNotRunning("monkey_fracas_jr")
            self.assertModeRunning("game")
            if row != ROW_ORDER[-1]:
                self._restart_video_mode()

    def _restart_video_mode(self):
        self.mock_event("mfj_ship_crashed")
        self.post_event("start_video_mode")
        self.advance_time_and_run(TITLE_SECS)
        self.assertModeRunning("monkey_fracas_jr")
        self._stop_wave()

    def test_planet_explosion(self):
        self._start_video_mode()
        self._move_to("b")
        self.post_event("planet_obstacle_b_appears")
        self.advance_time_and_run(.5)
        self._fire()
        with patch.object(self.mode, "_explode",
                          wraps=self.mode._explode) as explode:
            self.advance_time_and_run(1.5)
        explode.assert_called_once()
        explosion, x, y = explode.call_args[0]
        self.assertEqual("mfj_planet_explosion", explosion)
        # in the planet's row, somewhere between the ship and the screen edge
        self.assertEqual(818, y)
        self.assertTrue(426 < x < 1920, x)
        self.assertModeRunning("monkey_fracas_jr")

    def test_ship_explosion(self):
        self._start_video_mode()
        self.post_event("planet_obstacle_d_appears")
        with patch.object(self.mode, "_explode",
                          wraps=self.mode._explode) as explode:
            self.advance_time_and_run(4)
        explode.assert_called_once()
        explosion, x, y = explode.call_args[0]
        self.assertEqual("mfj_ship_explosion", explosion)
        # on the ship
        self.assertEqual(540, y)
        self.assertTrue(188 <= x <= 426, x)
        self._assert_in_flight(planets=0, lasers=0)

    def _hypnotoad_playing(self):
        shows = self.machine.show_player.instances["base"]["show_player"]
        return "hypnotoad_light_pulse_show" in shows

    def test_magnet_button_does_not_play_hypnotoad(self):
        self._start_video_mode()
        self.hit_switch_and_run("s_mag_button", .5)
        self.assertEqual("e", self.mode._row)
        self.assertFalse(self._hypnotoad_playing())
        self.release_switch_and_run("s_mag_button", .5)
        # it comes back when the mode is over
        self.post_event("end_video_mode")
        self.advance_time_and_run(1)
        self.hit_switch_and_run("s_mag_button", .5)
        self.assertTrue(self._hypnotoad_playing())
        # starting the mode with the button held down stops the clip
        self.post_event("start_video_mode")
        self.advance_time_and_run(1)
        self.assertFalse(self._hypnotoad_playing())
        self.release_switch_and_run("s_mag_button", .5)
        self.assertFalse(self._hypnotoad_playing())

    def test_dodging_at_the_last_moment(self):
        self._start_video_mode()
        self.post_event("planet_obstacle_d_appears")
        self.advance_time_and_run(1.2)
        self._move_to("e")
        self.advance_time_and_run(4)
        self.assertEventNotCalled("mfj_ship_crashed")
        self.assertModeRunning("monkey_fracas_jr")

    def test_full_wave_survived_then_score_resets(self):
        self._start_video_mode(stop_wave=False)
        self.mock_event("start_good_game_over")
        for row in ROW_ORDER:
            self.mock_event(f"planet_obstacle_{row}_appears")
        self.mode._is_crashing = lambda planet: False
        # the first planet comes down the row the ship starts in
        self.advance_time_and_run(2)
        self._fire()
        self.advance_time_and_run(2)
        self.assertPlayerVarEqual(1000, "mfj_score")
        self.advance_time_and_run(58)
        self.assertEqual(30, sum(
            self._events[f"planet_obstacle_{row}_appears"]
            for row in ROW_ORDER))
        self.assertEventNotCalled("start_good_game_over")
        self.advance_time_and_run(3)
        self.assertEventCalled("start_good_game_over")
        self.advance_time_and_run(8)
        self.assertModeNotRunning("monkey_fracas_jr")
        self.post_event("start_video_mode")
        self.advance_time_and_run(1)
        self.assertPlayerVarEqual(0, "mfj_score")
        self.assertPlayerVarEqual(0, "total_laser_hits")

    def test_crash_cancels_the_rest_of_the_wave(self):
        self._start_video_mode(stop_wave=False)
        self.mock_event("start_good_game_over")
        # stay put: the first planet is in the row the ship starts in
        self.advance_time_and_run(6)
        self.assertEventCalled("mfj_ship_crashed", 1)
        self.advance_time_and_run(8)
        self.assertModeNotRunning("monkey_fracas_jr")
        self.advance_time_and_run(45)
        self.assertEventNotCalled("start_good_game_over")
