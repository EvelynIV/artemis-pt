from __future__ import annotations

import logging
from typing import Optional

import typer

from artemis_pt.dynamixel.contronller import DynamixelConfig
from artemis_pt.servicers.pitch_yaw_control import PitchYawGrpcServer

app = typer.Typer(no_args_is_help=True)


@app.command("serve-grpc")
def serve_grpc(
    device: str = typer.Argument(
        ...,
        help="Dynamixel 串口设备名。",
        envvar="ARTEMIS_PT_DEVICE",
    ),
    baudrate: int = typer.Option(
        1_000_000,
        help="Dynamixel 串口波特率。",
        envvar="ARTEMIS_PT_BAUDRATE",
    ),
    pitch_id: int = typer.Option(
        1,
        help="Pitch 电机 ID。",
        envvar="ARTEMIS_PT_PITCH_ID",
    ),
    yaw_id: int = typer.Option(
        2,
        help="Yaw 电机 ID。",
        envvar="ARTEMIS_PT_YAW_ID",
    ),
    frequency: float = typer.Option(
        100.0,
        help="底层控制环频率，单位 Hz。",
        envvar="ARTEMIS_PT_FREQUENCY",
    ),
    feedback_hz: Optional[float] = typer.Option(
        None,
        help="gRPC 反馈刷新频率，单位 Hz；不传则跟随控制环频率。",
        envvar="ARTEMIS_PT_FEEDBACK_HZ",
    ),
    max_errors: int = typer.Option(
        3,
        help="连续错误达到该次数后控制环故障退出。",
        envvar="ARTEMIS_PT_MAX_ERRORS",
    ),
    host: str = typer.Option(
        "0.0.0.0",
        help="gRPC 服务绑定地址。",
        envvar="GRPC_HOST",
    ),
    port: int = typer.Option(
        50051,
        help="gRPC 服务监听端口。",
        envvar="GRPC_PORT",
    ),
):
    logger = logging.getLogger(__name__)
    logging.basicConfig(
        level=logging.INFO,
        format="[%(asctime)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    logger.info("Starting gRPC server with the following configuration:")
    logger.info(f"  Device: {device}")
    logger.info(f"  Baudrate: {baudrate}")
    logger.info(f"  Pitch ID: {pitch_id}")
    logger.info(f"  Yaw ID: {yaw_id}")
    logger.info(f"  Control Frequency: {frequency} Hz")
    logger.info(
        f"  Feedback Frequency: {feedback_hz if feedback_hz is not None else 'Same as control frequency'}"
    )
    logger.info(f"  Max Consecutive Errors: {max_errors}")

    if frequency <= 0.0:
        raise typer.BadParameter("frequency must be > 0")
    if feedback_hz is not None and feedback_hz <= 0.0:
        raise typer.BadParameter("feedback-hz must be > 0")

    config = DynamixelConfig(
        device_name=device,
        baudrate=baudrate,
        dxl_ids=(pitch_id, yaw_id),
    )
    control_period_sec = 1.0 / frequency
    feedback_period_sec = None if feedback_hz is None else (1.0 / feedback_hz)
    server = PitchYawGrpcServer(
        host=host,
        port=port,
        config=config,
        control_period_sec=control_period_sec,
        feedback_period_sec=feedback_period_sec,
        max_consecutive_errors=max_errors,
    )

    server.start()
    typer.echo(f"gRPC motor driver listening on {server.address}")

    try:
        server.wait_for_termination()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()


if __name__ == "__main__":
    app()
