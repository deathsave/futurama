from mpf.tests.MpfMachineTestCase import MpfMachineTestCase


class TestCryolabSecretStart(MpfMachineTestCase):

    """Cryolab delivery only starts if the player knows the secret."""

    def _start_game(self):
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(1)
        self.assertModeRunning("base")
        self.assertModeNotRunning("cryolab_delivery")

    def _plunge(self):
        self.hit_and_release_switch("s_shooter_lane")
        self.advance_time_and_run(1)

    def _verify_normal_ball(self):
        self.assertModeNotRunning("cryolab_delivery")
        self.assertModeRunning("delivery_manager")
        self.assertModeRunning("crew_manager")
        self.assertModeRunning("slurm_caps")
        self.assertEqual(
            "skillshots_active",
            self.machine.state_machines.normal_skillshots_state_machine.state)

    def test_normal_plunge(self):
        self._start_game()
        self._plunge()
        self._verify_normal_ball()

        # holding the flipper once the ball is in play does nothing
        self.hit_switch_and_run("s_left_flipper", 4)
        self.assertModeNotRunning("cryolab_delivery")

    def test_short_hold(self):
        self._start_game()
        self.hit_switch_and_run("s_left_flipper", 2)
        self.release_switch_and_run("s_left_flipper", 0)
        self._plunge()
        self._verify_normal_ball()

    def test_long_hold(self):
        self._start_game()
        self.hit_switch_and_run("s_left_flipper", 4)
        self.assertModeNotRunning("cryolab_delivery")
        self._plunge()
        self.assertModeRunning("cryolab_delivery")
        self.assertModeNotRunning("delivery_manager")
        self.assertModeNotRunning("crew_manager")
        self.assertModeNotRunning("slurm_caps")
        self.assertEqual(
            "panuccis", self.machine.state_machines.cryolab_delivery_state.state)
        self.assertEqual(
            "waiting",
            self.machine.state_machines.normal_skillshots_state_machine.state)
