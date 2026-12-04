"""FUN_0001c264 [0x0001c264]: a device that fails its eject `retries` times in a row (table 0x040e41f4 + dev * 0x24, byte +0x22: 30 for the AUTO
PLUNGER, 12 for the VIDEO GAME VUK) is flagged and the OPERATOR ALERT deff 12 (deff_012_operator_alert 0x010350e8) starts."""
from tests.tron_test import TronTestCase


class DeviceMalfunctionTest(TronTestCase):
    def fail(self, device, n):
        self.machine.events.post("balldevice_%s_ball_eject_failed" % device, target=None, balls=1, retry=True, num_attempts=n)
        self.advance_time_and_run(0.1)

    def test_vuk_malfunctions_after_12_failed_ejects(self):
        for n in range(1, 12):
            self.fail("bd_vuk", n)
        self.assertFalse(self.tron.display.running(12))
        self.fail("bd_vuk", 12)
        self.assertTrue(self.tron.display.running(12))
        self.assertIn("bd_vuk", self.tron.device_malfunction)

    def test_auto_plunger_needs_30(self):
        self.fail("bd_shooter_lane", 29)
        self.assertFalse(self.tron.display.running(12))
        self.fail("bd_shooter_lane", 30)
        self.assertTrue(self.tron.display.running(12))
