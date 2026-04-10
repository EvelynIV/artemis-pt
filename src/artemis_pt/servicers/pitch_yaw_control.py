from __future__ import annotations

"""基于控制环封装的仅位置模式 gRPC 电机驱动服务。"""

import logging
import threading
import time
from concurrent import futures
from typing import Protocol

import grpc
import numpy as np

from artemis_pt.dynamixel.control_adapter import PITCH_RANGE_RAD
from artemis_pt.dynamixel.control_loop import (
    CONTROL_PERIOD_SEC,
    ControlLoopState,
    LatestValueControlLoop,
)
from artemis_pt.dynamixel.contronller import DynamixelConfig
from artemis_pt.proto import pitch_yaw_control_pb2 as pb2
from artemis_pt.proto import pitch_yaw_control_pb2_grpc as pb2_grpc

DEFAULT_GRPC_HOST = "0.0.0.0"
DEFAULT_GRPC_PORT = 50051
DEFAULT_GRPC_WORKERS = 4
logger = logging.getLogger(__name__)


class ControlLoopProtocol(Protocol):
    """gRPC servicer 所依赖的最小控制环接口。"""

    def start(self) -> None: ...

    def stop(self) -> None: ...

    def submit_target(self, target_rad: np.ndarray) -> None: ...

    def get_state(self) -> ControlLoopState: ...


class StreamRequestError(Exception):
    """可直接映射为 gRPC 状态码的流式请求异常。"""

    def __init__(self, code: grpc.StatusCode, details: str):
        super().__init__(details)
        self.code = code
        self.details = details


def _build_motor_state(
    *,
    telemetry: np.ndarray | None,
    fallback_state: np.ndarray | None,
    index: int,
) -> pb2.MotorState:
    """根据五维遥测或兜底位置状态构造单电机反馈消息。"""

    telemetry_array = None if telemetry is None else np.asarray(telemetry, dtype=np.float64)
    if telemetry_array is not None and telemetry_array.shape == (2, 5):
        values = telemetry_array[index]
        return pb2.MotorState(
            position_rad=float(values[0]),
            velocity_rad_per_sec=float(values[1]),
            current=float(values[2]),
            voltage=float(values[3]),
            temperature=float(values[4]),
        )

    fallback_array = None if fallback_state is None else np.asarray(fallback_state, dtype=np.float64)
    position_rad = 0.0
    if fallback_array is not None and fallback_array.shape == (2,):
        position_rad = float(fallback_array[index])

    return pb2.MotorState(position_rad=position_rad)


def build_feedback_message(state: ControlLoopState) -> pb2.PitchYawFeedback:
    """把控制环最新快照转换为 gRPC 反馈消息。"""

    last_error = state.last_error or state.worker_error or ""
    return pb2.PitchYawFeedback(
        state=pb2.PitchYawState(
            timestamp_ns=time.time_ns(),
            active_mode=pb2.CONTROL_MODE_POSITION,
            pitch=_build_motor_state(
                telemetry=state.latest_telemetry,
                fallback_state=state.latest_state,
                index=0,
            ),
            yaw=_build_motor_state(
                telemetry=state.latest_telemetry,
                fallback_state=state.latest_state,
                index=1,
            ),
        ),
        pitch_out_of_range=bool(state.latest_pitch_out_of_range),
        is_faulted=bool(state.is_faulted or state.worker_error),
        last_error=last_error,
    )


def command_to_position_target(command: pb2.PitchYawCommand) -> np.ndarray:
    """校验位置命令并转换成 pitch/yaw 目标向量。"""

    command_name = command.WhichOneof("command")
    if command_name != "position":
        raise StreamRequestError(
            grpc.StatusCode.INVALID_ARGUMENT,
            "only position commands are supported by this server",
        )
    if command.mode not in (
        pb2.CONTROL_MODE_UNSPECIFIED,
        pb2.CONTROL_MODE_POSITION,
    ):
        raise StreamRequestError(
            grpc.StatusCode.INVALID_ARGUMENT,
            "only CONTROL_MODE_POSITION is currently supported",
        )

    target = np.array(
        [command.position.pitch_rad, command.position.yaw_rad],
        dtype=np.float64,
    )
    if not np.all(np.isfinite(target)):
        raise StreamRequestError(
            grpc.StatusCode.INVALID_ARGUMENT,
            "position target must contain finite pitch/yaw values",
        )

    pitch_rad = float(target[0])
    if not 0.0 <= pitch_rad <= PITCH_RANGE_RAD:
        raise StreamRequestError(
            grpc.StatusCode.INVALID_ARGUMENT,
            f"pitch must be within [0, pi/2], got {pitch_rad}",
        )

    return target


class _RequestReader:
    """后台消费客户端请求，使服务端能持续推送反馈。"""

    def __init__(
        self,
        *,
        request_iterator,
        context: grpc.ServicerContext,
        loop: ControlLoopProtocol,
    ) -> None:
        self._request_iterator = request_iterator
        self._context = context
        self._loop = loop
        self._done = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name="grpc-request-reader",
            daemon=True,
        )
        self._lock = threading.Lock()
        self._error: StreamRequestError | None = None

    @property
    def done(self) -> threading.Event:
        return self._done

    def start(self) -> None:
        """启动后台线程，持续读取客户端请求。"""

        self._thread.start()

    def join(self, timeout: float | None = None) -> None:
        """等待后台请求读取线程结束。"""

        self._thread.join(timeout=timeout)

    def pop_error(self) -> StreamRequestError | None:
        """取出首个请求侧异常；如果没有则返回空。"""

        with self._lock:
            error = self._error
            self._error = None
        return error

    def _set_error(self, error: StreamRequestError) -> None:
        with self._lock:
            if self._error is None:
                self._error = error

    def _run(self) -> None:
        try:
            for request in self._request_iterator:
                self._loop.submit_target(command_to_position_target(request))
        except StreamRequestError as exc:
            logger.exception("request stream validation failed: %s", exc)
            self._set_error(exc)
        except Exception as exc:
            if self._context.is_active():
                logger.exception("request stream failed unexpectedly: %r", exc)
                self._set_error(
                    StreamRequestError(
                        grpc.StatusCode.UNKNOWN,
                        f"request stream failed: {exc!r}",
                    )
                )
        finally:
            self._done.set()


