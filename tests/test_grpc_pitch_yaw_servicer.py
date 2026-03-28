from __future__ import annotations

import unittest

import grpc
import numpy as np

from artemis_pt.dynamixel.control_loop import ControlLoopState
from artemis_pt.proto import pitch_yaw_control_pb2 as pb2
from artemis_pt.servicers.pitch_yaw_control import (
    build_feedback_message,
    command_to_position_target,
)


class GrpcPitchYawServicerTest(unittest.TestCase):
    def test_command_to_position_target_accepts_position_mode(self) -> None:
        command = pb2.PitchYawCommand(
            timestamp_ns=123,
            mode=pb2.CONTROL_MODE_POSITION,
            position=pb2.PositionCommand(pitch_rad=0.25, yaw_rad=-0.5),
        )

        target = command_to_position_target(command)

        np.testing.assert_allclose(target, np.array([0.25, -0.5], dtype=np.float64))

    def test_command_to_position_target_rejects_non_position_mode(self) -> None:
        command = pb2.PitchYawCommand(
            timestamp_ns=123,
            mode=pb2.CONTROL_MODE_VELOCITY,
            velocity=pb2.VelocityCommand(
                pitch_rad_per_sec=0.25,
                yaw_rad_per_sec=-0.5,
            ),
        )

        with self.assertRaisesRegex(Exception, "only position commands are supported"):
            command_to_position_target(command)

    def test_non_position_command_uses_invalid_argument_status(self) -> None:
        command = pb2.PitchYawCommand(
            timestamp_ns=123,
            mode=pb2.CONTROL_MODE_CURRENT,
            current=pb2.CurrentCommand(pitch_current=1.0, yaw_current=2.0),
        )

        with self.assertRaises(Exception) as raised:
            command_to_position_target(command)

        self.assertEqual(raised.exception.code, grpc.StatusCode.INVALID_ARGUMENT)

    def test_build_feedback_message_uses_latest_telemetry(self) -> None:
        state = ControlLoopState(
            is_running=True,
            is_faulted=False,
            latest_target=np.array([0.2, -0.4], dtype=np.float64),
            last_target=np.array([0.2, -0.4], dtype=np.float64),
            latest_state=np.array([0.1, -0.3], dtype=np.float64),
            latest_telemetry=np.array(
                [
                    [0.1, 0.2, 1.0, 12.0, 30.0],
                    [-0.3, -0.4, 2.0, 12.1, 31.0],
                ],
                dtype=np.float64,
            ),
            latest_pitch_out_of_range=False,
            last_write_ok=True,
            last_telemetry_ok=True,
            last_error=None,
            consecutive_error_count=0,
            tick_count=1,
            last_tick_time=1.0,
            worker_error=None,
        )

        feedback = build_feedback_message(state)

        self.assertEqual(feedback.state.active_mode, pb2.CONTROL_MODE_POSITION)
        self.assertAlmostEqual(feedback.state.pitch.position_rad, 0.1)
        self.assertAlmostEqual(feedback.state.pitch.velocity_rad_per_sec, 0.2)
        self.assertAlmostEqual(feedback.state.pitch.current, 1.0)
        self.assertAlmostEqual(feedback.state.yaw.position_rad, -0.3)
        self.assertAlmostEqual(feedback.state.yaw.temperature, 31.0)


if __name__ == "__main__":
    unittest.main()