class PositionOnlyPitchYawControlServicer(pb2_grpc.PitchYawControlServiceServicer):
    """仅支持位置控制的双向流 gRPC servicer。"""

    def __init__(
        self,
        loop: ControlLoopProtocol,
        *,
        feedback_period_sec: float = CONTROL_PERIOD_SEC,
    ) -> None:
        if feedback_period_sec <= 0.0:
            raise ValueError(
                f"feedback_period_sec must be > 0, got {feedback_period_sec}"
            )
        self._loop = loop
        self._feedback_period_sec = float(feedback_period_sec)
        self._stream_lock = threading.Lock()

    def StreamControl(self, request_iterator, context):
        """接收位置目标流，并持续返回电机反馈流。"""

        logger.info("StreamControl started from peer=%s", context.peer())
        if not self._stream_lock.acquire(blocking=False):
            logger.error(
                "rejecting StreamControl from peer=%s because another stream is active",
                context.peer(),
            )
            context.abort(
                grpc.StatusCode.RESOURCE_EXHAUSTED,
                "only one active control stream is supported",
            )

        reader = _RequestReader(
            request_iterator=request_iterator,
            context=context,
            loop=self._loop,
        )
        reader.start()
        last_logged_loop_error: str | None = None
        last_logged_worker_error: str | None = None

        try:
            while context.is_active():
                error = reader.pop_error()
                if error is not None:
                    logger.error(
                        "request stream error from peer=%s code=%s details=%s",
                        context.peer(),
                        error.code,
                        error.details,
                    )
                    context.abort(error.code, error.details)

                state = self._loop.get_state()
                if state.last_error and state.last_error != last_logged_loop_error:
                    logger.error(
                        "control loop state error for peer=%s faulted=%s consecutive_error_count=%s last_error=%s",
                        context.peer(),
                        state.is_faulted,
                        state.consecutive_error_count,
                        state.last_error,
                    )
                    last_logged_loop_error = state.last_error

                if (
                    state.worker_error is not None
                    and state.worker_error != last_logged_worker_error
                ):
                    logger.error(
                        "control loop worker error for peer=%s: %s",
                        context.peer(),
                        state.worker_error,
                    )
                    last_logged_worker_error = state.worker_error

                yield build_feedback_message(state)

                if state.worker_error is not None:
                    context.abort(grpc.StatusCode.ABORTED, state.worker_error)

                time.sleep(self._feedback_period_sec)
        except GeneratorExit:
            if last_logged_worker_error or last_logged_loop_error:
                logger.info(
                    "StreamControl closed for peer=%s after prior loop error worker_error=%s last_error=%s",
                    context.peer(),
                    last_logged_worker_error,
                    last_logged_loop_error,
                )
            else:
                logger.info("StreamControl closed by peer=%s", context.peer())
            raise
        except Exception:
            logger.error("StreamControl failed for peer=%s", context.peer(), exc_info=True)
            raise
        finally:
            logger.info("StreamControl closing for peer=%s", context.peer())
            reader.join(timeout=1.0)
            self._stream_lock.release()


class PitchYawGrpcServer:
    """持有共享控制环，并通过 gRPC 对外暴露服务。"""

    def __init__(
        self,
        *,
        host: str = DEFAULT_GRPC_HOST,
        port: int = DEFAULT_GRPC_PORT,
        config: DynamixelConfig | None = None,
        control_period_sec: float = CONTROL_PERIOD_SEC,
        feedback_period_sec: float | None = None,
        max_consecutive_errors: int = 3,
    ) -> None:
        self._loop = LatestValueControlLoop(
            config=config,
            period_sec=control_period_sec,
            max_consecutive_errors=max_consecutive_errors,
        )
        self._servicer = PositionOnlyPitchYawControlServicer(
            self._loop,
            feedback_period_sec=(
                control_period_sec
                if feedback_period_sec is None
                else feedback_period_sec
            ),
        )
        self._server = grpc.server(futures.ThreadPoolExecutor(max_workers=1))
        pb2_grpc.add_PitchYawControlServiceServicer_to_server(
            self._servicer,
            self._server,
        )

        self.address = f"{host}:{port}"
        bound_port = self._server.add_insecure_port(self.address)
        if bound_port == 0:
            raise RuntimeError(f"failed to bind gRPC server on {self.address}")
        self._is_started = False

    def start(self) -> None:
        """启动控制环和 gRPC 服务。"""

        if self._is_started:
            return
        self._loop.start()
        self._server.start()
        self._is_started = True

    def stop(self, grace: float = 1.0) -> None:
        """先停止 gRPC 服务，再停止共享控制环。"""

        try:
            if self._is_started:
                self._server.stop(grace).wait(grace)
                self._is_started = False
        finally:
            self._loop.stop()

    def wait_for_termination(self) -> None:
        """阻塞等待底层 gRPC 服务退出。"""

        self._server.wait_for_termination()


__all__ = [
    "DEFAULT_GRPC_HOST",
    "DEFAULT_GRPC_PORT",
    "DEFAULT_GRPC_WORKERS",
    "PitchYawGrpcServer",
    "PositionOnlyPitchYawControlServicer",
    "build_feedback_message",
    "command_to_position_target",
]
